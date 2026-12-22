# Notices

FormStarter
Copyright 2026 NodeAgentc, Inc.
https://github.com/nodemode-dev/formstarter

This product is licensed under the Apache License 2.0 (see `LICENSE`).

## Third-party works

Every dependency, binary, font or asset gets a row here before it lands, with its licence and where it is used.

### Adapted from the Form family

FormStarter was made from FormAnything's app template, which is FormCAD's skeleton with everything about drafting and modelling taken out. Every file it adapts comes from an Apache-2.0 family app.

| Work | Licence | Where |
| --- | --- | --- |
| FormCAD 0.31.0 (nodemode-dev/formCAD): the launcher, the setup scripts and their batch twins, the agents kit (`setup/agents.py`), the check workflow, the behaviour of the engine's routes, command registry and MCP server, the root documents | Apache-2.0, Copyright 2026 NodeAgentc, Inc. | `formstarter`, `formstarter.bat`, `formstarter_oc_install`, `build_app`, `setup/`, `.github/workflows/ci.yml`, `engine/`, the root `.md` files |
| FormVis (nodemode-dev/formvis): the design tokens, theme boot, shell, splash and window state | Apache-2.0, Copyright 2026 NodeAgentc, Inc. | `frontend/`, `src-tauri/` |
| FormNET (nodemode-dev/formnet): the finder of agent programs, the pseudo-terminals, the key store and the private file writer, in Go | Apache-2.0, Copyright 2026 NodeAgentc, Inc. | `engine/internal/agentlookup/`, `engine/internal/terminal/`, `engine/internal/formsecrets/`, `engine/internal/userfile/` |
| The family's shared agent dock module, copied unchanged and listed file by file in its `MANIFEST.json` | Apache-2.0, Copyright 2026 NodeAgentc, Inc. | `frontend/src/dock/` |

### Window (frontend)

| Work | Licence | Where |
| --- | --- | --- |
| @fontsource/inter 5.3.0, @fontsource/jetbrains-mono 5.3.0 | OFL-1.1 (fonts), MIT (package) | `frontend/package.json` |
| @tauri-apps/api 2.12.5 | Apache-2.0 OR MIT | `frontend/package.json` |
| @xterm/xterm 6.0.0, @xterm/addon-fit 0.11.0 | MIT, Copyright (c) 2017-2019 The xterm.js authors and others; the agent dock's terminal, loaded only when a tab opens | `frontend/package.json` |
| @tauri-apps/cli 2.12.5, typescript 7.0.2, vite 8.3.5 | Apache-2.0 OR MIT, Apache-2.0, MIT | build tools, not shipped |

### Engine

The full licence texts are in `engine/NOTICES.txt`, which is also inside the program: `formstarter-engine --notices` prints it.

| Work | Licence | Where |
| --- | --- | --- |
| Go 1.26 standard library and runtime | BSD-3-Clause | compiled into the engine |
| github.com/coder/websocket v1.8.15 | ISC; the live channel, the dock's terminals and Chat | `engine/go.mod` |
| github.com/creack/pty v1.1.24 | MIT; the agent dock's pseudo-terminals on macOS and Linux | `engine/go.mod` |
| github.com/zalando/go-keyring v0.2.9 (with its shellescape package) | MIT; keys in the system's password store | `engine/go.mod` |
| golang.org/x/sys v0.49.0 | BSD-3-Clause; processes, and the pseudo-terminals on Windows | `engine/go.mod` |
| github.com/danieljoos/wincred v1.2.3 | MIT; the Windows Credential Manager, through go-keyring | `engine/go.mod` (indirect) |
| github.com/godbus/dbus/v5 v5.2.2 | BSD-2-Clause; the Secret Service on Linux, through go-keyring | `engine/go.mod` (indirect) |

### Desktop shell

| Work | Licence | Where |
| --- | --- | --- |
| tauri 2, tauri-plugin-shell, tauri-plugin-dialog, tauri-plugin-single-instance, regex, serde, serde_json | MIT OR Apache-2.0 | `src-tauri/Cargo.toml`, exact versions in `src-tauri/Cargo.lock` |
| tauri-build 2 | MIT OR Apache-2.0; build tool only, run by `src-tauri/build.rs` | `src-tauri/Cargo.toml` (`build-dependencies`), exact version in `src-tauri/Cargo.lock` |
| windows-sys 0.61.2 (Windows) | MIT OR Apache-2.0 | `src-tauri/Cargo.toml` |
| objc2, objc2-app-kit (macOS) | MIT OR Apache-2.0 OR Zlib | `src-tauri/Cargo.toml` |
