# FormAnything Registry

The public gate for whole apps in the Form family. Anyone can propose an app here by pull request: the proposal is
a small folder under `submissions/<id>/` that points at a public repository and one commit of it. Tools check the
folder and the repository, the owners `@nodemode-ai` and `@gbarnai` review the app, and an approved app is handed to
formcompiler, FormPortal and formadaptor, which build it, list it and describe it to agents the way they do for
every Form app.

Nothing here builds a release, signs anything or holds a signing key. formcompiler stays the only place a Form app
is built and released. This repository records what was proposed, what was checked and who approved it.

## How an app gets in

1. You make the app. FormAnything, the family's app studio, makes a new app from its template and keeps it within
   the Form App Contract; an app made by hand must keep the same contract.
2. You open a pull request that adds `submissions/<id>/` ([SUBMITTING.md](SUBMITTING.md)). FormAnything's Submit
   step writes the folder and runs the same checks on your machine first.
3. The `verify` workflow runs `tools/check.py --changed` and writes its report into the job summary. Each of the
   eight checks in [POLICY.md](POLICY.md) must pass. The checks read the submission and the repository at the
   pinned commit; they never run anything from either.
4. An owner reads the app and its clean-room statement and tries it. When it is worth trying on all three systems,
   an owner starts the `candidate` workflow, which builds the pinned commit unsigned with the app's own launcher on
   macOS, Windows and Linux, with no secrets, and keeps the installers for seven days.
5. An owner approves and merges. In the same pull request the owner adds the app to `registry/approved.json`: the
   id, the repository, the commit, the version, who approved it and the date.
6. nodemode-dev forks the app's repository. `tools/handoff.py <id>` writes the three files the family needs: the
   app's entry for formcompiler's `apps/`, its row for FormPortal's catalogue and its row for formadaptor's
   `spec/ids.json`. An owner opens those three pull requests.
7. formcompiler builds the fork and drafts a release on it. An owner publishes the release, and FormPortal offers
   the app from its next catalogue refresh.

[SUBMITTING.md](SUBMITTING.md) says what happens to the app and its author after approval.

## What approval means

An app is approved when, and only when, a code owner merged its submission and its line is in
`registry/approved.json`. That says:

- the repository at the recorded commit passed every check in [POLICY.md](POLICY.md);
- an owner read it against the standards in the same file and found it fit to be built with the Form family;
- that commit, forked into nodemode-dev, is what formcompiler builds first, signed in formcompiler's one place.

It does not say:

- that the app has no bugs, or that every later version is approved. Later versions are pull requests to the fork,
  and each is reviewed there before formcompiler builds it.
- that the author's own repository is endorsed. The family ships the forked build only.
- that the app's code may be copied into other Form apps. Its licence decides that, and an app under a copyleft
  licence cannot share code with the Apache-2.0 apps.
- that the app becomes the family's property. The author keeps their copyright and their repository, and is
  credited by name wherever the app is listed.

## Layout

```
submissions/<id>/                 one proposed app: submission.json, README.md, PROVENANCE.md, CHANGELOG.md
schema/submission.schema.json     the shape of submission.json
registry/approved.json            every approved app: id, repository, commit, version, approver, date
registry/licences.json            the licences a submission may declare
registry/blocklist.json           ids and versions that are refused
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

Python 3.12 with the `jsonschema` package. The checks read files only, so Node and Rust are not needed.

```sh
python3 tools/check.py submissions/<id>    # one submission
python3 tools/check.py --changed           # what this branch changes against origin/main
python3 tools/check.py --all               # every submission
python3 tools/handoff.py <id>              # dist/handoff/<id>/: the three files and the three pull request texts
```

The report names each of the eight checks, and for a failure the rule, the file and the line. `check.py` fetches
the repository at the pinned commit into a temporary folder and removes it afterwards; it runs nothing it fetched.
Check 4 clones formcompiler and check 3 reads formadaptor's agent manifest schema at run time, so both are judged
against the live contract and no code of theirs is copied here.
