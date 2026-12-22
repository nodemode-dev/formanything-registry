<p align="center">
  <img src="frontend/public/mark.svg" width="128" height="128" alt="FormStarter mark: a letter F on a dark tile, drawn in the app's hue">
</p>

<h1 align="center">FormStarter</h1>

<p align="center">
  <b>The smallest real Form app.</b><br>
  An engine, a window and a list of notes, on your own computer with no account.<br>
  Agents use it over MCP. Copy it, rename it, and it becomes a new app.
</p>

<p align="center">
  <img alt="version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-eef0f4?style=flat-square">
  <img alt="Rust" src="https://img.shields.io/badge/engine-Rust-b7410e?style=flat-square&logo=rust&logoColor=white">
  <img alt="TypeScript and Vite" src="https://img.shields.io/badge/TypeScript-Vite-3178c6?style=flat-square">
  <img alt="macOS, Windows, Linux" src="https://img.shields.io/badge/macOS%20%C2%B7%20Windows%20%C2%B7%20Linux-native-2f7bf5?style=flat-square">
  <img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-3a3a3a?style=flat-square">
  <img alt="Status: in development" src="https://img.shields.io/badge/status-in%20development-d69e2e?style=flat-square">
</p>

<p align="center">
  <a href="#download"><b>Download FormStarter</b></a> ·
  <a href="#run-it-from-source">Run it from source</a>
</p>

<br>

<p align="center">
  <a href="#features">Features</a> ·
  <a href="#everything-in-the-box">In the box</a> ·
  <a href="#built-for-agents">Agents</a> ·
  <a href="#under-the-hood">Under the hood</a> ·
  <a href="#download">Download</a> ·
  <a href="#run-it-from-source">Run from source</a>
</p>

<br>

<table>
  <tr>
    <td width="25%" valign="top"><h3>One engine</h3>The engine owns the notes and every command. The window only shows what the engine says and sends it commands.</td>
    <td width="25%" valign="top"><h3>One catalogue</h3>Each command is declared once; the MCP tools, the command line and the skill packs' reference are made from that list.</td>
    <td width="25%" valign="top"><h3>A Form app from the first boot</h3>The family's menu bar, sidebar, pages, themes and agent dock, before the app has any work of its own.</td>
    <td width="25%" valign="top"><h3>Local-first</h3>No account and no upload. The engine listens on this computer only, and nothing reaches it from outside.</td>
  </tr>
</table>

<br>

## Features

FormStarter keeps a list of notes. You add a note, remove one or clear the list, from the window, from the command line or through an agent; all three reach the same engine, so they always see the same list. That is all it does, on purpose: it is a whole Form app with as little work of its own as an app can have, so a new app can start from something that already boots, builds and passes its checks.

- **The family's window.** The mark, the name and the menus (File, Edit, View, Notes, Window, Help) in the top bar with the page's title and the square tool buttons; a side panel with the brand, Home, Notes and Commands, the agents, and Help and Preferences at its foot, which you can drag wider, narrower or away and bring back with its arrow.
- **Preferences in two joined panels.** The list of sections beside the settings, with a line from the one to the other: Appearance, Interface size, Agents, and Keys once the app asks for one. A key you save is kept in the computer's own password store, or in a sealed file where there is none, and is never shown again.
- **Home and pages.** Home with a greeting, the hero card, stat cards and recent notes; Notes, Commands and Help as pages; About with the version.
- **Themes and size.** The family's 26 themes with FORM-DARK first and the app's own hue as its accent, with text on it that stays readable; interface size from 50% to 200%.
- **The agent dock.** Shell tabs and Claude Code, Codex, Cursor, Antigravity and Grok beside the work, each connected to this engine, and an Install button for a program that is missing.
- **Ready to rename.** One name, `formstarter`, in every file and identifier, so a new app is a plain substitution away.

## Everything in the box

<table>
  <tr>
    <td width="33%" valign="top"><h4>The app</h4>Launcher · engine · window · desktop shell · MCP server · command line · agent dock</td>
    <td width="33%" valign="top"><h4>For agents</h4>Two skill packs · the command reference · <code>agents/manifest.json</code> · the MCP configs for five programs</td>
    <td width="33%" valign="top"><h4>For the family</h4>The check workflow · the registry entry <code>apps/formstarter.json</code> · the products row · <code>NOTICE.md</code></td>
  </tr>
</table>

## Built for agents

The window, the command line and the MCP server call the same command catalogue, so what you can click an agent can run.

```sh
./formstarter run mcp                   # the MCP server on stdio; add --check for its name, version and tool count
./formstarter cli help                  # the command line over the same catalogue
./formstarter agents install [--dry-run]   # register the server with Claude Code, Codex, Cursor, Antigravity and Grok
./formstarter agents sync | check       # write or check agents/manifest.json, the command reference and the mirrors
```

A checkout already names the server for Claude Code and Grok ([`.mcp.json`](.mcp.json)), Antigravity ([`.agents/mcp_config.json`](.agents/mcp_config.json)), Cursor ([`.cursor/mcp.json`](.cursor/mcp.json)) and Codex ([`.codex/config.toml`](.codex/config.toml)). Two skill packs live in [`skills/`](skills): `formstarter-harness`, for changing this code, and `formstarter-driving`, for using the running app; its `references/command-catalogue.md` lists every tool and command and is written by `agents sync`. The agent dock in the window runs a terminal and the five agent programs beside the notes, each tab connected to this engine, and `./formstarter claude`, `codex`, `cursor`, `antigravity` or `grok` starts one in any folder with FormStarter attached. See [`AGENTS.md`](AGENTS.md).

