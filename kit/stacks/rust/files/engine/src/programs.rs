use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex, PoisonError};
use std::thread;
use std::time::{Duration, Instant};

use serde_json::{json, Map, Value};

use crate::config::{self, Env};
use crate::lookup::{self, Found, Program, PROGRAMS};
use crate::server::App;
use crate::terminal::{base_env, workdir, Refused, Session, Start};
use crate::{files, process, APP_NAME};

pub const CONTRACT: &str = "2.3.1";
pub const SERVER: &str = "formstarter_tab";
pub const TOKEN_VAR: &str = "FORMSTARTER_TAB_TOKEN";
pub const URL_VAR: &str = "FORMSTARTER_MCP_URL";
pub const HEADER: &str = "X-FormStarter-Token";
const SKILL: &str = "formstarter-driving";
const BESIDE: &str = ".formstarter-tab";
const KEPT_FOR: Duration = Duration::from_secs(60);
const NOTE: &str = "You are running in a tab of the agent dock inside FormStarter, the app open on this computer. The formstarter_tab MCP server is the engine of that window: its formstarter_* tools act on the notes shown there, and the person sees every change. Use the formstarter-driving skill when it is available.";
const TYPE_QUIET: Duration = Duration::from_millis(800);
const TYPE_LIMIT: Duration = Duration::from_secs(30);

#[derive(Default)]
pub struct Programs {
    report: Mutex<Option<(Instant, Value)>>,
    opening: Mutex<()>,
}

pub struct TabFiles(Vec<PathBuf>);

impl Drop for TabFiles {
    fn drop(&mut self) {
        for path in &self.0 {
            let _ = fs::remove_file(path);
            if let Some(folder) = path.parent().filter(|f| f.file_name().is_some_and(|n| n == BESIDE)) {
                let _ = fs::remove_dir(folder);
            }
        }
    }
}

pub fn url(port: u16) -> String {
    format!("http://127.0.0.1:{port}/mcp")
}

fn signed_in(kind: &str, path: &str) -> Option<bool> {
    let env = config::env();
    let set = |name: &str| env.get(name).is_some_and(|v| !v.is_empty());
    if kind == "claude" && (set("ANTHROPIC_API_KEY") || set("CLAUDE_CODE_OAUTH_TOKEN")) {
        return Some(true);
    }
    let words: &[&str] = match kind {
        "claude" => &["auth", "status"],
        "codex" => &["login", "status"],
        _ => return None,
    };
    let child = lookup::child_env(Some(path), &env, &[]);
    let argv = lookup::start_words(&[path].iter().chain(words).map(|w| w.to_string()).collect::<Vec<_>>(), &child).ok()?;
    let said = process::run(&argv, &child, lookup::CHECK_WAIT).ok()?;
    if kind == "claude" {
        return serde_json::from_str::<Value>(&said.out).ok()?["loggedIn"].as_bool();
    }
    let text = format!("{}\n{}", said.out, said.err).to_lowercase();
    if text.contains("not logged in") {
        return Some(false);
    }
    (said.code == Some(0) && text.contains("logged in")).then_some(true)
}

fn brief(found: &Found) -> String {
    let title = found.program.title;
    match &found.path {
        Some(path) => format!("{title} is at {} but does not start: {}.", lookup::short(path), found.error),
        None => format!("{title} was not found on this computer. {APP_NAME} looked on its own PATH, in the usual install folders and on your shell's PATH; for a copy kept elsewhere, start {APP_NAME} with {} set to its path.", found.program.override_var),
    }
}

fn typed(prompt: &str) -> String {
    format!("\u{1b}[200~{}\u{1b}[201~\r", prompt.replace("\r\n", "\n").replace('\r', "\n"))
}

fn type_when_ready(session: Arc<Session>, prompt: String) {
    thread::spawn(move || {
        let start = Instant::now();
        let (mut seen, mut still) = (0, start);
        while start.elapsed() < TYPE_LIMIT && session.alive() {
            let printed = session.printed();
            if printed != seen {
                (seen, still) = (printed, Instant::now());
            } else if seen > 0 && still.elapsed() >= TYPE_QUIET {
                session.write(&typed(&prompt));
                return;
            }
            thread::sleep(Duration::from_millis(100));
        }
    });
}

fn servers(path: &Path) -> Result<Map<String, Value>, String> {
    if !path.exists() {
        return Ok(Map::new());
    }
    match files::read_json(path) {
        Some(Value::Object(map)) if map.get("mcpServers").is_none_or(Value::is_object) => Ok(map),
        _ => Err(format!("{} is not an MCP servers file {APP_NAME} can read, so it was left alone", path.display())),
    }
}

