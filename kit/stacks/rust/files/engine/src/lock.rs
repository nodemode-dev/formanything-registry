use std::fs;
use std::path::Path;

use serde_json::{json, Value};

use crate::{files, log, process, APP_NAME};

pub const LOCK: &str = "engine.lock";
pub const PORT: &str = "engine.port";
pub const KEPT_PORT: &str = "window.port";
const SLACK: f64 = 3.0;
const OLD_SLACK: f64 = 180.0;

enum Holder {
    Free,
    Busy,
    Leftover,
}

fn pid_in(value: &Value) -> u32 {
    value.as_u64().and_then(|n| u32::try_from(n).ok()).unwrap_or(0)
}

fn same_process(pid: u32, born: f64) -> bool {
    process::alive(pid) && (born <= 0.0 || (process::born(pid) - born).abs() <= SLACK)
}

fn holder(found: &Value, shell: u32) -> Holder {
    let held = pid_in(&found["pid"]);
    if held == 0 || held == std::process::id() || !process::alive(held) {
        return Holder::Free;
    }
    let born = found["born"].as_f64().unwrap_or(0.0);
    let started = found["started"].as_f64().unwrap_or(0.0);
    if born > 0.0 {
        if !same_process(held, born) {
            return Holder::Free;
        }
    } else if started > 0.0 {
        let seen = process::born(held);
        if seen <= 0.0 || !(-SLACK..=OLD_SLACK).contains(&(started - seen)) {
            return Holder::Free;
        }
    } else {
        return Holder::Busy;
    }
    if found.get("shell").is_none() {
        return if shell > 0 { Holder::Leftover } else { Holder::Busy };
    }
    let owner = pid_in(&found["shell"]);
    if owner == 0 || same_process(owner, found["shellBorn"].as_f64().unwrap_or(0.0)) {
        return Holder::Busy;
    }
    Holder::Leftover
}

pub fn claim(data: &Path, shell: u32) -> Result<(), String> {
    let path = data.join(LOCK);
    let found = files::read_json(&path).unwrap_or(Value::Null);
    let held = pid_in(&found["pid"]);
    match holder(&found, shell) {
        Holder::Free => {}
        Holder::Busy => return Err(format!("{APP_NAME} is already running on {} (engine process {held}).", data.display())),
        Holder::Leftover => {
            if !process::end(held) {
                return Err(format!("{APP_NAME} could not stop an engine that was left running on {} (engine process {held}).", data.display()));
            }
            log::warn(&format!("ended engine process {held}, left running by a {APP_NAME} window that has closed"));
        }
    }
    let own = std::process::id();
    let shell_born = if shell > 0 { process::born(shell) } else { 0.0 };
    let record = json!({ "pid": own, "started": log::now() as u64, "born": process::born(own), "shell": shell, "shellBorn": shell_born });
    files::write(&path, &record.to_string()).map_err(|e| format!("{APP_NAME} cannot write {}: {e}.", path.display()))
}

pub fn release(data: &Path) {
    for name in [LOCK, PORT] {
        let path = data.join(name);
        if files::read_json(&path).is_some_and(|v| pid_in(&v["pid"]) == std::process::id()) {
            let _ = fs::remove_file(path);
        }
    }
}

pub fn running_port(data: &Path) -> Option<u16> {
    files::read_json(&data.join(PORT))?["port"].as_u64().and_then(|p| u16::try_from(p).ok())
}
