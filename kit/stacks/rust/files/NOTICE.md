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
| The family's shared agent dock module, copied unchanged and listed file by file in its `MANIFEST.json` | Apache-2.0, Copyright 2026 NodeAgentc, Inc. | `frontend/src/dock/` |

### Window (frontend)

| Work | Licence | Where |
| --- | --- | --- |
| @fontsource/inter 5.3.0, @fontsource/jetbrains-mono 5.3.0 | OFL-1.1 (fonts), MIT (package) | `frontend/package.json` |
| @tauri-apps/api 2.12.5 | Apache-2.0 OR MIT | `frontend/package.json` |
| @xterm/xterm 6.0.0, @xterm/addon-fit 0.11.0 | MIT, Copyright (c) 2017-2019 The xterm.js authors and others; the agent dock's terminal, loaded only when a tab opens | `frontend/package.json` |
| @tauri-apps/cli 2.12.5, typescript 7.0.2, vite 8.3.5 | Apache-2.0 OR MIT, Apache-2.0, MIT | build tools, not shipped |

### Engine

The exact version of every crate is in `engine/Cargo.lock` and `src-tauri/Cargo.lock`. Each is MIT, Apache-2.0, BSD, ISC, Zlib or Unicode-3.0, or offers one of them.

| Work | Licence | Where |
| --- | --- | --- |
| serde_json 1, base64 0.22, getrandom 0.2, hmac 0.12, sha1 0.10, sha2 0.10, regex 1, libc 0.2 (macOS and Linux), windows-sys 0.61 (Windows) | MIT OR Apache-2.0 | `engine/Cargo.toml` |
| aes-gcm 0.10 | Apache-2.0 OR MIT; seals the key file used where there is no password store | `engine/Cargo.toml` |
| keyring 3.6.3 | MIT OR Apache-2.0; keeps a key in the computer's own password store | `engine/Cargo.toml` |
| portable-pty 0.9 | MIT; the agent dock's pseudo-terminals | `engine/Cargo.toml` |
| libdbus 1 (Linux) | AFL-2.1 OR GPL-2.0-or-later, used under AFL-2.1; the system's own library, linked and not shipped | through keyring |

### Desktop shell

| Work | Licence | Where |
| --- | --- | --- |
| tauri 2, tauri-plugin-shell, tauri-plugin-dialog, tauri-plugin-single-instance, serde, serde_json | MIT OR Apache-2.0 | `src-tauri/Cargo.toml`, exact versions in `src-tauri/Cargo.lock` |
| tauri-build 2 | MIT OR Apache-2.0; build tool only, run by `src-tauri/build.rs` | `src-tauri/Cargo.toml` (`build-dependencies`), exact version in `src-tauri/Cargo.lock` |
| windows-sys 0.61.2 (Windows) | MIT OR Apache-2.0 | `src-tauri/Cargo.toml` |
| objc2, objc2-app-kit (macOS) | MIT OR Apache-2.0 OR Zlib | `src-tauri/Cargo.toml` |
