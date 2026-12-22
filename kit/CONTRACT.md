# Form App Contract, version 1

One contract for every whole app that joins the Form family. An author makes the app to it, FormAnything checks a project by it, formanything-registry checks a submission by it, and the owners review what no tool can judge. It describes what the family's released apps (FormCAD 0.31.0, FormVis 2.8.1, FormSculpt 1.27.0, FormDeck 0.46.3) already do; where they differ, it says which form it chose, and `HASHOUT_LOG.md` says why. The kit's template, FormStarter (`template/`), keeps every clause the tool checks, MUST and SHOULD alike, and so does an app `tools/formapp.py new` makes from it under any licence on the registry's list, until its author changes it (under an unlisted licence the app fails 8.1 until its author puts the licence's text in `LICENSE`).

How to read a clause:

- **MUST** clauses are kept by every app. One MUST that fails stops a submission.
- **SHOULD** clauses are kept unless there is a reason, which the author gives in the submission's `README.md`. A SHOULD that does not hold is reported and does not stop anything.
- **tool** means `tools/formapp.py validate` checks the clause and names the file and line. **review** means an owner checks it when the submission is reviewed. Some clauses are both: the tool checks what it can read, the owner the rest.
- `<app>` is the app's registry name: the file name of its launcher, of its registry entry and of its releases. `<id>` is `<app>` in lower case.

The checker reads files only. It never runs, imports or builds anything of the app it checks.

## 1. What a Form app is

A Form app is a desktop program for one kind of work, built and released by the family's own pipeline. It has one engine that owns all state and work, one window that shows the engine's state and sends it commands, a launcher that installs, boots and builds it the same way on macOS, Linux and Windows, a command catalogue that agents reach through an MCP server and skill packs, and the family's laws written where its agents read them.

- **1.1** MUST, tool. The app has one registry name, `<app>`: the file name of its launcher at the root and of `<app>_oc_install`. It matches `^[A-Za-z][A-Za-z0-9.-]{1,40}$`.
- **1.2** SHOULD, tool. A new app's registry name is lower case, matches `^[a-z][a-z0-9-]{1,31}$`, and is also its catalogue id, so one word names the app everywhere. Older apps that differ keep their names.
- **1.3** MUST, review. The app does one kind of work well, says plainly what it sends over the network if it sends anything, keeps no tracking, and looks and behaves like a member of the family.
- **1.4** MUST, review. The app is built from its own source by formcompiler with the `contract` build mode (clause 2.4), on macOS, Linux and Windows, from a public repository that the family forks into `nodemode-dev` on approval (section 11).
- **1.5** SHOULD, tool. An app made from the kit's template (`template/`, the app FormStarter) answers only to its own names: no text file outside the dock module still holds the template's id or display name (`formstarter`, `FormStarter`, written in upper, lower or mixed case). `tools/formapp.py new` replaces them all; one that remains is a file copied in by hand. FormStarter itself is exempt, and so is an app that carries the template in `kit/template/` (FormAnything), whose own documents must name it.
- **1.6** SHOULD, tool. The kind in `apps/<app>.json`'s catalog and in `apps/products-row.json` is a word of the app's own for its kind of work, never the template's `starter`. `new` takes the id without `form` unless `--kind` names one, and refuses `starter`.
- **1.7** SHOULD, tool. The app's hue (its accent, and its colour in FormPortal: `hue` in `apps/products-row.json`, or `--app-hue` in the tokens file) and its window, preview and engine ports are its own: no other app in the kit's `family.json` has them, and no port is one `family.json` reserves. A hue within 12 of another's on every channel counts as the same. `new` refuses taken ones and, when none are given, picks a free block of ports and a hue far from every family hue. A family app listed in `family.json` passes on its own row; the template is exempt.

## 2. Launcher and scripts

The launcher is a short bash dispatcher at the root, `./<app>`, that changes to its own folder and hands each command to a script in `setup/`. Its `.bat` twin does the same under Windows' `cmd`. formcompiler's `contract` build mode calls exactly three things, on every platform, from the root of a fresh checkout:

```
./<app> install <install_args>        (install_args is usually --lite, or empty)
./<app> install-desktop
./<app> desktop build --config <file>
```

or `call <app>.bat ...` with the same words when the registry entry sets `windows_shell` to `cmd`.

