use std::io::BufReader;
use std::net::TcpStream;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::thread;

use serde_json::{json, Value};

use crate::guard::{self, Caller};
use crate::http::{Answer, Fail, Fields, Reply, Request};
use crate::lookup::{self, Program};
use crate::mcp::{self, Server, Who};
use crate::terminal::{self, Message, COLS, ROWS};
use crate::server::App;
use crate::{chat, programs, registry, ws, APP_ID, APP_NAME, VERSION};

const AGENT_HEADER: &str = "x-formstarter-agent";
const HEADER_MISMATCH: i64 = -32020;
const PROMPT_MAX: usize = 100_000;

fn missing() -> Fail {
    Fail(404, "Not Found".into())
}

fn said((status, sentence): (u16, String)) -> Fail {
    Fail(status, sentence)
}

fn size(body: &Fields) -> Result<(u16, u16), Fail> {
    let within = |n: u64, range: std::ops::RangeInclusive<u64>| n.clamp(*range.start(), *range.end()) as u16;
    Ok((within(body.number("cols", 100, 1..=10_000)?, COLS), within(body.number("rows", 30, 1..=10_000)?, ROWS)))
}

fn kind(body: &Fields) -> Result<&'static Program, Fail> {
    lookup::program(&body.needed("kind", 40)?).ok_or_else(|| Fail(422, "kind is claude, codex, cursor, antigravity or grok.".into()))
}

fn window_key(app: &App) -> Answer {
    app.guard
        .page_key()
        .map(|key| json!({ "key": key, "header": guard::HEADER }))
        .ok_or_else(|| Fail(409, format!("The window key of this engine run was already given to a window. Use that window, or restart {APP_NAME} and open the address it prints.")))
}

fn capabilities(app: &App) -> Value {
    let platform = match std::env::consts::OS {
        "macos" => "darwin",
        "windows" => "win32",
        other => other,
    };
    json!({ "version": VERSION, "platform": platform, "dataDir": app.config.data.to_string_lossy(), "dataDirSource": app.config.source, "desktop": app.config.desktop })
}

fn run(app: &App, body: &Fields) -> Answer {
    let name = body.needed("name", 120)?;
    let command = registry::resolve(&name).ok_or_else(|| Fail(404, format!("There is no command {name}. The catalogue lists every command.")))?;
    let args = command.clean(body.0.get("params").unwrap_or(&Value::Null)).map_err(|e| Fail(422, e))?;
    app.run(command, &args).map_err(|e| Fail(422, e))
}

fn step(app: &App, body: &Fields, back: bool) -> Answer {
    app.step(back, body.number("steps", 1, 1..=200)?).map_err(|e| Fail(500, e))
}

fn blocked(app: &App, body: &Fields) -> Answer {
    let wanted = body.yes("blocked")?.ok_or_else(|| Fail(422, "blocked is needed.".into()))?;
    match (wanted, app.consent.choice() == "blocked") {
        (true, _) => app.consent.set_choice("blocked").map_err(said),
        (false, true) => app.consent.set_choice("ask").map_err(said),
        (false, false) => Ok(app.consent.view()),
    }
}

fn consent_result(app: &App, body: &Fields) -> Answer {
    let id = body.needed("id", 40)?;
    let result = Fields(body.0.get("result").and_then(Value::as_object).cloned().ok_or_else(|| Fail(422, "result is needed.".into()))?);
    let allowed = result.yes("allowed")?.ok_or_else(|| Fail(422, "allowed is needed.".into()))?;
    let once = result.yes("once")?.unwrap_or(true);
    if app.consent.answer(&id, allowed, allowed && !once) {
        return Ok(json!({ "ok": true }));
    }
    Err(Fail(404, "That question is no longer waiting: it was answered, withdrawn or timed out.".into()))
}

fn preferences(app: &App, body: &Fields) -> Answer {
    let values = body.0.get("values").and_then(Value::as_object).ok_or_else(|| Fail(422, "values is an object of preferences.".into()))?;
    let changed = app.preferences.merge(values).map_err(said)?;
    if !changed.is_empty() {
        app.hub.publish(&json!({ "type": "preferences", "values": changed }));
    }
    Ok(app.preferences.view())
}

