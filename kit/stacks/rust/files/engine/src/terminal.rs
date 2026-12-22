use std::collections::VecDeque;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::sync::mpsc::{sync_channel, Receiver, SyncSender};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::thread;

use portable_pty::{native_pty_system, ChildKiller, CommandBuilder, MasterPty, PtySize};
use serde_json::{json, Value};

use crate::config::{self, Config, Env};
use crate::{files, lookup, APP_NAME};

const SCROLLBACK: usize = 256 * 1024;
const QUEUE: usize = 4000;
pub const COLS: std::ops::RangeInclusive<u64> = 10..=500;
pub const ROWS: std::ops::RangeInclusive<u64> = 4..=200;
const SESSIONS_MAX: usize = 16;
pub const SOCKETS_MAX: usize = 24;
const SECRETS: [&str; 5] = ["FORMSTARTER_TOKEN", "FORMSTARTER_WINDOW_KEY_STDOUT", "FORMSTARTER_WINDOW_CLAIM", "FORMSTARTER_TAB_TOKEN", "FORMSTARTER_MCP_URL"];

#[derive(Clone)]
pub enum Message {
    Text(String),
    Exit,
    Status(String),
}

pub struct Start {
    pub argv: Vec<String>,
    pub env: Env,
    pub cwd: PathBuf,
    pub title: Option<String>,
    pub kind: String,
    pub cols: u16,
    pub rows: u16,
}

struct Live {
    master: Option<Box<dyn MasterPty + Send>>,
    killer: Option<Box<dyn ChildKiller + Send + Sync>>,
    chunks: VecDeque<String>,
    size: usize,
    total: u64,
    alive: bool,
    gen: u64,
    status: String,
    argv: Vec<String>,
    cols: u16,
    rows: u16,
    readers: Vec<SyncSender<Message>>,
    on_close: Vec<Box<dyn FnOnce() + Send>>,
}

pub struct Session {
    pub id: String,
    pub title: String,
    pub kind: String,
    pub cwd: PathBuf,
    env: Env,
    writer: Mutex<Option<Box<dyn Write + Send>>>,
    live: Mutex<Live>,
}

#[derive(Default)]
pub struct Terminals {
    sessions: Mutex<Vec<Arc<Session>>>,
}

pub enum Refused {
    Missing(String),
    Conflict(String),
    Failed(String),
}