- **2.1** MUST, tool. `<app>` is at the root, is executable, and starts with `#!/usr/bin/env bash`.
- **2.2** MUST, tool. The launcher handles these commands: no command (boot the engine and the window together), `install`, `install-desktop`, `desktop dev`, `desktop build`, `doctor` (check the toolchain, installs and ports), `mcp` (the MCP server on stdio), `agents` (with `sync`, `sync --check` and `install`, clause 6.5) and `help`. The checker reads each command as an arm of the launcher's `case` statement (`install)`, or `boot|dev)` for several words), no command as the default `"${1:-boot}"` with a `boot` arm, and `desktop dev` and `desktop build` as `dev` and `build` arms within twelve lines after the `desktop` arm.
- **2.3** SHOULD, tool. It also handles `backend`, `frontend`, `build` (the window's production build), `serve`, `freeze` (the engine frozen for the desktop bundle), `clean` and `version`, the commands every released app but one or two has.
- **2.4** MUST, tool. `install` and `desktop build` pass every further argument on (`"$@"`), so `--lite` and `--config <file>` reach the scripts; the script behind `desktop build` passes them on to the desktop build, either as `"$@"` or through an array it fills from its arguments and expands in the build command (`"${args[@]}"`).
- **2.5** MUST, tool. Every script the launcher hands a command to under `setup/` exists.
- **2.6** MUST, tool. `<app>.bat` is at the root and handles `install`, `install-desktop` and `desktop`.
- **2.7** SHOULD, tool. `<app>.bat` handles every command of clause 2.2.
- **2.8** MUST, tool. `<app>_oc_install` and `<app>_oc_install.bat` are at the root: the one-step install a person runs after cloning.
- **2.9** SHOULD, tool. `build_app` and `build_app.bat` are at the root and build the installable desktop app start to finish.
- **2.10** SHOULD, tool. Every bash script in `setup/` (a file with no suffix or ending in `.sh`, `lib.sh` aside) starts with `#!/usr/bin/env bash`, and each one without a suffix has a `.bat` twin of the same name, unless it exists for one platform only and says so in its name (`macos` or `linux` in it).
- **2.11** MUST, review. The three commands formcompiler calls run with no question asked, no window opened and nothing typed, and they fail with a non-zero exit when they fail.
- **2.12** SHOULD, tool. The launcher handles `cli`, which runs a command of the catalogue from a shell (section 5), so a person reaches every command without the window and without an agent.

## 3. Layout

```
<app>, <app>.bat, <app>_oc_install, <app>_oc_install.bat, build_app, build_app.bat
README.md LICENSE NOTICE.md CLAUDE.md AGENTS.md CHANGELOG.md SECURITY.md CONTRIBUTING.md CODE_OF_CONDUCT.md
.gitignore .editorconfig .mcp.json .codex/config.toml .cursor/mcp.json .claude/settings.json
setup/        the scripts the launcher hands commands to
frontend/     the window: vanilla TypeScript and Vite, HASHOUT_LOG.md
backend/      the engine: Python and FastAPI, HASHOUT_LOG.md (another starter kit's folder: section 4)
src-tauri/    the desktop shell: Tauri 2
agents/       manifest.json
<skills>/     the skill packs (clause 6.6), mirrored into .claude/skills and .agents/skills
apps/         <app>.json and products-row.json, the proposed registry files (section 11)
LICENSES/     Apache-2.0.txt, in an app under another licence that carries the family's files (clause 8.9)
.github/workflows/ci.yml
```

- **3.1** MUST, tool. `README.md`, `LICENSE`, `NOTICE.md`, `CLAUDE.md`, `AGENTS.md` and `.gitignore` are at the root.
- **3.2** SHOULD, tool. `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` and `.editorconfig` are at the root.
- **3.3** MUST, tool. The folders `setup/`, `frontend/`, `backend/`, `src-tauri/`, `agents/` and `.github/workflows/` exist; an app made from another starter kit has that kit's engine folder in place of `backend/` (the table in section 4), and its `setup/stack.json`, when there is one, names a kit the checker knows.
- **3.4** MUST, tool. `frontend/HASHOUT_LOG.md` and `backend/HASHOUT_LOG.md` (or the log in the kit's engine folder, section 4) exist: the living logs beside the code, where each decision is written in the same change as the code it explains.
- **3.5** SHOULD, tool. `src-tauri/` and `setup/` keep a `HASHOUT_LOG.md` of their own.
- **3.6** MUST, tool. Planning documents stay out of the tree: there is no `DEV_PLAN.md`, `BUILD_NOTES.md`, `TEST_PLAN.md` or `HASHOUT_LOG.md` at the root. They travel in the planning sidecar.
- **3.7** MUST, tool. `.github/workflows/ci.yml` exists, runs on a push to `main` and to `compile_v*` branches and on pull requests, and sets `permissions: contents: read`. formcompiler builds a commit only when the workflows its entry names in `checks` passed on that commit (clause 11.4).
- **3.8** SHOULD, tool. Every third-party action in the workflows is pinned to a full 40-character commit SHA with its version as a trailing comment, and no `${{ }}` expression appears inside a `run:` script. The family's own actions, under `nodemode-dev/formcompiler/actions/`, are named at `main`.
- **3.9** MUST, review. Every pull request to the app runs `ci.yml`, and `ci.yml` type-checks and builds the window, byte-compiles and self-checks the engine, and runs the app's own consistency checks.

## 4. The engine and the window

The engine is a service bound to this computer, in Python and FastAPI unless the app was made from another starter kit. It owns every document, every process and every piece of state, and every command runs in it. The window is vanilla TypeScript built with Vite, inside a Tauri 2 shell: it renders what the engine says and sends the engine commands, and keeps no truth of its own. The command line, the MCP server and the window all reach the same engine, so they always see the same documents. For the desktop app the engine is frozen, or compiled, into a program the shell starts beside the window.

An app made by `tools/formapp.py new` keeps `setup/stack.json`, which names the starter kit it was made from and the folder of its engine. An app without that file has the Python engine. The clauses below name the Python engine's files; for another kit the same clause holds for the files in this table, and everything else in this contract is the same for every kit:

| Clause | `go` | `rust` | `web` (no engine process) |
| --- | --- | --- | --- |
| 3.3 the folder | `engine/` | `engine/` | the engine module's folder that `setup/stack.json` names |
| 3.4 the log | `engine/HASHOUT_LOG.md` | `engine/HASHOUT_LOG.md` | `frontend/HASHOUT_LOG.md` alone |
| 4.1 the source | `engine/go.mod` | `engine/Cargo.toml` | TypeScript in the engine module's folder |
| 4.2 the program | `package main` at `engine/main.go` or `engine/cmd/<program>/main.go` | `engine/src/main.rs` | the shell, `src-tauri/src/main.rs` |
| 4.3 the address | some file of the engine names `127.0.0.1`, none names `0.0.0.0` | the same | no file of the shell names `0.0.0.0` |
| 4.11 the pins | a version for every `require`, no `replace` that points at a folder, `engine/go.sum` | `engine/Cargo.lock`, no crate taken from git | the window's and the shell's lock files |
| 4.17 the self-check | the engine's program | the engine's program | the shell's program |
| 6.3 `/mcp` | a route in the engine | a route in the engine | a route in the shell, when `http` is listed |
| 7.2 the version | `Version = "<version>"` in the engine | `[package]` of `engine/Cargo.toml`, and its row in `engine/Cargo.lock` | no site of its own |
| 8.4 the credits | every direct `require` | every dependency of `engine/Cargo.toml` | the window's dependencies |

- **4.1** MUST, tool. `backend/app/main.py`, `frontend/index.html` and `frontend/src/main.ts` exist.
- **4.2** MUST, tool. The engine's frozen entry, `backend/<id>_engine.py`, exists: the file the desktop build freezes into the program beside the window.
- **4.3** MUST, tool. The engine binds to `127.0.0.1` by default: its frozen entry names `127.0.0.1` and never `0.0.0.0`.
- **4.4** MUST, tool. `frontend/vite.config.ts` (or `.mts`, `.js`, `.mjs`) has a `server` block and a `preview` block, and each sets `port` to a number (or to a constant the file sets to a number, plus or minus a number), `host: false` and `strictPort: true`. No `host` anywhere in the file is anything but `false`.
- **4.5** MUST, tool. `src-tauri/tauri.conf.json` has `productName`, an `identifier` matching `^[a-z0-9]+(\.[a-z0-9-]+)+$`, a `version` (section 7), and `build.frontendDist` set to `../frontend/dist`.
- **4.6** SHOULD, tool. The identifier is `ai.nodemode.<id>`, which is what the family's signing and FormPortal expect for an app built in `nodemode-dev`.
- **4.7** MUST, tool. Every layer comes from one tokens file, `frontend/src/styles/tokens.css`, which defines the layer scale as `--z-*` custom properties. No other CSS file under `frontend/src` sets a numeric `z-index`, and no TypeScript sets a numeric `zIndex`. Colours are clause 4.16; spacing from the tokens is checked by the owner at review.
- **4.8** MUST, tool. The window is dark by default and themeable: `frontend/index.html` puts a `data-theme` attribute on `<html>` and boots the theme in an inline script before the module script, so the first paint is already in the right theme.
- **4.9** SHOULD, tool. The shell's first window is a hidden splash (`splash.html`) and the main window is shown once it has painted.
- **4.10** MUST, tool. Every entry of `dependencies` and `devDependencies` in `frontend/package.json` is pinned to one exact version (`1.2.3`, no range such as `^1.2.3`), and none is an icon library (no dependency whose name contains `icon`): icons are inline SVG drawn with `currentColor` from the app's own icon module, which SHOULD be `frontend/src/ui/icons.ts`.
- **4.11** MUST, tool. Every line of `backend/requirements.txt` pins its package with `==`, and the lock files `frontend/package-lock.json` and `src-tauri/Cargo.lock` are in the tree.
- **4.12** MUST, review. The engine owns all state and work; the window renders engine state and dispatches. Features are modules that register themselves (routers mounted from one list or found by `main.py`, panes found by the shell), not edits spread through a core.
- **4.13** MUST, review. Zero DOM flash: every container exists in its final layout before the first paint and script fills it in place; a live container is patched, never rebuilt. Checked by a hard reload under 4x CPU and network throttling.
- **4.14** MUST, review. Every engine route that changes something needs the window's key, unless it is on a short open list, and outside agents come in only through the MCP route (clause 6.3).
- **4.15** MUST, review. The window uses no interface framework: vanilla TypeScript, CSS and HTML.
- **4.16** SHOULD, tool. Colours come from the tokens: no CSS file under `frontend/src` other than the tokens file writes a raw colour (a hex colour or a colour function such as `rgb()`, `hsl()` or `oklch()`) in a declaration, comments and `url()` aside. Defining a custom property (`--name: #000`), as a theme file does, is allowed, and the dock module (`frontend/src/dock/`) is left out because it is copied unchanged (clause 6.14). The tool reports each file once, with the count and the first line; colour names and colours set from script are left to review.
- **4.17** SHOULD, tool. The engine's frozen entry answers `--selfcheck`: it imports the engine, mounts every router, prints what it found as one JSON object and exits non-zero when something is missing, so CI and the freeze script can prove a frozen engine is whole without starting a server. The checker, which runs nothing, reads that the entry handles the word `--selfcheck`; what the self-check does is proved by running it in CI (clause 3.9).
- **4.18** SHOULD, tool. The preview port is the window port plus one, so an app's ports read as one pair and the next app can take the next block (`tools/formapp.py new` always sets it so). The engine's port is a third port, never one of the pair: `new` refuses one, and the template's boot scripts and Vite config refuse an engine port moved onto the pair with a sentence and exit 1, since a window proxying to its own port answers every engine request itself. The checker reads only the two ports of the Vite config.
- **4.19** SHOULD, tool. The window offers the family's 26 themes (the template's `themes.css`), FORM-DARK the default and true black, with AMOLED Black; the head script of `index.html` starts in the saved theme, FORM-DARK when there is none, before the first paint; the accent is the app's hue or a colour the person picks, and text on the accent takes `--accent-contrast`, black or white by the accent's luminance. The checker reads that `form-dark` and `amoled` are offered, that `index.html` names `form-dark` and that `--accent-contrast` is set.
- **4.20** SHOULD, tool. The interface can be made larger or smaller: the shell's `ui_scale.rs` keeps the size and applies it as the web view's page zoom before the first frame, and the window has `ui-scale.ts` (event `formai:ui-scale`), Zoom In, Zoom Out and Actual Size on Ctrl or Cmd and `=`, `-` and `0`, and the size in Preferences. In a browser tab, lengths taken from `100vw` and `100vh` are divided by the zoom.
- **4.21** SHOULD, tool. On Linux the AppImage uses the system's Wayland libraries (`system_wayland.rs`, with an `<APP>_BUNDLED_WAYLAND` switch) and adds itself to the applications menu (`desktop_entry.rs`, the family's file unchanged, with `desktop_entry_status` and `desktop_entry_set`), with a notice that can remove it and a switch in Preferences.
- **4.22** SHOULD, tool. The Windows installer stops a running engine before it writes: `bundle.windows.nsis.installerHooks` in `tauri.conf.json` names a hooks file whose pre-install and pre-uninstall macros end `<app>-engine.exe` with `taskkill`.
- **4.23** SHOULD, tool. The window is the family's shell, as the template's is: the top bar with the app's mark and name, a menu bar (File, Edit, View, the app's own menus, Window, Help), the page's title and square tool buttons; a sidebar with the brand (mark, name, by nodemode.ai), the app's pages and Preferences and Help at its foot; a Home page in the family's layout; and the status bar with the engine's state and the version. The checker reads `frontend/index.html` and `frontend/src` for a menu bar, the words by nodemode.ai, Preferences and Help; how the window looks is left to review (clause 1.3).