fn open_shell(app: &App, body: &Fields) -> Answer {
    let (cols, rows) = size(body)?;
    app.terminals.shell(&app.config, app.port(), cols, rows, body.text("title", 60)?).map(|s| s.describe()).map_err(|e| said(programs::refusal(e)))
}

fn open_agent(app: &Arc<App>, body: &Fields) -> Answer {
    let (cols, rows) = size(body)?;
    let resume = body.text("resume", 200)?.filter(|id| !id.is_empty());
    if resume.as_ref().is_some_and(|id| !id.chars().all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-')) {
        return Err(Fail(422, "resume is a session id: letters, digits, _ and -.".into()));
    }
    let prompt = body.text("prompt", PROMPT_MAX)?.filter(|p| !p.is_empty());
    programs::open(app, programs::Ask { program: kind(body)?, cols, rows, prompt, resume }).map_err(said)
}

fn terminal(app: &Arc<App>, method: &str, rest: &str) -> Answer {
    match (method, rest.split_once('/')) {
        ("DELETE", None) => {
            app.terminals.close(rest);
            Ok(json!({ "ok": true }))
        }
        ("POST", Some((id, "restart"))) => app.terminals.restart(id, &app.config).map(|s| s.describe()).map_err(|e| said(programs::refusal(e))),
        _ => Err(missing()),
    }
}

fn chat_route(app: &Arc<App>, method: &str, rest: &str, request: &Request) -> Answer {
    let body = request.fields()?;
    match (method, rest) {
        ("GET", "status") => Ok(chat::status(app, request.flag("fresh"))),
        ("POST", "start") => chat::start(app, &body.text("mode", 20)?.unwrap_or_else(|| "ask".into()), body.yes("fresh")?.unwrap_or(false)),
        ("POST", "send") => chat::send(app, &body.needed("text", PROMPT_MAX)?),
        ("POST", "stop") => Ok(chat::stop(app)),
        ("POST", "permission") => {
            let allow = body.yes("allow")?.ok_or_else(|| Fail(422, "allow is needed.".into()))?;
            if chat::answer(app, &body.needed("id", 200)?, allow) { Ok(json!({ "ok": true })) } else { Err(Fail(404, "That question is no longer waiting.".into())) }
        }
        _ => Err(missing()),
    }
}

fn api(app: &Arc<App>, request: &Request) -> Answer {
    let path = request.path.strip_prefix("/api/").unwrap_or_default();
    let method = request.method.as_str();
    if let Some(rest) = path.strip_prefix("agent/claude/") {
        return chat_route(app, method, rest, request);
    }
    if let Some(id) = path.strip_prefix("keys/") {
        return match method {
            "PUT" => app.keys.put(id, request.fields()?.0.get("value")),
            "DELETE" => app.keys.remove(id),
            _ => Err(missing()),
        };
    }
    let kinds = || -> Vec<&str> { ["shell"].into_iter().chain(lookup::PROGRAMS.iter().map(|p| p.key)).chain(["agent"]).collect() };
    match (method, path) {
        ("GET", "health") => Ok(json!({ "ok": true, "app": APP_ID, "version": VERSION, "started": app.started, "restart": false, "data": app.config.mark() })),
        ("GET", "capabilities") => Ok(capabilities(app)),
        ("POST", "window/key") => window_key(app),
        ("GET", "commands") => Ok(json!({ "commands": registry::catalogue("") })),
        ("POST", "commands/run") => run(app, &request.fields()?),
        ("GET", "doc") => Ok(app.doc.snapshot()),
        ("GET", "history") => Ok(app.doc.history()),
        ("POST", "undo") => step(app, &request.fields()?, true),
        ("POST", "redo") => step(app, &request.fields()?, false),
        ("GET", "preferences") => Ok(app.preferences.view()),
        ("PUT", "preferences") => preferences(app, &request.fields()?),
        ("GET", "keys") => Ok(app.keys.view()),
        ("GET", "agents") => Ok(app.consent.view()),
        ("POST", "agents/choice") => app.consent.set_choice(&request.fields()?.needed("value", 20)?).map_err(said),
        ("POST", "agents/blocked") => blocked(app, &request.fields()?),
        ("GET", "mcp/bridge/questions") => Ok(app.consent.questions()),
        ("POST", "mcp/bridge/result") => consent_result(app, &request.fields()?),
        ("GET", "terminal") => Ok(json!({ "terminals": app.terminals.list(), "contract": programs::CONTRACT, "available": true })),
        ("GET", "terminal/contract") => Ok(json!({ "contract": programs::CONTRACT, "available": true, "kinds": kinds() })),
        ("POST", "terminal") => open_shell(app, &request.fields()?),
        ("POST", "terminal/agent") => open_agent(app, &request.fields()?),
        ("GET", "agents/status") => {
            let mut out = app.programs.report(request.flag("fresh"));
            out["contract"] = json!(programs::CONTRACT);
            Ok(out)
        }
        ("POST", "agents/install") => {
            let body = request.fields()?;
            let (cols, rows) = size(&body)?;
            programs::install(app, kind(&body)?, cols, rows).map_err(said)
        }
        _ => path.strip_prefix("terminal/").map_or_else(|| Err(missing()), |rest| terminal(app, method, rest)),
    }
}

