# Contributing to formanything-registry

Thank you for helping. This repository is the public gate for whole apps in the Form family: every outside app
formcompiler builds was proposed, checked and approved here. It is not an app's codebase, so contributing here works
differently from the Form apps: almost every contribution is a submission, and the registry's own tools change
rarely and carefully.

## Which contribution you are making

| You want to | How |
| --- | --- |
| Propose your app | A pull request that adds `submissions/<id>/`. Follow [SUBMITTING.md](SUBMITTING.md); FormAnything's Submit step writes the folder for you. |
| Update your approved app | A pull request to its fork in nodemode-dev, not here ([SUBMITTING.md](SUBMITTING.md), "Updating an app"). Come here only when the name, kind, summary, identifier or licence changes. |
| Fix or improve someone else's app | An issue or pull request on that app's fork in nodemode-dev. A pull request here that changes another author's `submissions/<id>/` is accepted only with that author's approval on it, or from a maintainer. |
| Report a harmful app, or a way past the checks | Privately, as [SECURITY.md](SECURITY.md) says. Not a public issue. |
| Withdraw your app | Close your pull request, or after approval open an issue here that says why. |
| Submit an app under a licence not on the list | Submit it as it is: the checks mark the licence for the owners' decision rather than refuse it, and it may affect approval. Do not change `registry/licences.json` in the app's pull request; the owners change the list in a pull request of its own ([POLICY.md](POLICY.md), "Licences"). |
| Improve the registry itself: the checks, the hand-off, the schema, the workflows, the documents | A pull request as described under [Changing the registry itself](#changing-the-registry-itself). |
| Change the Form App Contract: the launcher, the files an app must have, the submission format | **Not here.** The contract is FormAnything's `kit/`, and this repository keeps an unchanged copy of it in `kit/` with its `kit.sha256`. Open an issue or pull request on FormAnything; once the kit changes there, a maintainer copies every file of the kit at that commit here again, hash list included, and names the FormAnything commit in the pull request. A pull request that edits `kit/` here is refused by `tools/check_kit.py`. |

## Submitting an app

[SUBMITTING.md](SUBMITTING.md) has the steps and the folder, and [POLICY.md](POLICY.md) says what an app must be to
get in and stay in. Some things the maintainers ask of every submission, beyond the checks:

- One app per pull request, and only that app's folder in it.
- The commit you pin is the commit you want reviewed and built. Pin a new one when you push a fix.
- The app's source is readable, not minified or generated past recognition, and its lock files say exactly what
  it is built with.
- Everything the app sends over the network is named in the submission's README.
- Your own words, pictures and code, or ones you have the right to share under the licence you chose, credited in
  the app's `NOTICE.md`.
- Other products' names appear only in `alt_of`, in `PROVENANCE.md` to say what was studied, or to name a file
  format; never in the app's name, identifier or commands.

A submission that fails a check stays open while you fix it. A submission that breaks the policy is closed with the
rule it breaks, and a declined app is not resubmitted under another id.

## Changing the registry itself

The registry's tools decide which strangers' apps reach formcompiler, so a change to them needs more care than a
submission.

Set up with Python 3.12 and git:

```sh
pip install -r tools/requirements.txt
for r in formcompiler formadaptor formportal; do git clone --depth 1 "https://github.com/nodemode-dev/$r.git" "../$r"; done
python3 -I tools/check_kit.py      # the kit copy matches kit/kit.sha256 and schema/ copies the kit's schema
python3 tools/registry.py check     # the schema and the three registry files are well formed
python3 tools/check.py --formcompiler ../formcompiler --formadaptor ../formadaptor --formportal ../formportal --all
```

The last line is what the `self-check` workflow runs: every submission must still pass, unchanged.

| Path | What is there |
| --- | --- |
| `submissions/<id>/` | one proposed or approved app each |
| `kit/` | the Form App Contract kit, FormAnything's `kit/` copied unchanged with its `kit.sha256`; never edited here |
| `schema/submission.schema.json` | the shape of `submission.json`, an exact copy of `kit/schema/submission.schema.json` |
| `registry/` | `approved.json`, `licences.json`, `blocklist.json` |
| `tools/` | `check.py` (the eight checks), `check_kit.py` (the kit copy's check), `registry.py` (shared helpers and the self-check), `handoff.py` (the files for an approved app); why they are the way they are is in `tools/HASHOUT_LOG.md` |
| `.github/workflows/` | `verify` (the checks on a pull request), `candidate` (an owner-started unsigned build), `self-check` (on every push) |
| `docs/REVIEWING.md` | the owners' checklist |

- Never weaken a check to let an app in. An app that fails is fixed in its own repository, at a new commit. A
  change to a check comes with a reason, and `check.py --all` still passes on every existing submission or the pull
  request says which ones change and why.
- The checks only read. Never make `check.py` or the `verify` workflow install, build, import or run anything from
  a submission, and never use `pull_request_target`.
- Never give a workflow a secret or a write token where a submission's code could reach it. A build of a submission
  happens only in `candidate`, started by an owner.
- Pin every third-party action to a full commit SHA with its version as a trailing comment, and put no `${{ }}`
  expression inside a `run:` script.
- Never copy code from formcompiler or formadaptor (GPL-3.0-only) into this Apache-2.0 repository: clone them at run
  time and use their checks and schemas as they are.
- Edits are surgical and made by hand. No emoji, no em or en dashes, no commented-out code, near-zero comments;
  decisions go to `tools/HASHOUT_LOG.md` in the same commit. `dist/` is never committed.
- Write commit subjects as `type(scope): lowercase sentence describing the effect (x.yy.z)`. Leave `CHANGELOG.md` to
  the maintainers, who write its entry when the change is released.

## Maintainers

The registry is owned by:

- the [nodemode-dev](https://github.com/nodemode-dev) organisation on GitHub
- [@nodemode-ai](https://github.com/nodemode-ai)
- [@gbarnai](https://github.com/gbarnai)

They own every file (`.github/CODEOWNERS`), and they are the only ones who approve a submission, start a candidate
build, or change the licence list or the block list.

## How changes land

Only a maintainer pushes to `main`, and only through a pull request. Everyone else forks the repository and opens a
pull request into `main`. A pull request merges when its checks pass on an up-to-date branch and a maintainer has
approved it after its last push. Pull requests are merged with a merge commit, so the history of every submission
is kept.

So that GitHub credits the work to you, read the organization's
[contributing page](https://github.com/nodemode-dev/.github/blob/main/CONTRIBUTING.md) before you commit.

## Licensing

The registry's own files are licensed under the Apache License 2.0 ([LICENSE](LICENSE), SPDX `Apache-2.0`); a
contribution to them is licensed under the same terms.

A submission's folder is part of this repository and is under the same licence. The app it points at keeps its own
licence in its own repository. Submitting does not change that licence, but approval means the family forks the
repository and builds, signs and redistributes the app under it, so choose one of the eight on
`registry/licences.json` if you can; another is for the owners to decide.

## Conduct

Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md). Security problems and harmful apps go
through [SECURITY.md](SECURITY.md), never a public issue.