## 5. The command catalogue

Everything a person or an agent can do in the app is a command in one catalogue, declared once, in one place the app chooses (a module of the engine, a module of the window, a crate). Each command has an id, a title, a sentence that says what it does, its arguments and whether it changes anything. From that one catalogue the app makes its command palette and keys, its MCP tools, its command line, and the tool and command references in its skill packs. `agents sync` writes what is generated; `agents sync --check` fails when anything has drifted from the catalogue.

- **5.1** MUST, review. There is one catalogue, and the palette, the MCP tools, the command line and the skills' references are made from it, not kept by hand beside it. Adding a command is one change in one place, followed by `./<app> agents sync`.
- **5.2** MUST, review. Every command in the catalogue has a title and a sentence of description, and says whether it only reads.
- **5.3** MUST, tool. When the app has an MCP server, its manifest lists at least one tool, and at least one skill pack carries the generated reference: a file under a `references/` folder whose name contains `tool` or `command`.
- **5.4** SHOULD, tool. `ci.yml` runs `./<app> agents check` or `./<app> agents sync --check`, so a pull request that lets the catalogue and its references drift fails.

## 6. Agents

An agent reaches a Form app three ways: its MCP server, its skill packs, and the agent dock inside its window. `agents/manifest.json` says what the app offers, and the family's spec reads it at every released tag.

