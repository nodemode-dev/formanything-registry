<h1 align="center">FormAnything Registry</h1>

<p align="center">
  <b>The public gate for whole apps in the Form family.</b><br>
  Propose an app by pull request; the tools check it, the owners review it,<br>
  and an approved app is handed to the family to be built, listed and described.
</p>

<p align="center">
  <img alt="version v0.11.0" src="https://img.shields.io/badge/version-v0.11.0-eef0f4?style=flat-square">
  <img alt="GitHub Actions" src="https://img.shields.io/badge/GitHub_Actions-verify_%C2%B7_candidate-2088FF?style=flat-square&logo=githubactions&logoColor=white">
  <img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Form App Contract 1" src="https://img.shields.io/badge/Form_App_Contract-1-2f7bf5?style=flat-square">
  <img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-3a3a3a?style=flat-square">
  <img alt="Status: open for submissions" src="https://img.shields.io/badge/status-open_for_submissions-2ea043?style=flat-square">
</p>

<p align="center">
  <a href="SUBMITTING.md"><b>Submit an app</b></a> ·
  <a href="POLICY.md">The eight checks</a> ·
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="#run-it-from-source">Run it from source</a>
</p>

<br>

<p align="center">
  <a href="#features">Features</a> ·
  <a href="#everything-in-the-box">In the box</a> ·
  <a href="#how-an-app-gets-in">How an app gets in</a> ·
  <a href="#what-approval-means">Approval</a> ·
  <a href="#under-the-hood">Under the hood</a> ·
  <a href="#run-it-from-source">Run from source</a>
</p>

<br>

<table>
  <tr>
    <td width="25%" valign="top"><h3>Open to anyone</h3>A proposal is a small folder under <code>submissions/&lt;id&gt;/</code> that points at a public repository and one commit of it.</td>
    <td width="25%" valign="top"><h3>Checked, not trusted</h3>Eight checks read the folder and the repository at the pinned commit. They never run anything from either.</td>
    <td width="25%" valign="top"><h3>Reviewed by people</h3>The owners read the app and its clean-room papers, try it, and approve it or say what it needs.</td>
    <td width="25%" valign="top"><h3>Nothing signed here</h3>No release, no signing key, no secret. formcompiler stays the only place a Form app is built and released.</td>
  </tr>
</table>

<br>

## Features

- **One folder per app.** `submission.json`, `README.md`, `PROVENANCE.md`, `CHANGELOG.md` and one screenshot; the app's code stays in its own repository, and the commit pin makes the review exact.
- **Eight checks, one report.** Shape, Repository, the Form App Contract, the proposed registry entry, Dependencies, Refusals, Names and the block list ([POLICY.md](POLICY.md)), with the rule, the file and the line for each failure, and what to do about it.
- **The same checks on your machine.** FormAnything's Submit step writes the folder and runs this repository's own `tools/check.py` from a local clone before the pull request exists, with a preview of the hand-off.
- **Judged by the live family.** formcompiler, formadaptor and formportal are cloned at run time and passed in, so the entry, the names and the products row are checked against what the family holds today.
- **A fixed contract.** The Form App Contract kit is vendored unchanged with its hash list, so a pull request cannot quietly change the rules it is judged by.
- **A hand-off, not a hand-wave.** For an approved app `tools/handoff.py` writes the four files the family needs, its approved row and three pull request texts, and records what it wrote.
- **An unsigned candidate build.** An owner can build the pinned commit with the app's own launcher on macOS, Windows and Linux, with no secrets, and keep the installers for seven days.

## Everything in the box