fn put_server(path: &Path, entry: Value) -> Result<(), String> {
    let mut data = servers(path)?;
    let list = data.entry("mcpServers").or_insert_with(|| json!({}));
    if list[SERVER] == entry {
        return Ok(());
    }
    list[SERVER] = entry;
    if let Some(folder) = path.parent() {
        files::private_folder(folder).map_err(|e| e.to_string())?;
    }
    files::write_private(path, &files::pretty(&Value::Object(data))).map_err(|e| e.to_string())
}

fn take_server(path: &Path, token: &str) {
    let Ok(mut data) = servers(path) else { return };
    let Some(list) = data.get_mut("mcpServers").and_then(Value::as_object_mut) else { return };
    if list.get(SERVER).is_some_and(|entry| entry["headers"][HEADER] == token) {
        list.shift_remove(SERVER);
        let _ = files::write_private(path, &files::pretty(&Value::Object(data)));
    }
}

fn copy_tree(from: &Path, to: &Path) -> std::io::Result<()> {
    fs::create_dir_all(to)?;
    let mut wanted = Vec::new();
    for entry in fs::read_dir(from)?.flatten() {
        let (source, target) = (entry.path(), to.join(entry.file_name()));
        wanted.push(entry.file_name());
        if source.is_dir() {
            copy_tree(&source, &target)?;
        } else if fs::read(&source).ok() != fs::read(&target).ok() {
            fs::copy(&source, &target)?;
        }
    }
    for entry in fs::read_dir(to)?.flatten().filter(|e| !wanted.contains(&e.file_name())) {
        let _ = if entry.path().is_dir() { fs::remove_dir_all(entry.path()) } else { fs::remove_file(entry.path()) };
    }
    Ok(())
}

fn write_guide(app: &App, program: &Program, folder: &Path) -> Result<(), String> {
    let source = app.config.packs.join(SKILL);
    let text = format!("# {} in {APP_NAME}'s agent dock\n\n{NOTE}\n\nRead `.agents/skills/{SKILL}/SKILL.md` before the first change when it is here; it routes to the right sub-skill for each task.\n", program.title);
    let done = || -> std::io::Result<()> {
        if source.is_dir() {
            copy_tree(&source, &folder.join(".agents").join("skills").join(SKILL))?;
        }
        files::write(&folder.join("AGENTS.md"), &text)?;
        if program.key == "cursor" {
            files::write(&folder.join(".cursor").join("rules").join("formstarter.mdc"), &format!("---\ndescription: {APP_NAME}'s agent dock tab\nalwaysApply: true\n---\n\n{text}"))?;
        }
        Ok(())
    };
    done().map_err(|e| e.to_string())
}

fn tab_server(kind: &str, folder: &Path, port: u16, token: &str) -> Option<(PathBuf, Value)> {
    match kind {
        "cursor" => Some((folder.join(".cursor").join("mcp.json"), json!({ "url": format!("${{env:{URL_VAR}}}"), "headers": { HEADER: format!("${{env:{TOKEN_VAR}}}") } }))),
        "antigravity" => Some((folder.join(".agents").join("mcp_config.json"), json!({ "serverUrl": url(port), "headers": { HEADER: token } }))),
        "grok" => Some((folder.join(".mcp.json"), json!({ "type": "http", "url": url(port), "headers": { HEADER: token } }))),
        _ => None,
    }
}

fn private_file(app: &App, made: &mut TabFiles, ending: &str, text: &str) -> Result<String, String> {
    let path = app.config.data.join("agent-tabs").join("files").join(format!("{}{ending}", files::hex_id(16)));
    files::new_private(&path, text).map_err(|e| e.to_string())?;
    let said = path.to_string_lossy().into_owned();
    made.0.push(path);
    Ok(said)
}

fn beside(folder: &Path, made: &mut TabFiles, path: &str) -> Result<String, String> {
    let ending = Path::new(path).extension().unwrap_or_default().to_string_lossy().into_owned();
    let name = format!("{}.{ending}", files::hex_id(16));
    let copy = folder.join(BESIDE).join(&name);
    files::new_private(&copy, &fs::read_to_string(path).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    made.0.push(copy);
    Ok(Path::new(BESIDE).join(name).to_string_lossy().into_owned())
}

pub struct ClaudeWords<'a> {
    pub path: &'a str,
    pub before: &'a [String],
    pub after: &'a [String],
    pub note: &'a str,
    pub port: u16,
    pub folder: &'a Path,
    pub env: &'a Env,
}

