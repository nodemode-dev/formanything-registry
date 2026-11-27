# Changelog

## v0.4.0 · 2026-11-26

The owners' six answers about the gate are written into the documents and, where a machine can check them, enforced. The kit is copied again from FormAnything's 0.4.0 kit. The repository is still private until 13 December 2026 and holds no submission yet.

- The hand-off runs before the merge, with the approved row in the same pull request. The hand-off writes a record into the row; a row without its record, or one written for another commit or version, is refused, and `--changed` refuses an approved row whose submission is not in the same change.
- Any GitHub account may submit, organisations included. The report notes when the credited login is not the repository's owner and whether the owner is an organisation; `origin.login` names a person, since an organisation cannot be made a maintainer of the fork.
- Every direct dependency needs a NOTICE row, build tools included. A dependency counts as noticed only when a row or list item names it (a name inside a licence cell no longer counts), each finding names the dependency, its section and its file, and manifests are read within size bounds.
- Symbolic links in a submitted app are never followed, and a link whose target leaves the app refuses the submission.
- A submission folder holds the four files and one screenshot; anything else is refused by name. The screenshot is judged by its first bytes (PNG, JPEG or WebP), its name must match its type, and it is at most 5 MiB.
- The accepted licences are the eight rows of `registry/licences.json`. A licence outside the list is marked for the owners' decision instead of refused, and the report now lists such points apart from its notes.
- `kit/`: 259 files and `kit.sha256` taken whole from the committed bytes of FormAnything 0.4.0's kit. The copy is named by what it holds, not by a commit: the SHA-256 of `kit/kit.sha256` begins `57c6ecd018ec`, and the same file in FormAnything 0.4.0 gives the same value. A commit hash would not survive, because the owner signs every commit when pushing and signing changes its hash; the hashes the 0.2.0 and 0.3.0 entries below name are therefore not in FormAnything's history. The contract's clause 8.1 now marks an unlisted licence instead of refusing it, clauses 6.17 to 6.20 say what an app's dock offers per agent program, and the template carries the dock for Claude Code, Codex, Cursor and Antigravity with its launcher arms. `NOTICE.md` and the agent rules name the copy the same way.
- Run for this version: `tools/check_kit.py`, the tools compiled, `tools/registry.py check` and `tools/check.py --all` here (all exit 0); the eight checks on a throwaway FormBlocks submission at FormBlocks' 0.4.0 release commit, read with `--source` and formcompiler, formadaptor and formportal checkouts (all eight pass); hostile cases under `/tmp` for each new rule (an extra file, a wrong-typed and an oversized screenshot, links to outside paths, dependencies with no row, a hand-off out of order), each refused with a sentence that says what to do.
- Not run for this version: the three workflows on GitHub; the account type read from GitHub's API, which answers 403 from the build machine and was exercised with a stubbed answer; a fetch of FormBlocks from GitHub, which is private until 13 December.

## v0.3.0 · 2026-11-26

The Form App Contract kit is copied again from FormAnything's 0.3.0 kit, final at commit 149c4c1. The repository is still private until 13 December 2026 and holds no submission yet.

- `kit/`: 246 files and `kit.sha256` taken whole from the committed bytes of FormAnything 149c4c1; the ones that changed are `CONTRACT.md`, the kit's `HASHOUT_LOG.md`, `tools/formapp.py` and `kit.sha256`. Clause 1.5 (a SHOULD that looks for the template's names in an app made from it) now exempts a repository that carries `kit/template/`, as FormStarter already was; before, FormAnything itself reported 43 files under that clause. The template's batch files were copied again too, but git stores the same content for them here, so only the four files above are in the commits. `schema/submission.schema.json` is still the kit's copy, unchanged. `NOTICE.md` names 149c4c1.
- Run for this version: `tools/check_kit.py` and `tools/registry.py check` here, `tools/check.py --changed --base main` (no submission changed, all passed), `check_kit.py` and the kit's `kit_hashes.py --check` in a fresh clone under `/tmp` (all exit 0), and the eight checks on a throwaway FormBlocks submission read with `--source` and formcompiler, formadaptor and formportal checkouts: checks 1, 2, 3, 5, 6, 7 and 8 pass; check 4 fails because FormBlocks' `src-tauri/tauri.conf.json` still says 0.2.0 at the commit read while the submission says 0.3.0.
- Not run for this version: the three workflows on GitHub, and a fetch of FormBlocks from GitHub, which is private until 13 December.

## v0.2.0 · 2026-11-26

The Form App Contract kit is in, so all eight checks run. The repository is still private until 13 December 2026 and holds no submission yet.

