# Tools

Four Python scripts in `tools/`, needing Python 3.12, git and the one package pinned in `tools/requirements.txt` (`jsonschema`). The reasons behind them are in `tools/HASHOUT_LOG.md`, newest first.

## Layout

| Path | What it does |
|---|---|
| `tools/check.py` | The eight checks of `POLICY.md` on one or more submission folders, as one report ([[Checks]]) |
| `tools/check_kit.py` | Fails when any file of `kit/` differs from `kit/kit.sha256`, or `schema/submission.schema.json` differs from the kit's |
| `tools/registry.py` | Shared helpers (the licence list, the block list, the name rules) and two subcommands: `check` (the schema loads and the registry files keep their formats) and `candidate <id> [--app <checkout>]` (the values the candidate workflow needs, written to its output) |
| `tools/handoff.py` | The files and pull request texts for an approved submission, into `dist/handoff/<id>/` ([[Data-Formats]]) |
| `tools/HASHOUT_LOG.md` | Why the tools, schemas, data files and workflows are the way they are |

## check.py

```shell
F="--formcompiler ../formcompiler --formadaptor ../formadaptor --formportal ../formportal"
python3 tools/check.py $F submissions/<id>     # one submission
python3 tools/check.py $F --changed            # what this branch changes against origin/main
python3 tools/check.py $F --changed --base main
python3 tools/check.py $F --all                # every submission
```

| Option | Meaning |
|---|---|
| `--all`, `--changed`, folders | Which submissions; `--changed` uses `git diff --name-only <base>...HEAD` |
| `--base` | The branch `--changed` compares with (default origin/main) |
| `--source <checkout>` | Read the app from a local clone instead of GitHub (one folder only), for a private repository |
| `--formcompiler`, `--formadaptor`, `--formportal` | Checkouts of the three family repositories, for checks 3, 4 and 7 |
| `--allow-missing-kit` | Check 3 may report NOT RUN without failing the run, in a copy of the tools without the kit |
| `--json`, `--markdown FILE` | The report as JSON on standard output; the report also as markdown in FILE |

## handoff.py

```shell
python3 tools/handoff.py <id>                    # dist/handoff/<id>/
python3 tools/handoff.py <id> --preview <dir>    # only the family's files, into a new or empty dir
```

Options: `--folder` (the submission folder, default `submissions/<id>`), `--source`, `--out` (default the handoff folder under dist), `--formcompiler` (runs formcompiler's registry check on the written entry in a temporary copy) and `--preview`. It changes nothing outside its output folder.

## The interface others depend on

FormAnything's Submit step calls `check.py` with `--json`, `--source` and `--markdown` (and the three family options) and reads its JSON report's fields, and calls `handoff.py` with `--preview`, `--folder`, `--source` and `--formcompiler` and reads the three paths `--preview` writes. These change only together with FormAnything (agent rule 14 in `CLAUDE.md`).

Related: [[Getting-Started]] · [[Checks]] · [[How-Other-Repos-Use-It]]