### The MCP server

`./<app> run mcp` is the server on stdio, and `./<app> mcp` stays the same command; the packaged engine takes the same words, and `run mcp --check` prints one JSON line with the app, its version and the number of tools, and exits 0. It answers `initialize` and `tools/list` with no window open. The running engine also serves it over HTTP at `/mcp`. Its tools are made from the catalogue (section 5).

- **6.1** MUST, tool. `.mcp.json` at the root has `mcpServers` with a server named `<id>` that starts the app's server (the launcher's `run mcp` or `mcp` command, or the engine's `/mcp` address).
- **6.2** SHOULD, tool. `.codex/config.toml` and `.cursor/mcp.json` register the same server, and `.claude/settings.json` turns attribution off (`attribution.commit` and `attribution.pr` empty, `attribution.sessionUrl` false).
- **6.3** MUST, tool. When the manifest lists the `http` transport, the engine has a `/mcp` route: under `backend/app`, or where the table in section 4 says for another starter kit.
- **6.4** MUST, review. A tool marked read-only changes nothing, and a tool that changes the person's work either waits for the person's approval in the window or is confined to what the person allowed.

### The agent manifest

`agents/manifest.json`, written by `./<app> agents sync` and never by hand:

```json
{
  "format": "form-agent-manifest",
  "version": 1,
  "app": "<app>",
  "mcp": {"tools": ["..."], "read_only": ["..."], "approval_gated": ["..."], "transports": ["stdio", "http"]},
  "skills": [{"name": "<id>-harness", "sub_skills": ["..."]}],
  "dock": {"present": true, "positions": ["bottom", "right"], "tabs": ["terminal", "chat", "claude-code", "codex", "cursor", "antigravity"]},
  "extensions": null
}
```

| Key | What the kit expects |
| --- | --- |
| `format`, `version` | `"form-agent-manifest"` and `1` |
| `app` | `<app>` |
| `mcp` | `null` for an app with no server. Otherwise an object holding `tools` (the full set of tool names the server offers), `read_only` and `approval_gated` (each drawn from `tools`) and `transports` (`stdio`, `http`, or the pair). An app whose tools include one that runs commands by name may add `dispatch`: one `{"tool", "reaches"}` object per such tool, `reaches` being the count of commands it opens up beyond `tools`. `launch` says how an installed app starts its server: `{"binary", "args"}`, the bundled program's name and its words, such as `{"binary": "<id>-engine", "args": ["run", "mcp"]}`. |
| `skills` | one `{"name", "sub_skills"}` object per pack, in the sorted order of the skills folder |
| `dock` | `present` (true or false), `positions` (any of `left`, `right`, `bottom`, `floating`) and `tabs` |
| `extensions` | `null`, or `{"host_api": "<version>"}` for an app that hosts extensions |

