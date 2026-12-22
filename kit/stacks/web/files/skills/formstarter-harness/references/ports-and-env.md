# Ports, environment and data folder

## Contents

- Ports
- Environment variables
- Files the engine keeps in its data folder

## Ports

There is no engine process and no engine port. The desktop app opens one line on 127.0.0.1 for its MCP server, on a port the system picks, written with its key to `window.link` in the data folder.

| Service | Address | Notes |
| --- | --- | --- |
| Window | http://localhost:6280 | Vite dev server, `server.host` false, `strictPort`. |
| Preview | http://localhost:6281 | `vite preview` of the built window, also strict. |

Both numbers live in `setup/lib.sh` and `frontend/vite.config.ts`. `FORMSTARTER_PORT` is read by the shared scripts and moves nothing here. Never stop a process you did not start.

## Environment variables

Set them in the shell. The tree is the authority: search for `FORMSTARTER_` to find every reader.

| Variable | Read by | Meaning |
| --- | --- | --- |
| `FORMSTARTER_DATA_DIR` | shell, MCP program | The data folder. Default: the platform's app data folder under `FormStarter`. |
| `FORMSTARTER_PORTABLE` | shell, MCP program | `1` keeps the data beside the app, in `FormStarterData`. |
| `FORMSTARTER_RUST_TOOLCHAIN` | `setup/lib.sh` | Build only: the Rust toolchain. |

## Files the engine keeps in its data folder

In the desktop app; as a page in a browser the same files are entries of that browser's own storage, named `formstarter.file.<name>`.

| File | What it is |
| --- | --- |
| `notes.json`, `history.json` | The document with its revision, and the undo and redo steps. |
| `preferences.json` | What must outlive the window's own storage. |
| `agents.json` | The person's standing choice for outside agents. |
| `keys.json` | Which keys are saved and their last four characters, never a key; the keys are in the computer's password store. |
| `window.link` | While the app is open: the port and the key of the line its MCP server uses. Readable only by you. |
