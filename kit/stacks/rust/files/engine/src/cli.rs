use std::io::Write;

use serde_json::{json, Map, Value};

use crate::config::Config;
use crate::server::App;
use crate::stdio::Mode;
use crate::{files, registry, stdio, tools, APP_ID, PROGRAM, VERSION};

const HELP: &str = "usage: formstarter-engine <command> [options]

  commands [FILTER]                  print the command catalogue as JSON
  run NAME [PARAMS]                  run a command; PARAMS is a JSON object, or key=value words
  doc                                print the notes and the revision
  undo [N]                           undo the last N changes (1 when omitted)
  redo [N]                           redo N changes undo took back
  run mcp | mcp | --mcp [--connect HOST:PORT|auto] [--headless]
                                     MCP server on standard input and output: a bridge to the
                                     running engine when one answers, else headless
  run mcp --check                    say in one line whether the MCP server is good

With no command it serves the window's engine on 127.0.0.1.
serving: --user-data-dir DIR, --port N, --log-level LEVEL, --portable, --selfcheck
shared: --settings-dir DIR (empty means a throwaway folder), --compact, --version, --help
Each command prints one JSON object. When the engine is running the command goes through it,
so the window shows the change; otherwise it runs here on the same data folder.
exit codes: 0 success, 1 a command failed, 2 usage error
";

enum Stop {
    Usage(String),
    Failed(String),
}

type Done = Result<Value, Stop>;

#[derive(Default)]
struct Options {
    words: Vec<String>,
    folder: Option<String>,
    connect: Option<String>,
    compact: bool,
    headless: bool,
    check: bool,
}

fn usage<T>(text: impl Into<String>) -> Result<T, Stop> {
    Err(Stop::Usage(text.into()))
}

fn split(args: &[String]) -> Result<Options, Stop> {
    let mut out = Options::default();
    let mut rest = args.iter();
    while let Some(word) = rest.next() {
        let (name, inline) = word.split_once('=').map_or((word.as_str(), None), |(n, v)| (n, Some(v.to_string())));
        match name {
            "--" => {
                out.words.extend(rest.cloned());
                break;
            }
            "--settings-dir" | "--connect" => {
                let Some(value) = inline.or_else(|| rest.next().cloned()) else { return usage(format!("The option {name} needs a value.")) };
                if name == "--connect" { out.connect = Some(value) } else { out.folder = Some(value) }
            }
            "--compact" => out.compact = true,
            "--headless" => out.headless = true,
            "--check" => out.check = true,
            _ if word.starts_with("--") => return usage(format!("Unknown option {name}.")),
            _ => out.words.push(word.clone()),
        }
    }
    Ok(out)
}

fn params(words: &[String]) -> Result<Value, Stop> {
    if let [one] = words {
        if one.trim_start().starts_with('{') {
            return serde_json::from_str(one).map_err(|e| Stop::Usage(format!("PARAMS is not JSON: {e}.")));
        }
    }
    let mut out = Map::new();
    for word in words {
        let Some((key, raw)) = word.split_once('=').filter(|(key, _)| !key.is_empty()) else { return usage("Write each parameter as key=value, or give one JSON object.") };
        out.insert(key.to_string(), serde_json::from_str(raw).unwrap_or_else(|_| json!(raw)));
    }
    Ok(Value::Object(out))
}

fn steps(words: &[String]) -> Result<u64, Stop> {
    match words {
        [] => Ok(1),
        [one] => one.parse().ok().filter(|n| (1..=200).contains(n)).ok_or_else(|| Stop::Usage("The step count is a whole number between 1 and 200.".into())),
        _ => usage("Give at most one step count."),
    }
}

fn through(config: Config, tool: &str, args: Value, here: impl FnOnce(&App) -> Result<Value, String>) -> Done {
    match stdio::running(&config, "").map_err(Stop::Failed)? {
        Some(address) => stdio::call(&config, &address, tool, args).map_err(Stop::Failed),
        None => here(&App::open(config)).map_err(Stop::Failed),
    }
}

fn command(name: &str, options: &Options, config: Config) -> Done {
    let words = options.words.as_slice();
    match name {
        "commands" => match words {
            [] => Ok(json!({ "commands": registry::catalogue("") })),
            [word] => Ok(json!({ "commands": registry::catalogue(word) })),
            _ => usage("commands takes at most one filter."),
        },
        "doc" if words.is_empty() => through(config, "formstarter_get_doc", json!({}), |app| Ok(app.doc.snapshot())),
        "doc" => usage("doc takes no arguments."),
        "undo" | "redo" => {
            let count = steps(words)?;
            through(config, &format!("formstarter_{name}"), json!({ "steps": count }), |app| app.step(name == "undo", count))
        }
        _ => {
            let Some((wanted, given)) = words.split_first() else { return usage("run needs a command name.") };
            let given = params(given)?;
            let Some(found) = registry::resolve(wanted) else { return Err(Stop::Failed(format!("There is no command {wanted}. The catalogue lists every command."))) };
            if found.window_only {
                return Err(Stop::Failed(found.window_only_refusal()));
            }
            through(config, "formstarter_execute", json!({ "command": found.name, "params": given.clone() }), |app| app.run(found, &found.clean(&given)?))
        }
    }
}