## Under the hood

- **Window:** vanilla TypeScript and Vite, no framework; colours, spacing and layers from one tokens file, dark by default.
- **Engine:** a Rust crate, bound to 127.0.0.1, with threads and the standard library's sockets and no web framework; every route that changes something needs the window's key.
- **Desktop:** a Tauri 2 shell that runs the engine inside its own process; the same engine as a program, `formstarter-engine`, serves MCP and the command line.
- **Commands:** a registry in `engine/src/registry.rs`; a command is an entry in a file of `engine/src/commands/`.

## What FormStarter sends over the network

Nothing. It has no account, no telemetry and no update check, and the engine listens on 127.0.0.1 only. When an agent program is missing, the dock shows its maker's install line and runs it in a visible tab only when you press Install.

## Download

| Platform | Download | Release |
|---|---|---|
| macOS | [Download FormStarter for macOS](https://formai.tools/get/formstarter/macos) | [FormStarter releases on FormCompiler](https://github.com/nodemode-dev/formcompiler/releases?q=formstarter-v&expanded=true) |
| Windows | [Download FormStarter for Windows](https://formai.tools/get/formstarter/windows) | [FormStarter releases on FormCompiler](https://github.com/nodemode-dev/formcompiler/releases?q=formstarter-v&expanded=true) |
| Linux | [Download FormStarter for Linux](https://formai.tools/get/formstarter/linux) | [FormStarter releases on FormCompiler](https://github.com/nodemode-dev/formcompiler/releases?q=formstarter-v&expanded=true) |

All FormStarter builds are compiled and released from [FormCompiler](https://github.com/nodemode-dev/formcompiler) from [`apps/formstarter.json`](apps/formstarter.json), never by this repository; the links answer once the app is in the family and released.

## Run it from source

**Requires:** Node 22.12 or newer and Rust 1.88 or newer, on Linux with `libdbus-1-dev`; Python 3.12 or newer only for the agents kit (`./formstarter agents`, `claude`, `codex`, `cursor`, `antigravity`, `grok`).

```sh
git clone https://github.com/nodemode-dev/formstarter.git
cd formstarter
./formstarter_oc_install    # the engine and the window's packages
./formstarter               # the window at http://localhost:6280
```

On Windows use `formstarter_oc_install.bat` and `formstarter.bat`. `./formstarter doctor` checks the toolchain, the installs and the ports.

| Service | Address | Notes |
| --- | --- | --- |
| Window | http://localhost:6280 | Vite, this computer only; `./formstarter frontend` alone |
| Window preview | http://localhost:6281 | `npm run preview` in `frontend/` after a build |
| Engine | http://127.0.0.1:8280 | `FORMSTARTER_PORT` moves it; `./formstarter backend` alone |

| Command | What it does |
| --- | --- |
| `./formstarter build` | production build of the window into `frontend/dist` |
| `./formstarter serve` | the built window served by the engine on 127.0.0.1:8280 |
| `./formstarter freeze` | the engine program and the skill packs in `src-tauri/engine` |
| `./formstarter desktop build --config <file>` | the desktop bundle, as formcompiler builds it |
| `./formstarter clean [--all]` | remove build output (and the installs) |
| `./formstarter version` | the version and commit |

The desktop app: `./formstarter install-desktop`, then `./formstarter desktop dev` to run it or `./build_app` to build and install it. The bundle needs the app's icons in `src-tauri/icons`, which this version does not carry yet.

> [!IMPORTANT]
> **Status:** 0.1.0, in development. It is made to run from source on macOS, Linux and Windows, and has been run from source on Linux; desktop builds come from formcompiler once the app has its icons and is in the family. See [`CHANGELOG.md`](CHANGELOG.md).

**Contributing:** read [CLAUDE.md](CLAUDE.md) before changing anything; its laws bind people and agents alike. [CONTRIBUTING.md](CONTRIBUTING.md) says what CI runs, [docs/](docs) how a new app is made from this one and how it is released.

## Repository

| Path | What it is |
|---|---|
| `engine/` | Rust engine: `src/main.rs`, the commands in `src/commands/`, the routes in `src/routes.rs` |
| `frontend/` | Vanilla TypeScript and Vite window: `src/app.ts` (the shell), `src/ui/`, `src/styles/`, the agent dock in `src/dock/` |
| `src-tauri/` | Tauri 2 desktop shell |
| `setup/` | the launcher's install, boot, build, freeze and agent scripts |
| `skills/` | the two skill packs, mirrored into `.claude/skills` and `.agents/skills` |
| `apps/` | `formstarter.json` and `products-row.json`, the proposed formcompiler entry and FormPortal row |
| `docs/` | how a new app is made from this one and how it is released |

Docs: [`CHANGELOG.md`](CHANGELOG.md) · Agents: [`CLAUDE.md`](CLAUDE.md), [`AGENTS.md`](AGENTS.md) · Notices: [`NOTICE.md`](NOTICE.md)

<br>

---

## Maintainers

| Maintainer | Role |
|---|---|
| [@nodemode-ai](https://github.com/nodemode-ai) | Owner |

## License

Apache-2.0, see [LICENSE](LICENSE). Copyright 2026 NodeAgentc, Inc. Every dependency and every family source is listed in [NOTICE.md](NOTICE.md).
