use std::collections::{HashMap, HashSet};
use std::io::{BufRead, BufReader, Write};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::mpsc::{sync_channel, Receiver, SyncSender};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::thread;
use std::time::{Duration, Instant};

use serde_json::{json, Value};

use crate::http::Fail;
use crate::programs::{self, ClaudeWords, TabFiles};
use crate::server::App;
use crate::terminal::{base_env, workdir};
use crate::{lookup, process};

const MODES: [(&str, &str); 3] = [("ask", "manual"), ("auto-edits", "acceptEdits"), ("plan", "plan")];
const PERMISSION_WAIT: Duration = Duration::from_secs(600);
const LOG_KEEP: usize = 3000;
const QUEUE: usize = 8000;
pub const SOCKETS_MAX: usize = 8;
const NOTE: &str = "You are answering in the Chat tab of the agent dock inside FormStarter, the app open on this computer. Read and change the notes with the formstarter_tab MCP server's tools: formstarter_get_doc to read them, the cmd_* tools to change them. The person sees every change in the window and each one can be undone.";

struct Inner {
    child: Option<Child>,
    stdin: Option<ChildStdin>,
    gen: u64,
    mode: String,
    session: Option<String>,
    state: &'static str,
    token: String,
    files: Option<TabFiles>,
    log: Vec<Value>,
    readers: Vec<SyncSender<String>>,
    waiting: HashMap<String, SyncSender<bool>>,
    streamed: HashSet<String>,
    message: String,
    said: Vec<String>,
}

pub struct Chat(Mutex<Inner>);

impl Default for Chat {
    fn default() -> Chat {
        Chat(Mutex::new(Inner {
            child: None,
            stdin: None,
            gen: 0,
            mode: "ask".into(),
            session: None,
            state: "idle",
            token: String::new(),
            files: None,
            log: Vec::new(),
            readers: Vec::new(),
            waiting: HashMap::new(),
            streamed: HashSet::new(),
            message: String::new(),
            said: Vec::new(),
        }))
    }
}

fn text(value: &Value) -> &str {
    value.as_str().unwrap_or_default()
}

fn cut(text: &str, longest: usize) -> String {
    text.chars().take(longest).collect()
}

fn summary(name: &str, input: &Value) -> String {
    if name == "Bash" {
        return cut(text(&input["command"]), 400);
    }
    for key in ["file_path", "path"] {
        if let Some(path) = input[key].as_str() {
            return cut(path, 400);
        }
    }
    if input.as_object().is_some_and(|m| !m.is_empty()) { cut(&input.to_string(), 240) } else { String::new() }
}

fn text_of(content: &Value) -> String {
    match content {
        Value::String(said) => said.clone(),
        Value::Array(list) => list.iter().filter(|x| x["type"] == "text").map(|x| text(&x["text"])).collect::<Vec<_>>().join("\n"),
        _ => String::new(),
    }
}

impl Inner {
    fn running(&mut self) -> bool {
        self.child.as_mut().is_some_and(|c| matches!(c.try_wait(), Ok(None)))
    }

    fn describe(&mut self) -> Value {
        json!({ "running": self.running(), "state": self.state, "mode": self.mode, "session": self.session })
    }

    fn send(&mut self, message: &Value) {
        let line = message.to_string();
        self.readers.retain(|r| r.try_send(line.clone()).is_ok());
    }

    fn publish(&mut self, message: Value) {
        self.send(&message);
        self.log.push(message);
        let over = self.log.len().saturating_sub(LOG_KEEP);
        self.log.drain(..over);
    }

    fn state_line(&mut self) -> Value {
        let mut line = self.describe();
        line["type"] = json!("state");
        line
    }

    fn set_state(&mut self, state: &'static str) {
        self.state = state;
        let line = self.state_line();
        self.send(&line);
    }

    fn write(&mut self, message: &Value) -> bool {
        self.stdin.as_mut().is_some_and(|pipe| pipe.write_all(format!("{message}\n").as_bytes()).and_then(|()| pipe.flush()).is_ok())
    }

    fn respond(&mut self, id: &Value, body: Value) {
        self.write(&json!({ "type": "control_response", "response": { "subtype": "success", "request_id": id, "response": body } }));
    }