impl Session {
    fn held(&self) -> MutexGuard<'_, Live> {
        self.live.lock().unwrap_or_else(PoisonError::into_inner)
    }

    fn writer(&self) -> MutexGuard<'_, Option<Box<dyn Write + Send>>> {
        self.writer.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn describe(&self) -> Value {
        let live = self.held();
        let mut out = json!({ "id": self.id, "title": self.title, "alive": live.alive, "kind": self.kind, "tip": self.cwd.to_string_lossy() });
        if !live.status.is_empty() {
            out["status"] = json!(live.status);
        }
        out
    }

    pub fn alive(&self) -> bool {
        self.held().alive
    }

    pub fn printed(&self) -> u64 {
        self.held().total
    }

    fn send(live: &mut Live, message: &Message) {
        live.readers.retain(|r| r.try_send(message.clone()).is_ok());
    }

    fn keep(live: &mut Live, text: String) {
        live.size += text.len();
        live.total += text.len() as u64;
        live.chunks.push_back(text.clone());
        while live.size > SCROLLBACK && live.chunks.len() > 1 {
            live.size -= live.chunks.pop_front().map_or(0, |t| t.len());
        }
        Session::send(live, &Message::Text(text));
    }

    pub fn feed(&self, text: &str) {
        Session::keep(&mut self.held(), text.replace("\r\n", "\n").replace('\n', "\r\n"));
    }

    pub fn set_status(&self, text: &str) {
        let mut live = self.held();
        if live.status != text {
            live.status = text.to_string();
            Session::send(&mut live, &Message::Status(text.to_string()));
        }
    }

    pub fn attach(&self) -> Receiver<Message> {
        let mut live = self.held();
        let (tx, rx) = sync_channel(QUEUE);
        let _ = tx.try_send(Message::Text(live.chunks.iter().map(String::as_str).collect()));
        if !live.alive {
            let _ = tx.try_send(Message::Exit);
        }
        if !live.status.is_empty() {
            let _ = tx.try_send(Message::Status(live.status.clone()));
        }
        live.readers.push(tx);
        rx
    }

    pub fn write(&self, data: &str) {
        if let Some(writer) = self.writer().as_mut() {
            let _ = writer.write_all(data.as_bytes()).and_then(|()| writer.flush());
        }
    }

    pub fn resize(&self, cols: u16, rows: u16) {
        let mut live = self.held();
        (live.cols, live.rows) = (cols, rows);
        if let Some(master) = &live.master {
            let _ = master.resize(size(cols, rows));
        }
    }

    pub fn use_words(&self, argv: Vec<String>) {
        self.held().argv = argv;
    }

    pub fn when_closed(&self, done: impl FnOnce() + Send + 'static) {
        self.held().on_close.push(Box::new(done));
    }

    fn begin(self: &Arc<Session>, argv: &[String]) -> Result<(), String> {
        let (cols, rows) = {
            let live = self.held();
            (live.cols, live.rows)
        };
        let pair = native_pty_system().openpty(size(cols, rows)).map_err(|e| e.to_string())?;
        let mut command = CommandBuilder::new(&argv[0]);
        command.args(&argv[1..]);
        command.env_clear();
        for (name, value) in &self.env {
            command.env(name, value);
        }
        command.cwd(&self.cwd);
        let reader = pair.master.try_clone_reader().map_err(|e| e.to_string())?;
        let writer = pair.master.take_writer().map_err(|e| e.to_string())?;
        let mut child = pair.slave.spawn_command(command).map_err(|e| e.to_string())?;
        drop(pair.slave);
        let gen = {
            let mut live = self.held();
            live.gen += 1;
            live.master = Some(pair.master);
            live.killer = Some(child.clone_killer());
            live.alive = true;
            live.gen
        };
        *self.writer() = Some(writer);
        let session = Arc::clone(self);
        thread::spawn(move || {
            let _ = child.wait();
            let master = {
                let mut live = session.held();
                if live.gen == gen && cfg!(windows) { live.master.take() } else { None }
            };
            drop(master);
        });
        let session = Arc::clone(self);
        thread::spawn(move || session.pump(reader, gen));
        Ok(())
    }

    fn pump(&self, mut reader: Box<dyn Read + Send>, gen: u64) {
        let mut held: Vec<u8> = Vec::new();
        let mut chunk = vec![0u8; 65_536];
        loop {
            let n = match reader.read(&mut chunk) {
                Ok(0) => break,
                Ok(n) => n,
                Err(e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
                Err(_) => break,
            };
            held.extend_from_slice(&chunk[..n]);
            let text = whole_text(&mut held);
            let mut live = self.held();
            if live.gen != gen {
                return;
            }
            if !text.is_empty() {
                Session::keep(&mut live, text);
            }
        }
        let mut live = self.held();
        if live.gen == gen {
            live.alive = false;
            live.master = None;
            live.killer = None;
            Session::send(&mut live, &Message::Exit);
        }
    }

    fn halt(&self) {
        let (killer, master) = {
            let mut live = self.held();
            live.gen += 1;
            live.alive = false;
            (live.killer.take(), live.master.take())
        };
        #[cfg(unix)]
        let group = master.as_ref().and_then(|m| m.process_group_leader());
        if let Some(mut killer) = killer {
            let _ = killer.kill();
        }
        #[cfg(unix)]
        if let Some(group) = group.filter(|g| *g > 1) {
            unsafe { libc::killpg(group, libc::SIGHUP) };
        }
        drop(master);
        *self.writer() = None;
    }
}

fn size(cols: u16, rows: u16) -> PtySize {
    PtySize { rows, cols, pixel_width: 0, pixel_height: 0 }
}

fn whole_text(held: &mut Vec<u8>) -> String {
    let mut out = String::new();
    loop {
        match std::str::from_utf8(held) {
            Ok(text) => {
                out.push_str(text);
                held.clear();
                return out;
            }
            Err(e) => {
                let good = e.valid_up_to();
                out.push_str(&String::from_utf8_lossy(&held[..good]));
                let Some(bad) = e.error_len() else {
                    held.drain(..good);
                    return out;
                };
                out.push('\u{FFFD}');
                held.drain(..good + bad);
            }
        }
    }
}

fn shell_words(env: &Env) -> Vec<String> {
    if !cfg!(windows) {
        return vec![lookup::login_shell(env), "-l".into()];
    }
    let comspec = env.get("COMSPEC").cloned().unwrap_or_default();
    if Path::new(&comspec).is_file() {
        return vec![comspec];
    }
    match lookup::which("powershell.exe", env.get("PATH").map(String::as_str).unwrap_or_default()) {
        Some(found) => vec![found, "-NoLogo".into()],
        None => vec!["cmd.exe".into()],
    }
}