- `kit/`: FormAnything's Form App Contract kit copied unchanged from its 0.2.0 kit (first taken at commit b8ce07e, then again at 46462da when the kit was final), 246 files and `kit.sha256`: the contract, its four schemas, `formapp.py`, `kit_hashes.py` and the app template. It is never edited here; it is changed in FormAnything and copied again whole.
- `tools/check_kit.py` fails, naming the file, when the kit copy differs from `kit/kit.sha256` or `schema/submission.schema.json` is not the kit's. It runs the kit's own hash tool, which reads CR LF as LF in `.bat`, `.cmd` and `.ps1` files, so a checkout that writes the template's batch files with CR LF still matches. `verify` and `self-check` run it first.
- Check 3 runs `kit/tools/formapp.py validate <folder> --json` and reads the report the kit's report schema describes: each broken MUST clause is a line with the clause, its rule, the file and the line; SHOULD clauses are notes and the clauses left to people are listed for the owners. `--allow-missing-kit` only matters in a copy of the tools without `kit/`.
- The kit's `schema/submission.schema.json` is the authority for `submission.json`, and `schema/submission.schema.json` is its exact copy: `origin` now carries the author's `login` and the `fork` name in place of `author_url`, `minimum_os` names all three systems and `summary` is at most 160 characters. Shape keeps two registry rules on top: a released version with no suffix, and a fork named after the submitted repository. The hand-off credits the author by login.
- The app's tree is written out with its executable bits, so the contract's launcher clause can hold.
- The documents say check 3 runs and how the kit copy is updated; `NOTICE.md` lists the kit, the template's fonts (OFL-1.1) and the family's dock module; `CLAUDE.md` forbids editing `kit/`.
- Run for this version: `python3 -I kit/tools/kit_hashes.py --check` and `tools/check_kit.py` here (246 files match), `check_kit.py` and the kit's `kit_hashes.py --check` in a fresh clone, the eight checks on a throwaway FormBlocks submission read with `--source` and formcompiler, formadaptor and formportal checkouts while FormBlocks 0.2.0 was still being built (checks 1, 2, 3, 4, 6, 7 and 8 pass; check 5 failed first because FormBlocks' `NOTICE.md` named none of its dependencies, and at the last run only for a missing `tauri-build` row), check 3 on a copy with `.mcp.json` removed (fails at clause 6.1), and `tools/handoff.py`, whose entry formcompiler's `scripts/registry.py check` accepted in a copy of formcompiler under `/tmp`.
- Not run for this version: the three workflows on GitHub, and a fetch of FormBlocks from GitHub, which is private until 13 December.

## v0.1.0 · 2026-11-26

The first version: the rules, the submission format, the checker and the workflows. The repository is private until 13 December 2026 and holds no submission yet.

- The written rules. `README.md` says what the registry is and how an app gets in; `POLICY.md` has the eight machine checks (Shape, Repository, The Form App Contract, The proposed registry entry, Dependencies, Refusals, Names, Block list) and the standards the owners review; `SUBMITTING.md` describes the `submissions/<id>/` folder field by field and what happens after approval; `docs/REVIEWING.md` is the owners' checklist.
- After approval nodemode-dev forks the app's repository and formcompiler builds the fork. The original repository and its author are credited, later updates are pull requests to the fork, and the author becomes a maintainer of that one repository. A `submission.json` carries the `origin` to credit.
- `schema/submission.schema.json`: the `formanything-submission` format, version 1.
- `tools/check.py` runs the eight checks on one submission, on the changed ones (`--changed`) or on all (`--all`). It reads the app's repository at the pinned commit and never executes anything from it. What it reads is bounded in time and size, and symbolic links under `submissions/` are refused.
- `tools/handoff.py` writes, for an approved submission, the files formcompiler, formportal and formadaptor need, with the text of each pull request.
- `registry/licences.json` lists the eight licences a submission may use; `registry/blocklist.json` and `registry/approved.json` start empty.
- Workflows: `verify` on every pull request, with a read-only token and no secrets; `self-check` on push; `candidate`, started only by an owner, builds a submission's pinned commit unsigned on macOS, Windows and Linux.
- Not in this version: the copy of the Form App Contract kit. Until it is vendored in 0.2.0, check 3 reports that it did not run and a submission's run fails; `verify` is kept strict on purpose.
- Not run for this version: the three workflows on GitHub, and check 4 against a live formcompiler from inside a workflow. The checker and the hand-off tool were run locally on a throwaway submission that pointed at a released family app.