Nothing in the table may be missing, and nothing beside it may be added except `dispatch` and `launch` in `mcp`. A name in any of the lists starts with a letter or a digit, goes on with letters, digits, `.`, `_` and `-` up to 80 characters in all (`^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$`), and no list repeats a name.

- **6.5** MUST, tool. `./<app> agents sync` writes the manifest, the generated references and the mirrors, and `./<app> agents sync --check` exits non-zero on drift: the agents script, `setup/agents.py`, handles `sync` and `--check`.
- **6.6** MUST, tool. `agents/manifest.json` has the shape above.
- **6.7** MUST, tool. The manifest's `app` is `<app>`, compared without case.

### Skill packs

The skills folder is `skills/` when the app has one, else `.claude/skills`; it is the folder the registry entry names in `agents.skills`. A pack is any folder directly inside it that holds a `SKILL.md`. A pack's `SKILL.md` routes to its sub-skills, each at `sub-skills/<name>/SUB-SKILL.md`, and keeps its long material in `references/`. An app keeps at least a harness pack, for changing the app's own code, and a driving pack, for using the running app through its MCP tools (clause 6.12).

`SKILL.md` starts with front matter:

```
---
name: <id>-harness
description: What the pack does and when to use it, in plain words.
---
```

- **6.8** MUST, tool. The skills folder exists, holds at least one pack, and is the folder the registry entry names.
- **6.9** MUST, tool. Each pack's `SKILL.md` has front matter with `name`, equal to its folder's name and at most 64 characters, and `description`, at most 1024 characters; neither holds an XML tag.
- **6.10** MUST, tool. A pack holds no archive file, at most 200 files and under 30 MB.
- **6.11** MUST, tool. The manifest's `skills` lists exactly the packs in the skills folder, in the folder's sorted order, and each pack's `sub_skills` are exactly the folders under its `sub-skills/` that hold a `SUB-SKILL.md`.
- **6.12** SHOULD, tool. One pack is named `<id>-harness`, and there is at least one other pack.
- **6.13** SHOULD, tool. Every pack is mirrored unchanged into `.claude/skills` and `.agents/skills` (the mirror of a pack's `SKILL.md` is byte for byte the same).

### The agent dock

The dock is the family's shared module (Terminal, Claude Code, the other agent programs and Chat) copied unchanged into `frontend/src/dock/` and reached through an adapter outside that folder. `CONTRACT.md` inside the module says what an engine has to provide, in sixteen clauses; `MANIFEST.json` lists the module version and the SHA-256 of every other file in the folder.

- **6.14** MUST, tool. When the manifest says `dock.present`, `frontend/src/dock/MANIFEST.json` names the module `dock` and a version, and every file in the folder matches its listed SHA-256, with none missing and none extra: the module was not edited.
- **6.15** SHOULD, tool. The module is at version 2.2.1 or later, and the app reaches it through `frontend/src/dock-adapter.ts`.
- **6.16** MUST, review. The engine meets the dock module's sixteen engine clauses, or says in its port notes which it leaves out and the adapter leaves the matching member out.

### The four agent programs

A Form app carries the dock for four agent programs: Claude Code (program `claude`), Codex (`codex`), Cursor (`cursor-agent`) and Antigravity (`agy`). Each reaches the app three ways: the files it reads when it opens the repository, a launcher arm that starts it in any folder with the app attached, and a tab of its own in the dock.

- **6.17** SHOULD, tool. Besides the files of 6.1 and 6.2, `.agents/mcp_config.json` has `mcpServers` with the server `<id>` for Antigravity; `AGENTS.md` names `CLAUDE.md` and `./<app> mcp`; and `.cursor/rules/` holds an `.mdc` rule whose front matter has `alwaysApply: true` and whose text sends Cursor to `AGENTS.md`.
- **6.18** SHOULD, tool. The launcher has the arms `claude`, `codex`, `cursor` and `antigravity` (and its batch twin dispatches them, each by its own test `"%CMD%"=="<arm>"`, which is what the checker reads), each starting that program in the folder it was called from with the app's server attached for that run, and the agents script has a `status` command that says per program whether it is found and where the server and packs are set up for it.
- **6.19** SHOULD, tool. When the manifest says `dock.present`, its `dock.tabs` names `codex`, `cursor`, `antigravity` and `claude` or `claude-code`, and `frontend/src/dock-adapter.ts` offers each of `claude`, `codex`, `cursor` and `antigravity`.
- **6.20** SHOULD, review. A program's dock tab gets the engine's MCP address and a token of its own through its environment, or through a file only the person can read in a folder of the tab's own under the data folder, never as a program argument; a tab leaves the repository's own agent files as they were (a Cursor or an Antigravity tab starts in a folder of its own, or, when it must work in the repository, lends its entry and gives the file back byte for byte when it closes); the token reaches only the MCP address, is refused wherever the person's key is required and is revoked when the tab closes; and a question waiting for the person is withdrawn when its caller hangs up.

### The fifth program

Since the family's suite release of December 2026 the dock also carries Grok (program `grok`), which reads Claude Code's `.mcp.json` in the folder it starts in and its own `~/.grok/config.toml`. Clauses 6.17 to 6.19 still name four programs, as version 1 may not make them stricter; 6.21 and 6.22 ask for the rest.

- **6.21** SHOULD, tool. The dock module is 2.3.1 or later (Grok's tab, and Install buttons for a program that is not installed) and the agent finder `backend/app/services/agent_lookup.py` (`setup/agent_lookup.py` in an app without the Python engine) is 1.2.0 or later (each program's install line, and starts on Windows that the command interpreter cannot misread).
- **6.22** SHOULD, tool. Grok is the fifth agent program: the launcher and its batch twin have a `grok` arm, the agents script's install registers the server under `[mcp_servers.<id>]` in `~/.grok/config.toml`, and when the manifest says `dock.present`, `dock.tabs` names `grok` and `frontend/src/dock-adapter.ts` offers it.

## 7. Versions

A version is three numbers joined by dots, written `x.yy.z`. The first and the last are single digits, the middle one lies between 0 and 99, and no number begins with a 0 unless it is 0 itself. The numbers carry over the way a counter does: the version after 2.40.9 is 2.41.0, because 2.40.10 cannot be written, and the version after 3.99.9 is 4.0.0. The three numbers may be followed by `-beta.N` or `-rc.N` for a prerelease. formcompiler builds no version written any other way.

The version sites, all written by hand in the same change:

| File | Where the version is |
| --- | --- |
| `src-tauri/tauri.conf.json` | `version`; the site formcompiler reads |
| `src-tauri/Cargo.toml` | `version` of `[package]` |
| `src-tauri/Cargo.lock` | the `version` of the shell's own package |
| `frontend/package.json` | `version` |
| `frontend/package-lock.json` | `version`, and `packages[""].version` |
| `frontend/src/version.ts` | `export const VERSION = '<version>';` |
| `backend/app/__init__.py` | `__version__ = "<version>"` |
| `CHANGELOG.md` | the first `## <version>` heading |

- **7.1** MUST, tool. The version in `src-tauri/tauri.conf.json` is written `x.yy.z` as above: one digit, a number from 0 to 99 with no leading 0, and one digit, joined by dots, such as `0.1.0` or `1.12.3`, followed for a prerelease by `-beta.N` or `-rc.N`.
- **7.2** MUST, tool. Every version site in the table but `CHANGELOG.md` holds the same version.
- **7.3** SHOULD, tool. `CHANGELOG.md` has a `## <version>` section for the current version, which formcompiler uses as the release notes.
- **7.4** MUST, review. A release is a version bump at every site, by hand, in one commit, and a new version is strictly above the last one released.

## 8. Licences and `NOTICE.md`

The family's licence law, for everything a distributed build carries:

- Permissive licences (MIT, BSD, ISC, Apache-2.0, zlib and the like) may be used anywhere; fonts under OFL-1.1.
- MPL-licensed files are used unedited.
- LGPL code is used only as a separate, replaceable library that is not patched.
- GPL and AGPL code never goes into a distributed build. A tool that is only run at build time, or a program the person installs themselves, is not distributed.
- Every dependency gets a row in `NOTICE.md` (the work, its licence, where it is used) before it is used, and the row is removed when it goes.
- Where a capability exists only under a licence that is not allowed, it is written clean room from a functional spec (section 10).

An app is open source under one licence, in `LICENSE` at its root. Apache-2.0 is the family's default for apps; any other open-source licence on the registry's list (Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0, GPL-3.0-only, GPL-3.0-or-later) may be chosen, and the owners weigh it at review. A licence outside that list is allowed too and marked for the owners' decision; it is never refused by a tool. An app under a copyleft licence (MPL-2.0, GPL-3.0-only, GPL-3.0-or-later, or an unlisted one of that kind) cannot share code with the family's Apache-2.0 apps: none of its own code may go into them, and the owners weigh the licence at review. Whatever the app's licence, the files it took from the kit's template, the dock module and the window's shell above all, stay under the Apache License 2.0 with their attribution to NodeAgentc, Inc. (clause 8.9). `tools/formapp.py new --licence <SPDX id>` writes the chosen licence's text from the kit's `licences/` folder into `LICENSE` and names the licence in every place the template states one; for an unlisted id it writes a placeholder `LICENSE` that the author replaces with the licence's text (clause 8.1).

- **8.1** MUST, tool. `LICENSE` at the root holds the text of the app's licence. The checker recognises Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0, GPL-3.0 and AGPL-3.0. A text it does not recognise, or a licence named (8.2) that is not on the registry's list, is not refused: the report lists it under `marked`, for the owners' decision at review. Only an empty `LICENSE` fails, or one that is still the placeholder `tools/formapp.py new` writes for an unlisted licence (its first line is `LICENSE PLACEHOLDER`): the licence is allowed, but its text must be there.
- **8.2** MUST, tool. The licence is named the same everywhere it is named: `license` in `frontend/package.json`, `bundle.license` in `src-tauri/tauri.conf.json` when set, `catalog.licence` in `apps/<app>.json` and `licence` in `apps/products-row.json`. When the checker does not recognise `LICENSE`, these names are held to each other.
- **8.3** MUST, tool. `NOTICE.md` has at least one table whose header names a licence column.
- **8.4** SHOULD, tool. Every direct dependency of the window (`dependencies` of `frontend/package.json`) and of the engine (`backend/requirements.txt`) is named in `NOTICE.md`.
- **8.5** MUST, tool. No package the window ships (a package in `frontend/package-lock.json` that is not marked `dev`) is offered only under GPL or AGPL: its licence expression has at least one choice that the law above allows.
- **8.6** MUST, review. The rest of the law above holds, for the engine's frozen packages and the shell's crates as well as the window's packages.
- **8.7** MUST, review. An Apache-2.0 app copies code only from Apache-2.0 (or more permissive) sources, family or not, and credits each in `NOTICE.md`; it copies nothing from a GPL-3.0-only family repository.
- **8.8** SHOULD, tool. `license` of `[package]` in `src-tauri/Cargo.toml`, when set, names the same licence as clause 8.2's places, so the desktop shell's crate does not claim another licence than the app.
- **8.9** SHOULD, tool. An app whose `LICENSE` is not the Apache License 2.0 and that carries the family's dock module (`frontend/src/dock/`) also carries the Apache License 2.0's text in another licence file (`LICENSES/Apache-2.0.txt`, which `tools/formapp.py new` writes, or any file named `LICENSE*` or `COPYING*` or under a `LICENSES/` folder), because the dock module, and every file taken from the kit's template, stays under that licence with its attribution to NodeAgentc, Inc. whatever the app's own licence.

## 9. The laws every app's `CLAUDE.md` carries

Agents do most of the work on a Form app, so the laws are written where they read first: `CLAUDE.md` at the root, with `AGENTS.md` pointing to it. An app may keep the full text of a law in its harness pack's `SKILL.md` and a line in `CLAUDE.md` that sends the agent there; the checker reads `CLAUDE.md`, `AGENTS.md` and every pack's `SKILL.md` together.

1. Hand-made edits. A file is changed by a single-region edit made by hand with the editing tool, after reading it. No patch, diff, `git apply`, stream editor, codemod or script that edits tracked files. New files are written whole.
2. Zero DOM flash. Every container exists in its final layout before the first paint; script fills it in place and never rebuilds a live container. Interface changes are checked under 4x CPU and network throttling.
3. Tokens. Colours, spacing and every `z-index` come from the tokens file; icons are inline `currentColor` SVG from the app's own icon module.
4. No emoji or pictograph anywhere.
5. No em dash (U+2014) in markdown; the interpunct, a comma, a colon or a new sentence goes where a dash would.
6. Logs. Near-zero comments in code; why a thing is the way it is goes into the `HASHOUT_LOG.md` beside the code in the same change.
7. One commit identity. Every commit has the one author and committer the app names, and carries no `Co-Authored-By` or other attribution line, whatever a tool asks.

- **9.1** MUST, tool. Law 1 is stated: the law files name hand-made, surgical or single-region edits.
- **9.2** MUST, tool. Law 2 is stated: the law files name DOM flash or flicker.
- **9.3** MUST, tool. Law 3 is stated: the law files name tokens and `z-index`.
- **9.4** MUST, tool. Law 4 is stated: the law files name emoji.
- **9.5** MUST, tool. Law 5 is stated: the law files name the em dash or U+2014.
- **9.6** MUST, tool. Law 6 is stated: the law files name `HASHOUT_LOG`.
- **9.7** MUST, tool. Law 7 is stated: the law files give a commit identity as `name <address>` and forbid `Co-Authored-By`.
- **9.8** MUST, tool. No markdown file in the tree holds U+2014.
- **9.9** MUST, tool. No text file in the tree (markdown, TypeScript, JavaScript, CSS, HTML, JSON, Python, Rust, TOML, YAML, shell) holds an emoji or pictograph.
- **9.10** SHOULD, tool. No markdown file in the tree holds an en dash (U+2013).
- **9.11** MUST, review. The laws are kept, not only written: the review reads the history and a sample of the code against them.

The checker leaves out installed and generated folders: `node_modules`, `venv` and `.venv`, `target`, `dist`, `build`, `.git` and `__pycache__`.

## 10. Clean room and names

A Form app often does the work another product does. It is written from what that work is, never from how the other product does it.

- **10.1** MUST, review. The app is written from functional specs made from public sources only: documentation, published file-format specifications, reviews, the author's own use. No source, binary, help text, artwork, icon, preset, sample or data of another product is opened, fetched, quoted, traced or copied. The submission's `PROVENANCE.md` lists each source and what it established.
- **10.2** MUST, review. No other vendor's product or company name appears in the app's name, registry name, identifier, code, identifiers, commands, MCP tools or interface text. Such a name appears only to name a file format or compatibility, in the README's "instead of" line, in a trademark notice, and in the products row's `alt_of`.
- **10.3** MUST, review. The app's names (the registry name, the display name, the identifier and the project file extensions) are its own: not taken in formcompiler's registry or in FormPortal's products, and not close enough to another product's name to confuse.
- **10.4** MUST, review. A feature the owners have declined for a family app (for patent, licence or trademark risk) is not added under another name.
- **10.5** MUST, review. When the app is approved, the family forks its repository into `nodemode-dev` and builds the fork. The original repository and its author are credited in the fork's `README.md` and `NOTICE.md`, in the registry's approved list and in FormPortal's row, and the fork is described as "the forked build included with the Form family". Every later change reaches the fork by pull request, and the original author becomes a maintainer of that one repository only. An app whose repository is already in `nodemode-dev` is not forked again: its repository is the one the family builds, and the submission's `origin.fork` names that repository itself.

## 11. The proposed registry entry and products row

An app proposes the two files the family needs to build and list it, in its own `apps/` folder. On approval an owner copies them: `apps/<app>.json` into formcompiler's `apps/`, and `apps/products-row.json` into FormPortal's `catalog/products.json`. formcompiler's own `scripts/registry.py check` is the final word on the entry; the registry runs it at check time. This section says what the kit checks before that, in its own words.

`apps/<app>.json` is one object. A new app uses these fields and no others:

| Field | What a new app writes |
| --- | --- |
| `app` | `<app>`, equal to the file name |
| `repository` | `nodemode-dev/<repo>`, the fork the family will make |
| `title` | the display name for release titles |
| `enabled` | `true` |
| `release` | `"draft"`: a release waits for an owner to publish it |
| `version` | `{"file": "src-tauri/tauri.conf.json", "pattern": ""}` |
| `checks` | `["ci.yml"]` |
| `platforms` | any of `macos-arm64`, `macos-x64`, `macos-universal`, `linux-x64`, `linux-arm64`, `windows-x64`, `windows-x86`, `windows-arm64`; a name ending in `?` is a platform whose build may fail without stopping the release |
| `toolchain` | `node` `"22"`, `python` `"3.12"`, `rust` true, `rust_targets`, `rust_cache` `["src-tauri"]`, `go`, `linux_packages`, `windows_msvc` |
| `build` | `mode` `"contract"`, `cli` `<app>`, `install` true, `install_args`, `install_desktop` true, `windows_shell` `"bash"` or `"cmd"`, empty `macos`, `linux` and `windows`, `tauri_config` |
| `setup`, `post_build` | `{"macos": "", "linux": "", "windows": ""}` |
| `artifacts`, `extras` | `[]` |
| `assets`, `notes` | `""` |
| `updater` | `{"tauri": false, "tag_json": false, "files": []}` until the app carries the updater |
| `signing` | `{"macos": "apple", "windows": "certificate"}` |
| `agents` | `{"skills": "<skills folder>", "mcp": true}` |
| `catalog` | `id`, `name`, `kind`, `summary`, `identifier`, `licence`, `state`, `project_extensions`, `minimum_os` |
| `notes_for_owner` | optional: anything the owner must know before the first build |

`apps/products-row.json` is the app's row in FormPortal's product list: `id`, `name`, `kind`, `summary`, `identifier`, `repository` (`https://github.com/nodemode-dev/<repo>`), `licence`, and where they apply `alt_of`, `note`, `group`, `status`, `project_extensions`, `minimum_os`. `schema/products-row.schema.json` is its schema.

- **11.1** MUST, tool. `apps/<app>.json` exists and is one JSON object.
- **11.2** MUST, tool. It has every field the table marks for a new app and no field the table does not name. The other fields formcompiler knows (`tag_trigger`, `file_names`, `windows_start_check`, `with_portal`, `image`, `disabled_reason`) are the owners' to add.
- **11.3** MUST, tool. `app` is `<app>`; `repository` is `nodemode-dev/<repo>`; `release` is `draft`; `version.file` is `src-tauri/tauri.conf.json`; every workflow named in `checks` exists under `.github/workflows/`; every platform is on the list.
- **11.4** MUST, tool. `build.mode` is `contract`, `build.cli` is `<app>`, `build.install` and `build.install_desktop` are true, and `build.windows_shell` is `bash` or `cmd`.
- **11.5** MUST, tool. `agents.skills` is the skills folder of clause 6.8, and `agents.mcp` is true exactly when the manifest's `mcp` is not null.
- **11.6** MUST, tool. `catalog.identifier` is the identifier in `src-tauri/tauri.conf.json`; `catalog.id` matches `^[a-z][a-z0-9-]{1,31}$`; `catalog.kind` matches `^[a-z][a-z-]{1,23}$`; `catalog.state` is `prelaunch`, `public` or `live`; every project extension matches `^\.[a-z0-9]+$`.
- **11.7** MUST, tool. `apps/products-row.json` exists and follows `schema/products-row.schema.json`, and its `id`, `kind`, `identifier`, `licence` and `project_extensions` are those of the entry's `catalog`.
- **11.8** MUST, review. formcompiler's `scripts/registry.py check` accepts the entry placed in a clone of formcompiler, and the products row fits FormPortal's catalogue schema.
- **11.9** MUST, review. A new app's catalogue `state` and FormPortal `status` are the ones the owners give; a new app proposes `prelaunch` and `in-development`, as the family's own apps start, and the owners change the state when the app is released.

## 12. Releases, and what the family adds

An app never releases itself. formcompiler builds a release when an owner pushes a `compile_v<version>` branch on a commit already on `main` whose version file names that version and whose `checks` passed; it signs the installers, makes the release on the app's repository as a draft, and an owner publishes it. The publishing pipeline then feeds the download store, the update feed and FormPortal's catalogue.

Beside the installers and `SHA256SUMS.txt`, the family adds two files to every release of an app whose entry has `agents`:

- `form-app.json`, format `form-app`, format version 2: the app, its version, repository, tag and commit, whether it has an MCP server and how an installed copy starts it, and its skills archive with each pack's name, description and file count.
- `<app>-skills-v<version>.zip`: one top-level folder per pack of the skills folder. The archive fixes the order of its entries and gives each the date 1980-01-01, so two builds from one tree produce identical files.

formcompiler writes both from the app's checkout at the release commit. The app does not write them, and it keeps its packs within the gates of clause 6.10 so the archive can be made.

- **12.1** MUST, review. No workflow of the app signs, notarises, publishes or uploads a release, and no signing key or release token is kept in the app's repository or its secrets.
- **12.2** SHOULD, tool. If the app keeps a copy of `form-app.json` under `apps/` (for its own bundle), its `version` is the app's version.
- **12.3** MUST, review. The release notes are the `CHANGELOG.md` section of the version, written plainly: what changed for the person, then what changed for developers.
- **12.4** MUST, review. Before its first release the app installs and starts on macOS, Windows and Linux from the installers the family's candidate build makes.

## Versions of this contract

This is version 1. A clause may be added to version 1 only as a SHOULD; a new MUST, or a MUST made stricter, is version 2, and the kit's checker reports the version it checks by (`formapp.py --version`). A clause keeps its number for the life of a version.
