use std::path::PathBuf;

use serde_json::{json, Map, Value};

use crate::link::{self, Reach};
use crate::{catalogue, data, APP_ID, APP_NAME, VERSION};

pub const MODERN: &str = "2026-07-28";
pub const LEGACY: [&str; 4] = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
const META_VERSION: &str = "io.modelcontextprotocol/protocolVersion";
const META_CAPS: &str = "io.modelcontextprotocol/clientCapabilities";
const META_INFO: &str = "io.modelcontextprotocol/serverInfo";
const NAME_MAX: usize = 80;
const TEXT_MAX: usize = 60_000;
const INVALID_REQUEST: i64 = -32600;
const INVALID_PARAMS: i64 = -32602;
const UNSUPPORTED_VERSION: i64 = -32022;
const INSTRUCTIONS: &str = "FormStarter keeps one document: a list of notes, each with an id and a text, and a revision number that rises with every change. Start with formstarter_status, then read the notes with formstarter_get_doc; both work whether or not the app is open. formstarter_list_commands lists every command with its parameters; each also has its own cmd_* tool, and formstarter_execute runs any of them by name. A change is made by the FormStarter window, so the app must be open, and it waits until the person allows it there; if they decline, say what you wanted to do instead of trying again. Every change is one undo step: formstarter_undo and formstarter_redo take them back and put them back.";

type Wrong = (i64, String, Option<Value>);

pub struct Server {
    folder: PathBuf,
    client: String,
    legacy: bool,
}

pub fn error(id: Value, code: i64, message: &str) -> Value {
    json!({ "jsonrpc": "2.0", "id": id, "error": { "code": code, "message": message } })
}

fn supported() -> Vec<&'static str> {
    [MODERN].into_iter().chain(LEGACY).collect()
}

fn known(version: &Value) -> bool {
    version.as_str().is_some_and(|v| supported().contains(&v))
}

fn unsupported(version: &Value) -> Wrong {
    (UNSUPPORTED_VERSION, "Unsupported protocol version.".into(), Some(json!({ "supported": supported(), "requested": version })))
}