fn serve_mcp(options: &Options, config: Config) -> Result<i32, Stop> {
    if !options.words.is_empty() {
        return usage("mcp takes no positional arguments.");
    }
    if options.check {
        return Ok(stdio::check(config));
    }
    match &options.connect {
        Some(_) if options.headless => usage("--connect and --headless cannot be used together."),
        Some(connect) if connect.is_empty() => usage("--connect needs HOST:PORT or auto; it never falls back to headless."),
        Some(connect) => {
            stdio::address(connect, &config.data).map_err(Stop::Usage)?;
            Ok(stdio::serve(&config, Mode::Connect(connect)))
        }
        None if options.headless => Ok(stdio::serve(&config, Mode::Alone)),
        None => {
            stdio::running(&config, "").map_err(Stop::Failed)?;
            Ok(stdio::serve(&config, Mode::Follow))
        }
    }
}

fn print(value: &Value, compact: bool) {
    let text = if compact { format!("{value}\n") } else { files::pretty(value) };
    let _ = std::io::stdout().write_all(text.as_bytes());
}

fn say(text: &str) {
    let _ = writeln!(std::io::stderr(), "{text}");
}

pub fn mcp_words(args: &[String]) -> Option<&[String]> {
    match args {
        [run, mcp, rest @ ..] if run == "run" && mcp == "mcp" => Some(rest),
        [mcp, rest @ ..] if mcp == "mcp" || mcp == "--mcp" => Some(rest),
        _ => None,
    }
}

fn folder(options: &Options) -> Option<std::path::PathBuf> {
    let given = options.folder.as_ref()?;
    let dir = if given.is_empty() { std::env::temp_dir().join(format!("{APP_ID}-cli-{}", files::hex_id(12))) } else { crate::config::expand(given) };
    std::env::set_var("FORMSTARTER_DATA_DIR", &dir);
    (given.is_empty()).then_some(dir)
}

pub fn selfcheck() -> i32 {
    let config = Config::read();
    let packed = config.source_tree.is_none();
    let packs = config.packs.join("formstarter-driving").join("SKILL.md").is_file();
    let commands = registry::all().len();
    let good = commands > 0 && packs;
    let packs = if packs { "ok" } else { "missing: the skill packs are not beside the engine" };
    print(&json!({ "app": APP_ID, "version": VERSION, "commands": commands, "tools": tools::list().len(), "packs": packs, "packaged": packed, "dist": config.pages.is_some() }), true);
    i32::from(!good)
}

pub fn main(args: &[String]) -> i32 {
    let args = if args.first().is_some_and(|a| a == "cli") { &args[1..] } else { args };
    let Some(name) = args.first().map(String::as_str) else {
        print!("{HELP}");
        return 0;
    };
    if matches!(name, "--help" | "-h" | "help") {
        print!("{HELP}");
        return 0;
    }
    if name == "--version" {
        print(&json!({ "app": APP_ID, "version": VERSION }), true);
        return 0;
    }
    let serving = mcp_words(args);
    if serving.is_none() && !matches!(name, "commands" | "run" | "doc" | "undo" | "redo") {
        say(&format!("Unknown command {name}. Run {PROGRAM} --help."));
        return 2;
    }
    let options = match split(serving.unwrap_or(&args[1..])) {
        Ok(options) => options,
        Err(Stop::Usage(text) | Stop::Failed(text)) => {
            say(&format!("{PROGRAM} {name}: {text}"));
            return 2;
        }
    };
    let throwaway = folder(&options);
    let config = Config::read();
    let done = if serving.is_some() {
        serve_mcp(&options, config)
    } else {
        command(name, &options, config).map(|value| {
            print(&value, options.compact);
            0
        })
    };
    if let Some(dir) = throwaway {
        let _ = std::fs::remove_dir_all(dir);
    }
    match done {
        Ok(code) => code,
        Err(Stop::Usage(text)) => {
            say(&format!("{PROGRAM} {name}: {text}"));
            2
        }
        Err(Stop::Failed(text)) => {
            if serving.is_some() { say(&text) } else { print(&json!({ "ok": false, "error": text }), true) }
            1
        }
    }
}
