---
name: install-and-boot
description: Installs, boots and diagnoses a FormStarter checkout through the ./formstarter dispatcher and setup scripts. Use for a fresh clone, install, doctor, boot, ports, environment variables, the data folder and the window key.
---

# Install and boot

## Prerequisites

`./formstarter doctor` is the authority; its rules live in `setup/doctor` and `setup/lib.sh`. Today: Node 22.12 or newer with npm, Rust 1.88 or newer (`https://rustup.rs`) with `libdbus-1-dev` on Linux, Python 3.12 or newer for the agents kit only, and for desktop builds `libwebkit2gtk-4.1-dev` on Linux. When the README and the doctor disagree, follow the doctor.

## Install order

| Command | Effect |
| --- | --- |
| `chmod +x formstarter formstarter_oc_install build_app` | One time, on macOS and Linux, if the checkout lost the bits. |
| `./formstarter install` | Same as `./formstarter_oc_install`: the engine compiled into `engine/target/release`, then the window's packages with `npm ci`. Asks nothing; stops at the first error. |
| `./formstarter install --lite` | Accepted for formcompiler's sake and installs the same: FormStarter has no optional heavy part. |
| `./formstarter install-desktop` | Checks the Rust and Tauri toolchain and the system libraries the shell needs. |

Windows uses the `.bat` twins: `formstarter_oc_install.bat`, `formstarter.bat`, `build_app.bat`.

## Boot

| Command | Starts |
| --- | --- |
| `./formstarter` (also `boot`, `dev`) | The engine on 127.0.0.1:8280 and the window's Vite server on localhost:6280; Ctrl-C stops both. The engine is compiled when it starts and does not reload: after a change under `engine/`, stop it and start it again. |
| `./formstarter backend` | The engine only. |
| `./formstarter frontend` | The window only; it proxies `/api` to the engine's port. |
| `./formstarter build` then `./formstarter serve` | The window built into `frontend/dist`, served by the engine on 8280. |
| `./formstarter desktop dev` | The Tauri shell with the engine inside its own process (builds the MCP program once if there is none). |
| `./formstarter run mcp` | The MCP server on stdio (the formstarter-driving pack); `--check` prints its name, version and tool count. |
| `./formstarter cli <command> [args]` | One catalogue command from the shell. |

After booting, `python3 skills/formstarter-harness/scripts/health_probe.py --wait 30` waits for `GET /api/health`. A busy port stops the boot with a sentence. Move the engine with `FORMSTARTER_PORT` (the window's proxy follows it) instead of stopping a process you did not start; other agents may boot from the same tree.

## Data folder and the window key

The engine keeps its state in `FORMSTARTER_DATA_DIR`, else beside the app with `FORMSTARTER_PORTABLE=1`, else the platform's app data folder under `FormStarter`. For a throwaway run set `FORMSTARTER_DATA_DIR` to a temporary folder; never point a trial at the owner's real data folder.

Every route that changes something needs the window key, sent as a header; only `/api/health` is open. The window gets the key from the engine once per engine run (the desktop shell over standard output; in a browser, the page opened from the address `./formstarter` or `./formstarter serve` prints, whose `#claim=` code the page sends to `POST /api/window/key`, which answers nobody else); it lives only in memory. An outside agent never holds it: the stdio bridge and `cli` send the key in `agent.token`, which only `/mcp` accepts. A probe that gets 401 or 403 on a write route is the guard working, not a bug. `references/ports-and-env.md` lists every variable and file.

## Common failures

- `the engine is not installed`: Rust is missing and no program was built before; install Rust and run `./formstarter install`.
- `the engine did not compile`: the lines above it are the compiler's; fix the first one.
- The doctor says Node is too old: install Node 22.12 or newer; do not lower the floor in `setup/lib.sh`.
- The window loads but every action fails: the engine is not on the port the proxy uses (`FORMSTARTER_PORT`).
- `desktop dev` or `desktop build` fails on Linux at WebKitGTK: install `libwebkit2gtk-4.1-dev`; the doctor names it.
