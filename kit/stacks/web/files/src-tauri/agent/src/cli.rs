use std::io::{BufRead, Write};

use serde_json::{json, Map, Value};

use crate::mcp::{self, Server};
use crate::{catalogue, data, APP_ID, APP_NAME, VERSION};

const HELP: &str = "usage: formstarter <command> [options]

  commands [FILTER]     print the command catalogue as JSON
  doc                   print the notes and the revision
  run NAME [PARAMS]     run a command in the open window; PARAMS is a JSON object, or key=value words
  undo [N] | redo [N]   undo or redo the last N changes in the open window
  run mcp | mcp | --mcp MCP server on standard input and output
  run mcp --check       say in one line whether the MCP server is good
  --selfcheck, --version, --help

shared: --settings-dir DIR, --compact
Reading works on its own. The window owns the document, so a change needs the app to be open.
exit codes: 0 success, 1 a command failed, 2 usage error
";

struct Usage(String);

type Done = Result<(Value, bool), Usage>;

fn say(text: &str) {
    let _ = writeln!(std::io::stderr(), "{text}");
}

fn put(text: &str) -> bool {
    let mut out = std::io::stdout().lock();
    writeln!(out, "{text}").and_then(|()| out.flush()).is_ok()
}

pub fn mcp_words(args: &[String]) -> Option<&[String]> {
    match args {
        [run, mcp, rest @ ..] if run == "run" && mcp == "mcp" => Some(rest),
        [mcp, rest @ ..] if mcp == "mcp" || mcp == "--mcp" => Some(rest),
        _ => None,
    }
}

pub fn wanted(args: &[String]) -> bool {
    mcp_words(args).is_some() || args.first().is_some_and(|word| matches!(word.as_str(), "cli" | "commands" | "doc" | "run" | "undo" | "redo" | "--selfcheck" | "--version" | "--help" | "-h" | "help"))
}

fn serve() -> i32 {
    let mut server = Server::new(data::folder());
    for raw in std::io::stdin().lock().split(b'\n').map_while(Result::ok) {
        let line = String::from_utf8_lossy(&raw);
        if line.trim().is_empty() {
            continue;
        }
        if server.handle_text(line.trim()).is_some_and(|reply| !put(&reply)) {
            break;
        }
    }
    0
}

fn check() -> i32 {
    let mut server = Server::new(data::folder());
    let mut ask = |method: &str, params: Value| -> Value {
        let text = json!({ "jsonrpc": "2.0", "id": 1, "method": method, "params": params }).to_string();
        server.handle_text(&text).and_then(|reply| serde_json::from_str(&reply).ok()).unwrap_or(Value::Null)
    };
    let hello = ask("initialize", json!({ "protocolVersion": mcp::LEGACY[0], "capabilities": {}, "clientInfo": { "name": "check", "version": VERSION } }));
    let count = ask("tools/list", json!({}))["result"]["tools"].as_array().map_or(0, Vec::len);
    if hello["result"]["serverInfo"]["name"] != APP_ID || count == 0 {
        say(&format!("{APP_NAME}: the MCP server did not answer itself"));
        return 1;
    }
    put(&json!({ "app": APP_ID, "version": VERSION, "tools": count, "transports": ["stdio"] }).to_string());
    0
}

fn params(words: &[String]) -> Result<Value, Usage> {
    if let [one] = words {
        if one.trim_start().starts_with('{') {
            return serde_json::from_str(one).map_err(|e| Usage(format!("PARAMS is not JSON: {e}.")));
        }
    }
    let mut out = Map::new();
    for word in words {
        let Some((key, raw)) = word.split_once('=').filter(|(key, _)| !key.is_empty()) else {
            return Err(Usage("Write each parameter as key=value, or give one JSON object.".into()));
        };
        out.insert(key.to_string(), serde_json::from_str(raw).unwrap_or_else(|_| json!(raw)));
    }
    Ok(Value::Object(out))
}

fn change(tool: &str, args: Value) -> (Value, bool) {
    let args = args.as_object().cloned().unwrap_or_default();
    mcp::through_window(&data::folder(), &format!("the {APP_ID} command line"), tool, &args)
}

fn command(name: &str, words: &[String]) -> Done {
    match (name, words) {
        ("commands", []) => Ok((json!({ "commands": catalogue::commands("") }), false)),
        ("commands", [word]) => Ok((json!({ "commands": catalogue::commands(word) }), false)),
        ("doc", []) => Ok((data::document(&data::folder()), false)),
        ("run", [wanted, given @ ..]) => Ok(change("formstarter_execute", json!({ "command": wanted, "params": params(given)? }))),
        ("run", []) => Err(Usage("run needs a command name.".into())),
        ("undo" | "redo", [] | [_]) => {
            let steps = words.first().map_or(Some(1), |n| n.parse::<u64>().ok()).filter(|n| (1..=200).contains(n));
            let steps = steps.ok_or_else(|| Usage("The step count is a whole number between 1 and 200.".into()))?;
            Ok(change(&format!("formstarter_{name}"), json!({ "steps": steps })))
        }
        _ => Err(Usage("There are too many words.".into())),
    }
}

pub fn main(args: &[String]) -> i32 {
    let mut args = match args {
        [first, rest @ ..] if first == "cli" => rest.to_vec(),
        [first, _, rest @ ..] if first == "--words" => rest.to_vec(),
        _ => args.to_vec(),
    };
    if let Some(at) = args.iter().position(|a| a == "--settings-dir") {
        let Some(folder) = args.get(at + 1).cloned() else {
            say("The option --settings-dir needs a value.");
            return 2;
        };
        std::env::set_var("FORMSTARTER_DATA_DIR", folder);
        args.drain(at..at + 2);
    }
    if let Some(rest) = mcp_words(&args) {
        return match rest {
            [] => serve(),
            [word] if word == "--headless" => serve(),
            [word] if word == "--check" => check(),
            _ => {
                say("mcp takes --check, --headless or nothing.");
                2
            }
        };
    }
    let compact = args.iter().any(|a| a == "--compact");
    args.retain(|a| a != "--compact");
    let Some((name, words)) = args.split_first() else {
        print!("{HELP}");
        return 0;
    };
    let print = |value: &Value| put(&if compact { value.to_string() } else { serde_json::to_string_pretty(value).unwrap_or_default() });
    match name.as_str() {
        "help" | "--help" | "-h" => {
            print!("{HELP}");
            0
        }
        "--version" => {
            put(&json!({ "app": APP_ID, "version": VERSION }).to_string());
            0
        }
        "--selfcheck" => {
            let commands = catalogue::commands("").len();
            put(&json!({ "app": APP_ID, "version": VERSION, "commands": commands, "tools": catalogue::tools().len() }).to_string());
            i32::from(commands == 0)
        }
        "commands" | "doc" | "run" | "undo" | "redo" => match command(name, words) {
            Ok((value, failed)) => {
                print(&value);
                i32::from(failed)
            }
            Err(Usage(said)) => {
                say(&format!("{APP_ID} {name}: {said}"));
                2
            }
        },
        _ => {
            say(&format!("Unknown command {name}. Run {APP_ID} --help."));
            2
        }
    }
}