pub fn claude_words(app: &App, made: &mut TabFiles, ask: &ClaudeWords) -> Result<Vec<String>, String> {
    let entry = json!({ "mcpServers": { SERVER: { "type": "http", "url": url(ask.port), "headers": { HEADER: format!("${{{TOKEN_VAR}}}") } } } });
    let settings = private_file(app, made, ".json", &files::pretty(&entry))?;
    let words = |settings: &str, flag: &str, note: &str| -> Vec<String> {
        let mut out = vec![ask.path.to_string()];
        out.extend_from_slice(ask.before);
        out.extend(["--mcp-config", settings, "--allowedTools", &format!("mcp__{SERVER}"), flag, note].map(String::from));
        out.extend_from_slice(ask.after);
        out
    };
    if let Ok(argv) = lookup::start_words(&words(&settings, "--append-system-prompt", ask.note), ask.env) {
        return Ok(argv);
    }
    let filed = private_file(app, made, ".txt", ask.note)?;
    if let Ok(argv) = lookup::start_words(&words(&settings, "--append-system-prompt-file", &filed), ask.env) {
        return Ok(argv);
    }
    let (settings, filed) = (beside(ask.folder, made, &settings)?, beside(ask.folder, made, &filed)?);
    lookup::start_words(&words(&settings, "--append-system-prompt-file", &filed), ask.env)
}

pub fn no_files() -> TabFiles {
    TabFiles(Vec::new())
}

fn toml_text(value: &str) -> String {
    if value.contains(['\'', '\n']) { json!(value).to_string() } else { format!("'{value}'") }
}

fn codex_words(path: &str, port: u16, env: &Env) -> Result<Vec<String>, String> {
    let mut words: Vec<String> = [path.to_string(), "-c".into(), format!("mcp_servers.{SERVER}.url={}", toml_text(&url(port))), "-c".into()].into();
    words.push(format!("mcp_servers.{SERVER}.env_http_headers={{{}={}}}", toml_text(HEADER), toml_text(TOKEN_VAR)));
    let with_note: Vec<String> = words.iter().cloned().chain(["-c".into(), format!("developer_instructions={}", toml_text(NOTE))]).collect();
    lookup::start_words(&with_note, env).or_else(|_| lookup::start_words(&words, env))
}

pub struct Ask {
    pub program: &'static Program,
    pub cols: u16,
    pub rows: u16,
    pub prompt: Option<String>,
    pub resume: Option<String>,
}

struct Words {
    first: Vec<String>,
    again: Vec<String>,
    typed: Option<String>,
}

fn words_for(app: &App, made: &mut TabFiles, ask: &Ask, path: &str, port: u16, folder: &Path, env: &Env) -> Result<Words, String> {
    if ask.program.key == "codex" {
        let words = codex_words(path, port, env)?;
        return Ok(Words { first: words.clone(), again: words, typed: ask.prompt.clone() });
    }
    if ask.program.key != "claude" {
        let words = lookup::start_words(&[path.to_string()], env)?;
        return Ok(Words { first: words.clone(), again: words, typed: ask.prompt.clone() });
    }
    let tail: Vec<String> = ask.resume.iter().flat_map(|id| ["--resume".to_string(), id.clone()]).collect();
    let claude = |made: &mut TabFiles, after: &[String]| claude_words(app, made, &ClaudeWords { path, before: &[], after, note: NOTE, port, folder, env });
    let again = claude(made, &tail)?;
    let Some(prompt) = &ask.prompt else { return Ok(Words { first: again.clone(), again, typed: None }) };
    let with: Vec<String> = tail.iter().cloned().chain(["--".into(), prompt.clone()]).collect();
    Ok(match claude(made, &with) {
        Ok(first) => Words { first, again, typed: None },
        Err(_) => Words { first: again.clone(), again, typed: Some(prompt.clone()) },
    })
}

