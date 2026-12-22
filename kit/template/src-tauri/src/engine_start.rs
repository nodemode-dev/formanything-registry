use std::collections::VecDeque;
use std::io::{Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};

const LOG_NAME: &str = "formstarter-engine.log";
const KEY_MARK: &str = "window-key";
const TAIL_LINES: usize = 12;
const LINE_CHARS: usize = 300;
const LOG_READ_MAX: u64 = 65_536;

static LOG_MARK: OnceLock<u64> = OnceLock::new();
static SAID: Mutex<Tail> = Mutex::new(Tail(VecDeque::new()));

struct Tail(VecDeque<String>);

impl Tail {
    fn push(&mut self, line: &str) {
        if line.contains(KEY_MARK) {
            return;
        }
        let clean: String = line.chars().filter(|c| !c.is_control()).take(LINE_CHARS).collect();
        if clean.trim().is_empty() {
            return;
        }
        if self.0.len() == TAIL_LINES {
            self.0.pop_front();
        }
        self.0.push_back(clean);
    }

    fn text(&self) -> String {
        self.0.iter().map(String::as_str).collect::<Vec<_>>().join("\n")
    }
}

fn user_data_dir_arg(args: &[String]) -> Option<String> {
    args.iter()
        .enumerate()
        .find_map(|(i, a)| {
            a.strip_prefix("--user-data-dir=")
                .map(str::to_string)
                .or_else(|| (a == "--user-data-dir").then(|| args.get(i + 1).cloned()).flatten())
        })
        .filter(|dir| !dir.is_empty())
}

pub fn chosen_folder() -> Option<String> {
    user_data_dir_arg(&std::env::args().collect::<Vec<_>>())
}

pub fn data_folder() -> PathBuf {
    let var = |name: &str| std::env::var(name).ok().filter(|v| !v.is_empty());
    let home = || std::env::home_dir().unwrap_or_default();
    let beside = std::env::current_exe().ok().and_then(|exe| exe.parent().map(PathBuf::from)).unwrap_or_default();
    let portable = std::env::args().any(|a| a == "--portable")
        || var("FORMSTARTER_PORTABLE").as_deref() == Some("1")
        || ["portable", "portable.txt"].iter().any(|name| beside.join(name).is_file());
    let folder = if let Some(dir) = chosen_folder().or_else(|| var("FORMSTARTER_DATA_DIR")) {
        match dir.strip_prefix("~/") {
            Some(rest) => home().join(rest),
            None => PathBuf::from(dir),
        }
    } else if portable {
        beside.join("FormStarterData")
    } else if cfg!(target_os = "macos") {
        home().join("Library").join("Application Support").join("FormStarter")
    } else if cfg!(windows) {
        var("APPDATA").map(PathBuf::from).unwrap_or_else(|| home().join("AppData").join("Roaming")).join("FormStarter")
    } else {
        match var("XDG_DATA_HOME").map(PathBuf::from).filter(|p| p.is_absolute()) {
            Some(base) => base.join("FormStarter"),
            None => home().join(".local").join("share").join("FormStarter"),
        }
    };
    let absolute = if folder.is_absolute() { folder } else { std::env::current_dir().unwrap_or_default().join(folder) };
    std::fs::canonicalize(&absolute).unwrap_or(absolute)
}

fn log_path() -> PathBuf {
    data_folder().join("Logs").join(LOG_NAME)
}

pub fn mark_log() {
    let _ = LOG_MARK.set(std::fs::metadata(log_path()).map(|m| m.len()).unwrap_or(0));
}

pub fn heard(text: &str) {
    if let Ok(mut tail) = SAID.lock() {
        for line in text.lines() {
            tail.push(line);
        }
    }
}

fn logged_since(path: &Path, mark: u64) -> String {
    let mut tail = Tail(VecDeque::new());
    if let Ok(mut file) = std::fs::File::open(path) {
        let length = file.metadata().map(|m| m.len()).unwrap_or(0);
        let from = if length < mark { 0 } else { mark }.max(length.saturating_sub(LOG_READ_MAX));
        let mut bytes = Vec::new();
        if file.seek(SeekFrom::Start(from)).is_ok() && file.take(LOG_READ_MAX).read_to_end(&mut bytes).is_ok() {
            for line in String::from_utf8_lossy(&bytes).lines() {
                tail.push(line);
            }
        }
    }
    tail.text()
}

pub fn message(sentence: &str) -> String {
    let path = log_path();
    let said = SAID.lock().map(|tail| tail.text()).unwrap_or_default();
    let logged = logged_since(&path, LOG_MARK.get().copied().unwrap_or(0));
    let mut text = sentence.to_string();
    if !logged.is_empty() {
        text.push_str(&format!("\n\nThe last lines of the engine's log from this start:\n{logged}"));
    } else if !said.is_empty() {
        text.push_str(&format!("\n\nThe engine's last lines:\n{said}"));
    } else {
        text.push_str("\n\nThe engine wrote nothing, not even the first line of its log. Security software that holds a program as it starts can do this: allow the FormStarter folder there, or start FormStarter again once the check has finished.");
    }
    if path.is_file() {
        text.push_str(&format!("\n\nThe engine's log: {}", path.display()));
    }
    text
}
