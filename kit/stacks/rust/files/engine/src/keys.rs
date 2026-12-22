use std::path::Path;

use serde_json::{json, Value};

use crate::http::{Answer, Fail};
use crate::secrets::{self, Secrets};
use crate::{config, consent, APP_NAME};

pub const VALUE_MAX: usize = 8000;

pub struct Key {
    pub id: &'static str,
    pub title: &'static str,
    pub note: &'static str,
    pub url: &'static str,
    pub env: &'static [&'static str],
}

pub const KEYS: &[Key] = &[];

pub struct Keys(Secrets);

fn from_env(key: &Key) -> Option<String> {
    key.env.iter().map(|name| config::var(name)).find(|value| !value.is_empty())
}

fn known(id: &str) -> Result<&'static Key, Fail> {
    KEYS.iter().find(|key| key.id == id).ok_or_else(|| Fail(404, format!("{APP_NAME} keeps no key called {id}.")))
}

fn unchanged(reason: String) -> Fail {
    Fail(503, format!("Nothing was changed: {reason}."))
}

impl Keys {
    pub fn open(data: &Path) -> Keys {
        Keys(Secrets::open(data))
    }

    pub fn get(&self, id: &str) -> Result<Option<String>, Fail> {
        let key = known(id)?;
        match from_env(key) {
            Some(value) => Ok(Some(value)),
            None => self.0.get(key.id).map_err(|e| Fail(503, format!("The key could not be read: {e}."))),
        }
    }

    fn row(&self, key: &Key) -> Value {
        let given = from_env(key);
        let (kept, last4) = self.0.summary(key.id);
        let (set, last4, source) = match &given {
            Some(value) => (true, secrets::shown_last4(value), json!("environment")),
            None => (kept, last4, if kept { json!("store") } else { Value::Null }),
        };
        json!({ "id": key.id, "title": key.title, "note": key.note, "url": key.url, "set": set, "last4": last4, "source": source })
    }

    pub fn view(&self) -> Value {
        json!({ "store": self.0.store(), "keys": KEYS.iter().map(|key| self.row(key)).collect::<Vec<_>>() })
    }

    pub fn put(&self, id: &str, value: Option<&Value>) -> Answer {
        let key = known(id)?;
        let text = value.and_then(Value::as_str).unwrap_or_default().trim();
        if text.is_empty() || text.chars().count() > VALUE_MAX || !text.chars().all(consent::plain) {
            return Err(Fail(422, format!("A key is one line of text, {VALUE_MAX} characters at most.")));
        }
        self.0.put(key.id, text).map_err(unchanged)?;
        Ok(self.view())
    }

    pub fn remove(&self, id: &str) -> Answer {
        self.0.remove(known(id)?.id).map_err(unchanged)?;
        Ok(self.view())
    }
}
