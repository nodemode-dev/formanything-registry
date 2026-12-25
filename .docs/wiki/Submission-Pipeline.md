# Submission pipeline

How one app moves from a pull request here to a release built by formcompiler. The person-facing version is `SUBMITTING.md`; the owners' checklist is `docs/REVIEWING.md`.

## The stages

| Stage | Who | What happens | Where |
|---|---|---|---|
| 1. Make | The author | The app is made with FormAnything's template (or by hand) and keeps the Form App Contract | The author's repository |
| 2. Propose | The author, or FormAnything's Submit step | A pull request adds `submissions/<id>/`: submission.json, README.md, PROVENANCE.md, CHANGELOG.md and one screenshot | This repository |
| 3. Check | The `verify` workflow | `tools/check_kit.py`, `tools/registry.py check`, then `tools/check.py --changed` with formcompiler, formadaptor and FormPortal cloned at run time; the report is the job summary | `.github/workflows/verify.yml` |
| 4. Review | `@nodemode-ai` or `@gbarnai` (code owners) | Read the app at the pinned commit and its clean-room statement against `POLICY.md` | `docs/REVIEWING.md` |
| 5. Try | An owner | Starts the `candidate` workflow: the pinned commit built unsigned with the app's own launcher on macOS, Windows and Linux, no secrets, installers kept seven days; for an open pull request, its number goes in `pull_request` and only its `submission.json` is taken | `.github/workflows/candidate.yml` |
| 6. Approve | An owner | On the pull request's branch, runs `tools/handoff.py <id>`, adds the approved row to `registry/approved.json` in the same pull request, and merges with a merge commit | `tools/handoff.py` |
| 7. Fork | nodemode-dev | Forks the app's repository to `nodemode-dev/<repo>`; an app already in nodemode-dev is its own origin and is not forked | GitHub |
| 8. List | An owner | Opens three pull requests from the hand-off's files: formcompiler's `apps/<id>.json`, FormPortal's products row (and hue), formadaptor's ids row | formcompiler, FormPortal, formadaptor |
| 9. Build | formcompiler | Builds the fork, signs and drafts a release; an owner publishes it, and FormPortal offers the app from its next catalogue refresh | formcompiler |

## Rules that hold at every stage

- The checks read files only: nothing from a submission or its repository is installed, built, imported or run by `tools/check.py` or `verify`, and `verify` never uses `pull_request_target`.
- A build of a submission happens only in `candidate`, started by an owner, with no secrets and a read-only token.
- A failing app is fixed in its own repository at a new commit; a check is never weakened to let an app in.
- "Approved" means a code owner merged the submission and its row is in `registry/approved.json`, for that commit only. Later versions are pull requests to the fork, reviewed there.
- Blocked ids and versions (`registry/blocklist.json`) are never approved.

## A private repository

An app already in nodemode-dev may stay private until its release. `verify` cannot read it (check 2 fails with `repository.access`, checks 3 to 6 report NOT RUN), so an owner reads it from a local clone with `--source` and posts that report in the pull request; after the repository is public, re-running `verify` reads it with no file changed. `self-check` turns red at check 2 for a merged private submission until then. See `docs/REVIEWING.md`, "A private app".

## After approval

Updates are pull requests to the fork with a raised version and a CHANGELOG entry; this repository sees the app again only when what the submission says changes (name, kind, summary, identifier, licence). Before approval, an author withdraws by closing the pull request.

Related: [[Checks]] · [[Tools]] · [[How-Other-Repos-Use-It]]
