use std::sync::OnceLock;

use serde_json::{json, Map, Value};

const LISTED: &str = include_str!("../../../frontend/src/engine/catalogue.json");
const PREFIX: &str = "cmd_";

fn all() -> &'static [Value] {
    static COMMANDS: OnceLock<Vec<Value>> = OnceLock::new();
    COMMANDS.get_or_init(|| {
        let listed: Value = serde_json::from_str(LISTED).unwrap_or(Value::Null);
        listed["commands"].as_array().cloned().unwrap_or_default()
    })
}

fn text<'a>(command: &'a Value, key: &str) -> &'a str {
    command[key].as_str().unwrap_or_default()
}

pub fn commands(word: &str) -> Vec<Value> {
    let word = word.to_lowercase();
    let wanted = |c: &&Value| ["name", "title", "summary"].iter().any(|key| text(c, key).to_lowercase().contains(&word));
    all()
        .iter()
        .filter(wanted)
        .cloned()
        .map(|mut c| {
            if let Some(map) = c.as_object_mut() {
                map.shift_remove("destructive");
                map.shift_remove("idempotent");
            }
            c
        })
        .collect()
}

pub fn tool_name(command: &str) -> String {
    format!("{PREFIX}{}", command.replace(['.', '-'], "_"))
}

pub fn command_of(tool: &str) -> Option<&'static str> {
    all().iter().map(|c| text(c, "name")).find(|name| tool_name(name) == tool)
}

fn hints(title: &str, read_only: bool, destructive: bool, idempotent: bool) -> Value {
    json!({ "title": title, "readOnlyHint": read_only, "destructiveHint": destructive, "idempotentHint": idempotent, "openWorldHint": false })
}

fn tool(name: &str, description: &str, schema: Value, hints: Value) -> Value {
    json!({ "name": name, "title": hints["title"], "description": description, "inputSchema": schema, "annotations": hints })
}

fn object(props: Value) -> Value {
    json!({ "type": "object", "properties": props, "additionalProperties": false })
}

fn schema(command: &Value) -> Value {
    let params = command["params"].as_array().cloned().unwrap_or_default();
    let mut props = Map::new();
    for p in &params {
        let mut rule = json!({ "type": p["type"], "description": p["summary"] });
        if !p["maxLength"].is_null() {
            rule["maxLength"] = p["maxLength"].clone();
        }
        props.insert(text(p, "name").to_string(), rule);
    }
    let required: Vec<&str> = params.iter().filter(|p| p["required"] == true).map(|p| text(p, "name")).collect();
    json!({ "type": "object", "properties": props, "required": required, "additionalProperties": false })
}

fn of_command(command: &Value) -> Value {
    let read_only = command["readOnly"] == true;
    let note = if read_only { " Only reads." } else { " Changes the notes; one undo step. An outside agent waits for the person to allow it in the window." };
    let hint = |key: &str, missing: bool| command[key].as_bool().unwrap_or(missing);
    tool(&tool_name(text(command, "name")), &format!("{}{note}", text(command, "summary")), schema(command), hints(text(command, "title"), read_only, hint("destructive", !read_only), hint("idempotent", read_only)))
}

pub fn tools() -> Vec<Value> {
    let steps = json!({ "steps": { "type": "integer", "minimum": 1, "maximum": 200, "description": "How many steps; 1 when omitted." } });
    let mut execute = object(json!({ "command": { "type": "string", "maxLength": 120 }, "params": { "type": "object" } }));
    execute["required"] = json!(["command"]);
    let fixed = [
        tool("formstarter_execute", "Run any command by name with a JSON object of its parameters, for example {command: 'note.add', params: {text: 'Buy milk'}}. formstarter_list_commands gives the names and parameters. Returns {ok, command, result, revision}. Prefer the command's own cmd_* tool, whose hints say what it changes.", execute, hints("Run a command by name", false, true, false)),
        tool("formstarter_get_doc", "Read the document: {notes: [{id, text}], revision}. The revision rises by one with every change, undo and redo included.", object(json!({})), hints("Read the notes", true, false, true)),
        tool("formstarter_list_commands", "List the command catalogue: each command's name, title, one-sentence summary, typed parameters, whether it only reads, and the cmd_* tool that runs it. An optional filter keeps the commands whose name, title or summary contains the word.", object(json!({ "filter": { "type": "string", "maxLength": 80 } })), hints("List the commands", true, false, true)),
        tool("formstarter_redo", "Redo changes that formstarter_undo took back, one step each. A new change after an undo empties what can be redone. Returns {revision, labels, label}.", object(steps.clone()), hints("Redo undone changes", false, false, false)),
        tool("formstarter_status", "Read what this FormStarter is: its version, the document's revision and note count, how many commands there are, its data folder, whether the window is open, and the person's standing choice for outside agents (ask, allowed or blocked). Call it first.", object(json!({})), hints("Read the app's status", true, false, true)),
        tool("formstarter_undo", "Undo the last changes, one step per command. Returns {revision, labels, label}: the new revision and the titles of the commands taken back, newest first. Nothing to undo answers an empty labels list.", object(steps), hints("Undo the last changes", false, false, false)),
    ];
    fixed.into_iter().chain(all().iter().map(of_command)).collect()
}

fn fits(value: &Value, kind: &str) -> bool {
    match kind {
        "string" => value.is_string(),
        "integer" => value.is_i64() || value.is_u64(),
        "number" => value.is_number(),
        "boolean" => value.is_boolean(),
        "object" => value.is_object(),
        _ => true,
    }
}

fn required(schema: &Value) -> Vec<&str> {
    schema["required"].as_array().map(|list| list.iter().filter_map(Value::as_str).collect()).unwrap_or_default()
}

fn takes(schema: &Value) -> String {
    let mut names: Vec<&str> = schema["properties"].as_object().map(|m| m.keys().map(String::as_str).collect()).unwrap_or_default();
    names.sort_unstable();
    if names.is_empty() {
        return "This tool takes no arguments.".into();
    }
    let needed = required(schema);
    let tail = if needed.is_empty() { String::new() } else { format!(" Required: {}.", needed.join(", ")) };
    format!("This tool takes {}.{tail}", names.join(", "))
}

pub fn problem(args: &Map<String, Value>, schema: &Value) -> Option<String> {
    let props = &schema["properties"];
    let wrong = |said: String| Some(format!("{said} {}", takes(schema)));
    if let Some(name) = required(schema).into_iter().find(|name| !args.contains_key(*name)) {
        return wrong(format!("Missing required argument {name}."));
    }
    for (name, value) in args {
        let Some(rule) = props.get(name) else { return wrong(format!("Unknown argument {name}.")) };
        let kind = text(rule, "type");
        if !fits(value, kind) {
            return wrong(format!("Argument {name} must be a {kind}."));
        }
        if let Some(limit) = rule["maxLength"].as_u64().filter(|limit| value.as_str().is_some_and(|s| s.chars().count() as u64 > *limit)) {
            return wrong(format!("Argument {name} is at most {limit} characters."));
        }
        if let (Some(low), Some(high), Some(number)) = (rule["minimum"].as_f64(), rule["maximum"].as_f64(), value.as_f64()) {
            if !(low..=high).contains(&number) {
                return wrong(format!("Argument {name} is from {low} to {high}."));
            }
        }
    }
    None
}
