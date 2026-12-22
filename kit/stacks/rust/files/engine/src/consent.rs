use std::path::{Path, PathBuf};
use std::sync::mpsc::{sync_channel, SyncSender};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::time::{Duration, Instant};

use hmac::{Hmac, Mac};
use serde_json::{json, Value};
use sha2::Sha256;

use crate::live::Hub;
use crate::registry::Args;
use crate::{files, APP_NAME};

const WAIT: Duration = Duration::from_secs(90);
const WAITING_MAX: usize = 4;
const STATE_FILE: &str = "agents.json";
const KEY_FILE: &str = "agents.key";
const CHOICES: [&str; 3] = ["ask", "allowed", "blocked"];
pub const NAME_MAX: usize = 80;
const LINE_MAX: usize = 400;
const LINES_MAX: usize = 16;
const NO_ALWAYS: [&str; 5] = ["execute", "run", "terminal", "shell", "exec"];
const BLANK: [u32; 5] = [0x115F, 0x1160, 0x2800, 0x3164, 0xFFA0];
const TOO_LONG: &str = "The arguments of this call are too long to show the person in full, so it was not asked and nothing was changed. Send fewer or shorter arguments.";

struct Question {
    id: String,
    client: String,
    tool: String,
    what: String,
    lines: Vec<String>,
    always: bool,
    asked: Instant,
    answer: SyncSender<bool>,
}

struct State {
    choice: String,
    tools: Vec<String>,
    broken: bool,
    waiting: Vec<Question>,
}

pub struct Consent {
    data: PathBuf,
    hub: Arc<Hub>,
    state: Mutex<State>,
}

pub fn plain(c: char) -> bool {
    let odd = matches!(c as u32, 0xA0 | 0xAD | 0x61C | 0x1680 | 0x180E | 0x2000..=0x200F | 0x2028..=0x202F | 0x205F..=0x206F | 0x3000 | 0xD800..=0xF8FF | 0xFE00..=0xFE0F | 0xFEFF | 0xFFF0..=0xFFFB | 0xFFFE | 0xFFFF | 0xE0000..=0xE0FFF | 0xF0000..);
    !c.is_control() && !odd && !BLANK.contains(&(c as u32))
}

pub fn arguments(args: &Args) -> Result<Vec<String>, String> {
    if args.len() > LINES_MAX {
        return Err(TOO_LONG.into());
    }
    args.iter()
        .map(|(key, value)| {
            let shown = value.as_str().map_or_else(|| value.to_string(), str::to_string);
            let clean: String = shown.chars().map(|c| if plain(c) { c.to_string() } else { format!("\\u{:04x}", c as u32) }).collect();
            let line = format!("{key}: {clean}");
            if line.chars().count() > LINE_MAX { Err(TOO_LONG.to_string()) } else { Ok(line) }
        })
        .collect()
}

fn offers_always(tool: &str) -> bool {
    !tool.to_lowercase().split(['_', '-']).any(|part| NO_ALWAYS.contains(&part))
}

fn texts(value: Option<&Value>) -> Option<Vec<String>> {
    let mut out: Vec<String> = value?.as_array()?.iter().map(|v| v.as_str().map(str::to_string)).collect::<Option<_>>()?;
    out.sort();
    out.dedup();
    Some(out)
}

fn ascii(value: &Value) -> String {
    value.to_string().chars().flat_map(|c| if c.is_ascii() { vec![c.to_string()] } else { c.encode_utf16(&mut [0; 2]).iter().map(|u| format!("\\u{u:04x}")).collect() }).collect()
}

impl Question {
    fn view(&self) -> Value {
        let left = WAIT.saturating_sub(self.asked.elapsed()).as_secs();
        json!({ "id": self.id, "tool": self.tool, "what": self.what, "lines": self.lines, "client": self.client, "wait": left, "always": self.always })
    }
}

impl Consent {
    pub fn open(data: &Path, hub: Arc<Hub>) -> Consent {
        let consent = Consent { data: data.to_path_buf(), hub, state: Mutex::new(State { choice: "ask".into(), tools: Vec::new(), broken: false, waiting: Vec::new() }) };
        consent.load();
        consent
    }

