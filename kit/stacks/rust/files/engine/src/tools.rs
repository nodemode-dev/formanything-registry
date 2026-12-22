use serde_json::{json, Value};

use crate::registry::{self, fits, Command};

const PREFIX: &str = "cmd_";

pub fn tool_name(command: &str) -> String {
    format!("{PREFIX}{}", command.replace(['.', '-'], "_"))
}

pub fn command_of(tool: &str) -> Option<&'static Command> {
    registry::all().into_iter().find(|c| tool_name(c.name) == tool)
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

fn fixed() -> Vec<Value> {
    let steps = json!({ "steps": { "type": "integer", "minimum": 1, "maximum": 200, "description": "How many steps; 1 when omitted." } });
    let mut execute = object(json!({ "command": { "type": "string", "maxLength": 120 }, "params": { "type": "object" } }));
    execute["required"] = json!(["command"]);
    vec![
        tool(
            "formstarter_execute",
            "Run any command by name with a JSON object of its parameters, for example {command: 'note.add', params: {text: 'Buy milk'}}. formstarter_list_commands gives the names and parameters. Returns {ok, command, result, revision}. Prefer the command's own cmd_* tool, whose hints say what it changes.",
            execute,
            hints("Run a command by name", false, true, false),
        ),
        tool(
            "formstarter_get_doc",
            "Read the document: {notes: [{id, text}], revision}. The revision rises by one with every change, undo and redo included.",
            object(json!({})),
            hints("Read the notes", true, false, true),
        ),
        tool(
            "formstarter_list_commands",
            "List the command catalogue: each command's name, title, one-sentence summary, typed parameters, whether it only reads, and the cmd_* tool that runs it. An optional filter keeps the commands whose name, title or summary contains the word.",
            object(json!({ "filter": { "type": "string", "maxLength": 80 } })),
            hints("List the commands", true, false, true),
        ),
        tool(
            "formstarter_redo",
            "Redo changes that formstarter_undo took back, one step each. A new change after an undo empties what can be redone. Returns {revision, labels, label}.",
            object(steps.clone()),
            hints("Redo undone changes", false, false, false),
        ),
        tool(
            "formstarter_status",
            "Read what this FormStarter is: its version, the document's revision and note count, how many commands there are, its data folder, whether the window's engine is running, and the person's standing choice for outside agents (ask, allowed or blocked). Call it first.",
            object(json!({})),
            hints("Read the app's status", true, false, true),
        ),
        tool(
            "formstarter_undo",
            "Undo the last changes, one step per command. Returns {revision, labels, label}: the new revision and the titles of the commands taken back, newest first. Nothing to undo answers an empty labels list.",
            object(steps),
            hints("Undo the last changes", false, false, false),
        ),
    ]
}

fn of_command(command: &Command) -> Value {
    let note = if command.read_only { " Only reads." } else { " Changes the notes; one undo step. An outside agent waits for the person to allow it in the window." };
    tool(
        &tool_name(command.name),
        &format!("{}{note}", command.summary),
        command.schema(),
        hints(command.title, command.read_only, command.destructive.unwrap_or(!command.read_only), command.idempotent.unwrap_or(command.read_only)),
    )
}

pub fn list() -> Vec<Value> {
    fixed().into_iter().chain(registry::all().into_iter().map(of_command)).collect()
}

fn names(value: &Value) -> Vec<&str> {
    let mut out: Vec<&str> = value.as_object().map(|m| m.keys().map(String::as_str).collect()).unwrap_or_default();
    out.sort_unstable();
    out
}

fn required(schema: &Value) -> Vec<&str> {
    schema["required"].as_array().map(|list| list.iter().filter_map(Value::as_str).collect()).unwrap_or_default()
}

pub fn takes(schema: &Value) -> String {
    let props = names(&schema["properties"]);
    if props.is_empty() {
        return "This tool takes no arguments.".into();
    }
    let needed = required(schema);
    let tail = if needed.is_empty() { String::new() } else { format!(" Required: {}.", needed.join(", ")) };
    format!("This tool takes {}.{tail}", props.join(", "))
}

pub fn problem(args: &Value, schema: &Value) -> Option<String> {
    let props = &schema["properties"];
    if let Some(name) = required(schema).into_iter().find(|name| args.get(name).is_none()) {
        return Some(format!("Missing required argument {name}."));
    }
    let extra: Vec<&str> = names(args).into_iter().filter(|name| props.get(name).is_none()).collect();
    if !extra.is_empty() {
        return Some(format!("Unknown argument {}.", extra.join(", ")));
    }
    for (name, value) in args.as_object()? {
        let rule = &props[name];
        let Some(kind) = rule["type"].as_str() else { continue };
        if !fits(value, kind) {
            return Some(format!("Argument {name} must be a {kind}."));
        }
        if let Some(limit) = rule["maxLength"].as_u64().filter(|limit| value.as_str().is_some_and(|s| s.chars().count() as u64 > *limit)) {
            return Some(format!("Argument {name} is at most {limit} characters."));
        }
        let Some(number) = value.as_f64() else { continue };
        if let Some(low) = rule["minimum"].as_f64().filter(|low| number < *low) {
            return Some(format!("Argument {name} is at least {low}."));
        }
        if let Some(high) = rule["maximum"].as_f64().filter(|high| number > *high) {
            return Some(format!("Argument {name} is at most {high}."));
        }
    }
    None
}
