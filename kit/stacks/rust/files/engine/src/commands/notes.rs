use serde_json::{json, Value};

use crate::document::{Note, Notes};
use crate::registry::{Args, Command, Param};

const TEXT_MAX: usize = 2000;

pub const COMMANDS: &[Command] = &[
    Command {
        name: "note.add",
        title: "Add Note",
        summary: "Add a note with the given text to the end of the list.",
        params: &[Param { name: "text", kind: "string", summary: "The note's text, one line or several.", required: true, max_length: TEXT_MAX }],
        read_only: false,
        window_only: false,
        destructive: Some(false),
        idempotent: Some(false),
        run: add,
    },
    Command {
        name: "note.remove",
        title: "Remove Note",
        summary: "Remove the note with the given id from the list.",
        params: &[Param { name: "id", kind: "string", summary: "The id of the note, as the document lists it.", required: true, max_length: 40 }],
        read_only: false,
        window_only: false,
        destructive: Some(false),
        idempotent: Some(false),
        run: remove,
    },
    Command {
        name: "note.clear",
        title: "Clear Notes",
        summary: "Remove every note from the list.",
        params: &[],
        read_only: false,
        window_only: false,
        destructive: Some(false),
        idempotent: Some(true),
        run: clear,
    },
];

fn text<'a>(args: &'a Args, name: &str) -> &'a str {
    args.get(name).and_then(Value::as_str).unwrap_or_default()
}

fn add(doc: &mut Notes, args: &Args) -> Result<Value, String> {
    let words = text(args, "text").trim();
    if words.is_empty() {
        return Err("A note needs some text.".into());
    }
    let note = Note { id: doc.new_id(), text: words.to_string() };
    let shown = json!({ "note": note.view() });
    doc.notes.push(note);
    Ok(shown)
}

fn remove(doc: &mut Notes, args: &Args) -> Result<Value, String> {
    let id = text(args, "id");
    let before = doc.notes.len();
    doc.notes.retain(|n| n.id != id);
    if doc.notes.len() == before {
        return Err(format!("There is no note {id}."));
    }
    Ok(json!({ "removed": id }))
}

fn clear(doc: &mut Notes, _args: &Args) -> Result<Value, String> {
    let count = doc.notes.len();
    doc.notes.clear();
    Ok(json!({ "removed": count }))
}
