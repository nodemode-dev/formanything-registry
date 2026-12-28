# The eight checks

`tools/check.py` runs eight checks on each submission folder and prints one report. The rules are written in `POLICY.md`, which is the authority; this page says what each check reads and what it needs, for someone changing the tools.

## The report

Each check passes, fails, or reports NOT RUN. A failure names the rule, the file and the line, and every refusal ends with what to do next. What a check cannot settle by itself (a licence off the list, a hue another app already has, a GPL package in a shipped lock file) is **marked for the owners' decision**: that never fails the check. The run exits 0 only when every check passed; a NOT RUN, like a family check that crashes, fails the run (except check 3 with `--allow-missing-kit`). `--json` prints the report as JSON, and `--markdown FILE` writes it as markdown too.

## What each check reads

| Check | Reads | Needs |
|---|---|---|
| 1. Shape | The submission folder: submission.json against `kit/schema/submission.schema.json`, the version as a release `x.yy.z`, `origin.fork`, the four files and one screenshot (PNG, JPEG or WebP by its first bytes, at most 5 MiB), the CHANGELOG heading for the version | Nothing outside the folder |
| 2. Repository | GitHub: the repository is public and the commit exists; the root `LICENSE` matches the declared SPDX id by the markers in `registry/licences.json`. A credit to the kit template's holder (NodeAgentc, Inc.) outside nodemode-dev is a note (v0.12.1). More than 100000 files or 1 GiB fails | Network, or `--source` |
| 3. The Form App Contract | The kit's own checker, `python3 -I kit/tools/formapp.py validate <folder> --json`, from this repository's copy, against the repository at the commit (a clause 4.11 refusal that rests only on `--hash` values or joined lines in `backend/requirements.txt` is not counted); the app's agents manifest against formadaptor's schema | The kit copy, `--formadaptor` |
| 4. The proposed registry entry | The app's `apps/<id>.json` (with `repository` set to the fork) through formcompiler's own `scripts/registry.py check` in a temporary copy, and the app's products row (apps/products-row.json) through FormPortal's products schema, with the row's `hue` set aside and checked as lower-case `#rrggbb` | `--formcompiler`, `--formportal` |
| 5. Dependencies | Lock files for each toolchain, and a `NOTICE.md` row for every direct dependency of every `package.json`, `requirements*.txt`, `Cargo.toml` and `go.mod` (a crate in the app's own folder needs none); manifests read up to 1 MiB (64 MiB for `package-lock.json`), never installed | The repository |
| 6. Refusals | Secrets by pattern, prebuilt executables and libraries, archives, source lines over 1000 characters, long encoded blobs, links that leave the app | The repository |
| 7. Names | The `id`, `name` and `identifier` are not taken in formcompiler's registry and name no other vendor's product as a word of its own (inside a longer word the owners decide); only `alt_of` may | `--formcompiler`, `--formportal` |
| 8. Block list | The id and version against `registry/blocklist.json` | Nothing outside the repository |

Without `--formcompiler`, checks 4 and 7 report NOT RUN and the run fails.

## Changing a check safely

1. Say why in `tools/HASHOUT_LOG.md` (newest first) in the same commit, and change `POLICY.md` with it.
2. Never make a check install, build, import or run anything from a submission.
3. Run `tools/check.py --all` with the three family checkouts: every existing submission must still pass, or the pull request says which ones change and why.
4. Keep the interface FormAnything's Submit step depends on: `--json`, `--source`, `--markdown`, the three family options, and the JSON report's fields ([[How-Other-Repos-Use-It]]).

Related: [[Tools]] · [[Data-Formats]] · [[Submission-Pipeline]]
