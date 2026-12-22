# The kit copy

`kit/` is FormAnything's `kit/` at one release, copied whole and never edited here, not even one byte or a line ending. The checks judge every app by this fixed copy, so a pull request cannot quietly change the rules it is judged by.

## Layout

| Path | What it is |
|---|---|
| `kit/CONTRACT.md` | The Form App Contract: MUST and SHOULD clauses, and those left to people |
| `kit/tools/formapp.py` | The kit's checker (`validate <folder> --json`), which check 3 runs |
| `kit/tools/kit_hashes.py` | Writes and checks the kit's hash list |
| `kit/kit.sha256` | The SHA-256 of every file of the copy |
| `kit/schema/` | The submission, products row, template and contract report schemas |
| `kit/licences/` | The licence texts the kit recognises |
| `kit/family.json` | The family's ids, names, hues and default ports, which `formapp.py new` keeps free |
| `kit/fixes.json` | The template's fixes; the registry's checks do not read it |
| `kit/template/` | The app template FormAnything's New makes apps from, with a Python engine |
| `kit/stacks/` | What the Python, Go, Rust and Web kits lay over the template |
| `schema/submission.schema.json` | An exact copy of `kit/schema/submission.schema.json`, kept so its path still answers |

## Which copy this is

FormAnything 0.14.0's, with 538 files. The SHA-256 of `kit/kit.sha256` begins `4ed5e0cb1778`; the hash is what `tools/check_kit.py` checks.

## Updating the kit

1. Change the contract, schemas, tools or template in FormAnything's `kit/`, with its `kit.sha256` in the same commit, and release FormAnything.
2. Copy every file FormAnything's git lists under `kit/` at that release over this repository's `kit/`, whole, with `cp`, the hash list included.
3. Copy `kit/schema/submission.schema.json` to `schema/`.
4. Run `python3 -I tools/check_kit.py` and the checks on every submission.
5. Name FormAnything's version, and the first twelve characters of the SHA-256 of `kit/kit.sha256`, in the commit, the pull request and `NOTICE.md`. Never name a FormAnything commit hash: signing on push changes it. Nothing else changes in that commit.

`verify` and `self-check` both run `tools/check_kit.py` first; a red kit step is never the submitter's to fix.

Related: [[Checks]] · [[How-Other-Repos-Use-It]] · [[Development-Workflow]]
