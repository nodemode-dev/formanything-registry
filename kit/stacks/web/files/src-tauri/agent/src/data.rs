use std::collections::BTreeMap;
use std::fs;
use std::io::{self, Write};
use std::path::{Path, PathBuf};

use serde_json::{json, Value};

use crate::APP_NAME;

pub const NOTES: &str = "notes.json";
pub const AGENTS: &str = "agents.json";
const NAMES: [&str; 5] = [NOTES, "history.json", "preferences.json", "keys.json", AGENTS];

fn var(name: &str) -> Option<String> {
    std::env::var(name).ok().map(|v| v.trim().to_string()).filter(|v| !v.is_empty())
}

fn home() -> PathBuf {
    var(if cfg!(windows) { "USERPROFILE" } else { "HOME" }).map(PathBuf::from).unwrap_or_default()
}

pub fn folder() -> PathBuf {
    if let Some(given) = var("FORMSTARTER_DATA_DIR") {
        return given.strip_prefix("~/").map_or_else(|| PathBuf::from(&given), |rest| home().join(rest));
    }
    let beside = std::env::current_exe().ok().and_then(|exe| exe.parent().map(Path::to_path_buf)).unwrap_or_default();
    if var("FORMSTARTER_PORTABLE").as_deref() == Some("1") || ["portable", "portable.txt"].iter().any(|name| beside.join(name).is_file()) {
        return beside.join("FormStarterData");
    }
    if cfg!(target_os = "macos") {
        return home().join("Library").join("Application Support").join(APP_NAME);
    }
    if cfg!(windows) {
        return var("APPDATA").map(PathBuf::from).unwrap_or_else(|| home().join("AppData").join("Roaming")).join(APP_NAME);
    }
    var("XDG_DATA_HOME").map(PathBuf::from).filter(|p| p.is_absolute()).unwrap_or_else(|| home().join(".local").join("share")).join(APP_NAME)
}

pub fn token() -> io::Result<String> {
    let mut raw = [0u8; 32];
    getrandom::getrandom(&mut raw).map_err(|e| io::Error::other(e.to_string()))?;
    Ok(raw.iter().map(|b| format!("{b:02x}")).collect())
}

pub fn write_private(path: &Path, text: &str) -> io::Result<()> {
    if let Some(folder) = path.parent() {
        fs::create_dir_all(folder)?;
    }
    let part = path.with_file_name(format!("{}.part-{}", path.file_name().unwrap_or_default().to_string_lossy(), std::process::id()));
    let _ = fs::remove_file(&part);
    let mut options = fs::OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(&part)?;
    file.write_all(text.as_bytes()).and_then(|()| file.sync_all())?;
    drop(file);
    fs::rename(&part, path).inspect_err(|_| {
        let _ = fs::remove_file(&part);
    })
}

fn known(name: &str) -> Result<&str, String> {
    if NAMES.contains(&name) { Ok(name) } else { Err(format!("{APP_NAME} keeps no file called {name}")) }
}

pub fn read(folder: &Path, name: &str) -> Result<Option<String>, String> {
    match fs::read_to_string(folder.join(known(name)?)) {
        Ok(text) => Ok(Some(text)),
        Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(None),
        Err(e) => Err(format!("{name} could not be read ({e})")),
    }
}

pub fn write(folder: &Path, files: &BTreeMap<String, String>) -> Result<(), String> {
    for name in files.keys() {
        known(name)?;
    }
    for (name, text) in files {
        write_private(&folder.join(name), text).map_err(|e| format!("{name} could not be written ({e})"))?;
    }
    Ok(())
}

fn value(folder: &Path, name: &str) -> Value {
    read(folder, name).ok().flatten().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or(Value::Null)
}

pub fn document(folder: &Path) -> Value {
    let kept = value(folder, NOTES);
    let notes: Vec<Value> = kept["notes"].as_array().into_iter().flatten().map(|n| json!({ "id": n["id"], "text": n["text"] })).collect();
    json!({ "notes": notes, "revision": kept["revision"].as_u64().unwrap_or(0) })
}

pub fn choice(folder: &Path) -> String {
    let kept = value(folder, AGENTS);
    kept["choice"].as_str().filter(|c| matches!(*c, "allowed" | "blocked")).unwrap_or("ask").to_string()
}