fn protocol(app: &App, request: &Request, caller: &Caller) -> Reply {
    if request.method != "POST" {
        return Reply::empty(405).with("Allow", "POST");
    }
    let refused = |code: i64, message: &str| Reply::json(400, &mcp::error(Value::Null, code, message));
    let version = request.header("mcp-protocol-version");
    let text = String::from_utf8_lossy(&request.body);
    let message: Value = serde_json::from_str(&text).unwrap_or(Value::Null);
    if version == mcp::MODERN && message.is_object() {
        if message["method"].as_str() != request.headers.get("mcp-method").map(String::as_str) {
            return refused(HEADER_MISMATCH, "The Mcp-Method header must match the request method.");
        }
        if message["method"] == "tools/call" && message["params"]["name"].as_str() != request.headers.get("mcp-name").map(String::as_str) {
            return refused(HEADER_MISMATCH, "The Mcp-Name header must match the request name.");
        }
    } else if !version.is_empty() && !mcp::supported().contains(&version) {
        let mut out = mcp::error(Value::Null, mcp::UNSUPPORTED_VERSION, "Unsupported protocol version.");
        out["error"]["data"] = json!({ "supported": mcp::supported(), "requested": version });
        return Reply::json(400, &out);
    }
    let reply = if let Caller::Tab(label) = caller {
        Server::new(app, Who::Tab, label).handle_text(&text, version)
    } else {
        let named = request.header(AGENT_HEADER);
        let client = if named.is_empty() { message["params"]["clientInfo"]["name"].as_str().unwrap_or_default() } else { named };
        let calls = app.feed.asked(&app.terminals, &app.hub, client, &message);
        let reply = Server::new(app, Who::Outside, named).handle_text(&text, version);
        app.feed.answered(&app.terminals, &app.hub, calls, reply.as_deref());
        reply
    };
    match reply {
        Some(body) => Reply { status: 200, headers: vec![("Content-Type", "application/json".into())], body: body.into_bytes() },
        None => Reply::empty(202),
    }
}

fn page(app: &App, request: &Request) -> Reply {
    if !matches!(request.method.as_str(), "GET" | "HEAD") {
        return Reply::detail(405, "Method Not Allowed");
    }
    let path = if request.path == "/" { "/index.html" } else { &request.path };
    let Some(asset) = app.config.pages.as_ref().and_then(|pages| pages(path)) else { return Reply::detail(404, "Not Found") };
    let html = asset.mime.starts_with("text/html");
    let reply = Reply { status: 200, headers: vec![("Content-Type", asset.mime)], body: asset.bytes };
    reply.with("Cache-Control", if html { "no-store" } else { "no-cache" }).with("X-Content-Type-Options", "nosniff")
}

pub fn answer(app: &Arc<App>, request: &Request, caller: &Caller) -> Reply {
    if request.method == "OPTIONS" {
        return Reply::empty(200);
    }
    if request.path == "/mcp" {
        return protocol(app, request, caller);
    }
    if request.path.starts_with("/api/") {
        return Reply::from(api(app, request));
    }
    page(app, request)
}

