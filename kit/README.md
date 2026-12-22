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
| `schema/stack.schema.json` | `stacks/<id>/STACK.json`, one starter kit (format `form-app-stack`, version 1), and the `setup/stack.json` a new app keeps of it |
| `template/` | FormStarter, the smallest real Form app, which `formapp.py new` copies under a new app's names |
| `stacks/` | The starter kits: one folder for each kind of engine (`python`, `go`, `rust`, `web`), laid over the template. `stacks/README.md` says how |
| `template/TEMPLATE.json` | The template's identity and rename map: its tokens, what is copied byte for byte and what is never copied, and where it states its licence |
| `fixes.json` | Faults of the template fixed after apps were made from it (format `form-app-kit-fixes`, version 1): per fix its id, the kit version that brought it, what a person sees without it, the template's files that do it, how an agent with only the app brings it in, and a probe that tells from an app's files that it is absent. An app that does a fix its own way writes `kit fix <id>` in a `HASHOUT_LOG.md` |
| `licences/` | The standard texts of the licences `new` writes besides the template's own Apache-2.0 (MIT, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0, GPL-3.0), the placeholder it writes for an unlisted licence, and `LICENCES.json`, the list of the registry's eight with their names; `HASHOUT_LOG.md` says where each text was taken from |
| `tools/formapp.py` | The checker and the maker: `validate`, `entry`, `stacks`, `new`, `--version` |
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
python3 -I kit/tools/formapp.py validate path/to/app --explain 4.4
python3 -I kit/tools/formapp.py validate --explain 8.1
python3 -I kit/tools/formapp.py entry path/to/app
python3 -I kit/tools/formapp.py --version
```

`validate` prints one report: every MUST clause that failed, then every SHOULD clause that did not hold, each with its clause number, the rule, and the file and line where there is one, and under each such clause one sentence on what to change; then what is marked for the owners' decision without being refused (such as a licence outside the registry's list), then the clauses an owner checks at review, and last one line with the licence it read in `LICENSE` and each place the licence is declared. It exits 0 when no MUST clause failed and 1 otherwise.

`--explain <clause>`, given once or more, prints for each clause its text as `CONTRACT.md` writes it, what the checker reads for it, what it found in the folder (or that the clause holds there), and the sentence on what to change; without a folder it prints the clause alone. A review clause says that an owner checks it. With `--json` the report carries the same three texts in `explain`, keyed by each clause that failed or did not hold. The clause's text is read from `CONTRACT.md` beside the tool, never kept in a second copy, so a copy of the kit always explains the contract it carries.

`entry` prints the app's proposed registry entry, `apps/<app>.json`. The checker reads files only; it never runs, imports or builds anything from the folder it checks.

## The template

`template/` is FormStarter: a whole Form app that boots, with nothing in it but what every app needs. A window in vanilla TypeScript and Vite with the tokens, the shell, the command palette and the agent dock; an engine in Python and FastAPI that owns one document, a list of notes, with three commands (`note.add`, `note.remove`, `note.clear`), undo and redo, a guard on every write and an MCP server made from the catalogue; a Tauri 2 shell; the launcher and its `setup/` scripts; `agents sync`; a harness skill pack and a driving skill pack; the proposed registry entry and products row under `apps/`. Its identity is fixed: id `formstarter`, display name `FormStarter`, identifier `ai.nodemode.formstarter`, window port 6280, preview 6281, engine 8280, kind `starter`, version 0.1.0, Apache-2.0. `FORMSTARTER_PORT` moves the engine for one run; the boot scripts and the Vite config refuse an engine port that another program holds, or that is the window's or the preview's, with one sentence naming the port and what to do, and exit 1.

It is the contract done rather than described, and FormCAD's skeleton with everything about CAD taken out: copy it, rename it, and the app keeps every clause the checker reads. A new app grows by adding commands to the catalogue, routers to the engine and panes to the window; the harness pack in `template/skills/` says how.

`template/TEMPLATE.json` declares how the template spells its names and ports, in the order they are replaced, which files are copied byte for byte (the dock module, `LICENSE`, fonts and every binary file), the two lock files where only the id changes, what is never copied (installed folders, build output, caches), and in its `licence` block the licence file, its copyright holder, where the template's own licence is kept for an app under another, and each sentence that states the licence.

## Making a new app

```
python3 -I kit/tools/formapp.py new ../formdemo --id formdemo --name FormDemo --window-port 6310 --engine-port 8310
python3 -I kit/tools/formapp.py new ../formdemo --id formdemo --name FormDemo --json
python3 -I kit/tools/formapp.py stacks --for "keeps two folders in sync with a server"
python3 -I kit/tools/formapp.py new ../formdemo --id formdemo --name FormDemo --stack go
```

`stacks` lists the starter kits with what each is good for and not for; with `--for` (and `--kind`) it also suggests one from the words of the idea and says why in one sentence. `--json` prints `{"stacks", "default", "suggested"}`.

`new <dest>` copies the template, with the chosen kit's files laid over it, into `<dest>`, which must not exist or must be empty, replacing every token of the rename map in the files' text and in file and folder names. The options:

| Option | Default | Rule |
| --- | --- | --- |
| `--id` | required | The catalogue id, launcher and registry name: `^[a-z][a-z0-9]{1,31}$`, the catalogue pattern without a hyphen, because the id is written inside Python and Rust names |
| `--name` | required | The display name, one word of letters and digits: `FormDemo` |
| `--identifier` | `ai.nodemode.<id>` | `^[a-z0-9]+(\.[a-z0-9-]+)+$` |
| `--kind` | `starter` | `^[a-z][a-z-]{1,23}$` |
| `--stack` | `python` | The starter kit: `python`, `go`, `rust` or `web` |
| `--summary` | the template's | One printable line, at most 160 characters, without the dashes U+2013 and U+2014 and without pictographs. Quotes, apostrophes, backslashes and the other signs are allowed: each file gets them escaped for its own language |
| `--licence` (or `--license`) | `Apache-2.0` | An SPDX id, `^[A-Za-z0-9][A-Za-z0-9.+-]{1,40}$`, the shape a submission takes. Any id of that shape is accepted, never refused; see Licences below |
| `--window-port` | 6280 | 1024 to 65535; the preview takes the next port |
| `--engine-port` | 8280 | 1024 to 65535, not the window's or the preview's |
| `--family-ids FILE` | none | Refuses an id a family app uses: one id per line, or JSON (a list of ids, of objects with `id` or `app`, or an object with `apps`) |
| `--json` | off | Prints `{"path", "id", "name", "stack", "files", "licence", "kind", "hue", "ports", "notes"}`, or `{"error"}` when nothing was made; `notes` holds the sentences below for an unlisted or copyleft licence |

It refuses an id, name or identifier equal to the template's own. It installs, builds and regenerates nothing that needs a toolchain: the new app's next step is its own `./<id>_oc_install`. It uses the Python standard library only, writes nothing outside `<dest>`, never follows a symbolic link (a link in the template or at `<dest>` stops it before anything is written) and creates every file exclusively, so it cannot overwrite one. Exit 0 when the app was made, 1 when it was refused.

### Licences

```
python3 -I kit/tools/formapp.py new ../formdemo --id formdemo --name FormDemo --licence MIT
python3 -I kit/tools/formapp.py new ../formdemo --id formdemo --name FormDemo --licence GPL-3.0-only
```

Apache-2.0 is the family's default, and an app made under it is the template with its names replaced. For the seven other licences on the registry's list (MIT, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0, GPL-3.0-only, GPL-3.0-or-later) `new` writes the licence's standard text from `licences/` into `LICENSE`, its copyright line filled with the year and NodeAgentc, Inc., and names the licence everywhere the template states one: `license` in `frontend/package.json`, the root entry of `frontend/package-lock.json` and `src-tauri/Cargo.toml`, the licence of `apps/<id>.json` and `apps/products-row.json`, the README's badge and licence section, `NOTICE.md`, `CONTRIBUTING.md`, `CLAUDE.md` and the skill packs' front matter. The files the app takes from the template, the dock module (never edited) and the window's shell above all, stay under the Apache License 2.0 with their attribution to NodeAgentc, Inc. whatever the app's licence: `new` writes the Apache text to `LICENSES/Apache-2.0.txt` and the made app's `NOTICE.md` and README say so (clause 8.9).

Any other SPDX id is accepted too and marked for the owners' decision, never refused (clause 8.1). The kit holds no text for it, so `LICENSE` is a placeholder whose first line is `LICENSE PLACEHOLDER`; `new` says in one sentence that it must be replaced with the licence's full text, and `validate` fails 8.1 until it is. For a copyleft licence (MPL-2.0 and the GPLs on the list, or an unlisted AGPL, LGPL, EUPL, EPL and the like) `new` prints that the app cannot share code with the family's Apache-2.0 apps and that the owners weigh the licence at review. `validate` ends its report with the licence it read in `LICENSE` and every place it is declared.

## Keeping the kit whole

```
python3 -I kit/tools/kit_hashes.py --write
python3 -I kit/tools/kit_hashes.py --check
```

Change a kit file, then write `kit.sha256` again in the same commit. A copy of the kit elsewhere is checked against the same list.
