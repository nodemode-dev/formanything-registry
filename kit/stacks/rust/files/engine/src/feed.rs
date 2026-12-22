use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;

use serde_json::{json, Value};

use crate::live::Hub;
use crate::terminal::{Session, Terminals};
use crate::{consent, log, APP_NAME};

const ARGS_SHOWN: usize = 160;
const SAID_SHOWN: usize = 300;
const DIM: &str = "\x1b[2m";
const BOLD: &str = "\x1b[1m";
const CYAN: &str = "\x1b[36m";
const GREEN: &str = "\x1b[32m";
const RED: &str = "\x1b[31m";
const YELLOW: &str = "\x1b[33m";
const RESET: &str = "\x1b[0m";

#[derive(Default)]
pub struct Feed {
    pending: AtomicUsize,
}

pub struct Calls(Vec<(Value, String, Value)>);

fn clean(text: &str) -> String {
    text.chars().map(|c| if consent::plain(c) { c } else { ' ' }).collect()
}

fn cut(text: &str, longest: usize) -> String {
    text.chars().take(longest).collect()
}

fn short(arguments: &Value) -> String {
    let text = match arguments {
        Value::Object(map) if !map.is_empty() => clean(&arguments.to_string()),
        _ => return String::new(),
    };
    if text.chars().count() <= ARGS_SHOWN { text } else { cut(&text, ARGS_SHOWN - 3) + "..." }
}

fn each(message: &Value) -> Vec<&Value> {
    message.as_array().map_or_else(|| vec![message], |list| list.iter().collect())
}

fn outcome(replies: &Value, id: &Value) -> (&'static str, String) {
    let Some(reply) = each(replies).into_iter().find(|r| r.get("id") == Some(id)) else { return ("error", "no answer".into()) };
    if let Some(error) = reply.get("error") {
        return ("error", error["message"].as_str().unwrap_or_default().into());
    }
    let result = &reply["result"];
    let data = &result["structuredContent"];
    let said = data["error"].as_str().unwrap_or_default().to_string();
    match (data["refused"] == true, result["isError"] == true) {
        (true, _) => ("refused", said),
        (_, true) => ("error", said),
        _ => ("ok", String::new()),
    }
}

impl Feed {
    fn session(&self, terminals: &Terminals, hub: &Hub) -> Arc<Session> {
        let (session, made) = terminals.feed("Outside agents");
        if made {
            session.feed(&format!("{DIM}What agents outside this window ask {APP_NAME} to do, as they ask it. Read only: nothing typed here is sent.{RESET}\n"));
            hub.publish(&json!({ "type": "terminals", "added": session.id }));
        }
        session
    }

    fn running(&self, session: &Session, count: usize) {
        session.set_status(&match count {
            0 => String::new(),
            1 => "1 call running".into(),
            n => format!("{n} calls running"),
        });
    }

    pub fn asked(&self, terminals: &Terminals, hub: &Hub, client: &str, message: &Value) -> Calls {
        let calls: Vec<(Value, String, Value)> = each(message)
            .into_iter()
            .filter(|m| m["method"] == "tools/call")
            .filter_map(|m| Some((m.get("id").cloned().unwrap_or(Value::Null), m["params"]["name"].as_str()?.to_string(), m["params"]["arguments"].clone())))
            .collect();
        if calls.is_empty() {
            return Calls(calls);
        }
        let session = self.session(terminals, hub);
        self.running(&session, self.pending.fetch_add(calls.len(), Ordering::SeqCst) + calls.len());
        let (_, _, _, h, m, s) = log::civil(log::now() as i64);
        let who = cut(&clean(client), consent::NAME_MAX);
        let who = if who.is_empty() { "an agent" } else { &who };
        for (_, name, arguments) in &calls {
            let line = format!("{DIM}{h:02}:{m:02}:{s:02} UTC{RESET} {BOLD}{CYAN}{who}{RESET} {} {DIM}{}{RESET}", clean(name), short(arguments));
            session.feed(&format!("{line}\n"));
        }
        Calls(calls)
    }

    pub fn answered(&self, terminals: &Terminals, hub: &Hub, calls: Calls, reply: Option<&str>) {
        if calls.0.is_empty() {
            return;
        }
        let replies = reply.and_then(|r| serde_json::from_str(r).ok()).unwrap_or(Value::Null);
        let session = self.session(terminals, hub);
        self.running(&session, self.pending.fetch_sub(calls.0.len(), Ordering::SeqCst).saturating_sub(calls.0.len()));
        for (id, name, _) in &calls.0 {
            let (state, said) = outcome(&replies, id);
            let said = cut(&clean(&said), SAID_SHOWN);
            session.feed(&match state {
                "ok" => format!("  {GREEN}done{RESET} {DIM}{}{RESET}\n", clean(name)),
                "refused" => format!("  {YELLOW}refused{RESET} {said}\n"),
                _ => format!("  {RED}failed{RESET} {said}\n"),
            });
        }
    }
}