<table>
  <tr>
    <td width="33%" valign="top"><h4>Tools</h4><code>check.py</code> (the eight checks; text, JSON and markdown) · <code>handoff.py</code> (the family's files; <code>--preview</code>) · <code>check_kit.py</code> · <code>registry.py</code></td>
    <td width="33%" valign="top"><h4>3 workflows</h4>verify (every pull request, read-only) · candidate (an unsigned build, by an owner) · self-check (the registry's own consistency)</td>
    <td width="33%" valign="top"><h4>Records</h4><code>registry/approved.json</code> · <code>licences.json</code> (the eight accepted licences) · <code>blocklist.json</code> · the kit copy of FormAnything 0.11.0</td>
  </tr>
</table>

## How an app gets in

1. You make the app. FormAnything, the family's app studio, makes a new app from its template and keeps it within the Form App Contract; an app made by hand must keep the same contract.
2. You open a pull request that adds `submissions/<id>/` ([SUBMITTING.md](SUBMITTING.md)). FormAnything's Submit step writes the folder and runs the same checks on your machine first.
3. The `verify` workflow runs `tools/check.py --changed` and writes its report into the job summary. Each of the eight checks in [POLICY.md](POLICY.md) must pass. The checks read the submission and the repository at the pinned commit; they never run anything from either.
4. An owner reads the app and its clean-room statement and tries it. When it is worth trying on all three systems, an owner starts the `candidate` workflow, which builds the pinned commit unsigned with the app's own launcher on macOS, Windows and Linux, with no secrets, and keeps the installers for seven days.
5. An owner approves. Before merging, on the pull request's branch, the owner runs `tools/handoff.py <id>`, which writes the files the family needs (the app's entry for formcompiler's `apps/`, its row for FormPortal's catalogue, its hue for FormPortal's `design/app-hues.json` when its products row names one, and its row for formadaptor's `spec/ids.json`) and the app's approved row. The owner adds that row to `registry/approved.json` in the same pull request: the id, the fork in nodemode-dev, the original repository and author it credits, the commit, the version, who approved it, the date and the hand-off's record. Then the owner merges.
6. nodemode-dev forks the app's repository, and an owner opens the three pull requests from the hand-off's files. An app whose repository already lives in nodemode-dev is not forked: that repository is its own origin and is what formcompiler builds, its author is still credited, its approved row says `forked: false`, and the pull requests say it is already in the organisation.
7. formcompiler builds the fork and drafts a release on it. An owner publishes the release, and FormPortal offers the app from its next catalogue refresh.

[SUBMITTING.md](SUBMITTING.md) says what happens to the app and its author after approval.

## What approval means

An app is approved when, and only when, a code owner merged its submission and its line is in `registry/approved.json`. That says:

- the repository at the recorded commit passed every check in [POLICY.md](POLICY.md);
- an owner read it against the standards in the same file and found it fit to be built with the Form family;
- that commit, forked into nodemode-dev or already there, is what formcompiler builds first, signed in formcompiler's one place.

It does not say:

- that the app has no bugs, or that every later version is approved. Later versions are pull requests to the fork, and each is reviewed there before formcompiler builds it.
- that the author's own repository is endorsed. The family ships the forked build only.
- that the app's code may be copied into other Form apps. Its licence decides that, and an app under a copyleft licence cannot share code with the Apache-2.0 apps.
- that the app becomes the family's property. The author keeps their copyright and their repository, and is credited by name wherever the app is listed.

## Under the hood

- **Reads only:** `check.py` fetches the repository at the pinned commit into a temporary folder and removes it afterwards; it runs nothing it fetched. `--source <checkout>` reads the same commit from a local clone instead, for a repository that is still private: the clone must be at the submitted commit with no uncommitted change, and the report says it was read that way ([docs/REVIEWING.md](docs/REVIEWING.md#a-private-app)).
- **The family's own checks:** check 4 runs formcompiler's own `scripts/registry.py check` on the proposed entry in a temporary copy of formcompiler, and FormPortal's products schema on the proposed row; check 7 reads the names formcompiler, formadaptor and FormPortal already hold. Without `--formcompiler`, checks 4 and 7 report NOT RUN, and a NOT RUN fails the run, as does a family check that crashes.
- **The contract:** check 3 runs the kit's own checker, `python3 -I kit/tools/formapp.py validate <folder> --json`, from the copy in `kit/`, and every MUST clause it finds broken is a line of the report with the clause, its rule, the file and the line. The kit's SHOULD clauses (whether the app looks and works like the family, among them) are notes for the owners.
- **The kit copy:** `kit/` is FormAnything's `kit/` at one commit, copied whole and never edited here. Its submission schema is the authority for `submission.json`; `schema/submission.schema.json` is the same file, kept so its path still answers. To update the kit, change it in FormAnything first, where its `kit.sha256` is written in the same commit; then copy every file FormAnything's git lists under `kit/` at that commit over this repository's `kit/`, copy `kit/schema/submission.schema.json` to `schema/`, run `tools/check_kit.py` and the checks, and name FormAnything's version and the first twelve characters of the SHA-256 of `kit/kit.sha256` in the pull request.
- **An interface FormAnything depends on:** its Submit step calls `handoff.py` with `--preview`, `--folder`, `--source` and `--formcompiler`, and `check.py` with `--json`, `--source` and `--markdown`; these options change only together with FormAnything (agent rule 14 in [CLAUDE.md](CLAUDE.md)).

## Run it from source

The registry has no window and nothing to install but its tools. **Requires:** Python 3.12, git and the one package pinned in `tools/requirements.txt`; the checks read files only, so Node and Rust are not needed.

```sh
git clone git@github.com:nodemode-dev/formanything-registry.git
cd formanything-registry
pip install -r tools/requirements.txt
for r in formcompiler formadaptor formportal; do git clone --depth 1 "https://github.com/nodemode-dev/$r.git" "../$r"; done
F="--formcompiler ../formcompiler --formadaptor ../formadaptor --formportal ../formportal"
python3 tools/check.py $F submissions/<id>    # one submission
python3 tools/check.py $F --changed           # what this branch changes against origin/main (--base to change)
python3 tools/check.py $F --all               # every submission
python3 tools/handoff.py <id>                 # dist/handoff/<id>/: the family's files, the approved row, three pull request texts
python3 tools/handoff.py <id> --preview <dir> # only the family's files, into a new or empty <dir>; nothing else
python3 -I tools/check_kit.py                 # the kit copy against kit/kit.sha256
```

`--markdown <file>` writes the report as markdown as well, which `verify` puts in its job summary and an owner can post in a pull request. The report names each of the eight checks, and for a failure the rule, the file and the line; it exits 0 only when every check passed.

> [!IMPORTANT]
> **Status:** open for submissions. The rules, the submission schema, the checker with its text, JSON and markdown reports, the hand-off tool with its preview, the workflows and the kit copy of FormAnything 0.11.0 are in place, so all eight checks run, on GitHub or on an owner's machine from a local clone. An app made with FormAnything 0.11.0 has been taken through Submit against this repository's tools on one computer: every check passed and the hand-off's preview wrote its four files. No app has been submitted yet, and `registry/approved.json` is empty. See [`CHANGELOG.md`](CHANGELOG.md).

**Contributing:** most contributions are apps: add yours as `submissions/<id>/` in a pull request ([SUBMITTING.md](SUBMITTING.md), [POLICY.md](POLICY.md)). Changes to the registry's own tools, workflows and documents are welcome too, with more care. [CONTRIBUTING.md](CONTRIBUTING.md) says which is which, [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) how we treat each other, and [SECURITY.md](SECURITY.md) how to report a harmful app or a weakness in the checks privately.

## Repository

| Path | What it is |
|---|---|
| `submissions/<id>/` | one proposed app: `submission.json`, `README.md`, `PROVENANCE.md`, `CHANGELOG.md`, one screenshot |
| `kit/` | the Form App Contract kit, an unchanged copy of FormAnything's `kit/`, with `kit/kit.sha256`, the SHA-256 of every file |
| `schema/submission.schema.json` | the shape of `submission.json`, an exact copy of `kit/schema/submission.schema.json` |
| `registry/approved.json` | every approved app: id, fork, forked, origin, commit, version, approver, date, hand-off |
| `registry/licences.json` | the eight accepted licences; another is marked for the owners' decision |
| `registry/blocklist.json` | ids and versions that are refused |
| `tools/` | `check_kit.py`, `check.py`, `registry.py` (the helpers the tools share) and `handoff.py` (into `dist/handoff/<id>/`) |
| `.github/workflows/` | `verify.yml` (the checks on every pull request, read-only), `candidate.yml` (an unsigned build of one submission, started only by an owner), `self-check.yml` (the registry's own consistency, on every push) |
| `docs/REVIEWING.md` | the owners' checklist for a submission |

Docs: [`POLICY.md`](POLICY.md), [`SUBMITTING.md`](SUBMITTING.md), [`CHANGELOG.md`](CHANGELOG.md) · Agents: [`CLAUDE.md`](CLAUDE.md), [`AGENTS.md`](AGENTS.md) · Notices: [`NOTICE.md`](NOTICE.md)

<br>

---

## Maintainers

| Maintainer | Role |
|---|---|
| [@nodemode-ai](https://github.com/nodemode-ai) | Owner |
| [@gbarnai](https://github.com/gbarnai) | Co-owner |

Code owners are set in [`.github/CODEOWNERS`](.github/CODEOWNERS).

## License

The registry's own files are under the Apache License 2.0 ([`LICENSE`](LICENSE), SPDX `Apache-2.0`). Copyright 2026 NodeAgentc, Inc. Notices: [`NOTICE.md`](NOTICE.md). Each submitted app keeps its own licence in its own repository.