    fn on_stream(&mut self, event: &Value) {
        let block_id = format!("{}:{}", self.message, event["index"].as_u64().unwrap_or(0));
        match text(&event["type"]) {
            "message_start" => self.message = text(&event["message"]["id"]).to_string(),
            "content_block_start" => {
                let kind = text(&event["content_block"]["type"]);
                if matches!(kind, "text" | "thinking") {
                    self.streamed.insert(self.message.clone());
                    self.publish(json!({ "type": "block", "id": block_id, "kind": kind }));
                }
            }
            "content_block_delta" => {
                let delta = &event["delta"];
                let piece = match text(&delta["type"]) {
                    "text_delta" => text(&delta["text"]),
                    "thinking_delta" => text(&delta["thinking"]),
                    _ => "",
                };
                if !piece.is_empty() {
                    self.publish(json!({ "type": "delta", "id": block_id, "text": piece }));
                }
            }
            _ => {}
        }
    }

    fn on_assistant(&mut self, message: &Value) {
        let id = text(&message["id"]);
        for (i, block) in message["content"].as_array().into_iter().flatten().enumerate() {
            let kind = text(&block["type"]);
            if kind == "tool_use" {
                self.publish(json!({ "type": "tool", "id": text(&block["id"]), "name": text(&block["name"]), "summary": summary(text(&block["name"]), &block["input"]) }));
            } else if matches!(kind, "text" | "thinking") && !self.streamed.contains(id) {
                self.publish(json!({ "type": "block", "id": format!("{id}:{i}"), "kind": kind }));
                self.publish(json!({ "type": "delta", "id": format!("{id}:{i}"), "text": text(&block[kind]) }));
            }
        }
    }

    fn on_results(&mut self, message: &Value) {
        for block in message["content"].as_array().into_iter().flatten().filter(|b| b["type"] == "tool_result") {
            self.publish(json!({ "type": "tool_result", "id": text(&block["tool_use_id"]), "text": cut(&text_of(&block["content"]), 2000), "error": block["is_error"] == true }));
        }
    }

    fn on_result(&mut self, event: &Value) {
        if let Some(id) = event["session_id"].as_str() {
            self.session = Some(id.to_string());
        }
        let bad = event["is_error"] == true || !matches!(event["subtype"].as_str(), None | Some("success"));
        let mut said = text(&event["result"]).to_string();
        let lower = said.to_lowercase();
        if bad && (lower.contains("login") || lower.contains("api key")) {
            said.push_str(" Open a terminal, run claude and sign in with /login, then send again.");
        }
        let mut out = json!({ "type": "result", "ok": !bad, "text": if bad { said } else { String::new() } });
        if !event["total_cost_usd"].is_null() {
            out["meta"] = json!({ "costUsd": event["total_cost_usd"] });
        }
        self.publish(out);
        self.set_state("ready");
    }

    fn drop_token(&mut self, app: &App) {
        if !self.token.is_empty() {
            app.guard.revoke_tab(&self.token);
            self.token.clear();
        }
        self.files = None;
    }
}

impl Chat {
    fn held(&self) -> MutexGuard<'_, Inner> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn attach(&self) -> Receiver<String> {
        let mut chat = self.held();
        let (tx, rx) = sync_channel(QUEUE);
        for line in &chat.log {
            let _ = tx.try_send(line.to_string());
        }
        let _ = tx.try_send(chat.state_line().to_string());
        chat.readers.push(tx);
        rx
    }
}

pub fn status(app: &App, fresh: bool) -> Value {
    let report = app.programs.report(fresh);
    let claude = &report["claude"];
    let mut out = json!({ "installed": claude["installed"] == true, "version": claude["version"], "signedIn": claude["signedIn"], "install": claude["install"], "modes": MODES.map(|(name, _)| name) });
    if let (Some(all), Value::Object(own)) = (out.as_object_mut(), app.chat.held().describe()) {
        all.extend(own);
    }
    out
}

