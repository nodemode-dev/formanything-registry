# Changelog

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
