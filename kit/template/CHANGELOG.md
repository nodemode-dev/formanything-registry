# Changelog

Every release of FormStarter, newest first. Each section is the release notes formcompiler publishes: what changed for the person using the app, then what changed for developers.

## 0.1.0

The first version.

For the person using it:

- A desktop window that keeps a list of notes: add a note, remove one, clear the list. The engine on your computer holds the notes; the window shows them.
- An agent dock in the window, and an MCP server, so an agent program can read and change the same list.
- Menus that scroll and say so when there is more below, and open to the side for longer lists; the whole menu bar works from the keyboard.
- Preferences in two joined panels: appearance with 26 themes, interface size, agents, and, once the app asks for one, keys, which are kept in the computer's password store or a sealed file, never in plain text.
- A side panel you can resize or hide. The agent dock's tour shows once; Preferences, Agents shows it again.
- Nothing is sent over the network.

For developers:

- `./formstarter run mcp` starts the MCP server, and `./formstarter run mcp --check` says whether it would start; `mcp` and `--mcp` still work, and the packaged app takes all three.
- `setup/stack.sh`, `stack.bat` and `stack.py` are the only scripts that know what the engine is written in.
- The engine starts on Windows without asking the system anything that can hang; the shell waits 90 seconds and then shows the log's last lines.

- `./formstarter` boots the engine on 127.0.0.1:8280 and the window on http://localhost:6280; `install`, `install-desktop`, `desktop dev`, `desktop build`, `doctor`, `mcp`, `cli`, `agents`, `build`, `serve`, `freeze`, `clean` and `version` work on macOS, Linux and Windows (`formstarter.bat`).
- One command catalogue in the engine feeds the MCP tools, the command line and the driving skill pack's reference; `./formstarter agents sync` writes `agents/manifest.json` and the mirrors, and `agents check` fails on drift.
- `ci.yml` type-checks and builds the window, compiles, self-checks and probes the engine, checks the scripts and runs `agents check`.
- `apps/formstarter.json` and `apps/products-row.json` propose the registry entry and the portal row.
