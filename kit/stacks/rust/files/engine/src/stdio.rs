use std::io::{BufRead, BufReader, Read, Write};
use std::net::{SocketAddr, TcpStream, ToSocketAddrs};
use std::path::Path;
use std::time::Duration;

use serde_json::{json, Value};

use crate::config::{self, Config};
use crate::mcp::{self, Server, Who};
use crate::server::App;
use crate::{consent, guard, lock, tools, APP_ID, APP_NAME, ENGINE_PORT, VERSION};

const CALL_WAIT: Duration = Duration::from_secs(300);
const LOOK_WAIT: Duration = Duration::from_millis(1500);
const REPLY_MAX: u64 = 32 * 1024 * 1024;

pub enum Lost {
    Refused,
    Dropped(String),
    Said(u16, String),
}

pub struct Address {
    place: SocketAddr,
    host: String,
}

fn post(address: &Address, method: &str, path: &str, headers: &[(&str, &str)], body: &str, wait: Duration) -> Result<(u16, String), Lost> {
    let mut stream = TcpStream::connect_timeout(&address.place, LOOK_WAIT).map_err(|_| Lost::Refused)?;
    let lost = |e: std::io::Error| Lost::Dropped(e.to_string());
    stream.set_read_timeout(Some(wait)).map_err(lost)?;
    let mut head = format!("{method} {path} HTTP/1.1\r\nHost: {}\r\nConnection: close\r\nContent-Length: {}\r\n", address.host, body.len());
    for (name, value) in headers.iter().filter(|(_, value)| !value.is_empty()) {
        head.push_str(&format!("{name}: {}\r\n", value.chars().filter(|c| c.is_ascii() && !c.is_ascii_control()).collect::<String>()));
    }
    stream.write_all(format!("{head}\r\n{body}").as_bytes()).map_err(lost)?;
    let mut reader = BufReader::new(stream);
    let mut first = String::new();
    reader.read_line(&mut first).map_err(lost)?;
    let status: u16 = first.split(' ').nth(1).and_then(|s| s.parse().ok()).ok_or_else(|| Lost::Dropped("no answer".into()))?;
    let mut length = None;
    loop {
        let mut line = String::new();
        if reader.read_line(&mut line).map_err(lost)? == 0 || line.trim().is_empty() {
            break;
        }
        if let Some((name, value)) = line.split_once(':') {
            if name.eq_ignore_ascii_case("content-length") {
                length = value.trim().parse::<u64>().ok();
            }
        }
    }
    let mut raw = Vec::new();
    reader.take(length.unwrap_or(REPLY_MAX).min(REPLY_MAX)).read_to_end(&mut raw).map_err(lost)?;
    if length.is_some_and(|n| raw.len() as u64 != n) {
        return Err(Lost::Dropped("the answer was cut short".into()));
    }
    Ok((status, String::from_utf8_lossy(&raw).into_owned()))
}

pub fn address(connect: &str, data: &Path) -> Result<Address, String> {
    let given = if !connect.is_empty() && connect != "auto" { connect.to_string() } else { config::var("FORMSTARTER_URL") };
    let host = if given.is_empty() {
        let port = lock::running_port(data).or_else(|| config::var("FORMSTARTER_PORT").parse().ok()).filter(|p| *p != 0).unwrap_or(ENGINE_PORT);
        format!("127.0.0.1:{port}")
    } else {
        given.trim_start_matches("http://").split('/').next().unwrap_or_default().to_string()
    };
    let name = host.rsplit_once(':').map_or(host.as_str(), |(name, _)| name).trim_matches(['[', ']']);
    if !guard::loopback(&name.to_ascii_lowercase()) {
        return Err("The engine address must be 127.0.0.1 or localhost; the agent key is never sent elsewhere.".into());
    }
    let place = host.to_socket_addrs().ok().and_then(|places| places.into_iter().find(|p| p.ip().is_loopback())).ok_or_else(|| format!("{host} is not an address of this computer, such as 127.0.0.1:{ENGINE_PORT}."))?;
    Ok(Address { place, host })
}

pub fn running(config: &Config, connect: &str) -> Result<Option<Address>, String> {
    let address = match address(connect, &config.data) {
        Ok(address) => address,
        Err(e) if connect.is_empty() => {
            say(&e);
            return Ok(None);
        }
        Err(e) => return Err(e),
    };
    let Ok((200, body)) = post(&address, "GET", "/api/health", &[], "", LOOK_WAIT) else { return Ok(None) };
    let found: Value = serde_json::from_str(&body).unwrap_or(Value::Null);
    if found["app"] != APP_ID {
        return Ok(None);
    }
    if found["data"].as_str().is_some_and(|mark| mark != config.mark()) {
        return Err(format!("The {APP_NAME} engine at http://{} serves another data folder, not {}: stop that engine, or start one for this folder on a port of its own with FORMSTARTER_PORT, then try again.", address.host, config.data.display()));
    }
    Ok(Some(address))
}

fn agent_key(data: &Path) -> Result<String, String> {
    let given = config::var("FORMSTARTER_TOKEN");
    if !given.is_empty() {
        return Ok(given);
    }
    std::fs::read_to_string(data.join(guard::AGENT_FILE)).map(|key| key.trim().to_string()).map_err(|_| format!("Cannot read the agent key file in {}.", data.display()))
}

pub fn forward(address: &Address, key: &str, text: &str, version: &str, agent: &str) -> Result<String, Lost> {
    let headers = [("Content-Type", "application/json"), ("Accept", "application/json"), (guard::HEADER, key), ("X-FormStarter-Agent", agent), ("MCP-Protocol-Version", version)];
    match post(address, "POST", "/mcp", &headers, text, CALL_WAIT)? {
        (200 | 202, body) => Ok(body),
        (status, body) => Err(Lost::Said(status, body.chars().take(300).collect())),
    }
}

