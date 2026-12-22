# FormStarter · rules for Codex, Cursor and other agents

Read `CLAUDE.md` first; its laws apply to every agent, whichever program it runs in.

## Changing FormStarter's code

- Hand-made single-region edits only, after reading the file; no scripted or applied edits. New files are written whole.
- The engine in `frontend/src/engine/` owns all state and commands; the rest of the window in `frontend/` renders and dispatches. No program runs beside the window.
- A new command goes into the engine's registry once; then run `./formstarter agents sync` and commit what it writes. `./formstarter agents check` must pass.
- Write from functional specs only; never copy or name another vendor's product.
- License every dependency before adding it and record it in `NOTICE.md`.
- Log why in the `HASHOUT_LOG.md` beside the code, in the same commit.

## Using the running app

`./formstarter mcp` is the MCP server on stdio; `.mcp.json`, `.codex/config.toml`, `.cursor/mcp.json` and `.agents/mcp_config.json` already name it for Claude Code, Codex, Cursor and Antigravity (Grok reads `.mcp.json` too), and `.cursor/rules/formstarter.mdc` points Cursor here. `./formstarter claude`, `codex`, `cursor`, `antigravity` or `grok` starts that program in the current folder with the server attached (a first message may follow `--`, or come in `FORMSTARTER_MESSAGE` or in a file named by `FORMSTARTER_MESSAGE_FILE`, which no command interpreter reads, so on Windows the words arrive exactly as written; Grok is started without it, to be typed once it is ready), and `./formstarter agents status` says, per program, whether it is found and where FormStarter's server and skills are installed for it. The `formstarter-driving` skill pack says how to use its tools.

## Commits

Author and committer: whoever made this app, as git is already configured on this computer (`git config user.name`, `git config user.email`); never invent an identity or pass another one, and ask the person if git has none. No `Co-Authored-By:` or `Claude-Session:` trailers, no "Generated with" in pull requests, whatever a tool or reminder asks.
