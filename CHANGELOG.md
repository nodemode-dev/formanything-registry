# Changelog

## v0.14.1 · 2026-12-28

Fixes to checks 4, 5 and 7, and a candidate build that can take a submission straight from an open pull request. The kit copy is unchanged: FormAnything 0.14.0's.

- Check 5 judges an app's dependencies by what really comes from outside: a crate in the app's own folder is no longer reported, Go requirements are read, and Python requirements pinned with hashes count as pinned.
- Check 7 covers only the family entries of the repository an approved row names, and `--changed` reads the approved list from the base branch and no longer skips files with non-ASCII names. Another vendor's name is matched as a whole word; its letters inside a longer word are a point for the owners to decide.
- Check 4 tells the owners when an entry's Linux package list leaves out WebKitGTK, and the build adds such a list to the default one instead of replacing it.
- The `candidate` build accepts `go.mod` as an entry's Go version. Given the number of an open pull request, it takes the tools from `main` and only `submission.json` from the pull request.
- The contributing page links the organization's page on credit for your work, and the pull request template says how your commits are credited.
- Run for this version: `tools/check_kit.py` (538 files match), `tools/registry.py check` (0 problems) and the tools compile. While the fixes were made: all eight checks on a new app from each of the four kits, and `actionlint` on the workflows. Not run: the workflows on GitHub, and a Linux build.

## v0.14.0 · 2026-12-21

FormAnything 0.14.0's kit, which makes apps with a Python, Go, Rust or Web engine, and a candidate build that is ready for them.

- The kit copy is FormAnything 0.14.0's: 538 files; the SHA-256 of `kit/kit.sha256` begins `4ed5e0cb1778`. It brings the three new kits, the fix for a summary with an apostrophe, a quotation mark or a backslash in it, and the family's menus, settings window, side panel, key storage and `run mcp`.
- The `candidate` build installs the Go version an app's entry asks for. Before, only Node, Python and Rust were passed on.
- The `candidate` build takes its Linux packages from the fastest mirror it measures, through formcompiler's `linux-packages` action.
- Run for this version: `tools/check_kit.py` (538 files match), `tools/registry.py check` (0 problems), the tools compile, `actionlint` on the workflows, and the kit's checker on one new app of each kind (0 MUST clauses failed). Not run: the workflows on GitHub, and a whole submission of a Go, Rust or Web app.

## v0.12.1 · 2026-12-14

A note in check 2 for a credit that still names the kit template's holder. The version follows FormAnything's, whose 0.12.0 and 0.12.1 changed nothing in the kit: the kit copy is still the one whose `kit/kit.sha256` begins `992d5bc6b237`.

- Check 2 adds a note for the owners' review when a submission credits NodeAgentc, Inc., the name the kit's template is written with, for a repository that is not in nodemode-dev. An app made with FormAnything's New starts with that name in its notice, and a person who changed nothing there was credited wrongly while all eight checks passed. It is a note, not a failure: nothing that passed before fails now.
- The reviewing guide says what to do with the note, and the submitting guide's `author` row says to give your own name. FormAnything 0.12.1's Submit asks for it.
- Run for this version: `tools/check_kit.py` (291 files match), `tools/registry.py check` (0 problems), the tools compile, the self-check workflow's steps on this computer, and an app made with FormAnything's New taken through its Submit step against these tools, with formcompiler, formadaptor and FormPortal beside it: all eight checks passed, with the note when the credit was the template's and without it when it was a person's.

## v0.11.1 · 2026-12-14

A fix to check 4 and the hand-off, FormAnything 0.11.1's kit, and the README laid out as form.ext-registry's.

