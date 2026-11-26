# The Form App Contract kit

This folder is the Form App Contract, version 1, and the tools that check it. It says what a whole app must have to join the Form family, in clauses a tool or an owner can check, and it carries the schemas of the files an app proposes to the registry.

The kit is licensed under the Apache License 2.0 (`LICENSE` in this folder), although the repository around it, FormAnything, is GPL-3.0-only. Anything here may be copied into an app under that app's own licence.

## What is here

| Path | What it is |
| --- | --- |
| `CONTRACT.md` | The contract: twelve sections of numbered clauses, each marked MUST or SHOULD and each saying how it is checked |
| `schema/submission.schema.json` | `submission.json` of a submission folder in formanything-registry (format `formanything-submission`, version 1) |
| `schema/products-row.schema.json` | `apps/products-row.json`, the app's proposed row in FormPortal's product list |
| `schema/contract-report.schema.json` | The JSON report `tools/formapp.py validate --json` prints |
| `schema/template.schema.json` | `template/TEMPLATE.json`, the template's identity and rename map (format `form-app-template`, version 1) |
| `template/` | FormStarter, the smallest real Form app, which `formapp.py new` copies under a new app's names |
| `template/TEMPLATE.json` | The template's identity and rename map: its tokens, what is copied byte for byte and what is never copied |
| `tools/formapp.py` | The checker and the maker: `validate`, `entry`, `new`, `--version` |
| `tools/kit_hashes.py` | Writes and checks `kit.sha256` |
| `kit.sha256` | The SHA-256 of every other file in this folder |
| `HASHOUT_LOG.md` | Why the contract says what it says, newest first |

## Who uses it

- FormAnything runs the checker on the project that is open in it and shows the report clause by clause.
- formanything-registry vendors this folder unchanged, checks the copy against `kit.sha256`, and runs the checker on every submitted app at its pinned commit.
- An author runs the checker on their own app before they submit.

## Running the checker

Python 3.11 or newer and nothing else:

```
python3 -I kit/tools/formapp.py validate path/to/app
python3 -I kit/tools/formapp.py validate path/to/app --json
python3 -I kit/tools/formapp.py entry path/to/app
python3 -I kit/tools/formapp.py --version
```

`validate` prints one report: every MUST clause that failed, then every SHOULD clause that did not hold, each with its clause number, the rule, and the file and line where there is one, then the clauses an owner checks at review. It exits 0 when no MUST clause failed and 1 otherwise. `entry` prints the app's proposed registry entry, `apps/<app>.json`. The checker reads files only; it never runs, imports or builds anything from the folder it checks.

## The template

`template/` is FormStarter: a whole Form app that boots, with nothing in it but what every app needs. A window in vanilla TypeScript and Vite with the tokens, the shell, the command palette and the agent dock; an engine in Python and FastAPI that owns one document, a list of notes, with three commands (`note.add`, `note.remove`, `note.clear`), undo and redo, a guard on every write and an MCP server made from the catalogue; a Tauri 2 shell; the launcher and its `setup/` scripts; `agents sync`; a harness skill pack and a driving skill pack; the proposed registry entry and products row under `apps/`. Its identity is fixed: id `formstarter`, display name `FormStarter`, identifier `ai.nodemode.formstarter`, window port 6280, preview 6281, engine 8280, kind `starter`, version 0.1.0, Apache-2.0.

It is the contract done rather than described, and FormCAD's skeleton with everything about CAD taken out: copy it, rename it, and the app keeps every clause the checker reads. A new app grows by adding commands to the catalogue, routers to the engine and panes to the window; the harness pack in `template/skills/` says how.

`template/TEMPLATE.json` declares how the template spells its names and ports, in the order they are replaced, which files are copied byte for byte (the dock module, `LICENSE`, fonts and every binary file), the two lock files where only the id changes, and what is never copied (installed folders, build output, caches).

## Making a new app

```
python3 -I kit/tools/formapp.py new ../formdemo --id formdemo --name FormDemo --window-port 6300 --engine-port 8300
python3 -I kit/tools/formapp.py new ../formdemo --id formdemo --name FormDemo --json
```

`new <dest>` copies the template into `<dest>`, which must not exist or must be empty, replacing every token of the rename map in the files' text and in file and folder names. The options:

| Option | Default | Rule |
| --- | --- | --- |
| `--id` | required | The catalogue id, launcher and registry name: `^[a-z][a-z0-9]{1,31}$`, the catalogue pattern without a hyphen, because the id is written inside Python and Rust names |
| `--name` | required | The display name, one word of letters and digits: `FormDemo` |
| `--identifier` | `ai.nodemode.<id>` | `^[a-z0-9]+(\.[a-z0-9-]+)+$` |
| `--kind` | `starter` | `^[a-z][a-z-]{1,23}$` |
| `--summary` | the template's | One printable line, at most 160 characters, without quotes, backslashes, angle brackets, `&`, `` ` ``, `$`, dashes U+2013 or U+2014 |
| `--licence` | `Apache-2.0` | Only `Apache-2.0` for now: the kit carries no other licence text to write |
| `--window-port` | 6280 | 1024 to 65535; the preview takes the next port |
| `--engine-port` | 8280 | 1024 to 65535, not the window's or the preview's |
| `--family-ids FILE` | none | Refuses an id a family app uses: one id per line, or JSON (a list of ids, of objects with `id` or `app`, or an object with `apps`) |
| `--json` | off | Prints `{"path", "id", "name", "files"}`, or `{"error"}` when nothing was made |

It refuses an id, name or identifier equal to the template's own. It installs, builds and regenerates nothing that needs a toolchain: the new app's next step is its own `./<id>_oc_install`. It uses the Python standard library only, writes nothing outside `<dest>`, never follows a symbolic link (a link in the template or at `<dest>` stops it before anything is written) and creates every file exclusively, so it cannot overwrite one. Exit 0 when the app was made, 1 when it was refused.

## Keeping the kit whole

```
python3 -I kit/tools/kit_hashes.py --write
python3 -I kit/tools/kit_hashes.py --check
```

Change a kit file, then write `kit.sha256` again in the same commit. A copy of the kit elsewhere is checked against the same list.
