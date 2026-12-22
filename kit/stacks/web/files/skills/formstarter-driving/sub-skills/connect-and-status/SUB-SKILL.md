---
name: connect-and-status
description: Connects an agent program to FormStarter's MCP server, makes the first calls and explains when a change waits for the person. Use when registering the formstarter server, when a call is refused or waits, and to read status, the command list and the document.
---

# Connect and status

## Registering the server

The server is the launcher's `run mcp` command: `<checkout>/formstarter run mcp` on stdio (`formstarter.bat run mcp` on Windows), and in an installed app the app's own program with the same words, `formstarter run mcp`. `mcp` and `--mcp` alone mean the same. `run mcp --check` prints one JSON line with the app, its version and how many tools it offers, then ends. The checkout already carries the registration for agent programs started inside it: `.mcp.json`, `.codex/config.toml` and `.cursor/mcp.json` name the server `formstarter`. To register it for an agent program everywhere, the person runs `./formstarter agents install` (with `--dry-run` first to see what would change); it writes the same entry into each program's own settings.

The server reads the notes from the app's data folder, open or not. A change is handed to the open window, which makes it. Notes kept by a browser page are out of its reach. `--settings-dir DIR` names another data folder for a trial.

## The first calls

1. `formstarter_status`: `app`, `version`, `revision`, `notes` (the count), `commands`, `data_folder`, `engine` (`running` when the window is open, `headless` when it is not), and `outside_agents`, the person's standing choice: `ask`, `allowed` or `blocked`.
2. `formstarter_list_commands`: every command with its name, title, summary, parameters, read-only flag and its `cmd_` tool. This is the catalogue the window's palette shows.
3. `formstarter_get_doc`: `{notes: [{id, text}], revision}`. The revision rises by one with every change, undo and redo included, whoever made it.

## When a change waits

Reading never waits. A change (any command that is not read-only, undo and redo) from an outside agent is gated by the person:

| `outside_agents` | `engine` | What happens to a change |
| --- | --- | --- |
| `ask` | `running` | The window asks the person; the call waits up to two minutes for the answer. |
| `allowed`, or this tool always allowed | `running` | It runs at once. |
| `blocked` | either | Refused: nothing was changed. |
| `ask` or `allowed` | `headless` | Refused: the app is not open, and its window makes every change. Ask the person to start FormStarter, then try again. |

A refusal says which of these it was. When the person declines, do not send the same change again another way; say what you wanted to do and let them choose.

## Results and errors

- A command's result is `{ok, command, result, revision}`; undo and redo answer `{revision, labels, label}` with the titles of the steps taken back or put back.
- A bad call is refused with one plain sentence: a missing or mistyped parameter, a note id that does not exist, empty or too long text, an unknown tool. Fix the call; do not repeat it unchanged.
- A tool the server does not list does not exist. Use `formstarter_execute` with a name from `formstarter_list_commands`, never a guessed tool name.
