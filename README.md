<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/registry-icon-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/registry-icon-light.png">
    <img src="assets/registry-icon-dark.png" width="128" height="128" alt="FormAnything Registry icon: FormAnything's ribbon folded into a letter A, violet to coral">
  </picture>
</p>

# FormAnything Registry

The public gate for whole apps in the Form family. Anyone can propose an app here by pull request: the proposal is
a small folder under `submissions/<id>/` that points at a public repository and one commit of it. Tools check the
folder and the repository, the owners review the app, and an approved app is handed to formcompiler, FormPortal and
formadaptor, which build it, list it and describe it to agents the way they do for every Form app.

Nothing here builds a release, signs anything or holds a signing key; formcompiler stays the only place a Form app
is built and released. The repository is open for submissions: all eight checks run, on GitHub and on an owner's
machine, and FormAnything's Submit step runs the same checks before the pull request exists. No app has been approved
yet, so `registry/approved.json` is empty.

## How an app gets in

1. Someone makes the app. FormAnything, the family's app studio, makes a new app from its template and keeps it
   within the Form App Contract; an app made by hand must keep the same contract.
2. They open a pull request that adds `submissions/<id>/` (see [SUBMITTING.md](SUBMITTING.md), or use FormAnything's
   Submit step, which writes the folder and runs the same checks).
3. The `verify` workflow runs `tools/check.py --changed` and posts its report as the job summary. Each of the eight
   checks in [POLICY.md](POLICY.md) must pass. The checks read the submission and the repository at the pinned
   commit; they never run anything from either.
4. The owners, `@nodemode-ai` and `@gbarnai`, read the app and its clean-room statement and try it. Both are code
   owners, so nothing merges without one of them. When it is worth trying on all three systems, an owner starts the
   `candidate` workflow, which builds the pinned commit unsigned with the app's own launcher on macOS, Windows and
   Linux, with no secrets, and keeps the installers for seven days. For an open pull request, the owner gives the
   workflow its number, and it takes only the `submission.json` from it ([docs/REVIEWING.md](docs/REVIEWING.md)).
5. An owner approves. Before merging, on the pull request's branch, the owner runs `tools/handoff.py <id>`, which
   writes the files the family needs and the app's approved row, and adds that row to `registry/approved.json` in
   the same pull request. Then the owner merges.
6. nodemode-dev forks the app's repository (an app already in nodemode-dev is its own origin and is not forked), and
   an owner opens the three pull requests from the hand-off's files. formcompiler builds the fork and drafts a
   release; an owner publishes it, and FormPortal offers the app from its next catalogue refresh.

[SUBMITTING.md](SUBMITTING.md) says what happens to the app and its author after approval.

## What "approved" means

An app is approved when, and only when, a code owner merged its submission and its line is in
`registry/approved.json`. It says the repository at the recorded commit passed every check in [POLICY.md](POLICY.md),
that an owner read it against the standards in the same file and found it fit to be built with the Form family, and
that this commit, forked into nodemode-dev or already there, is what formcompiler builds first. It is not a promise
that the app has no bugs, nor an approval of later versions, which are pull requests to the fork and reviewed there.
The author keeps their copyright and their repository and is credited by name wherever the app is listed; whether
the app's code may be copied into other Form apps is for its licence to say.

## Where an approved app goes

| What the hand-off writes | Where it goes |
|---|---|
| `formcompiler/apps/<id>.json` | formcompiler's registry, with the repository set to the fork |
| `formportal/catalog/products-row.json` | a row of FormPortal's catalogue |
| `formportal/design/app-hue.json` | the app's hue, for FormPortal's `design/app-hues.json`, when its products row names one |
| `formadaptor/spec/ids-row.json` | a row of formadaptor's `spec/ids.json` |
| the approved row | `registry/approved.json` here: id, fork, forked, origin, commit, version, approver, date and the hand-off's record |
| three pull request texts | one for each of formcompiler, FormPortal and formadaptor |

The hand-off writes into `dist/handoff/<id>/` and changes nothing else; `--preview <dir>` writes only the family's
files. Blocked ids and versions are never approved ([`registry/blocklist.json`](registry/blocklist.json),
[SECURITY.md](SECURITY.md)).

## Layout

