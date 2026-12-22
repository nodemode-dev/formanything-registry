use std::collections::{BTreeMap, HashMap};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard, PoisonError};

use aes_gcm::aead::{Aead, KeyInit, Payload};
use aes_gcm::{Aes256Gcm, Nonce};
use base64::engine::general_purpose::STANDARD;
use base64::Engine as _;
use serde_json::{json, Map, Value};

use crate::{config, files, APP_ID};

const INDEX_FILE: &str = "keys.json";
const SEALED_FILE: &str = "secrets.sealed";
const SEALING_KEY: &str = "secrets.key";
const MARK: &str = "fss2:";
const NONCE: usize = 12;
const NAMES: &str = ".names";
const ADOPTED: &str = ".adopted";

type Sealed = BTreeMap<String, String>;

struct Session {
    held: HashMap<String, String>,
    chain_failed: bool,
    looked: bool,
}

pub struct Secrets {
    data: PathBuf,
    session: Mutex<Session>,
}

pub enum Kept {
    System,
    File,
}

enum Asked {
    Found(String),
    Nothing,
    NoAnswer,
}

fn last4(value: &str) -> String {
    let chars: Vec<char> = value.chars().collect();
    if chars.len() >= 8 { chars[chars.len() - 4..].iter().collect() } else { String::new() }
}

fn key_folder() -> PathBuf {
    let given = |name: &str| Some(config::var(name)).filter(|v| !v.is_empty()).map(PathBuf::from);
    if cfg!(windows) {
        return given("APPDATA").unwrap_or_else(|| config::home().join("AppData").join("Roaming")).join(format!("{APP_ID}-keys"));
    }
    if cfg!(target_os = "macos") {
        return config::home().join("Library").join("Application Support").join(format!("{APP_ID}-keys"));
    }
    given("XDG_CONFIG_HOME").filter(|p| p.is_absolute()).unwrap_or_else(|| config::home().join(".config")).join(APP_ID)
}

fn chain_here() -> bool {
    if !cfg!(target_os = "linux") {
        return true;
    }
    !config::var("DBUS_SESSION_BUS_ADDRESS").is_empty() || Path::new(&config::var("XDG_RUNTIME_DIR")).join("bus").exists()
}

impl Secrets {
    pub fn open(data: &Path) -> Secrets {
        Secrets { data: data.to_path_buf(), session: Mutex::new(Session { held: HashMap::new(), chain_failed: false, looked: false }) }
    }

