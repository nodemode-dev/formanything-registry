use serde_json::{json, Map, Value};

use crate::server::App;
use crate::{consent, registry, tools, APP_ID, APP_NAME, VERSION};

pub const MODERN: &str = "2026-07-28";
pub const LEGACY: [&str; 4] = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
const META_VERSION: &str = "io.modelcontextprotocol/protocolVersion";
const META_CAPS: &str = "io.modelcontextprotocol/clientCapabilities";
const META_INFO: &str = "io.modelcontextprotocol/serverInfo";
const TEXT_MAX: usize = 60_000;
const PARSE_ERROR: i64 = -32700;
const INVALID_REQUEST: i64 = -32600;
const METHOD_NOT_FOUND: i64 = -32601;
const INVALID_PARAMS: i64 = -32602;
pub const UNSUPPORTED_VERSION: i64 = -32022;
const INSTRUCTIONS: &str = "FormStarter keeps one document: a list of notes, each with an id and a text, and a revision number that rises with every change. Start with formstarter_status, then read the notes with formstarter_get_doc. formstarter_list_commands lists every command with its parameters; each also has its own cmd_* tool, and formstarter_execute runs any of them by name. Every change is one undo step: formstarter_undo and formstarter_redo take them back and put them back. A change you make from outside the FormStarter window waits until the person allows it there; if they decline, say what you wanted to do instead of trying again.";

#[derive(Clone, Copy, PartialEq)]
pub enum Who {
    Outside,
    Tab,
    Headless,
}

struct RpcError {
    code: i64,
    message: String,
    data: Option<Value>,
}

enum Refusal {
    Refused(String),
    Failed(String),
}

pub struct Server<'a> {
    app: &'a App,
    who: Who,
    pub client: String,
    pub legacy: bool,
}

pub fn supported() -> Vec<&'static str> {
    [MODERN].into_iter().chain(LEGACY).collect()
}

pub fn error(id: Value, code: i64, message: &str) -> Value {
    json!({ "jsonrpc": "2.0", "id": id, "error": { "code": code, "message": message } })
}

fn wrong(code: i64, message: impl Into<String>) -> RpcError {
    RpcError { code, message: message.into(), data: None }
}

fn unsupported(wanted: &Value) -> RpcError {
    RpcError { code: UNSUPPORTED_VERSION, message: "Unsupported protocol version.".into(), data: Some(json!({ "supported": supported(), "requested": wanted })) }
}

fn result(data: Value, failed: bool) -> Value {
    let mut text = data.to_string();
    if text.chars().count() > TEXT_MAX {
        text = text.chars().take(TEXT_MAX).collect::<String>() + "...\"truncated\"";
    }
    let mut out = json!({ "content": [{ "type": "text", "text": text }], "structuredContent": data });
    if failed {
        out["isError"] = json!(true);
    }
    out
}

fn info() -> Value {
    json!({ "name": APP_ID, "title": APP_NAME, "version": VERSION })
}

fn capabilities() -> Value {
    json!({ "tools": { "listChanged": false } })
}

fn steps_said(verb: &str, steps: u64, tail: &str) -> String {
    match (steps, tail.is_empty()) {
        (1, true) => format!("{verb} the last change"),
        (n, true) => format!("{verb} the last {n} changes"),
        (1, false) => format!("{verb} the last change that was undone"),
        (n, false) => format!("{verb} the last {n} changes that were undone"),
    }
}

