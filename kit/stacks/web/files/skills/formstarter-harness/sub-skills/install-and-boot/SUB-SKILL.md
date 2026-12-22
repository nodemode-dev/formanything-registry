---
name: install-and-boot
description: Installs, boots and diagnoses a FormStarter checkout through the ./formstarter dispatcher and setup scripts. Use for a fresh clone, install, doctor, boot, ports, environment variables, the data folder and the window key.
---

# Install and boot

## Prerequisites

`./formstarter doctor` is the authority; its rules live in `setup/doctor` and `setup/lib.sh`. Today: Node 22.12 or newer with npm, for the MCP server from source and for desktop builds Rust 1.82 or newer (`https://rustup.rs`), Python 3.12 or newer for the agents kit only, and for desktop builds `libwebkit2gtk-4.1-dev` and `libdbus-1-dev` on Linux. When the README and the doctor disagree, follow the doctor.

## Install order

| Command | Effect |
| --- | --- |
| `chmod +x formstarter formstarter_oc_install build_app` | One time, on macOS and Linux, if the checkout lost the bits. |
| `./formstarter install` | Same as `./formstarter_oc_install`: the MCP program compiled into `src-tauri/agent/target` when Rust is there, then the window's packages with `npm ci`. Asks nothing; stops at the first error. |
| `./formstarter install --lite` | Accepted for formcompiler's sake and installs the same: FormStarter has no optional heavy part. |
| `./formstarter install-desktop` | Checks the Rust and Tauri toolchain and the system libraries the shell needs. |

Windows uses the `.bat` twins: `formstarter_oc_install.bat`, `formstarter.bat`, `build_app.bat`.

## Boot

| Command | Starts |
| --- | --- |
| `./formstarter` (also `boot`, `dev`) | The window's Vite server on localhost:6280, with the engine in the page. This browser keeps the notes. |
| `./formstarter frontend` | The same. |
| `./formstarter build` then `./formstarter serve` | The page built into `frontend/dist`, served on localhost:6281. The folder works at the root of any web server. |
| `./formstarter desktop dev` | The Tauri shell with the built window; it keeps the notes in the data folder. |
| `./formstarter run mcp` | The MCP server on stdio (the formstarter-driving pack); `--check` prints its name, version and tool count. |
| `./formstarter cli <command> [args]` | One catalogue command from the shell. |

A busy port stops the boot with a sentence. Never stop a process you did not start; other agents may boot from the same tree.

## Data folder

The desktop app keeps its state in `FORMSTARTER_DATA_DIR`, else beside the app with `FORMSTARTER_PORTABLE=1`, else the platform's app data folder under `FormStarter`. For a throwaway run set `FORMSTARTER_DATA_DIR` to a temporary folder; never point a trial at the owner's real data folder. In a browser each address has notes of its own, in that browser's storage, which the MCP server cannot read.

There is no window key, since no process listens for the window's calls. `references/ports-and-env.md` lists every variable and file.

## Common failures

- `the MCP server and the command line need Rust`: install Rust and run `./formstarter install`; the window works without it.
- The doctor says Node is too old: install Node 22.12 or newer; do not lower the floor in `setup/lib.sh`.
- Notes made in the browser are not in the desktop app: each keeps its own.
- `desktop dev` or `desktop build` fails on Linux at WebKitGTK: install `libwebkit2gtk-4.1-dev`; the doctor names it.
