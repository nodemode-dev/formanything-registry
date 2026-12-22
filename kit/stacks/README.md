# The starter kits

Every Form app has the same window, menus, settings, agent dock and desktop shell. What differs is the engine, because some languages suit some work better. Each folder here is one starter kit:

| Kit | The engine | Best for | Not for |
| --- | --- | --- | --- |
| `python` | Python and FastAPI, in `backend/` | documents, data, AI, imaging | very small downloads, tools that must start at once |
| `go` | one static program, in `engine/` | servers, sync, networking, small downloads, command line tools | machine learning, heavy image or document libraries |
| `rust` | a Rust crate, in `engine/` | speed, large files, graphics, small memory | quick experiments, machine learning in Python |
| `web` | no engine process: a TypeScript module in the window, and the shell for files | small tools, viewers, calculators, single-page helpers | long work in the background, heavy processing |

`python3 -I kit/tools/formapp.py stacks` prints the same from each kit's `STACK.json`, and `stacks --for "what the app does"` suggests one. `new` without `--stack` makes a Python app.

## How a kit is laid over the template

`../template/` is the whole Python kit and the base of every other one, so the window exists once. A kit's folder holds `STACK.json` and a `files/` tree. `formapp.py new --stack <id>`

1. takes the template's files, leaving out the paths in the kit's `without`, and writes the files in `copy` to their second place;
2. lays the kit's `files/` over them, a file of the kit winning over the template's;
3. replaces the names, ports, summary and licence in all of them, by the map in `../template/TEMPLATE.json`;
4. writes `.claude/skills` and `.agents/skills` as copies of the app's `skills/`, as `agents sync` does, so a kit ships a changed skill page once;
5. writes `setup/stack.json` into the app: the kit's own description, from which `validate` knows where the engine is (the table in section 4 of `../CONTRACT.md`).

The `python` kit has no `files/`: it is the template.

## Rules for a kit's files

- They use the template's own names (`formstarter`, `FormStarter`, `FORMSTARTER_`, `8280`, the template's summary), so the rename map needs no change.
- They hold only what differs: the engine, how it is built, the launcher's lines for it, the CI, the licence notices, and the pages of the docs and skills that name the language. Never a copy of the window.
- The engine answers the HTTP API and events of `../template/backend/`, so the window runs against it unchanged.
- A file that replaces one named in `licence.statements` of `TEMPLATE.json` holds the same sentence once, word for word, or `new --licence` stops.
- The summary stands inside double quotes in source files. `new` escapes it for the file's language, and stops where a raw string cannot be escaped.
- No symbolic links. `Cargo.lock`, `go.sum`, `package-lock.json` and the paths in `locks` keep every line but the app's id.
- A path in `without` must be in the template.
