---
name: add-command
description: Adds or changes a command in FormStarter's one catalogue, so the window, the command line, the MCP server and the skill references all gain it at once. Use when adding a command, changing its parameters or title, or marking it read-only.
---

# Add a command

Load `sub-skills/laws-and-logs/SUB-SKILL.md` first. A command is the only way anything changes the document: the window, `./formstarter cli`, the MCP server and the agent dock all reach the engine through the same catalogue, so a command added here appears everywhere at once. Adding one is one change in one place, followed by `./formstarter agents sync`.

## Where commands live

- `frontend/src/engine/catalogue.json`: every command's id, title, sentence, parameters and hints. The window and the MCP server both read this one file.
- `frontend/src/engine/commands/`: one file per area with the work of each command. `notes.ts` holds `note.add`, `note.remove` and `note.clear`. `registry.ts` joins the areas in `WORK`; a new area is one import and one entry there. A listed command without work is not offered by the window.
- `Document.change` in `frontend/src/engine/document.ts` gives the work a draft, takes the undo step, bumps the revision, saves and tells the window. If the work throws, or the save fails, the notes stay as they were.

## Steps

1. Pick an id in the form `area.verb` (`note.add`), a title in title case (`Add Note`) and one sentence that says what it does. Every command needs all three (clause 5.2 of the Form App Contract).
2. Add its entry to `catalogue.json`, in id order, and its work to the area's file:

   ```ts
   'note.rename': (doc, params) => {
     const note = doc.notes.find((n) => n.id === params.id);
     if (!note) throw new Refusal(422, `There is no note ${String(params.id)}.`);
     note.text = String(params.text);
     return { note };
   },
   ```

   The work takes a draft of the document and the checked parameters and returns a small object. It refuses bad input with `Refusal(422, 'A plain sentence.')`, which every surface shows as it is. Parameter types are `string`, `integer`, `number` and `boolean`; give strings a `maxLength`. `"readOnly": true` marks a command that only reads. `"windowOnly": true` marks one only the person may start from the window: every agent is refused it at once, before any question is asked.
3. Change only `doc.notes` (or the state your app adds to the document) inside the function; never write files, start processes or keep state of your own there. Anything the window must show comes from the document, never from the command's return value alone.
4. Run `./formstarter agents sync`. It rewrites `agents/manifest.json` and the generated tool reference in the formstarter-driving pack, and mirrors the skills. The MCP server gains one tool for the command; read its name from `tools/list`, never guess it.
5. Verify: `./formstarter cli commands <id>` shows the entry, the window's palette runs it, undo takes it back, `./formstarter agents sync --check` passes. Log the decision in `frontend/HASHOUT_LOG.md` in the same commit.

## Changing a command

An id is permanent once released: agents and saved scripts call it. Add a parameter as optional, never retype or remove one; give a replacement command a new id and keep the old one until the owner says otherwise. Run `agents sync` after any change to a title, a sentence or a parameter.