fn info() -> Value {
    json!({ "name": APP_ID, "title": APP_NAME, "version": VERSION })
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

fn refused(said: &str) -> Value {
    json!({ "ok": false, "error": said, "refused": true })
}

pub fn through_window(folder: &std::path::Path, client: &str, tool: &str, args: &Map<String, Value>) -> (Value, bool) {
    if data::choice(folder) == "blocked" {
        return (refused(&format!("The person has blocked outside agents in {APP_NAME}. Nothing was changed.")), true);
    }
    let (command, params) = match catalogue::command_of(tool) {
        Some(name) => (json!(name), Value::Object(args.clone())),
        None => (args.get("command").cloned().unwrap_or(json!("")), args.get("params").cloned().unwrap_or(json!({}))),
    };
    let steps = args.get("steps").and_then(Value::as_u64).unwrap_or(1);
    match link::ask(folder, json!({ "client": client, "tool": tool, "command": command, "params": params, "steps": steps })) {
        Ok(reply) => (reply["data"].clone(), reply["failed"] == true),
        Err(Reach::Closed) => (refused(&format!("{APP_NAME} is not open, and its window makes every change. Ask the person to start the app, then try again; reading works without it.")), true),
        Err(Reach::Lost) => (json!({ "ok": false, "error": "The window gave no answer, so this call may have run. Read the notes before sending it again." }), true),
    }
}

impl Server {
    pub fn new(folder: PathBuf) -> Server {
        Server { folder, client: String::new(), legacy: false }
    }

    fn status(&self) -> Value {
        let doc = data::document(&self.folder);
        json!({
            "app": APP_ID,
            "version": VERSION,
            "revision": doc["revision"],
            "notes": doc["notes"].as_array().map_or(0, Vec::len),
            "commands": catalogue::commands("").len(),
            "data_folder": self.folder.to_string_lossy(),
            "engine": if link::window_open(&self.folder) { "running" } else { "headless" },
            "outside_agents": data::choice(&self.folder),
        })
    }

    fn call(&self, params: &Value) -> Result<Value, Wrong> {
        let name = params["name"].as_str().ok_or((INVALID_PARAMS, "tools/call needs a tool name.".to_string(), None))?;
        let args = match params.get("arguments") {
            None | Some(Value::Null) => Map::new(),
            Some(Value::Object(map)) => map.clone(),
            Some(_) => return Err((INVALID_PARAMS, "Tool arguments must be an object.".into(), None)),
        };
        let tool = catalogue::tools().into_iter().find(|t| t["name"] == name);
        let tool = tool.ok_or_else(|| (INVALID_PARAMS, format!("Unknown tool: {name}. formstarter_list_commands lists the commands; formstarter_execute runs any of them by name."), None))?;
        if let Some(bad) = catalogue::problem(&args, &tool["inputSchema"]) {
            return Ok(result(json!({ "ok": false, "error": bad }), true));
        }
        Ok(match name {
            "formstarter_status" => result(self.status(), false),
            "formstarter_get_doc" => result(data::document(&self.folder), false),
            "formstarter_list_commands" => {
                let mut commands = catalogue::commands(args.get("filter").and_then(Value::as_str).unwrap_or_default());
                for c in &mut commands {
                    c["tool"] = json!(catalogue::tool_name(c["name"].as_str().unwrap_or_default()));
                }
                result(json!({ "total": commands.len(), "commands": commands }), false)
            }
            _ => {
                let (data, failed) = through_window(&self.folder, &self.client, name, &args);
                result(data, failed)
            }
        })
    }

    fn initialize(&mut self, params: &Value) -> Value {
        let wanted = params["protocolVersion"].as_str().unwrap_or_default();
        let version = LEGACY.iter().find(|v| **v == wanted).unwrap_or(&LEGACY[0]);
        self.legacy = true;
        self.client = params["clientInfo"]["name"].as_str().unwrap_or_default().chars().filter(|c| !c.is_control()).take(NAME_MAX).collect();
        json!({ "protocolVersion": version, "capabilities": { "tools": { "listChanged": false } }, "serverInfo": info(), "instructions": INSTRUCTIONS })
    }

    fn modern(&self, params: &Value) -> Result<bool, Wrong> {
        let meta = &params["_meta"];
        let Some(version) = meta.get(META_VERSION) else {
            return if self.legacy { Ok(false) } else { Err((INVALID_PARAMS, format!("Missing _meta {META_VERSION}. Send server/discover first, or initialize for the earlier lifecycle."), None)) };
        };
        if !known(version) {
            return Err(unsupported(version));
        }
        if version == MODERN && meta.get(META_CAPS).is_none() {
            return Err((INVALID_PARAMS, format!("Missing _meta {META_CAPS}."), None));
        }
        Ok(version == MODERN)
    }

    fn dispatch(&mut self, method: &str, params: &Value) -> Result<Value, Wrong> {
        match method {
            "initialize" => return Ok(self.initialize(params)),
            "ping" => return Ok(json!({})),
            "server/discover" => {
                if let Some(version) = params["_meta"].get(META_VERSION).filter(|v| !known(v)) {
                    return Err(unsupported(version));
                }
                return Ok(json!({ "resultType": "complete", "supportedVersions": supported(), "capabilities": { "tools": { "listChanged": false } }, "_meta": { META_INFO: info() }, "instructions": INSTRUCTIONS, "ttlMs": 60000, "cacheScope": "public" }));
            }
            _ => {}
        }
        let modern = self.modern(params)?;
        let mut out = match method {
            "tools/list" => json!({ "tools": catalogue::tools() }),
            "resources/list" => json!({ "resources": [] }),
            "resources/templates/list" => json!({ "resourceTemplates": [] }),
            "prompts/list" => json!({ "prompts": [] }),
            "tools/call" => self.call(params)?,
            _ => return Err((-32601, format!("Method not found: {method}."), None)),
        };
        if modern {
            if method != "tools/call" {
                out["ttlMs"] = json!(60000);
                out["cacheScope"] = json!("public");
            }
            out["resultType"] = json!("complete");
            out["_meta"] = json!({ META_INFO: info() });
        }
        Ok(out)
    }

    fn handle(&mut self, message: &Value) -> Option<Value> {
        if message["jsonrpc"] != "2.0" {
            return Some(error(Value::Null, INVALID_REQUEST, "Not a JSON-RPC 2.0 message."));
        }
        let id = message["id"].clone();
        let Some(method) = message["method"].as_str() else {
            let reply = message.get("result").is_some() || message.get("error").is_some();
            return (!reply).then(|| error(id, INVALID_REQUEST, "A request needs a method."));
        };
        if id.is_null() {
            return None;
        }
        Some(match self.dispatch(method, &message["params"]) {
            Ok(out) => json!({ "jsonrpc": "2.0", "id": id, "result": out }),
            Err((code, said, data)) => {
                let mut out = error(id, code, &said);
                if let Some(data) = data {
                    out["error"]["data"] = data;
                }
                out
            }
        })
    }

    pub fn handle_text(&mut self, text: &str) -> Option<String> {
        let Ok(message) = serde_json::from_str::<Value>(text) else { return Some(error(Value::Null, -32700, "Parse error.").to_string()) };
        if let Value::Array(list) = &message {
            let out: Vec<Value> = list.iter().filter_map(|m| self.handle(m)).collect();
            return (!out.is_empty()).then(|| Value::Array(out).to_string());
        }
        self.handle(&message).map(|reply| reply.to_string())
    }
}
