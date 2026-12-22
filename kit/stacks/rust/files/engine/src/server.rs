use std::io::BufReader;
use std::net::{TcpListener, TcpStream, ToSocketAddrs};
use std::sync::atomic::{AtomicBool, AtomicU16, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, PoisonError};
use std::thread;
use std::time::Duration;

use serde_json::{json, Value};

use crate::chat::{self, Chat};
use crate::config::Config;
use crate::consent::Consent;
use crate::document::Document;
use crate::feed::Feed;
use crate::guard::{self, Guard};
use crate::http::{self, Reply};
use crate::keys::Keys;
use crate::live::Hub;
use crate::preferences::Preferences;
use crate::programs::Programs;
use crate::registry::{Args, Command};
use crate::terminal::Terminals;
use crate::{files, lock, log, routes, ws, APP_NAME};

const CONNECTIONS_MAX: usize = 256;
const IDLE: Duration = Duration::from_secs(75);

pub struct App {
    pub config: Config,
    pub doc: Document,
    pub hub: Arc<Hub>,
    pub consent: Consent,
    pub guard: Guard,
    pub terminals: Terminals,
    pub programs: Programs,
    pub feed: Feed,
    pub chat: Chat,
    pub keys: Keys,
    pub preferences: Preferences,
    pub started: u64,
    pub terminal_sockets: AtomicUsize,
    pub chat_sockets: AtomicUsize,
    port: AtomicU16,
}

pub struct Refused {
    pub code: i32,
    pub said: String,
}

pub struct Engine {
    pub app: Arc<App>,
    pub port: u16,
    pub key: String,
    ended: AtomicBool,
    waiter: Mutex<Option<thread::JoinHandle<()>>>,
}

impl App {
    pub fn open(config: Config) -> App {
        let hub = Arc::new(Hub::default());
        App {
            doc: Document::open(&config.data),
            consent: Consent::open(&config.data, Arc::clone(&hub)),
            guard: Guard::new(&config),
            preferences: Preferences::open(&config.data),
            keys: Keys::open(&config.data),
            hub,
            terminals: Terminals::default(),
            programs: Programs::default(),
            feed: Feed::default(),
            chat: Chat::default(),
            started: log::now() as u64,
            terminal_sockets: AtomicUsize::new(0),
            chat_sockets: AtomicUsize::new(0),
            port: AtomicU16::new(crate::ENGINE_PORT),
            config,
        }
    }

    pub fn port(&self) -> u16 {
        self.port.load(Ordering::SeqCst)
    }

    fn told(&self, revision: u64) {
        self.hub.publish(&json!({ "type": "doc", "revision": revision }));
    }

    pub fn run(&self, command: &Command, args: &Args) -> Result<Value, String> {
        let done = self.doc.run(command, args)?;
        if done.changed {
            self.told(done.revision);
        }
        Ok(json!({ "ok": true, "command": command.name, "result": done.result, "revision": done.revision }))
    }

    pub fn step(&self, back: bool, steps: u64) -> Result<Value, String> {
        let done = self.doc.step(back, steps)?;
        if done.changed {
            self.told(done.revision);
        }
        Ok(done.result)
    }
}

fn bind(config: &Config) -> Result<TcpListener, Refused> {
    let open = |port: u16| (config.host.as_str(), port).to_socket_addrs().and_then(|places| TcpListener::bind(places.collect::<Vec<_>>().as_slice()));
    if config.port != 0 {
        return open(config.port).map_err(|_| Refused {
            code: 3,
            said: format!("Port {} on {} is held by another program, perhaps another {APP_NAME}. Close it, or set FORMSTARTER_PORT to a free port (0 lets the engine choose).", config.port, config.host),
        });
    }
    let kept = std::fs::read_to_string(config.data.join(lock::KEPT_PORT)).ok().and_then(|text| text.trim().parse::<u16>().ok()).filter(|port| *port >= 1024);
    kept.and_then(|port| open(port).ok()).map_or_else(|| open(0), Ok).map_err(|e| Refused { code: 3, said: format!("{APP_NAME} could not open a port on {} ({e}).", config.host) })
}

