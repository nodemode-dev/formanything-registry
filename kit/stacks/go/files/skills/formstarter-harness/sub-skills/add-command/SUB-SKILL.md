---
name: add-command
description: Adds or changes a command in FormStarter's one catalogue, so the window, the command line, the MCP server and the skill references all gain it at once. Use when adding a command, changing its parameters or title, or marking it read-only.
---

# Add a command

Load `sub-skills/laws-and-logs/SUB-SKILL.md` first. A command is the only way anything changes the document: the window, `./formstarter cli`, the MCP server and the agent dock all reach the engine through the same catalogue, so a command added here appears everywhere at once. Adding one is one change in one place, followed by `./formstarter agents sync`.

## Where commands live

- `engine/internal/command/command.go`: `Register`, `Command`, `Param`, `refuse`, and the catalogue every surface reads. Do not edit it to add a command.
- The other files of `engine/internal/command/`: one per area. Each registers its commands in an `init` function, so a new file needs no list edited anywhere. `notes.go` holds `note.add`, `note.remove` and `note.clear`.
- `Run` in `command.go` runs a command by name. A command that changes something runs inside `Document.Change`, which gives it a draft, takes the undo step, bumps the revision, saves and tells the window; if the command returns an error, or the save fails, the notes stay as they were. A read-only command gets a copy of the document and changes nothing.

## Steps

1. Pick an id in the form `area.verb` (`note.add`), a title in title case (`Add Note`) and one sentence that says what it does. Every command needs all three (clause 5.2 of the Form App Contract).
2. Register it in the area's file, or a new file in `engine/internal/command/`:

   ```go
   Register(Command{
   	Name:    "note.rename",
   	Title:   "Rename Note",
   	Summary: "Give the note with the given id new text.",
   	Params: []Param{
   		{Name: "id", Type: "string", Summary: "The id of the note.", MaxLength: 40},
   		{Name: "text", Type: "string", Summary: "The new text.", MaxLength: 2000},
   	},
   	Harmless: true,
   	Change: func(draft *doc.Draft, a Args) (any, error) {
   		...
   		return map[string]any{"note": note}, nil
   	},
   })
   ```

   `Change` takes a draft of the document and the checked parameters and returns a small result. It refuses bad input with `refuse("A plain sentence.")`, which every surface shows as it is. Parameter types are `string`, `integer`, `number` and `boolean` (numbers arrive as `float64`); give strings a maximum length, and mark a parameter that may be left out `Optional`. A command that only reads sets `ReadOnly: true` and `Read` in place of `Change`; the window's palette shows what it returns. `Harmless: true` says that undo gives back everything the command takes, so agents are not told it destroys something. `WindowOnly: true` marks a command only the person may start from the window (one that fetches from the network or asks for a file, say): the command line and every agent are refused it at once, before any question is asked, with a sentence that says to ask the person to run it there.
3. Change only `draft.Notes` (or the state your app adds to the draft) inside the function; never write files, start processes or keep state of your own there. Anything the window must show comes from the document, never from the command's return value alone.
4. Run `./formstarter agents sync`. It rewrites `agents/manifest.json` and the generated tool reference in the formstarter-driving pack, and mirrors the skills. The MCP server gains one tool for the command; read its name from `tools/list`, never guess it.
5. Verify: the selfcheck (its `commands` count goes up by one), `./formstarter cli commands <id>` to see the entry, `./formstarter cli run <id> key=value --settings-dir ''` once on a throwaway folder, `./formstarter agents sync --check`, then `scripts/mcp_smoke.py`. Log the decision in `engine/HASHOUT_LOG.md` in the same commit.

## Changing a command

An id is permanent once released: agents and saved scripts call it. Add a parameter as optional, never retype or remove one; give a replacement command a new id and keep the old one until the owner says otherwise. Run `agents sync` after any change to a title, a sentence or a parameter.