pub fn base_env(port: u16) -> Env {
    let mut env = config::env();
    env.retain(|name, _| !SECRETS.contains(&name.as_str()));
    env.insert("TERM".into(), "xterm-256color".into());
    env.insert("COLORTERM".into(), "truecolor".into());
    env.insert("FORMSTARTER_TERMINAL".into(), "1".into());
    env.insert("FORMSTARTER_ENGINE_URL".into(), format!("http://127.0.0.1:{port}"));
    env
}

pub fn workdir(config: &Config) -> PathBuf {
    let given = config::var("FORMSTARTER_TERMINAL_DIR");
    let chosen = config::expand(&given);
    if !given.is_empty() && chosen.is_dir() {
        return chosen;
    }
    config.source_tree.clone().unwrap_or_else(config::home)
}

impl Terminals {
    fn held(&self) -> MutexGuard<'_, Vec<Arc<Session>>> {
        self.sessions.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn all(&self) -> Vec<Arc<Session>> {
        self.held().clone()
    }

    pub fn list(&self) -> Vec<Value> {
        self.all().iter().map(|s| s.describe()).collect()
    }

    pub fn get(&self, id: &str) -> Option<Arc<Session>> {
        self.held().iter().find(|s| s.id == id).cloned()
    }

    pub fn open(&self, start: Start) -> Result<Arc<Session>, Refused> {
        if self.held().len() >= SESSIONS_MAX {
            return Err(Refused::Conflict(format!("{APP_NAME} keeps at most {SESSIONS_MAX} terminal tabs. Close one first.")));
        }
        if !start.cwd.is_dir() {
            return Err(Refused::Failed(format!("There is no folder {}.", start.cwd.display())));
        }
        let shells = self.held().iter().filter(|s| s.kind == "shell").count();
        let session = Session::made(start.kind, start.title.unwrap_or_else(|| format!("Terminal {}", shells + 1)), start.cwd, start.env, start.argv.clone(), start.cols, start.rows);
        session.begin(&start.argv).map_err(Refused::Failed)?;
        self.held().push(Arc::clone(&session));
        Ok(session)
    }

    pub fn shell(&self, config: &Config, port: u16, cols: u16, rows: u16, title: Option<String>) -> Result<Arc<Session>, Refused> {
        let env = base_env(port);
        self.open(Start { argv: shell_words(&env), env, cwd: workdir(config), title, kind: "shell".into(), cols, rows })
    }

    pub fn restart(&self, id: &str, config: &Config) -> Result<Arc<Session>, Refused> {
        let session = self.get(id).ok_or_else(|| Refused::Missing("There is no such terminal.".into()))?;
        if session.kind == "agent" {
            return Err(Refused::Conflict("This tab has no program to restart.".into()));
        }
        session.halt();
        let argv = {
            let mut live = session.held();
            live.chunks.clear();
            live.size = 0;
            Session::send(&mut live, &Message::Text("\u{1b}c".into()));
            live.argv.clone()
        };
        if !session.cwd.is_dir() {
            return Err(Refused::Failed(format!("There is no folder {}; close this tab and open another in {}.", session.cwd.display(), workdir(config).display())));
        }
        session.begin(&argv).map_err(Refused::Failed)?;
        Ok(session)
    }

    pub fn close(&self, id: &str) {
        let gone = {
            let mut sessions = self.held();
            sessions.iter().position(|s| s.id == id).map(|at| sessions.remove(at))
        };
        let Some(session) = gone else { return };
        session.halt();
        let done = {
            let mut live = session.held();
            Session::send(&mut live, &Message::Exit);
            std::mem::take(&mut live.on_close)
        };
        done.into_iter().for_each(|f| f());
    }

    pub fn close_all(&self) {
        for session in self.all() {
            self.close(&session.id);
        }
    }

    pub fn feed(&self, title: &str) -> (Arc<Session>, bool) {
        let mut sessions = self.held();
        if let Some(found) = sessions.iter().find(|s| s.kind == "agent") {
            return (Arc::clone(found), false);
        }
        let session = Session::made("agent".into(), title.into(), PathBuf::new(), Env::new(), Vec::new(), 100, 30);
        session.held().alive = true;
        sessions.push(Arc::clone(&session));
        (session, true)
    }
}

impl Session {
    fn made(kind: String, title: String, cwd: PathBuf, env: Env, argv: Vec<String>, cols: u16, rows: u16) -> Arc<Session> {
        Arc::new(Session {
            id: files::hex_id(12),
            title,
            kind,
            cwd,
            env,
            writer: Mutex::new(None),
            live: Mutex::new(Live {
                master: None,
                killer: None,
                chunks: VecDeque::new(),
                size: 0,
                total: 0,
                alive: false,
                gen: 0,
                status: String::new(),
                argv,
                cols,
                rows,
                readers: Vec::new(),
                on_close: Vec::new(),
            }),
        })
    }
}
