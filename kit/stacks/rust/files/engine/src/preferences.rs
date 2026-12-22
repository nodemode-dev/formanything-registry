use std::path::{Path, PathBuf};
use std::sync::{Mutex, PoisonError};

use serde_json::{json, Map, Value};

use crate::files;

const FILE: &str = "preferences.json";
const KEYS_MAX: usize = 200;
const TEXT_MAX: usize = 2000;

pub struct Preferences {
    path: PathBuf,
    values: Mutex<Map<String, Value>>,
}

fn key_ok(key: &str) -> bool {
    key.len() <= 64 && key.starts_with(|c: char| c.is_ascii_lowercase()) && key.chars().all(|c| c.is_ascii_alphanumeric() || c == '.')
}

fn value_ok(value: &Value) -> bool {
    match value {
        Value::Null | Value::Bool(_) | Value::Number(_) => true,
        Value::String(text) => text.chars().count() <= TEXT_MAX,
        _ => false,
    }
}

impl Preferences {
    pub fn open(folder: &Path) -> Preferences {
        let path = folder.join(FILE);
        let values = match files::read_json(&path) {
            Some(Value::Object(map)) => map.into_iter().filter(|(k, v)| key_ok(k) && value_ok(v) && !v.is_null()).collect(),
            _ => Map::new(),
        };
        Preferences { path, values: Mutex::new(values) }
    }

    pub fn view(&self) -> Value {
        json!({ "values": *self.values.lock().unwrap_or_else(PoisonError::into_inner) })
    }

    pub fn merge(&self, given: &Map<String, Value>) -> Result<Map<String, Value>, (u16, String)> {
        if let Some(key) = given.keys().find(|k| !key_ok(k)) {
            return Err((422, format!("{key:?} is not a preference name: letters, digits and dots, starting with a small letter, at most 64.")));
        }
        if let Some((key, _)) = given.iter().find(|(_, v)| !value_ok(v)) {
            return Err((422, format!("The preference {key} is a yes or no, a number or a text of at most {TEXT_MAX} characters.")));
        }
        let mut held = self.values.lock().unwrap_or_else(PoisonError::into_inner);
        let mut next = held.clone();
        let mut changed = Map::new();
        for (key, value) in given {
            if next.get(key).unwrap_or(&Value::Null) == value {
                continue;
            }
            if value.is_null() {
                next.shift_remove(key);
            } else {
                next.insert(key.clone(), value.clone());
            }
            changed.insert(key.clone(), value.clone());
        }
        if next.len() > KEYS_MAX {
            return Err((422, format!("At most {KEYS_MAX} preferences are kept.")));
        }
        if !changed.is_empty() {
            files::write(&self.path, &files::pretty(&Value::Object(next.clone()))).map_err(|e| (500, format!("The preferences could not be saved: {e}.")))?;
            *held = next;
        }
        Ok(changed)
    }
}