```
submissions/<id>/                 one proposed app: submission.json, README.md, PROVENANCE.md, CHANGELOG.md, one screenshot
kit/                              the Form App Contract kit, an unchanged copy of FormAnything's kit/
kit/kit.sha256                    the SHA-256 of every file of that copy
schema/submission.schema.json     the shape of submission.json, an exact copy of kit/schema/submission.schema.json
registry/approved.json            every approved app
registry/licences.json            the eight accepted licences; another is marked for the owners' decision
registry/blocklist.json           ids and versions that are refused
tools/check_kit.py                fails when the kit copy or the schema copy differs from kit/kit.sha256
tools/check.py                    the eight checks of POLICY.md, one report
tools/registry.py                 the helpers the tools share: licence list, block list, name rules
tools/handoff.py                  the files and pull request texts for an approved app, into dist/handoff/<id>/
.github/workflows/verify.yml      the checks on every pull request, read-only
.github/workflows/candidate.yml   an unsigned build of one submission, started only by an owner
.github/workflows/self-check.yml  the registry's own consistency, on every push
docs/REVIEWING.md                 the owners' checklist for a submission
```

A submission holds no app source. The app's code stays in its own repository, and the commit pin makes the review
exact.

## Tools

```sh
pip install -r tools/requirements.txt
for r in formcompiler formadaptor formportal; do git clone --depth 1 "https://github.com/nodemode-dev/$r.git" "../$r"; done
F="--formcompiler ../formcompiler --formadaptor ../formadaptor --formportal ../formportal"
python3 tools/check.py $F submissions/<id>    # one submission
python3 tools/check.py $F --changed           # what this branch changes against origin/main (--base to change)
python3 tools/check.py $F --all               # every submission
python3 tools/check_kit.py                    # the kit copy against kit/kit.sha256
python3 tools/handoff.py <id>                 # dist/handoff/<id>/: the family's files, the approved row, three pull request texts
python3 tools/handoff.py <id> --preview <dir> # only the family's files, into a new or empty <dir>
```

The checks read files only, so Python 3.12, git and the one pinned package are all they need. The report names each
check and, for a failure, the rule, the file and the line; it exits 0 only when every check passed, and
`--markdown <file>` writes it as markdown too. `--source <checkout>` reads the app from a local clone instead of
GitHub, for a repository that is still private ([docs/REVIEWING.md](docs/REVIEWING.md#a-private-app)). Check 4
runs formcompiler's own `scripts/registry.py check` on the proposed entry in a temporary copy, and checks 4 and 7
read what formcompiler, formadaptor and FormPortal already hold; without `--formcompiler` they report NOT RUN, and a
NOT RUN, like a family check that crashes, fails the run. Check 3 runs the kit's own checker,
`python3 -I kit/tools/formapp.py validate <folder> --json`, from the copy in `kit/`.

FormAnything's Submit step calls `handoff.py` with `--preview`, `--folder`, `--source` and `--formcompiler`, and
`check.py` with `--json`, `--source` and `--markdown`: these options are an interface another repository depends
on, and change only together with FormAnything (agent rule 14 in [CLAUDE.md](CLAUDE.md)).

## The kit copy

`kit/` is FormAnything's `kit/` at one commit, copied whole and never edited here, so the checks judge every app by
a fixed copy that a pull request cannot quietly change. The kit's submission schema is the authority for
`submission.json`; `schema/submission.schema.json` is the same file, kept so its path still answers. To update the
kit, change it in FormAnything first, where its `kit.sha256` is written in the same commit; then copy every file
FormAnything's git lists under `kit/` at that commit over this repository's `kit/`, copy
`kit/schema/submission.schema.json` to `schema/`, run `tools/check_kit.py` and the checks, and name FormAnything's
version and the first twelve characters of the SHA-256 of `kit/kit.sha256` in the pull request. Today's copy is
FormAnything 0.14.0's ([NOTICE.md](NOTICE.md)).

## Contributing

Most contributions are apps: add yours as `submissions/<id>/` in a pull request ([SUBMITTING.md](SUBMITTING.md),
[POLICY.md](POLICY.md)). Changes to the registry's own tools, workflows and documents are welcome too, with more
care, and changes to the contract go to FormAnything's kit first. [CONTRIBUTING.md](CONTRIBUTING.md) says which is
which, [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) how we treat each other, and [SECURITY.md](SECURITY.md) how to report
a harmful app or a weakness in the checks privately. Agents: [CLAUDE.md](CLAUDE.md), [AGENTS.md](AGENTS.md).

## Licence

The registry's own files are under the Apache License 2.0 ([LICENSE](LICENSE)). Copyright 2026 NodeAgentc, Inc.
Each submitted app keeps its own licence in its own repository.