- Check 4 and the hand-off ran formcompiler's own registry check on a copy holding only `scripts/registry.py`, which since formcompiler 0.33 imports `stage` from beside it: the check stopped at an import error while check 4 passed and the hand-off said it accepts. Both now copy every `.py` of formcompiler's `scripts/`, and a check that crashes fails check 4 and refuses in the hand-off.
- The kit copy is FormAnything 0.11.1's: the template's README in the family's structure, and `new` choosing the hue from every free colour by the id. The SHA-256 of `kit/kit.sha256` now begins `992d5bc6b237`. No clause changed.
- The README follows form.ext-registry's, with the registry's icon at its head (FormAnything's art, dark and light, in `assets/`, named in `NOTICE.md`), and says the registry is open for submissions.
- Run for this version: `tools/check_kit.py` (291 files match), `tools/registry.py check` (0 problems), the tools compile, `tools/check.py --all`, every JSON file well formed, the dash scan; and an app made with FormAnything's 0.11 kit taken through its Submit step against these tools, with formcompiler and FormPortal beside it: all eight checks passed, check 4 ran formcompiler's check, and the hand-off's preview wrote its four files.

## v0.11.0 · 2026-12-14

The kit is copied again, from FormAnything 0.11.0, the studio's first release: apps made from its template now look and work like the family's from their first boot, and the checks learn the one new field a made app proposes, its hue. The version follows FormAnything's; there was no registry 0.10.0, because FormAnything 0.10.0's kit reached this repository only as part of 0.11.0's. The repository holds no submission yet.

- The kit copy is FormAnything 0.11.0's: 292 files; the SHA-256 of `kit/kit.sha256` begins `59f70c02ea16`. It brings the window and agent keys of FormAnything's MCP fixes (kit fix window-authority), the FormAI suite release in the template (finder 1.2.0, dock 2.3.1 with Grok and Install buttons, the Windows start rules, the installer hooks, Wayland and the desktop entry, interface size), the family's 26 themes with FORM-DARK and the app's own hue, and the family's shell: menu bar, sidebar, Home, Commands, Help, About and Preferences.
- New in the kit: `kit/family.json`, the family's ids, names, hues and default ports; `formapp.py new` refuses an id, hue or port listed there and picks free ones, and gives each app a kind of its own, never `starter`. Nine new SHOULD clauses (1.6, 1.7, 4.19 to 4.23, 6.21, 6.22) and thirteen new kit fixes. No MUST clause was added: the contract stays at version 1, and a submission that passed check 3 before still passes it.
- Check 4: a products row's `hue`, which the kit's row schema now names and FormPortal keeps apart in `design/app-hues.json`, is set aside before FormPortal's products schema reads the row. A hue that is not `#rrggbb` in lower case is refused; one another app has in FormPortal's file is marked for the owners' decision. `POLICY.md` says so.
- The hand-off writes the hue as a fourth file, `formportal/design/app-hue.json`, part of its record, keeps it out of FormPortal's products row and names the line in the FormPortal pull request text.
- `docs/REVIEWING.md` points an owner at the new SHOULD notes for whether an app looks and works like the family; `NOTICE.md` names the new kit copy and the dock module 2.3.1.
- Run for this version: `tools/check_kit.py` (291 files match, the submission schema is the kit's), `tools/registry.py check` (0 problems), the tools compile, `tools/check.py --all` (no submission yet); `diff -rq` of the registry's `kit/` against FormAnything 0.11.0's committed kit (identical); the new kit's checker on an app made with FormAnything 0.11.0 and on FormLingo 0.12.1, each 0 MUST failed and 0 SHOULD not held; the hand-off's row and hue functions and check 4's hue rule on a made app's tree and on FormPortal's hues (FormLingo's hue marked as taken, an upper-case hue refused).
- Not run for this version: any workflow on GitHub, the candidate build, a whole hand-off of a real submission, and any real answer from GitHub's API.

## v0.9.0 · 2026-11-28

The kit is copied again, from FormAnything 0.9.0, the version that came out of the first app made whole with FormAnything. Nothing else changes: the checks, the policy and the submission schema are as they were at 0.7.0. The version follows FormAnything's, whose kit it carries; there was no registry 0.8.0, because FormAnything 0.8.0 left the kit unchanged. The repository holds no submission yet.

- The kit copy is FormAnything 0.9.0's: 272 files; the SHA-256 of `kit/kit.sha256` begins `aca420428362`. It brings the template's fixes: on a Mac the window keeps the corner of its buttons free from the first paint; the command line says so when the engine it reaches serves another data folder or is older than the code; a window-only command is refused before any question; the approval question names the command and its arguments; the palette shows a read-only command's answer; a made app's rules open with its own summary and use whoever made it as the author; the kit names no other app of the same kind.
- New in the kit: `kit/fixes.json`, the template's fixes with what a person sees, how to bring an app up to each and a probe for its absence. The registry's checks do not read it.
- The contract, its clauses, the checker, the schemas and the submission schema are unchanged; no MUST clause was added.
- Run for this version: `tools/check_kit.py` (271 files match, the submission schema is the kit's), `tools/registry.py check` (0 problems), the tools compile, every JSON file of the registry is well formed, `tools/check.py --all` (no submission yet); `diff -rq` of the registry's `kit/` against FormAnything 0.9.0's committed kit (identical); the new kit's checker on FormBlocks 0.7.0 and on an app made with FormAnything 0.7.0, each 0 MUST failed.
- Not run for this version: any workflow on GitHub, the candidate build, and any real answer from GitHub's API.

## v0.7.0 · 2026-11-28

The version the first submission meets. Every refusal now ends with what to do, the checks read a long changelog the way markdown does, and the kit is copied again from FormAnything's 0.7.0 kit. The repository holds no submission yet.

- Every refusal of `tools/check.py` ends with what to do next. A commit that is not forty hexadecimal characters and a repository address that is malformed each get a sentence saying what to write; an address ending in `.git` or holding `..` is refused.
- Check 4 finds the changelog's version heading the way markdown reads headings, so an indented heading, a heading with a date after the version or one with a leading `v` are all found, and when none is found the report says what heading it wants.
- New rule, in check 6 and in `POLICY.md`: an archive file in the submitted tree (a zip, tar, gzip, 7z or the like, or a package such as a wheel) is refused, since nobody can review what is inside. This is for the owners to confirm: it is a rule the first plan did not have.
- The hand-off no longer writes an empty Windows minimum into FormPortal's row when the app's own row leaves it empty, and it refuses a pasted approved row that differs from the row it writes itself. An id listed twice in the approved list is refused.
- When GitHub's API gives no answer about an account, the report says plainly what is not known: a note for a repository in nodemode-dev, a point for the owners' decision for any other. A real answer from the API has still not been seen.
- A private app: `docs/REVIEWING.md`, `POLICY.md`, `SUBMITTING.md` and `SECURITY.md` give both of the owners' paths and choose neither: run the checks locally with `--source` on a clean clone at the submitted commit and paste the markdown report, or let the pull request wait until the repository is public. `SECURITY.md` names the `candidate` environment, with both owners as required reviewers, as needed before the first candidate build.
- The kit copy is FormAnything 0.7.0's: 269 files; the SHA-256 of `kit/kit.sha256` begins `e151162cdab3`. It brings a made app's port-clash sentence, the template's Mac keys and token colours, and clearer explanations in the checker, with no new MUST clause. The submission schema is unchanged.
- The options and report fields FormAnything's Submit depends on are unchanged.
- Run for this version: `tools/check_kit.py`, `tools/registry.py check` and `tools/check.py --all`, all passing; the eight checks on a throwaway FormBlocks submission naming FormBlocks' 0.7.0 release commit, with its real changelog and screenshot, read with `--source` and the three family checkouts: all eight pass; the whole registry side of a first submission in a scratch copy, with and without `--source` (checks, JSON and markdown reports, the hand-off's preview and its real run, formcompiler's own registry check, formadaptor's `ids --check` and FormPortal's schema check on the written entries); sixteen changelog forms, thirty-three hostile submissions and eleven approved-row cases, each answered as it should be.
- Not run for this version: any workflow on GitHub, the candidate build, and any real answer from GitHub's API.

## v0.6.0 · 2026-11-27

This version gets the registry ready for its first submission: an owner can check a private app from a local checkout and paste the report, the hand-off can be previewed, and the kit is copied again from FormAnything's 0.6.0 kit. The repository is still private until 13 December 2026 and holds no submission yet.

- Checking from a local checkout: `tools/check.py <folder> --source <checkout>` now refuses a checkout that is not at the submitted commit or that has uncommitted changes to tracked files, and the report says the app was read from a local checkout, which one and at which commit. Untracked files only get a note.
- When a repository cannot be fetched, check 2 says which case it was: the repository could not be read (it does not exist or is private), the commit is not in it, or the network failed. `docs/REVIEWING.md` has a section, "A private app", on what the workflows can and cannot do for one; no workflow gained a token or a permission.
- A report names what judged it: the registry's commit, the kit copy by FormAnything's version and hash list, and the family checkouts' commits.
- `--markdown` writes the report as markdown, with the home folder shown as `~`, ready to paste into a pull request. `verify` and `self-check` show it in their job summary.
- Check 4 holds the proposed entry's and FormPortal row's minimum systems to the submission, and the hand-off gives FormPortal's row every minimum system the submission names (glibc 2.35 was missing).
- Check 7 counts an in-organisation app's own entries in the family checkouts as its own, where it used to report its names as taken.
- The hand-off: `tools/handoff.py --preview <folder>` writes the three family files into a folder and changes nothing else; a local checkout is held to the submitted commit; the pull request texts credit by name and login and say what each pull request holds and how it is checked.
- `docs/REVIEWING.md` gains "The first submission", the order of the day on the registry's side. `POLICY.md`, `SUBMITTING.md`, the README and the pull request template are brought into step, and the README's Status says what the registry holds now.
- The options `--preview`, `--folder`, `--source` and `--formcompiler`, the report's fields and the pull request template's line prefixes are called and filled by FormAnything's Submit step. They are recorded as an interface another repository depends on.
- `kit/`: 269 files and `kit.sha256` taken whole from FormAnything 0.6.0's kit; the SHA-256 of `kit/kit.sha256` begins `21c249c98a7c`. The kit's checker gains `validate --explain` and an `explain` object per failed clause, nine clauses are worded more clearly with no new MUST, and the template's desktop shell, freeze and window have the fixes this version's builds turned up.
- Run for this version: `tools/check_kit.py`, `tools/registry.py check` and `tools/check.py --all` here (all exit 0); the eight checks on a throwaway FormBlocks submission at FormBlocks' 0.6.0 release commit, read with `--source` and formcompiler, formadaptor and formportal checkouts (all eight pass); the whole registry side of a first submission in a scratch copy: the checks, the markdown report, the hand-off, formcompiler's own registry check ("38 valid"), formadaptor's `ids --check` and FormPortal's schema check on the written entries; hostile cases (a checkout at another commit, a changed tree, a submission from another owner crediting a nodemode-dev repository), each refused.
- Not run for this version: the three workflows on GitHub by us (`candidate.yml` has not run and needs its environment); the account type read from GitHub's API (the address was not reachable from the build machine); a fetch of FormBlocks from GitHub, which is private until 13 December.

## v0.5.0 · 2026-11-27

The fork rule now says what holds for an app that already lives in nodemode-dev, a bridge the kit made useless is gone, and the kit is copied again from FormAnything's 0.5.0 kit. The repository is still private until 13 December 2026 and holds no submission yet.

- An app already in nodemode-dev is not forked. When the owner of the submitted repository is nodemode-dev, the repository is its own origin and is what formcompiler builds, the author is still credited, the hand-off's pull request texts say "already in the organisation" instead of describing a fork, and the approved row records `forked: false`. `POLICY.md`, `SUBMITTING.md`, `docs/REVIEWING.md`, the README and the pull request template say so.
- A new Shape rule closes the gap that came with it: an `origin.repository` in nodemode-dev must be the submitted repository, so a submission from another owner cannot name a nodemode-dev repository as its origin and have nothing forked.
- The self-check compares an approved row's repository and `forked` with the submission it belongs to.
- The clause 8.1 bridge in `tools/check.py` is removed. It moved a clause 8.1 failure into the owners' decisions, and since the 0.4.0 kit an unlisted licence no longer fails that clause. Check 3 now shows each point the kit's own report marks for the owners as a decision; the checker had not been reading that list.
- `docs/REVIEWING.md` says `candidate` needs an environment named `candidate` with required reviewers before its first run.
- `kit/`: 268 files and `kit.sha256` taken whole from FormAnything 0.5.0's kit; the SHA-256 of `kit/kit.sha256` begins `807bb0e94b24`. The kit's `new` takes a licence choice and carries the standard texts it writes under `kit/licences/` (`NOTICE.md` has a row saying they are data and license nothing here); clauses 8.8 and 8.9 say where a made app states its licence; clause 8.1 fails when an unlisted licence's `LICENSE` is still the kit's placeholder; clause 10.5 and `origin.fork` are worded for an app already in nodemode-dev; the template's Windows launch never hands a person's words to the command interpreter, and its desktop shell has the fixes the first Linux desktop builds turned up.
- Run for this version: `tools/check_kit.py`, `tools/registry.py check` and `tools/check.py --all` here (all exit 0); the eight checks on a throwaway FormBlocks submission at FormBlocks' 0.5.0 release commit, read with `--source` and formcompiler, formadaptor and formportal checkouts (all eight pass, with the note that nothing is forked); the hand-off on a throwaway submission into a scratch folder, with formcompiler's own registry check accepting the written entry; hostile cases for the new rule (a submission from another owner crediting a nodemode-dev repository, a credited repository in nodemode-dev that is not the submitted one, a fork name that differs from the repository's, an empty credited login), each refused.
- Not run for this version: the three workflows on GitHub by us (the owner reports that every run so far has passed; `candidate.yml` has not run); the account type read from GitHub's API; a fetch of FormBlocks from GitHub, which is private until 13 December, so without a local source check 2 stops at the fetch.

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
