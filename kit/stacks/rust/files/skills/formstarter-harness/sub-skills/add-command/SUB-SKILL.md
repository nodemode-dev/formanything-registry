---
name: add-command
description: Adds or changes a command in FormStarter's one catalogue, so the window, the command line, the MCP server and the skill references all gain it at once. Use when adding a command, changing its parameters or title, or marking it read-only.
---

# Add a command

Load `sub-skills/laws-and-logs/SUB-SKILL.md` first. A command is the only way anything changes the document: the window, `./formstarter cli`, the MCP server and the agent dock all reach the engine through the same catalogue, so a command added here appears everywhere at once. Adding one is one change in one place, followed by `./formstarter agents sync`.

## Where commands live

- `engine/src/registry.rs`: `Command`, `Param`, the checks of the parameters, and the catalogue every surface reads. Do not edit it to add a command.
- `engine/src/commands/`: one file per area, each with a `COMMANDS` list. `mod.rs` names the areas in `MODULES`; a new area is one `mod` line and one entry there. `notes.rs` holds `note.add`, `note.remove` and `note.clear`.
- `Document::run` in `engine/src/document.rs` runs a command. It takes the undo step, bumps the revision and saves; if the command returns an error, the notes stay as they were. A read-only command changes nothing, whatever its function does.

## Steps

1. Pick an id in the form `area.verb` (`note.add`), a title in title case (`Add Note`) and one sentence that says what it does. Every command needs all three (clause 5.2 of the Form App Contract).
2. Write the function in the area's module, or a new file in `engine/src/commands/`, and list it:

   ```rust
   Command {
       name: "note.rename",
       title: "Rename Note",
       summary: "Give the note with the given id new text.",
       params: &[
           Param { name: "id", kind: "string", summary: "The id of the note.", required: true, max_length: 40 },
           Param { name: "text", kind: "string", summary: "The new text.", required: true, max_length: TEXT_MAX },
       ],
       read_only: false,
       window_only: false,
       destructive: Some(false),
       idempotent: Some(true),
       run: rename,
   }

   fn rename(doc: &mut Notes, args: &Args) -> Result<Value, String> {
       ...
       Ok(json!({ "note": note.view() }))
   }
   ```

   The function takes the document and the checked parameters and returns a small JSON value. It refuses bad input with `Err("A plain sentence.".into())`, which every surface shows as it is. Parameter kinds are `string`, `integer`, `number` and `boolean`; give strings a `max_length` (0 means none). `read_only: true` marks a command that only reads; the window's palette shows what it returns. `window_only: true` marks a command only the person may start from the window (one that fetches from the network or asks for a file, say): the command line and every agent are refused it at once, before any question is asked, with a sentence that says to ask the person to run it there.
3. Change only `doc.notes` (or the state your app adds to `Notes`) inside the function; never write files, start processes or keep state of your own there. Anything the window must show comes from the document, never from the command's return value alone.
4. Run `./formstarter agents sync`. It rewrites `agents/manifest.json` and the generated tool reference in the formstarter-driving pack, and mirrors the skills. The MCP server gains one tool for the command; read its name from `tools/list`, never guess it.
5. Verify: the selfcheck (its `commands` count goes up by one), `./formstarter cli commands <id>` to see the entry, `./formstarter cli run <id> key=value --settings-dir ''` once on a throwaway folder, `./formstarter agents sync --check`, then `scripts/mcp_smoke.py`. Log the decision in `engine/HASHOUT_LOG.md` in the same commit.

## Changing a command

An id is permanent once released: agents and saved scripts call it. Add a parameter as optional, never retype or remove one; give a replacement command a new id and keep the old one until the owner says otherwise. Run `agents sync` after any change to a title, a sentence or a parameter.