    fn held(&self) -> MutexGuard<'_, Session> {
        self.session.lock().unwrap_or_else(PoisonError::into_inner)
    }

    fn index(&self) -> Map<String, Value> {
        match files::read_json(&self.data.join(INDEX_FILE)) {
            Some(Value::Object(map)) => map,
            _ => Map::new(),
        }
    }

    fn write_index(&self, map: Map<String, Value>) -> Result<(), String> {
        files::write_private(&self.data.join(INDEX_FILE), &files::pretty(&Value::Object(map))).map_err(|e| format!("the list of keys could not be written ({e})"))
    }

    fn cipher(&self, make: bool) -> Result<Option<Aes256Gcm>, String> {
        let path = key_folder().join(SEALING_KEY);
        if !path.exists() {
            if !make {
                return Ok(None);
            }
            if self.data.join(SEALED_FILE).exists() {
                return Err(format!("the sealing key {} is missing, so the sealed keys cannot be opened", path.display()));
            }
            let mut raw = [0u8; 32];
            getrandom::getrandom(&mut raw).map_err(|e| e.to_string())?;
            files::new_private(&path, &STANDARD.encode(raw)).map_err(|e| format!("the sealing key could not be written ({e})"))?;
        }
        let text = fs::read_to_string(&path).map_err(|e| format!("the sealing key {} could not be read ({e})", path.display()))?;
        let raw = STANDARD.decode(text.trim()).map_err(|_| format!("the sealing key {} is damaged", path.display()))?;
        Aes256Gcm::new_from_slice(&raw).map(Some).map_err(|_| format!("the sealing key {} is damaged", path.display()))
    }

    fn sealed(&self) -> Result<Sealed, String> {
        let path = self.data.join(SEALED_FILE);
        if !path.exists() {
            return Ok(Sealed::new());
        }
        let broken = || format!("the sealed keys in {} could not be opened; nothing was changed", path.display());
        let text = fs::read_to_string(&path).map_err(|_| broken())?;
        let raw = STANDARD.decode(text.trim().strip_prefix(MARK).ok_or_else(broken)?).map_err(|_| broken())?;
        let cipher = self.cipher(false)?.ok_or_else(broken)?;
        if raw.len() < NONCE {
            return Err(broken());
        }
        let (nonce, body) = raw.split_at(NONCE);
        let plain = cipher.decrypt(Nonce::from_slice(nonce), Payload { msg: body, aad: APP_ID.as_bytes() }).map_err(|_| broken())?;
        let map: Map<String, Value> = serde_json::from_slice(&plain).map_err(|_| broken())?;
        Ok(map.into_iter().filter_map(|(k, v)| Some((k, v.as_str()?.to_string()))).collect())
    }

    fn seal(&self, values: &Sealed) -> Result<(), String> {
        let path = self.data.join(SEALED_FILE);
        if values.is_empty() {
            return if path.exists() { fs::remove_file(&path).map_err(|e| e.to_string()) } else { Ok(()) };
        }
        let cipher = self.cipher(true)?.ok_or("there is no sealing key")?;
        let mut nonce = [0u8; NONCE];
        getrandom::getrandom(&mut nonce).map_err(|e| e.to_string())?;
        let plain = json!(values).to_string();
        let body = cipher.encrypt(Nonce::from_slice(&nonce), Payload { msg: plain.as_bytes(), aad: APP_ID.as_bytes() }).map_err(|_| "the key could not be sealed".to_string())?;
        files::write_private(&path, &format!("{MARK}{}\n", STANDARD.encode([nonce.as_slice(), &body].concat()))).map_err(|e| format!("the sealed keys could not be written ({e})"))
    }

    fn unseal_one(&self, name: &str) -> Result<(), String> {
        let mut values = self.sealed()?;
        if values.remove(name).is_some() { self.seal(&values) } else { Ok(()) }
    }

    fn ask(&self, session: &mut Session, name: &str) -> Asked {
        if !chain_here() {
            return Asked::NoAnswer;
        }
        match keyring::Entry::new(APP_ID, name).and_then(|entry| entry.get_password()) {
            Ok(value) if !value.is_empty() => Asked::Found(value),
            Ok(_) | Err(keyring::Error::NoEntry) => Asked::Nothing,
            Err(_) => {
                session.chain_failed = true;
                Asked::NoAnswer
            }
        }
    }

    fn chain_put(&self, session: &mut Session, name: &str, value: &str) -> bool {
        if !chain_here() {
            return false;
        }
        let kept = keyring::Entry::new(APP_ID, name).and_then(|entry| entry.set_password(value).and_then(|()| entry.get_password())).is_ok_and(|back| back == value);
        session.chain_failed = !kept;
        kept
    }

    fn chain_names(&self, session: &mut Session) -> Result<Vec<String>, String> {
        match self.ask(session, NAMES) {
            Asked::Found(text) => Ok(serde_json::from_str(&text).unwrap_or_default()),
            Asked::Nothing => Ok(Vec::new()),
            Asked::NoAnswer if chain_here() => Err("the system's password store gave no answer".into()),
            Asked::NoAnswer => Ok(Vec::new()),
        }
    }

    fn list_name(&self, session: &mut Session, name: &str, kept: bool) {
        let Ok(mut names) = self.chain_names(session) else { return };
        if names.iter().any(|n| n == name) == kept {
            return;
        }
        names.retain(|n| n != name);
        if kept {
            names.push(name.to_string());
            names.sort();
        }
        let _ = keyring::Entry::new(APP_ID, NAMES).and_then(|entry| entry.set_password(&json!(names).to_string()));
    }

    fn adopt(&self, session: &mut Session) -> Result<(), String> {
        let mut map = self.index();
        if map.get(ADOPTED) == Some(&json!(true)) {
            return Ok(());
        }
        let in_chain = self.chain_names(session)?.into_iter().map(|name| (name, "system"));
        for (name, kept) in in_chain.chain(self.sealed()?.into_keys().map(|name| (name, "file"))) {
            map.entry(name).or_insert_with(|| json!({ "last4": "", "kept": kept }));
        }
        map.insert(ADOPTED.into(), json!(true));
        self.write_index(map)
    }

    fn note(&self, session: &mut Session, name: &str, value: &str, kept: &str) -> Result<(), String> {
        session.held.insert(name.to_string(), value.to_string());
        let entry = json!({ "last4": last4(value), "kept": kept });
        let mut map = self.index();
        if map.get(name) == Some(&entry) {
            return Ok(());
        }
        map.insert(name.to_string(), entry);
        self.write_index(map)
    }

    pub fn put(&self, name: &str, value: &str) -> Result<Kept, String> {
        let mut session = self.held();
        if self.chain_put(&mut session, name, value) {
            self.note(&mut session, name, value, "system")?;
            self.list_name(&mut session, name, true);
            self.unseal_one(name)?;
            return Ok(Kept::System);
        }
        let mut values = self.sealed()?;
        values.insert(name.to_string(), value.to_string());
        self.seal(&values)?;
        self.note(&mut session, name, value, "file")?;
        Ok(Kept::File)
    }

    pub fn get(&self, name: &str) -> Result<Option<String>, String> {
        let mut session = self.held();
        if let Some(value) = session.held.get(name) {
            return Ok(Some(value.clone()));
        }
        let asked = self.ask(&mut session, name);
        if let Asked::Found(value) = asked {
            self.note(&mut session, name, &value, "system")?;
            return Ok(Some(value));
        }
        if let Some(value) = self.sealed()?.remove(name) {
            let moved = matches!(asked, Asked::Nothing) && self.chain_put(&mut session, name, &value);
            self.note(&mut session, name, &value, if moved { "system" } else { "file" })?;
            if moved {
                self.list_name(&mut session, name, true);
                self.unseal_one(name)?;
            }
            return Ok(Some(value));
        }
        let mut map = self.index();
        match asked {
            Asked::NoAnswer if map.contains_key(name) => Err("the system's password store gave no answer; unlock it, then try again".into()),
            _ => {
                if map.shift_remove(name).is_some() {
                    self.write_index(map)?;
                }
                Ok(None)
            }
        }
    }

    pub fn remove(&self, name: &str) -> Result<(), String> {
        let mut session = self.held();
        let mut map = self.index();
        let in_chain = map.get(name).is_some_and(|entry| entry["kept"] == "system");
        if chain_here() {
            match keyring::Entry::new(APP_ID, name).and_then(|entry| entry.delete_credential()) {
                Ok(()) | Err(keyring::Error::NoEntry) => {}
                Err(_) if in_chain => return Err("the system's password store did not let the key go; unlock it, then try again".into()),
                Err(_) => session.chain_failed = true,
            }
        } else if in_chain {
            return Err("the system's password store that holds this key is not running".into());
        }
        self.unseal_one(name)?;
        if in_chain {
            self.list_name(&mut session, name, false);
        }
        session.held.remove(name);
        if map.shift_remove(name).is_some() {
            self.write_index(map)?;
        }
        Ok(())
    }

    pub fn summary(&self, name: &str) -> (bool, String) {
        let mut session = self.held();
        if !session.looked {
            session.looked = true;
            let _ = self.adopt(&mut session);
        }
        self.index().get(name).filter(|entry| entry.is_object()).map_or((false, String::new()), |entry| (true, entry["last4"].as_str().unwrap_or_default().to_string()))
    }

    pub fn store(&self) -> &'static str {
        if chain_here() && !self.held().chain_failed { "system" } else { "file" }
    }
}

pub fn shown_last4(value: &str) -> String {
    last4(value)
}
