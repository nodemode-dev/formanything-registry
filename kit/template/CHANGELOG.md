# Changelog

Every release of FormStarter, newest first. Each section is the release notes formcompiler publishes: what changed for the person using the app, then what changed for developers.

## 0.1.0

The first version.

For the person using it:

- A desktop window that keeps a list of notes: add a note, remove one, clear the list. The engine on your computer holds the notes; the window shows them.
- An agent dock in the window, and an MCP server, so an agent program can read and change the same list.
- Nothing is sent over the network.

For developers:

- `./formstarter` boots the engine on 127.0.0.1:8280 and the window on http://localhost:6280; `install`, `install-desktop`, `desktop dev`, `desktop build`, `doctor`, `mcp`, `cli`, `agents`, `build`, `serve`, `freeze`, `clean` and `version` work on macOS, Linux and Windows (`formstarter.bat`).
- One command catalogue in the engine feeds the MCP tools, the command line and the driving skill pack's reference; `./formstarter agents sync` writes `agents/manifest.json` and the mirrors, and `agents check` fails on drift.
- `ci.yml` type-checks and builds the window, compiles, self-checks and probes the engine, checks the scripts and runs `agents check`.
- `apps/formstarter.json` and `apps/products-row.json` propose the registry entry and the portal row.
