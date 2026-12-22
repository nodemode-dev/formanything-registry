# Contributing to FormStarter

Thank you for helping. FormStarter is a Form family desktop app that keeps a list of notes, on your own computer with no account, and open to agents over MCP. It is also the starting point for new Form apps, so a change here should keep it small, working and easy to rename.

## Where to start

- **Use it and report what goes wrong.** A clear bug report, with steps, the version and your platform, is one of the most useful things you can give.
- **Look at the open issues.** Comment on one before starting larger work, so nobody builds the same thing twice.
- **Read the laws first.** [CLAUDE.md](CLAUDE.md) and [AGENTS.md](AGENTS.md) bind every change, whether a person or an agent makes it.

## Setting up

Clone the repository and run `./formstarter_oc_install`, then `./formstarter` (on Windows, `formstarter_oc_install.bat`, then `formstarter.bat`). The first compiles the engine and installs the window's packages; the second starts the engine on 127.0.0.1:8280 and the window at http://localhost:6280. `./formstarter doctor` checks the toolchain, the installs and the ports, and `./formstarter desktop dev` opens the desktop window after `./formstarter install-desktop`.

| Folder | What is there |
| --- | --- |
| `engine` | the engine (Rust): the document, the command registry and its commands, the routes, the MCP server |
| `frontend/src` | the window (TypeScript, Vite): it renders engine state and dispatches commands |
| `frontend/src/dock` | the family's agent dock, copied unchanged |
| `src-tauri` | the desktop shell (Rust, Tauri 2) |
| `setup` | the scripts behind `./formstarter` |
| `skills` | the agent skill packs, mirrored into `.claude/skills` and `.agents/skills` |
| `agents` | `manifest.json`, written by `./formstarter agents sync` |
| `apps` | the proposed registry entry and portal row |
| `docs` | how the app is made and released |

## Before you open a pull request

Run what CI runs:

```sh
(cd frontend && npm ci && npm run typecheck && npm run build)
(cd engine && cargo clippy --locked --all-targets -- -D warnings && cargo build --release --locked && target/release/formstarter-engine --selfcheck)
./formstarter agents check
```

CI also boots the engine and probes `/api/health`, checks the desktop shell, runs `bash -n` over the shell scripts, and fails on a long dash in tracked markdown or a pictograph in tracked text.

- Keep each pull request to one change.
- Write commit subjects the way the history does: `type(scope): lowercase sentence describing the effect (x.y.z)`. Leave the version alone; a maintainer bumps every version site together when releasing.
- A feature is a command in the engine's registry, so the window, the command line and the MCP server all get it. Run `./formstarter agents sync` after adding one and commit what it writes.
- Every route that changes something needs the window's key. The engine binds 127.0.0.1 and nothing else.
- The window renders once and patches in place: no flash, no flicker, no re-render of a live container. Colours, spacing and `z-index` come from the tokens file; icons are inline SVG from the app's own icon module.
- Every dependency is permissive, pinned exactly, and has a row in [NOTICE.md](NOTICE.md) before it lands.
- Write why in the `HASHOUT_LOG.md` beside the code, in the same commit.

## Licence

By contributing you agree that your contribution is licensed under the [Apache License 2.0](LICENSE), the licence of this repository.