fn connection(app: &Arc<App>, stream: TcpStream) {
    let _ = stream.set_nodelay(true);
    let _ = stream.set_read_timeout(Some(IDLE));
    let Ok(copy) = stream.try_clone() else { return };
    let mut reader = BufReader::new(copy);
    loop {
        let request = match http::read(&mut reader) {
            Ok(Some(request)) => request,
            Ok(None) | Err(0) => return,
            Err(status) => {
                let _ = Reply::detail(status, "The request could not be read.").send(&stream, false, true);
                return;
            }
        };
        let caller = match app.guard.check(&request) {
            Ok(caller) => caller,
            Err((status, said)) => {
                let _ = Reply::detail(status, &said).send(&stream, false, request.method != "HEAD");
                return;
            }
        };
        if ws::wanted(&request) {
            if let Some(reply) = routes::socket(app, &request, reader) {
                let _ = reply.send(&stream, false, true);
            }
            return;
        }
        let keep = !request.header("connection").to_ascii_lowercase().contains("close");
        let reply = routes::cross_origin(app, &request, routes::answer(app, &request, &caller));
        if reply.send(&stream, keep, request.method != "HEAD").is_err() || !keep {
            return;
        }
    }
}

struct Counted(Arc<AtomicUsize>);

impl Drop for Counted {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::SeqCst);
    }
}

fn serve(app: &Arc<App>, listener: &TcpListener) {
    let open = Arc::new(AtomicUsize::new(0));
    for stream in listener.incoming() {
        let Ok(stream) = stream else {
            thread::sleep(Duration::from_millis(50));
            continue;
        };
        if open.fetch_add(1, Ordering::SeqCst) >= CONNECTIONS_MAX {
            open.fetch_sub(1, Ordering::SeqCst);
            continue;
        }
        let counted = Counted(Arc::clone(&open));
        let app = Arc::clone(app);
        thread::spawn(move || {
            let _counted = counted;
            connection(&app, stream);
        });
    }
}

pub fn start(config: Config) -> Result<Engine, Refused> {
    let unwritable = |e: String| Refused { code: 4, said: format!("{APP_NAME} cannot write its data folder {} ({e}). Make the folder writable, or start {APP_NAME} with --user-data-dir naming a folder you can write.", config.data.display()) };
    let trial = config.data.join(format!(".writable-{}", std::process::id()));
    config.ready().and_then(|()| files::write(&trial, "")).and_then(|()| std::fs::remove_file(&trial)).map_err(|e| unwritable(e.to_string()))?;
    lock::claim(&config.data, config.shell).map_err(|said| Refused { code: 2, said: format!("{said} Close that copy first, or start this one with --user-data-dir naming another folder.") })?;
    let data = config.data.clone();
    let begun = || -> Result<Engine, Refused> {
        let listener = bind(&config)?;
        let port = listener.local_addr().map_err(|e| Refused { code: 3, said: e.to_string() })?.port();
        log::start(&data);
        if !guard::loopback(&config.host.to_lowercase()) {
            log::warn(&format!("FORMSTARTER_HOST={} makes the engine listen beyond this computer; it answers only requests whose Host is 127.0.0.1 or localhost", config.host));
        }
        let reuse = config.port == 0;
        let app = Arc::new(App::open(config.clone()));
        app.port.store(port, Ordering::SeqCst);
        app.guard.write_agent_key(&data).map_err(|e| unwritable(e.to_string()))?;
        files::write(&data.join(lock::PORT), &json!({ "pid": std::process::id(), "port": port }).to_string()).map_err(|e| unwritable(e.to_string()))?;
        if reuse {
            let _ = files::write(&data.join(lock::KEPT_PORT), &format!("{port}\n"));
        }
        let key = app.guard.window_key().to_string();
        let serving = Arc::clone(&app);
        let waiter = thread::Builder::new().name("engine".into()).spawn(move || serve(&serving, &listener)).map_err(|e| Refused { code: 5, said: e.to_string() })?;
        Ok(Engine { app, port, key, ended: AtomicBool::new(false), waiter: Mutex::new(Some(waiter)) })
    };
    begun().inspect_err(|_| lock::release(&data))
}

impl Engine {
    pub fn address(&self) -> String {
        format!("http://127.0.0.1:{}", self.port)
    }

    pub fn end(&self) {
        if self.ended.swap(true, Ordering::SeqCst) {
            return;
        }
        self.app.consent.withdraw_all();
        chat::end(&self.app);
        self.app.terminals.close_all();
        self.app.hub.close();
        lock::release(&self.app.config.data);
        log::info("engine ended");
        log::stop();
    }

    pub fn wait(&self) {
        let waiter = self.waiter.lock().unwrap_or_else(PoisonError::into_inner).take();
        if let Some(waiter) = waiter {
            let _ = waiter.join();
        }
    }
}
