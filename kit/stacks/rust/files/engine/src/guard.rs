use std::fs;
use std::path::Path;
use std::sync::{Mutex, PoisonError};

use crate::files::{same, token, write_private};
use crate::http::Request;
use crate::{config::Config, ws, APP_NAME};

pub const HEADER: &str = "x-formstarter-token";
pub const KEY_LINE: &str = "formstarter-window-key: ";
const CLAIM_HEADER: &str = "x-formstarter-claim";
const CLAIM_PATH: &str = "/api/window/key";
const HEALTH_PATH: &str = "/api/health";
const MCP_PATH: &str = "/mcp";
pub const AGENT_FILE: &str = "agent.token";
const LOOPBACK: [&str; 3] = ["127.0.0.1", "localhost", "::1"];

#[derive(Clone, Debug, PartialEq)]
pub enum Caller {
    Window,
    Agent,
    Tab(String),
}

pub struct Guard {
    window_key: String,
    agent_key: String,
    claim: String,
    key_on_stdout: bool,
    page_given: Mutex<bool>,
    tabs: Mutex<Vec<(String, String)>>,
    allowed: Vec<(String, String, u16)>,
}

pub fn loopback(host: &str) -> bool {
    LOOPBACK.contains(&host)
}

fn host_name(value: &str) -> String {
    let value = value.trim().to_ascii_lowercase();
    if let Some(rest) = value.strip_prefix('[') {
        return rest.split(']').next().unwrap_or_default().to_string();
    }
    if value.matches(':').count() == 1 { value.split(':').next().unwrap_or_default().to_string() } else { value }
}

fn origin_key(value: &str) -> Option<(String, String, u16)> {
    let (scheme, rest) = value.trim().split_once("://")?;
    let place = rest.split(['/', '?', '#']).next()?;
    if place.is_empty() || place.contains('@') {
        return None;
    }
    let after = if place.starts_with('[') { place.split_once(']')?.1 } else { &place[place.find(':').unwrap_or(place.len())..] };
    let scheme = scheme.to_ascii_lowercase();
    let port = match after.strip_prefix(':') {
        Some(port) => port.parse().ok()?,
        None if !after.is_empty() => return None,
        None => match scheme.as_str() {
            "http" => 80,
            "https" => 443,
            _ => 0,
        },
    };
    Some((scheme, host_name(place), port))
}

impl Guard {
    pub fn new(config: &Config) -> Guard {
        Guard {
            window_key: token(32),
            agent_key: token(32),
            claim: config.claim.clone(),
            key_on_stdout: config.key_on_stdout,
            page_given: Mutex::new(false),
            tabs: Mutex::new(Vec::new()),
            allowed: config.origins().iter().filter_map(|o| origin_key(o)).collect(),
        }
    }

    pub fn window_key(&self) -> &str {
        &self.window_key
    }

    pub fn write_agent_key(&self, data: &Path) -> std::io::Result<()> {
        write_private(&data.join(AGENT_FILE), &self.agent_key)?;
        let _ = fs::remove_file(data.join("session.token"));
        Ok(())
    }

    pub fn page_key(&self) -> Option<&str> {
        let mut given = self.page_given.lock().unwrap_or_else(PoisonError::into_inner);
        if self.key_on_stdout || *given {
            return None;
        }
        *given = true;
        Some(&self.window_key)
    }

    pub fn issue_tab(&self, label: &str) -> String {
        let made = token(24);
        self.tabs.lock().unwrap_or_else(PoisonError::into_inner).push((made.clone(), label.to_string()));
        made
    }

    pub fn revoke_tab(&self, gone: &str) {
        self.tabs.lock().unwrap_or_else(PoisonError::into_inner).retain(|(token, _)| token != gone);
    }

    fn tab_of(&self, given: &str) -> Option<String> {
        self.tabs.lock().unwrap_or_else(PoisonError::into_inner).iter().find(|(token, _)| same(given, token)).map(|(_, label)| label.clone())
    }

    fn origin_ok(&self, request: &Request) -> bool {
        let host = request.header("host");
        if !loopback(&host_name(host)) {
            return false;
        }
        let Some(origin) = request.headers.get("origin") else {
            return !request.header("sec-fetch-site").eq_ignore_ascii_case("cross-site");
        };
        let Some(key) = origin_key(origin) else { return false };
        self.allowed.contains(&key) || (key.0 == "http" && origin_key(&format!("http://{host}")).as_ref() == Some(&key))
    }

    pub fn check(&self, request: &Request) -> Result<Caller, (u16, String)> {
        if !self.origin_ok(request) {
            return Err((403, format!("{APP_NAME} answers this computer's own window and agents only")));
        }
        let path = request.path.as_str();
        let within = |base: &str| path == base || path.strip_prefix(base).is_some_and(|rest| rest.starts_with('/'));
        if path == HEALTH_PATH || !(within("/api") || within(MCP_PATH)) || request.method == "OPTIONS" {
            return Ok(Caller::Window);
        }
        let given = request.header(HEADER);
        let refused = || Err((401, format!("A valid X-{APP_NAME}-Token is required")));
        if path == CLAIM_PATH {
            let claimed = given.is_empty() && !self.claim.is_empty() && same(request.header(CLAIM_HEADER), &self.claim);
            return if claimed { Ok(Caller::Window) } else { refused() };
        }
        if same(given, &self.window_key) {
            return Ok(Caller::Window);
        }
        if ws::wanted(request) {
            return if request.param("token").is_some_and(|t| same(&t, &self.window_key)) { Ok(Caller::Window) } else { refused() };
        }
        if same(given, &self.agent_key) {
            return if within(MCP_PATH) { Ok(Caller::Agent) } else { Err((403, format!("This key is an agent's and is good only for /mcp; the window's routes answer the {APP_NAME} window alone"))) };
        }
        if let Some(label) = self.tab_of(given) {
            return if within(MCP_PATH) { Ok(Caller::Tab(label)) } else { Err((403, "This token is an agent tab's and is good only for its own routes".into())) };
        }
        refused()
    }
}