pub fn call(config: &Config, address: &Address, tool: &str, args: Value) -> Result<Value, String> {
    let key = agent_key(&config.data)?;
    let text = json!({ "jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": { "name": tool, "arguments": args } }).to_string();
    let body = forward(address, &key, &text, mcp::LEGACY[0], &format!("the {APP_ID} command line")).map_err(|lost| match lost {
        Lost::Refused => "The engine stopped answering.".to_string(),
        Lost::Dropped(why) => format!("The engine stopped answering: {why}."),
        Lost::Said(status, body) => format!("The engine refused the call: HTTP {status}: {body}"),
    })?;
    let reply: Value = serde_json::from_str(&body).map_err(|_| "The engine's /mcp answered something that is not JSON.".to_string())?;
    if let Some(error) = reply.get("error") {
        return Err(error["message"].as_str().unwrap_or("The engine refused the call.").to_string());
    }
    let result = &reply["result"];
    if result["isError"] == true {
        return Err(result["structuredContent"]["error"].as_str().unwrap_or("The engine refused the call.").to_string());
    }
    Ok(result["structuredContent"].clone())
}

fn say(text: &str) {
    let _ = writeln!(std::io::stderr(), "{text}");
}

fn put(line: &str) -> bool {
    let mut out = std::io::stdout().lock();
    writeln!(out, "{line}").and_then(|()| out.flush()).is_ok()
}

fn lines() -> impl Iterator<Item = String> {
    std::io::stdin().lock().split(b'\n').map_while(Result::ok).map(|raw| String::from_utf8_lossy(&raw).trim().to_string()).filter(|line| !line.is_empty())
}

pub enum Mode<'a> {
    Alone,
    Follow,
    Connect(&'a str),
}

fn alone(config: &Config, line: &str, client: &str, legacy: bool) -> Option<String> {
    let app = App::open(config.clone());
    let mut server = Server::new(&app, Who::Headless, client);
    server.legacy = legacy;
    server.handle_text(line, "")
}

fn agreed(wanted: &str) -> String {
    mcp::LEGACY.iter().find(|v| **v == wanted).unwrap_or(&mcp::LEGACY[0]).to_string()
}

pub fn serve(config: &Config, mode: Mode) -> i32 {
    let connect = if let Mode::Connect(given) = mode { given } else { "" };
    let (mut version, mut agent) = (String::new(), String::new());
    for line in lines() {
        let Ok(message) = serde_json::from_str::<Value>(&line) else {
            put(&mcp::error(Value::Null, -32700, "Parse error.").to_string());
            continue;
        };
        let id = message.get("id").filter(|id| !id.is_null()).cloned();
        let method = message["method"].as_str().unwrap_or_default();
        if method == "initialize" {
            version = agreed(message["params"]["protocolVersion"].as_str().unwrap_or_default());
            agent = message["params"]["clientInfo"]["name"].as_str().unwrap_or_default().chars().filter(|c| consent::plain(*c)).take(consent::NAME_MAX).collect();
        }
        let here = match mode {
            Mode::Alone => true,
            Mode::Follow => !matches!(running(config, ""), Ok(Some(_))),
            Mode::Connect(_) => false,
        };
        if here {
            if alone(config, &line, &agent, !version.is_empty()).is_some_and(|reply| !put(&reply)) {
                break;
            }
            continue;
        }
        let reached = address(connect, &config.data).and_then(|address| Ok((agent_key(&config.data)?, address)));
        let reply = match reached {
            Err(why) => Err(format!("{why} Start {APP_NAME}, then retry.")),
            Ok((key, address)) => forward(&address, &key, &line, &version, &agent).map_err(|lost| match lost {
                Lost::Refused => format!("{APP_NAME} is not accepting connections at http://{}. Start the app, then retry; this call did not run.", address.host),
                Lost::Dropped(why) if method == "tools/call" => format!("The reply was lost, so this call may have run. Read the notes before sending it again. ({why})"),
                Lost::Dropped(why) => format!("The reply was lost. ({why})"),
                Lost::Said(status, body) => format!("HTTP {status}: {body}"),
            }),
        };
        let batch = message.is_array();
        let out = match (reply, id) {
            (Ok(body), id) if !body.is_empty() && (batch || id.is_some()) => body,
            (Err(why), Some(id)) => mcp::error(id, -32603, &why).to_string(),
            _ => continue,
        };
        if !put(&out) {
            break;
        }
    }
    0
}

pub fn check(config: Config) -> i32 {
    let app = App::open(config);
    let mut server = Server::new(&app, Who::Headless, "check");
    let mut ask = |id: u32, method: &str, params: Value| -> Value {
        let text = json!({ "jsonrpc": "2.0", "id": id, "method": method, "params": params }).to_string();
        server.handle_text(&text, "").and_then(|reply| serde_json::from_str(&reply).ok()).unwrap_or(Value::Null)
    };
    let hello = ask(1, "initialize", json!({ "protocolVersion": mcp::LEGACY[0], "capabilities": {}, "clientInfo": { "name": "check", "version": VERSION } }));
    let count = ask(2, "tools/list", json!({}))["result"]["tools"].as_array().map_or(0, Vec::len);
    if hello["result"]["serverInfo"]["name"] != APP_ID || count == 0 || count != tools::list().len() {
        say(&format!("{APP_NAME}: the MCP server did not answer itself"));
        return 1;
    }
    put(&json!({ "app": APP_ID, "version": VERSION, "tools": count, "transports": ["stdio"] }).to_string());
    0
}
