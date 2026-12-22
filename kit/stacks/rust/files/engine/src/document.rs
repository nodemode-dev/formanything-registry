use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard, PoisonError};

use serde_json::{json, Value};

use crate::files;
use crate::registry::{Args, Command};

const FILE: &str = "notes.json";
const HISTORY_FILE: &str = "history.json";
const FORMAT: &str = "formstarter-notes";
const HISTORY: usize = 200;

#[derive(Clone, PartialEq)]
pub struct Note {
    pub id: String,
    pub text: String,
}

impl Note {
    pub fn view(&self) -> Value {
        json!({ "id": self.id, "text": self.text })
    }

    fn read(value: &Value) -> Option<Note> {
        Some(Note { id: value.get("id")?.as_str()?.to_string(), text: value.get("text")?.as_str()?.to_string() })
    }
}

pub struct Notes {
    pub notes: Vec<Note>,
    next: u64,
}

impl Notes {
    pub fn new_id(&mut self) -> String {
        let id = format!("n{}", self.next);
        self.next += 1;
        id
    }
}

struct Step {
    label: String,
    before: Vec<Note>,
    after: Vec<Note>,
}

struct Inner {
    doc: Notes,
    revision: u64,
    undo: Vec<Step>,
    redo: Vec<Step>,
}

pub struct Document {
    folder: PathBuf,
    inner: Mutex<Inner>,
}

fn views(notes: &[Note]) -> Value {
    notes.iter().map(Note::view).collect()
}

fn read_notes(value: Option<&Value>) -> Vec<Note> {
    value.and_then(Value::as_array).map(|list| list.iter().filter_map(Note::read).collect()).unwrap_or_default()
}

fn read_steps(value: Option<&Value>) -> Vec<Step> {
    let step = |s: &Value| Some(Step { label: s.get(0)?.as_str()?.to_string(), before: read_notes(s.get(1)), after: read_notes(s.get(2)) });
    value.and_then(Value::as_array).map(|list| list.iter().filter_map(step).collect()).unwrap_or_default()
}

fn step_views(steps: &[Step]) -> Value {
    steps.iter().map(|s| json!([s.label, views(&s.before), views(&s.after)])).collect()
}

impl Inner {
    fn read(folder: &Path) -> Inner {
        let mut inner = Inner { doc: Notes { notes: Vec::new(), next: 1 }, revision: 0, undo: Vec::new(), redo: Vec::new() };
        let Some(data) = files::read_json(&folder.join(FILE)).filter(|d| d["format"] == FORMAT) else { return inner };
        inner.doc.notes = read_notes(data.get("notes"));
        inner.revision = data["revision"].as_u64().unwrap_or(0);
        inner.doc.next = data["next"].as_u64().unwrap_or(1).max(1);
        if let Some(steps) = files::read_json(&folder.join(HISTORY_FILE)).filter(|s| s["revision"].as_u64() == Some(inner.revision)) {
            inner.undo = read_steps(steps.get("undo"));
            inner.redo = read_steps(steps.get("redo"));
        }
        inner
    }

    fn save(&self, folder: &Path) -> Result<(), String> {
        let notes = json!({ "format": FORMAT, "version": 1, "revision": self.revision, "next": self.doc.next, "notes": views(&self.doc.notes) });
        let steps = json!({ "revision": self.revision, "undo": step_views(&self.undo), "redo": step_views(&self.redo) });
        files::write(&folder.join(FILE), &files::pretty(&notes))
            .and_then(|()| files::write(&folder.join(HISTORY_FILE), &files::pretty(&steps)))
            .map_err(|e| format!("The notes could not be saved in {}: {e}.", folder.display()))
    }
}

pub struct Changed {
    pub result: Value,
    pub revision: u64,
    pub changed: bool,
}

impl Document {
    pub fn open(folder: &Path) -> Document {
        Document { folder: folder.to_path_buf(), inner: Mutex::new(Inner::read(folder)) }
    }

    fn held(&self) -> MutexGuard<'_, Inner> {
        self.inner.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn snapshot(&self) -> Value {
        let inner = self.held();
        json!({ "notes": views(&inner.doc.notes), "revision": inner.revision })
    }

    pub fn revision(&self) -> u64 {
        self.held().revision
    }

    pub fn count(&self) -> usize {
        self.held().doc.notes.len()
    }

    pub fn history(&self) -> Value {
        let inner = self.held();
        let labels = |steps: &[Step]| steps.iter().rev().map(|s| s.label.clone()).collect::<Vec<_>>();
        json!({ "undo": labels(&inner.undo), "redo": labels(&inner.redo) })
    }

    pub fn run(&self, command: &Command, args: &Args) -> Result<Changed, String> {
        let mut inner = self.held();
        let before = inner.doc.notes.clone();
        let next = inner.doc.next;
        let result = match (command.run)(&mut inner.doc, args) {
            Ok(result) => result,
            Err(e) => {
                inner.doc.notes = before;
                inner.doc.next = next;
                return Err(e);
            }
        };
        if command.read_only || inner.doc.notes == before {
            inner.doc.notes = before;
            return Ok(Changed { result, revision: inner.revision, changed: false });
        }
        let after = inner.doc.notes.clone();
        inner.undo.push(Step { label: command.title.to_string(), before, after });
        let over = inner.undo.len().saturating_sub(HISTORY);
        inner.undo.drain(..over);
        inner.redo.clear();
        inner.revision += 1;
        inner.save(&self.folder)?;
        Ok(Changed { result, revision: inner.revision, changed: true })
    }

    pub fn step(&self, back: bool, steps: u64) -> Result<Changed, String> {
        let mut held = self.held();
        let inner = &mut *held;
        let mut labels: Vec<String> = Vec::new();
        for _ in 0..steps.max(1) {
            let (from, to) = if back { (&mut inner.undo, &mut inner.redo) } else { (&mut inner.redo, &mut inner.undo) };
            let Some(step) = from.pop() else { break };
            inner.doc.notes = if back { step.before.clone() } else { step.after.clone() };
            labels.push(step.label.clone());
            to.push(step);
        }
        let changed = !labels.is_empty();
        if changed {
            inner.revision += 1;
            inner.save(&self.folder)?;
        }
        let last = labels.last().cloned().unwrap_or_default();
        Ok(Changed { result: json!({ "revision": inner.revision, "labels": labels, "label": last }), revision: inner.revision, changed })
    }
}