pub fn start(app: &Arc<App>, mode: &str, fresh: bool) -> Result<Value, Fail> {
    let Some((_, permission)) = MODES.iter().find(|(name, _)| *name == mode) else { return Err(Fail(422, "The mode is ask, auto-edits or plan.".into())) };
    let program = lookup::program("claude").ok_or_else(|| Fail(424, "Claude Code is not in the table of programs.".into()))?;
    let found = lookup::usable(program);
    let Some(path) = found.path.clone().filter(|_| found.state == "runs") else { return Err(Fail(424, found.sentence())) };
    {
        let mut chat = app.chat.held();
        if chat.running() && chat.mode == mode && !fresh {
            return Ok(chat.describe());
        }
    }
    halt(app, true);
    let mut chat = app.chat.held();
    if fresh {
        chat.session = None;
        chat.log.clear();
        chat.send(&json!({ "type": "reset" }));
    }
    chat.mode = mode.to_string();
    chat.gen += 1;
    chat.said.clear();
    chat.streamed.clear();
    chat.set_state("starting");
    let port = app.port();
    chat.token = app.guard.issue_tab("chat");
    let env = lookup::child_env(Some(&path), &base_env(port), &[(programs::TOKEN_VAR, &chat.token), (programs::URL_VAR, &programs::url(port))]);
    let folder = workdir(&app.config);
    let before = ["-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--include-partial-messages", "--permission-prompt-tool", "stdio", "--permission-mode", permission, "--strict-mcp-config"].map(String::from);
    let after: Vec<String> = chat.session.iter().flat_map(|id| ["--resume".to_string(), id.clone()]).collect();
    let mut made = programs::no_files();
    let words = programs::claude_words(app, &mut made, &ClaudeWords { path: &path, before: &before, after: &after, note: NOTE, port, folder: &folder, env: &env });
    let spawned = words.and_then(|argv| {
        let mut command = Command::new(&argv[0]);
        command.args(&argv[1..]).env_clear().envs(&env).current_dir(&folder).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
        process::quiet(&mut command).spawn().map_err(|e| e.to_string())
    });
    let mut child = match spawned {
        Ok(child) => child,
        Err(e) => {
            chat.drop_token(app);
            chat.set_state("exited");
            return Err(Fail(500, format!("Claude Code could not start: {e}")));
        }
    };
    let gen = chat.gen;
    let (out, err) = (child.stdout.take(), child.stderr.take());
    chat.stdin = child.stdin.take();
    chat.child = Some(child);
    chat.files = Some(made);
    if let Some(out) = out {
        let app = Arc::clone(app);
        thread::spawn(move || read(&app, BufReader::new(out), gen));
    }
    if let Some(err) = err {
        let app = Arc::clone(app);
        thread::spawn(move || {
            for line in BufReader::new(err).split(b'\n').map_while(Result::ok) {
                let mut chat = app.chat.held();
                if chat.gen != gen {
                    return;
                }
                chat.said.push(String::from_utf8_lossy(&line).trim_end().to_string());
                let over = chat.said.len().saturating_sub(20);
                chat.said.drain(..over);
            }
        });
    }
    chat.write(&json!({ "type": "control_request", "request_id": "formstarter-init", "request": { "subtype": "initialize", "hooks": null } }));
    chat.set_state("ready");
    Ok(chat.describe())
}

fn read(app: &Arc<App>, out: impl BufRead, gen: u64) {
    for line in out.split(b'\n').map_while(Result::ok) {
        let mut chat = app.chat.held();
        if chat.gen != gen {
            return;
        }
        let Ok(event) = serde_json::from_slice::<Value>(&line) else { continue };
        let inner = event["parent_tool_use_id"].is_string();
        match text(&event["type"]) {
            "stream_event" if !inner => chat.on_stream(&event["event"]),
            "assistant" => chat.on_assistant(&event["message"]),
            "user" if !inner => chat.on_results(&event["message"]),
            "system" if event["subtype"] == "init" => {
                if let Some(id) = event["session_id"].as_str() {
                    chat.session = Some(id.to_string());
                }
                let state = if chat.state == "busy" { "busy" } else { "ready" };
                chat.set_state(state);
            }
            "control_request" if event["request"]["subtype"] == "can_use_tool" => {
                let app = Arc::clone(app);
                thread::spawn(move || decide(&app, &event["request_id"], &event["request"], gen));
            }
            "control_request" => chat.respond(&event["request_id"], json!({})),
            "result" => chat.on_result(&event),
            _ => {}
        }
    }
    let mut chat = app.chat.held();
    if chat.gen != gen {
        return;
    }
    if let Some(mut child) = chat.child.take() {
        let _ = child.wait();
    }
    chat.stdin = None;
    chat.drop_token(app);
    let tail = chat.said[chat.said.len().saturating_sub(3)..].join(" ").trim().to_string();
    chat.publish(json!({ "type": "notice", "text": if tail.is_empty() { "Claude Code stopped.".to_string() } else { format!("Claude Code stopped: {tail}") } }));
    chat.set_state("exited");
}

