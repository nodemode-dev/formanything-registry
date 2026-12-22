use serde_json::{json, Map, Value};

use crate::commands;
use crate::document::Notes;
use crate::APP_NAME;

pub type Args = Map<String, Value>;

pub struct Param {
    pub name: &'static str,
    pub kind: &'static str,
    pub summary: &'static str,
    pub required: bool,
    pub max_length: usize,
}

pub struct Command {
    pub name: &'static str,
    pub title: &'static str,
    pub summary: &'static str,
    pub params: &'static [Param],
    pub read_only: bool,
    pub window_only: bool,
    pub destructive: Option<bool>,
    pub idempotent: Option<bool>,
    pub run: fn(&mut Notes, &Args) -> Result<Value, String>,
}

pub fn fits(value: &Value, kind: &str) -> bool {
    match kind {
        "string" => value.is_string(),
        "integer" => value.is_i64() || value.is_u64(),
        "number" => value.is_number(),
        "boolean" => value.is_boolean(),
        "object" => value.is_object(),
        "array" => value.is_array(),
        _ => true,
    }
}

impl Param {
    fn entry(&self) -> Value {
        let mut out = json!({ "name": self.name, "type": self.kind, "summary": self.summary, "required": self.required });
        if self.max_length > 0 {
            out["maxLength"] = json!(self.max_length);
        }
        out
    }

    fn schema(&self) -> Value {
        let mut out = json!({ "type": self.kind, "description": self.summary });
        if self.kind == "string" && self.max_length > 0 {
            out["maxLength"] = json!(self.max_length);
        }
        out
    }
}

impl Command {
    pub fn entry(&self) -> Value {
        let params: Vec<Value> = self.params.iter().map(Param::entry).collect();
        let mut out = json!({ "name": self.name, "title": self.title, "summary": self.summary, "params": params, "readOnly": self.read_only });
        if self.window_only {
            out["windowOnly"] = json!(true);
        }
        out
    }

    pub fn schema(&self) -> Value {
        let props: Map<String, Value> = self.params.iter().map(|p| (p.name.to_string(), p.schema())).collect();
        let required: Vec<&str> = self.params.iter().filter(|p| p.required).map(|p| p.name).collect();
        json!({ "type": "object", "properties": props, "required": required, "additionalProperties": false })
    }

    pub fn window_only_refusal(&self) -> String {
        format!("{} ({}) runs only from the {APP_NAME} window, so nothing was asked and nothing changed: ask the person to run it there, from the menu or the command palette.", self.title, self.name)
    }

    pub fn clean(&self, given: &Value) -> Result<Args, String> {
        let empty = Map::new();
        let given = match given {
            Value::Null => &empty,
            Value::Object(map) => map,
            _ => return Err(format!("The parameters of {} are an object.", self.name)),
        };
        let mut extra: Vec<&str> = given.keys().map(String::as_str).filter(|k| !self.params.iter().any(|p| p.name == *k)).collect();
        extra.sort_unstable();
        if !extra.is_empty() {
            return Err(format!("{} takes no parameter {}.", self.name, extra.join(", ")));
        }
        let mut out = Map::new();
        for p in self.params {
            let Some(value) = given.get(p.name) else {
                if p.required {
                    return Err(format!("{} needs {} ({}).", self.name, p.name, p.kind));
                }
                continue;
            };
            if !fits(value, p.kind) {
                return Err(format!("{} of {} is a {}.", p.name, self.name, p.kind));
            }
            if p.max_length > 0 && value.as_str().is_some_and(|s| s.chars().count() > p.max_length) {
                return Err(format!("{} of {} is at most {} characters.", p.name, self.name, p.max_length));
            }
            out.insert(p.name.to_string(), value.clone());
        }
        Ok(out)
    }
}

pub fn all() -> Vec<&'static Command> {
    let mut out: Vec<&'static Command> = commands::MODULES.iter().flat_map(|module| module.iter()).collect();
    out.sort_by_key(|c| c.name);
    out
}

pub fn resolve(name: &str) -> Option<&'static Command> {
    all().into_iter().find(|c| c.name == name.trim())
}

pub fn catalogue(word: &str) -> Vec<Value> {
    let word = word.to_lowercase();
    all().into_iter().filter(|c| [c.name, c.title, c.summary].iter().any(|t| t.to_lowercase().contains(&word))).map(Command::entry).collect()
}
