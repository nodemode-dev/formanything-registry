# HASHOUT_LOG · engine (engine/)

Living record of decisions and removed context for the engine, newest first. Read before editing.

## One crate, two uses · 0.1.0 (src/lib.rs, src/main.rs, ../src-tauri/src/engine.rs)

The desktop shell links the crate and calls `server::start` in its own process, so a start needs no second program, no key on standard output and no process to end. The same crate is the program `formstarter-engine`, which serves MCP on stdio, the command line and the engine from source. The window's files come through one function type, `Pages`: the program reads a folder, the shell hands over the files Tauri packed.

## Threads and the standard library's sockets · 0.1.0 (src/server.rs, src/http.rs, src/ws.rs)

One thread per connection, no async runtime and no web framework: one person's window and a few agents never need more, and the crate stays small. `http.rs` refuses what it does not need (a repeated Host, Origin or length header, a length beside a chunked body, more than 64 KB of headers, more than 8 MB of body). `ws.rs` is the server's half of RFC 6455 only.

## Locks are taken in one order and never held over a wait · 0.1.0 (src/consent.rs, src/terminal.rs, src/chat.rs)

A question to the person waits on a channel of its own, never under the lock of the questions. A terminal's writer has its own lock, since a program that does not read would else hold up its output.

## The key store follows the family's rules · 0.1.0 (src/secrets.rs, src/keys.rs)

The computer's password store first, read back before a save counts; a file sealed with AES-GCM second, its key in the user's config folder, away from the data folder; never plain. `keys.json` holds which keys are saved and their last four characters, so opening the settings never reaches the password store. An app declares its keys in `KEYS`.