pub fn cross_origin(app: &App, request: &Request, reply: Reply) -> Reply {
    let origin = request.header("origin");
    if origin.is_empty() || !app.config.cross_origins().iter().any(|o| o == origin) {
        return reply;
    }
    let asked = request.header("access-control-request-headers");
    let reply = reply.with("Access-Control-Allow-Origin", origin).with("Vary", "Origin");
    if request.method != "OPTIONS" {
        return reply;
    }
    reply.with("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS").with("Access-Control-Allow-Headers", asked).with("Access-Control-Max-Age", "600")
}

struct Place<'a>(&'a AtomicUsize);

impl<'a> Place<'a> {
    fn take(count: &'a AtomicUsize, most: usize) -> Option<Place<'a>> {
        let place = Place(count);
        (count.fetch_add(1, Ordering::SeqCst) < most).then_some(place)
    }
}

impl Drop for Place<'_> {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::SeqCst);
    }
}

fn full() -> Option<Reply> {
    Some(Reply::detail(429, "Too many windows are listening already."))
}

fn live_socket(app: &App, request: &Request, reader: BufReader<TcpStream>) -> Option<Reply> {
    let Some(events) = app.hub.join(|| json!({ "type": "doc", "revision": app.doc.revision() })) else { return full() };
    let Ok((sender, mut receiver)) = ws::accept(request, reader) else { return None };
    let out = sender.clone();
    thread::spawn(move || {
        for text in events.iter().filter(|t| !t.is_empty()) {
            if !out.text(&text) {
                break;
            }
        }
        out.close();
    });
    while receiver.message().is_some() {}
    sender.close();
    None
}

fn terminal_socket(app: &App, id: &str, request: &Request, reader: BufReader<TcpStream>) -> Option<Reply> {
    let Some(session) = app.terminals.get(id) else { return Some(Reply::detail(404, "There is no such terminal.")) };
    let Some(_place) = Place::take(&app.terminal_sockets, terminal::SOCKETS_MAX) else { return full() };
    let Ok((sender, mut receiver)) = ws::accept(request, reader) else { return None };
    let messages = session.attach();
    let out = sender.clone();
    thread::spawn(move || {
        for message in messages {
            let sent = match message {
                Message::Text(text) => out.text(&text),
                Message::Exit => out.binary(&json!({ "type": "exit" }).to_string()),
                Message::Status(text) => out.binary(&json!({ "type": "status", "text": text }).to_string()),
            };
            if !sent {
                break;
            }
        }
        out.close();
    });
    while let Some(text) = receiver.message() {
        let Ok(message) = serde_json::from_str::<Value>(&text) else { continue };
        match message["type"].as_str() {
            Some("input") => session.write(message["data"].as_str().unwrap_or_default()),
            Some("resize") => {
                let within = |name: &str, missing: u64, range: std::ops::RangeInclusive<u64>| message[name].as_u64().unwrap_or(missing).clamp(*range.start(), *range.end()) as u16;
                session.resize(within("cols", 80, COLS), within("rows", 24, ROWS));
            }
            _ => {}
        }
    }
    sender.close();
    None
}

fn chat_socket(app: &App, request: &Request, reader: BufReader<TcpStream>) -> Option<Reply> {
    let Some(_place) = Place::take(&app.chat_sockets, chat::SOCKETS_MAX) else { return full() };
    let Ok((sender, mut receiver)) = ws::accept(request, reader) else { return None };
    let lines = app.chat.attach();
    let out = sender.clone();
    thread::spawn(move || {
        for line in lines {
            if !out.text(&line) {
                break;
            }
        }
        out.close();
    });
    while receiver.message().is_some() {}
    sender.close();
    None
}

pub fn socket(app: &Arc<App>, request: &Request, reader: BufReader<TcpStream>) -> Option<Reply> {
    if request.header("sec-websocket-version") != "13" || request.header("sec-websocket-key").is_empty() {
        return Some(Reply::detail(400, "This is not a web socket this engine can answer."));
    }
    match request.path.as_str() {
        "/api/live" => live_socket(app, request, reader),
        "/api/agent/claude/stream" => chat_socket(app, request, reader),
        path => match path.strip_prefix("/api/terminal/").and_then(|rest| rest.strip_suffix("/stream")) {
            Some(id) => terminal_socket(app, id, request, reader),
            None => Some(Reply::detail(404, "Not Found")),
        },
    }
}