    fn held(&self) -> MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }

    fn seal(&self, choice: &str, clients: &[String], tools: &[String]) -> std::io::Result<String> {
        let path = self.data.join(KEY_FILE);
        let mut key = std::fs::read_to_string(&path).unwrap_or_default().trim().to_string();
        if key.len() < 32 {
            key = files::token(32);
            files::write_private(&path, &key)?;
        }
        let mut body = json!({ "choice": choice, "clients": clients });
        if !tools.is_empty() {
            body["tools"] = json!(tools);
        }
        let mut mac = Hmac::<Sha256>::new_from_slice(key.as_bytes()).map_err(std::io::Error::other)?;
        mac.update(ascii(&body).as_bytes());
        Ok(mac.finalize().into_bytes().iter().map(|b| format!("{b:02x}")).collect())
    }

    fn load(&self) {
        let path = self.data.join(STATE_FILE);
        if !path.exists() {
            return;
        }
        let mut state = self.held();
        state.broken = true;
        let Some(data) = files::read_json(&path) else { return };
        let Some(choice) = data["choice"].as_str().filter(|c| CHOICES.contains(c)) else { return };
        let tools = data.get("tools").map_or(Some(Vec::new()), |v| texts(Some(v)));
        let (Some(clients), Some(tools)) = (texts(data.get("clients")), tools) else { return };
        let good = self.seal(choice, &clients, &tools).is_ok_and(|seal| files::same(&seal, data["seal"].as_str().unwrap_or_default()));
        if !good {
            state.choice = if choice == "blocked" { "blocked".into() } else { "ask".into() };
            return;
        }
        state.broken = false;
        state.choice = choice.to_string();
        state.tools = tools.into_iter().filter(|t| offers_always(t)).collect();
    }

    fn save(&self, state: &mut State) -> Result<(), String> {
        let kept = |e: std::io::Error| format!("The choice for outside agents could not be saved: {e}.");
        let seal = self.seal(&state.choice, &[], &state.tools).map_err(kept)?;
        let body = json!({ "choice": state.choice, "clients": [], "tools": state.tools, "seal": seal });
        files::write_private(&self.data.join(STATE_FILE), &files::pretty(&body)).map_err(kept)?;
        state.broken = false;
        Ok(())
    }

    pub fn view(&self) -> Value {
        let state = self.held();
        json!({ "choice": state.choice, "blocked": state.choice == "blocked", "allowedAgents": [], "allowedTools": state.tools, "sealBroken": state.broken, "waiting": state.waiting.len() })
    }

    pub fn choice(&self) -> String {
        self.held().choice.clone()
    }

    pub fn standing(&self, tool: &str) -> Option<bool> {
        let state = self.held();
        match state.choice.as_str() {
            "blocked" => Some(false),
            "allowed" => Some(true),
            _ if offers_always(tool) && state.tools.iter().any(|t| t == tool) => Some(true),
            _ => None,
        }
    }

    fn finish(&self, question: &Question, allowed: bool, reason: &str) {
        let _ = question.answer.try_send(allowed);
        self.hub.publish(&json!({ "type": "consent_done", "id": question.id, "allowed": allowed, "reason": reason }));
    }

    pub fn ask(&self, client: &str, tool: &str, what: &str, lines: Vec<String>) -> Result<(), String> {
        match self.standing(tool) {
            Some(true) => return Ok(()),
            Some(false) => return Err(format!("The person has blocked outside agents in {APP_NAME}. Nothing was changed.")),
            None => {}
        }
        let (tx, rx) = sync_channel(1);
        let question = Question {
            id: files::hex_id(16),
            client: client.chars().take(NAME_MAX).collect(),
            tool: tool.to_string(),
            what: what.to_string(),
            lines,
            always: offers_always(tool),
            asked: Instant::now(),
            answer: tx,
        };
        let id = question.id.clone();
        let mut event = question.view();
        event["type"] = json!("consent");
        {
            let mut state = self.held();
            if state.waiting.len() >= WAITING_MAX {
                return Err(format!("{WAITING_MAX} changes are already waiting for the person in the {APP_NAME} window, so this one was not asked. Wait for an answer, then try again."));
            }
            state.waiting.push(question);
        }
        self.hub.publish(&event);
        if let Ok(allowed) = rx.recv_timeout(WAIT) {
            return if allowed { Ok(()) } else { Err(format!("The person declined this change in the {APP_NAME} window. Do not retry it the same way; say what you wanted to do instead.")) };
        }
        let late = {
            let mut state = self.held();
            state.waiting.iter().position(|q| q.id == id).map(|at| state.waiting.remove(at))
        };
        if let Some(question) = late {
            self.finish(&question, false, "timeout");
        }
        Err(format!("Nobody answered in the {APP_NAME} window within {} seconds, so nothing was changed. Ask the person to look at the window, then try again.", WAIT.as_secs()))
    }

    pub fn answer(&self, id: &str, allowed: bool, always: bool) -> bool {
        let question = {
            let mut state = self.held();
            let Some(at) = state.waiting.iter().position(|q| q.id == id) else { return false };
            let question = state.waiting.remove(at);
            if allowed && always && question.always && !state.tools.contains(&question.tool) {
                state.tools.push(question.tool.clone());
                state.tools.sort();
                let _ = self.save(&mut state);
            }
            question
        };
        self.finish(&question, allowed, "answered");
        true
    }

    pub fn questions(&self) -> Value {
        json!({ "questions": self.held().waiting.iter().map(Question::view).collect::<Vec<_>>() })
    }

    pub fn set_choice(&self, value: &str) -> Result<Value, (u16, String)> {
        if !CHOICES.contains(&value) {
            return Err((422, "The choice is ask, allowed or blocked.".into()));
        }
        let held = {
            let mut state = self.held();
            state.choice = value.to_string();
            if value == "ask" {
                state.tools.clear();
            }
            self.save(&mut state).map_err(|e| (500, e))?;
            if value == "ask" { Vec::new() } else { std::mem::take(&mut state.waiting) }
        };
        for question in &held {
            self.finish(question, value == "allowed", "choice");
        }
        Ok(self.view())
    }

    pub fn withdraw_all(&self) {
        let held = std::mem::take(&mut self.held().waiting);
        for question in &held {
            self.finish(question, false, "engine");
        }
    }
}