fn decide(app: &App, id: &Value, request: &Value, gen: u64) {
    let name = text(&request["tool_name"]).to_string();
    let input = &request["input"];
    let key = id.as_str().map_or_else(|| id.to_string(), str::to_string);
    let deny = |message: String| json!({ "behavior": "deny", "message": message });
    let rx = {
        let mut chat = app.chat.held();
        if chat.mode == "plan" || name == "ExitPlanMode" {
            return chat.respond(id, deny("Plan mode is on in FormStarter: describe the plan and the person will switch modes to carry it out.".into()));
        }
        if name == "AskUserQuestion" {
            return chat.respond(id, deny("Questions cannot be shown here: ask in your reply instead.".into()));
        }
        let (tx, rx) = sync_channel(1);
        chat.waiting.insert(key.clone(), tx);
        chat.publish(json!({ "type": "permission", "id": key, "tool": name, "summary": summary(&name, input) }));
        rx
    };
    let allowed = rx.recv_timeout(PERMISSION_WAIT).unwrap_or(false);
    let mut chat = app.chat.held();
    chat.waiting.remove(&key);
    chat.publish(json!({ "type": "permission_done", "id": key, "allowed": allowed }));
    if chat.gen != gen {
        return;
    }
    let body = if allowed { json!({ "behavior": "allow", "updatedInput": input }) } else { deny(format!("The person declined this {name} call. Do not retry it the same way; say what you would have done instead.")) };
    chat.respond(id, body);
}

pub fn answer(app: &App, id: &str, allow: bool) -> bool {
    app.chat.held().waiting.remove(id).is_some_and(|tx| tx.try_send(allow).is_ok())
}

pub fn send(app: &App, words: &str) -> Result<Value, Fail> {
    let mut chat = app.chat.held();
    if !chat.running() {
        return Err(Fail(409, "Claude Code is not running in Chat: start it first.".into()));
    }
    if chat.state == "busy" {
        return Err(Fail(409, "Claude Code is still answering. Wait for it, or stop it first.".into()));
    }
    chat.publish(json!({ "type": "user", "text": words }));
    if !chat.write(&json!({ "type": "user", "message": { "role": "user", "content": [{ "type": "text", "text": words }] }, "parent_tool_use_id": null, "session_id": "" })) {
        return Err(Fail(500, "Claude Code did not take the message.".into()));
    }
    chat.set_state("busy");
    Ok(chat.describe())
}

fn halt(app: &App, quiet: bool) {
    let (child, busy) = {
        let mut chat = app.chat.held();
        chat.gen += 1;
        chat.stdin = None;
        chat.drop_token(app);
        chat.waiting.clear();
        (chat.child.take(), chat.state == "busy")
    };
    let had = child.is_some();
    if let Some(mut child) = child {
        #[cfg(unix)]
        unsafe {
            libc::killpg(child.id() as i32, libc::SIGTERM);
        }
        let until = Instant::now() + Duration::from_secs(3);
        while cfg!(unix) && matches!(child.try_wait(), Ok(None)) && Instant::now() < until {
            thread::sleep(Duration::from_millis(50));
        }
        process::end_group(&mut child);
    }
    let mut chat = app.chat.held();
    if had && busy {
        chat.publish(json!({ "type": "result", "ok": false, "text": "Stopped." }));
    }
    if !quiet {
        chat.publish(json!({ "type": "notice", "text": "Stopped." }));
        chat.set_state("stopped");
    }
}

pub fn stop(app: &App) -> Value {
    halt(app, false);
    app.chat.held().describe()
}

pub fn end(app: &App) {
    halt(app, true);
}
