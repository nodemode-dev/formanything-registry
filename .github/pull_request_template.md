<!-- FormAnything's Submit step fills this template by the start of its lines: keep the headings and line beginnings as they are unless FormAnything changes with them (CLAUDE.md, rule 14). -->
<!--
Commit under your own name and your own GitHub email.
Tick "Allow edits by maintainers".
Pull requests are merged with a merge commit, so your commits reach main as you made them.
-->

## What this pull request is

- [ ] A new app: adds `submissions/<id>/`
- [ ] A change to an approved app's submission (name, kind, summary, identifier or licence)
- [ ] A change to the registry itself (tools, schema, workflows, lists, documents)

## For an app

**What it does**, in two or three sentences:

**Repository and commit**: the same as `repository` and `commit` in `submission.json`.

**What it sends over the network**, where, and when (or "nothing"):

**Licence**, and why you chose it:

- [ ] `tools/check.py` with the three family checkouts passes on my machine, all eight checks (SUBMITTING.md,
      step 4), or I used FormAnything's Submit step.
- [ ] `PROVENANCE.md` names the public sources the behaviour came from, and no other product's code, binary, text,
      artwork or data was used.
- [ ] This pull request changes only my app's folder.
- [ ] I have read [POLICY.md](https://github.com/nodemode-dev/formanything-registry/blob/main/POLICY.md), and I understand that on approval the repository is forked into
      nodemode-dev, the fork is what is built, and later updates are pull requests to the fork; a repository
      already in nodemode-dev is not forked, and is itself what is built and what later updates go to.

## For a change to the registry

What changes and why, and what you ran to check it (`python3 -I tools/check_kit.py`, `python3 tools/registry.py check`, and `python3 tools/check.py --all` with the three family checkouts as
[CONTRIBUTING.md](https://github.com/nodemode-dev/formanything-registry/blob/main/CONTRIBUTING.md) shows).

A new copy of the kit names the FormAnything version it was copied from and the first twelve characters of the SHA-256 of `kit/kit.sha256`, never a commit hash, and changes nothing else in the same pull request.