impl<'a> Server<'a> {
    pub fn new(app: &'a App, who: Who, client: &str) -> Server<'a> {
        Server { app, who, client: client.chars().take(consent::NAME_MAX).collect(), legacy: false }
    }

    fn gate(&self, tool: &str, what: &str, lines: Vec<String>) -> Result<(), Refusal> {
        let blocked = |who: &str| Err(Refusal::Refused(format!("The person has blocked {who} in {APP_NAME}. Nothing was changed.")));
        let standing = self.app.consent.standing(tool);
        match self.who {
            Who::Tab if standing == Some(false) => blocked("agents"),
            Who::Tab => Ok(()),
            Who::Headless => match standing {
                Some(true) => Ok(()),
                Some(false) => blocked("outside agents"),
                None => Err(Refusal::Refused(format!("{APP_NAME} is not open, so nobody can allow this change. Ask the person to start the app, then try again; reading works without it."))),
            },
            Who::Outside => self.app.consent.ask(&self.client, tool, what, lines).map_err(Refusal::Refused),
        }
    }

    fn run_command(&self, name: &str, params: &Value, tool: &str) -> Result<Value, Refusal> {
        let Some(command) = registry::resolve(name) else {
            return Err(Refusal::Failed(format!("There is no command {name}. formstarter_list_commands lists them.")));
        };
        if command.window_only {
            return Ok(result(json!({ "ok": false, "error": command.window_only_refusal(), "refused": true, "window_only": true }), true));
        }
        let args = command.clean(params).map_err(Refusal::Failed)?;
        if !command.read_only {
            let lines = if self.who == Who::Outside { consent::arguments(&args).map_err(Refusal::Refused)? } else { Vec::new() };
            self.gate(tool, &format!("run {} ({})", command.title, command.name), lines)?;
        }
        self.app.run(command, &args).map(|data| result(data, false)).map_err(Refusal::Failed)
    }

    fn step(&self, back: bool, args: &Value) -> Result<Value, Refusal> {
        let steps = args["steps"].as_u64().unwrap_or(1);
        let (tool, what) = if back { ("formstarter_undo", steps_said("undo", steps, "")) } else { ("formstarter_redo", steps_said("redo", steps, "undone")) };
        self.gate(tool, &what, Vec::new())?;
        self.app.step(back, steps).map(|data| result(data, false)).map_err(Refusal::Failed)
    }

    fn status(&self) -> Value {
        json!({
            "app": APP_ID,
            "version": VERSION,
            "revision": self.app.doc.revision(),
            "notes": self.app.doc.count(),
            "commands": registry::all().len(),
            "data_folder": self.app.config.data.to_string_lossy(),
            "engine": if self.who == Who::Headless { "headless" } else { "running" },
            "outside_agents": self.app.consent.choice(),
        })
    }

    fn listed(&self, word: &str) -> Value {
        let mut commands = registry::catalogue(word);
        for command in &mut commands {
            command["tool"] = json!(tools::tool_name(command["name"].as_str().unwrap_or_default()));
        }
        json!({ "total": commands.len(), "commands": commands })
    }

    fn call(&self, params: &Value) -> Result<Value, RpcError> {
        let Some(name) = params["name"].as_str() else { return Err(wrong(INVALID_PARAMS, "tools/call needs a tool name.")) };
        let args = match params.get("arguments") {
            None | Some(Value::Null) => json!({}),
            Some(Value::Object(map)) => Value::Object(map.clone()),
            Some(_) => return Err(wrong(INVALID_PARAMS, "Tool arguments must be an object.")),
        };
        let Some(tool) = tools::list().into_iter().find(|t| t["name"] == name) else {
            return Err(wrong(INVALID_PARAMS, format!("Unknown tool: {name}. formstarter_list_commands lists the commands; formstarter_execute runs any of them by name.")));
        };
        if let Some(bad) = tools::problem(&args, &tool["inputSchema"]) {
            return Ok(result(json!({ "ok": false, "error": format!("{bad} {}", tools::takes(&tool["inputSchema"])) }), true));
        }
        let done = match name {
            "formstarter_status" => Ok(result(self.status(), false)),
            "formstarter_get_doc" => Ok(result(self.app.doc.snapshot(), false)),
            "formstarter_list_commands" => Ok(result(self.listed(args["filter"].as_str().unwrap_or_default()), false)),
            "formstarter_execute" => self.run_command(args["command"].as_str().unwrap_or_default(), &args["params"], name),
            "formstarter_undo" => self.step(true, &args),
            "formstarter_redo" => self.step(false, &args),
            _ => self.run_command(tools::command_of(name).map_or("", |c| c.name), &args, name),
        };
        Ok(match done {
            Ok(done) => done,
            Err(Refusal::Refused(said)) => result(json!({ "ok": false, "error": said, "refused": true }), true),
            Err(Refusal::Failed(said)) => result(json!({ "ok": false, "error": said }), true),
        })
    }

    fn modern(&self, params: &Value, hint: &str) -> Result<bool, RpcError> {
        let meta = &params["_meta"];
        let Some(version) = meta.get(META_VERSION) else {
            if self.legacy || LEGACY.contains(&hint) {
                return Ok(false);
            }
            return Err(wrong(INVALID_PARAMS, format!("Missing _meta {META_VERSION}. Send server/discover first, or initialize for the earlier lifecycle.")));
        };
        if !version.as_str().is_some_and(|v| supported().contains(&v)) {
            return Err(unsupported(version));
        }
        let modern = version == MODERN;
        if modern && meta.get(META_CAPS).is_none() {
            return Err(wrong(INVALID_PARAMS, format!("Missing _meta {META_CAPS}.")));
        }
        Ok(modern)
    }

    fn initialize(&mut self, params: &Value) -> Value {
        let wanted = params["protocolVersion"].as_str().unwrap_or_default();
        let version = LEGACY.iter().find(|v| **v == wanted).unwrap_or(&LEGACY[0]);
        self.legacy = true;
        if self.client.is_empty() {
            self.client = params["clientInfo"]["name"].as_str().unwrap_or_default().chars().take(consent::NAME_MAX).collect();
        }
        json!({ "protocolVersion": version, "capabilities": capabilities(), "serverInfo": info(), "instructions": INSTRUCTIONS })
    }

    fn dispatch(&mut self, method: &str, params: &Value, hint: &str) -> Result<Value, RpcError> {
        match method {
            "initialize" => return Ok(self.initialize(params)),
            "ping" => return Ok(json!({})),
            "server/discover" => {
                if let Some(version) = params["_meta"].get(META_VERSION).filter(|v| !v.as_str().is_some_and(|v| supported().contains(&v))) {
                    return Err(unsupported(version));
                }
                return Ok(json!({ "resultType": "complete", "supportedVersions": supported(), "capabilities": capabilities(), "_meta": { META_INFO: info() }, "instructions": INSTRUCTIONS, "ttlMs": 60000, "cacheScope": "public" }));
            }
            _ => {}
        }
        let modern = self.modern(params, hint)?;
        let listed = match method {
            "tools/list" => Some(json!({ "tools": tools::list() })),
            "resources/list" => Some(json!({ "resources": [] })),
            "resources/templates/list" => Some(json!({ "resourceTemplates": [] })),
            "prompts/list" => Some(json!({ "prompts": [] })),
            _ => None,
        };
        let list = listed.is_some();
        let mut out = match (listed, method) {
            (Some(out), _) => out,
            (None, "tools/call") => self.call(params)?,
            _ => return Err(wrong(METHOD_NOT_FOUND, format!("Method not found: {method}."))),
        };
        if modern {
            if list {
                out["ttlMs"] = json!(60000);
                out["cacheScope"] = json!("public");
            }
            out["resultType"] = json!("complete");
            out["_meta"] = json!({ META_INFO: info() });
        }
        Ok(out)
    }

    pub fn handle(&mut self, message: &Value, hint: &str) -> Option<Value> {
        let whole = message.as_object().filter(|m| m.get("jsonrpc") == Some(&json!("2.0")));
        let Some(whole) = whole else { return Some(error(Value::Null, INVALID_REQUEST, "Not a JSON-RPC 2.0 message.")) };
        let id = whole.get("id").cloned().unwrap_or(Value::Null);
        let Some(method) = whole.get("method").and_then(Value::as_str) else {
            let reply = whole.contains_key("result") || whole.contains_key("error");
            return (!reply).then(|| error(id, INVALID_REQUEST, "A request needs a method."));
        };
        if id.is_null() {
            return None;
        }
        let params = whole.get("params").filter(|p| p.is_object()).cloned().unwrap_or(Value::Object(Map::new()));
        Some(match self.dispatch(method, &params, hint) {
            Ok(out) => json!({ "jsonrpc": "2.0", "id": id, "result": out }),
            Err(e) => {
                let mut out = error(id, e.code, &e.message);
                if let Some(data) = e.data {
                    out["error"]["data"] = data;
                }
                out
            }
        })
    }

    pub fn handle_text(&mut self, text: &str, hint: &str) -> Option<String> {
        let Ok(message) = serde_json::from_str::<Value>(text) else { return Some(error(Value::Null, PARSE_ERROR, "Parse error.").to_string()) };
        if let Value::Array(list) = &message {
            let out: Vec<Value> = list.iter().filter_map(|m| self.handle(m, hint)).collect();
            return (!out.is_empty()).then(|| Value::Array(out).to_string());
        }
        self.handle(&message, hint).map(|reply| reply.to_string())
    }
}