impl Programs {
    pub fn report(&self, fresh: bool) -> Value {
        let mut kept = self.report.lock().unwrap_or_else(PoisonError::into_inner);
        if let Some((_, value)) = kept.as_ref().filter(|(at, _)| !fresh && at.elapsed() < KEPT_FOR) {
            return value.clone();
        }
        let mut out = json!({});
        for key in PROGRAMS.iter().map(|p| p.key) {
            let Some(program) = lookup::program(key) else { continue };
            let found = lookup::located(program, fresh);
            let mut row = found.answer();
            row["signedIn"] = json!(found.path.as_deref().filter(|_| found.state == "runs").and_then(|path| signed_in(key, path)));
            row["install"] = json!(program.install());
            row["title"] = json!(program.title);
            if found.state != "runs" {
                row["note"] = json!(brief(&found));
            }
            out[key] = row;
        }
        *kept = Some((Instant::now(), out.clone()));
        out
    }

    fn forget(&self) {
        lookup::forget();
        *self.report.lock().unwrap_or_else(PoisonError::into_inner) = None;
    }
}

pub fn open(app: &Arc<App>, ask: Ask) -> Result<Value, (u16, String)> {
    let _one = app.programs.opening.lock().unwrap_or_else(PoisonError::into_inner);
    let kind = ask.program.key;
    if let Some(prompt) = ask.prompt.as_ref().filter(|_| kind == "claude" && ask.resume.is_none()) {
        if let Some(running) = app.terminals.all().into_iter().find(|s| s.kind == kind && s.alive()) {
            running.write(&typed(prompt));
            return Ok(running.describe());
        }
    }
    let found = lookup::usable(ask.program);
    let Some(path) = found.path.clone().filter(|_| found.state == "runs") else { return Err((424, found.sentence())) };
    let own = !matches!(kind, "claude" | "codex");
    let folder = if own { app.config.data.join("agent-tabs").join(kind) } else { workdir(&app.config) };
    let port = app.port();
    let token = app.guard.issue_tab(kind);
    let env = lookup::child_env(Some(&path), &base_env(port), &[(TOKEN_VAR, &token), (URL_VAR, &url(port))]);
    let server = tab_server(kind, &folder, port, &token);
    let mut made = no_files();
    let mut begin = || -> Result<Arc<Session>, (u16, String)> {
        if own {
            files::private_folder(&folder).map_err(|e| (500, e.to_string()))?;
            write_guide(app, ask.program, &folder).map_err(|e| (500, e))?;
        }
        let words = words_for(app, &mut made, &ask, &path, port, &folder, &env).map_err(|e| (409, e))?;
        if let Some((file, entry)) = &server {
            put_server(file, entry.clone()).map_err(|e| (500, e))?;
        }
        let start = Start { argv: words.first, env: env.clone(), cwd: folder.clone(), title: Some(ask.program.title.into()), kind: kind.into(), cols: ask.cols, rows: ask.rows };
        let session = app.terminals.open(start).map_err(refusal)?;
        session.use_words(words.again);
        if let Some(prompt) = words.typed {
            type_when_ready(Arc::clone(&session), prompt);
        }
        Ok(session)
    };
    let file = server.as_ref().filter(|_| kind != "cursor").map(|(file, _)| file.clone());
    match begin() {
        Ok(session) => {
            let app = Arc::clone(app);
            session.when_closed(move || {
                app.guard.revoke_tab(&token);
                if let Some(file) = file {
                    take_server(&file, &token);
                }
                drop(made);
            });
            Ok(session.describe())
        }
        Err(refused) => {
            app.guard.revoke_tab(&token);
            if let Some(file) = file {
                take_server(&file, &token);
            }
            Err(refused)
        }
    }
}

pub fn refusal(refused: Refused) -> (u16, String) {
    match refused {
        Refused::Missing(said) => (404, said),
        Refused::Conflict(said) => (409, said),
        Refused::Failed(said) => (500, format!("The program could not start: {said}")),
    }
}

pub fn install(app: &Arc<App>, program: &'static Program, cols: u16, rows: u16) -> Result<Value, (u16, String)> {
    let _one = app.programs.opening.lock().unwrap_or_else(PoisonError::into_inner);
    let title = format!("Install {}", program.title);
    if let Some(running) = app.terminals.all().into_iter().find(|s| s.kind == "shell" && s.title == title && s.alive()) {
        return Ok(running.describe());
    }
    let env = base_env(app.port());
    let start = Start { argv: program.install_words(&env), env, cwd: config::home(), title: Some(title), kind: "shell".into(), cols, rows };
    let session = app.terminals.open(start).map_err(refusal)?;
    let mut out = session.describe();
    out["install"] = json!(program.install());
    let app = Arc::clone(app);
    thread::spawn(move || {
        while session.alive() {
            thread::sleep(Duration::from_secs(1));
        }
        app.programs.forget();
    });
    Ok(out)
}
