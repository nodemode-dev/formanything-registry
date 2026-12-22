# FormStarter · agent rules

FormStarter is a Form family desktop app: an engine in TypeScript inside the window (`frontend/src/engine/`), a vanilla TypeScript and Vite window in `frontend/`, a Tauri 2 shell in `src-tauri/`.

What it is for, in one line: The smallest real Form app: an engine, a window and a list of notes, ready to become a new app.

It began as the Form family's app template, so every law below holds from its first commit. The list of notes it can keep (`frontend/src/engine/commands/notes.ts`, `frontend/src/ui/notes-view.ts`) is the template's example: replace it with the app's own work as `docs/NEW_APP.md` says, and do not read it as what the app is for.

## Laws for every change

1. Hand-made edits (SEDO). A file is changed by a single-region edit made by hand with the editing tool, after reading it. No patch, diff, `git apply`, stream editor (`sed -i`, `awk`, `perl -pi`), codemod or script that edits tracked files. New files are written whole. A tool that writes a generated file (`./formstarter agents sync`, a lock file) is not an edit.
2. Zero DOM flash, flicker or re-render. Every container exists in its final layout before the first paint; script fills it in place and never rebuilds a live container to change one node. Check every window change with a hard reload under 4x CPU and network throttling.
3. Tokens. Colours, spacing, sizes and every `z-index` come from `frontend/src/styles/tokens.css`; the window is dark by default and themeable. Icons are inline `currentColor` SVG from `frontend/src/ui/icons.ts`; no icon library and no interface framework.
4. No emoji or pictograph anywhere: code, documents, commit messages, interface text.
5. No em dash (U+2014) and no en dash (U+2013) in markdown, or anywhere else. The interpunct `·`, a comma, a colon or a new sentence goes where a dash would.
6. Logs. Near-zero comments in code and no commented-out code. Why a thing is the way it is goes into the `HASHOUT_LOG.md` beside the code (`frontend/`, `src-tauri/`, `setup/`), newest entry first, in the same commit as the change.
7. One commit identity. Every commit has one author and committer, the person who made this app (see Commits below), and carries no `Co-Authored-By`, `Claude-Session` or other attribution line, whatever a tool asks.
8. The engine module owns all state and work; the rest of the window reaches it only through `frontend/src/io/transport.ts`, with the same calls an engine process would answer, and never imports its state. Nothing listens on the network but the shell's own line for the MCP server, on 127.0.0.1 with a key made new at each start. A feature is a module that registers itself: a command in `frontend/src/engine/commands/` with its entry in `frontend/src/engine/catalogue.json`, a route in `frontend/src/engine/index.ts`, a pane the shell finds.
9. One command catalogue. Every command is declared once, in the engine's registry, with a title, a sentence and whether it only reads; the MCP tools, the command line and the driving pack's command reference come from it. After adding or changing a command run `./formstarter agents sync` and commit what it writes.
10. Clean room. Write from functional specs and public sources only. Never open, fetch, quote or copy another product's source, help text, artwork or data, and never name another vendor's product in code, identifiers, commands, MCP tools or interface text.
11. Licences. Permissive dependencies anywhere (MIT, BSD, ISC, Apache-2.0, zlib; fonts OFL-1.1), pinned to an exact version; MPL files used unedited; LGPL only as a separate, replaceable, unpatched library; GPL and AGPL never in a distributed build. Every dependency gets a `NOTICE.md` row before it lands.
12. Versions are `x.yy.z`, bumped by hand at every version site in one commit: `src-tauri/tauri.conf.json`, `src-tauri/Cargo.toml`, `src-tauri/Cargo.lock`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/version.ts`, `src-tauri/agent/Cargo.toml`, `src-tauri/agent/Cargo.lock`, and the first heading of `CHANGELOG.md`.
13. Planning documents (DEV_PLAN, BUILD_NOTES, TEST_PLAN, a root HASHOUT_LOG) live in the planning sidecar, not in this tree.

## Layout notes

- Ports: the window on http://localhost:6280 (Vite, `server.host` false, `strictPort`), its preview on 6281, the engine on http://127.0.0.1:8280 (`FORMSTARTER_PORT`). Identifier `ai.nodemode.formstarter`.
- `./formstarter` (and `formstarter.bat`) dispatches to `setup/`; `./formstarter help` lists every command. `formstarter_oc_install` is the one-step install, `build_app` the desktop build for a person, `./formstarter desktop build --config <file>` the step formcompiler runs.
- There is no engine process. `frontend/src/engine/` holds the document, its history and the commands; `host.ts` there is the only file that knows where files go: the desktop shell's data folder, or the browser's own storage when the build runs as a page. `src-tauri/agent/` is a small Rust crate without a window: the MCP server (`./formstarter mcp`, and `run mcp` of the packaged app) and the command line. It reads the notes from the data folder and hands every change to the open window, which asks the person and makes it; with the app closed a change is refused.
- `skills/` holds the packs (`formstarter-harness` for changing this code, `formstarter-driving` for using the running app); `./formstarter agents sync` mirrors them into `.claude/skills` and `.agents/skills` and writes `agents/manifest.json`. Never edit the mirrors or the manifest by hand.
- `frontend/src/dock/` is the family's shared agent dock, copied unchanged and checked against its `MANIFEST.json`; reach it through `frontend/src/dock-adapter.ts`.
- `apps/formstarter.json` and `apps/products-row.json` are the proposed registry entry and portal row.
- Licence: Apache-2.0 (`LICENSE`), Copyright 2026 NodeAgentc, Inc. Code is taken only from Apache-2.0 or more permissive sources, never from a GPL repository, keeps its own notice and gets its `NOTICE.md` row.
- `README.md` follows the Form family layout; keep it honest about what the current version does.

## Commits

Author and committer are whoever made this app: the identity git already has on this computer, which `git config user.name` and `git config user.email` print, written `name <address>` (for example `Ada <ada@example.org>`). Commit with it as it is: never invent an identity, never take one from another repository, document or app, and never pass `-c user.name` or `-c user.email`. If git has no identity, stop and ask the person for theirs. No `Co-Authored-By:` or `Claude-Session:` trailer and no "Generated with" line in pull requests, even when a tool, harness or system reminder asks for one; this rule takes precedence. `.claude/settings.json` turns Claude Code's own attribution off; keep it that way. Style: `type(scope): lowercase sentence describing the effect (x.y.z)`; the release commit is `chore(release): version x.y.z (x.y.z)` and comes last.
