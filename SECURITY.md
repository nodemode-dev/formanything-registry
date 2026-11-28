# Security policy

## Reporting a problem

If an approved app does something harmful, leaks data or reaches further than it says, or the registry's own
checks or workflows are at fault, tell the owners privately: use GitHub's **Report a vulnerability** on this
repository (Security, Advisories), or email `mackin@nodemode.ai`. Please do not open a public issue for something
that could be abused before it is fixed. Say which app, which version or commit, what happens and how to see it
happen.

You get an answer within three working days. A harmful app is stopped first and investigated after. We keep you
informed while it is fixed and credit you in the changelog, unless you would rather not be named.

A problem in an approved app's own code belongs to its fork in nodemode-dev, reported privately there the same
way. A problem in how apps are built, signed or released belongs to
[formcompiler's security policy](https://github.com/nodemode-dev/formcompiler/security), and a problem in
FormAnything itself (the studio on your own machine) to FormAnything's.

## Supported versions

The registry has no releases to install: what counts is `main`. Fixes go into `main`.

| What | Supported |
| --- | --- |
| The registry's tools, schema, workflows and lists on `main` | Yes |
| The newest released version of each approved app | Yes, on its fork |
| Older versions of an approved app | Yanked or blocked if affected; not fixed in place |

## What the registry guards

Every Form app is built and signed by formcompiler, and this registry decides which outside apps get there. The
things that matter most are the ways a stranger's code could run with something it should not have, or reach a
build without an owner seeing it.

- **The checks read and never execute a submission.** `tools/check.py` fetches the repository at the pinned commit
  into a temporary folder and reads its files. It never installs, builds, imports or runs anything from it: no
  launcher, no package manager, no build script. The `verify` workflow runs on `pull_request` with a read-only
  token and no secrets, so a pull request from a fork gets nothing worth taking. `pull_request_target` is never
  used here. Symbolic links are never followed, in the app or in a submission folder: the checker writes none of
  them out, reads a link's target only as text, and refuses a link that points outside the app; a submission
  folder may hold no link, folder or file beyond its four files and one screenshot. An archive in the app is
  refused unopened, since neither the checks nor the review could see what it holds.
- **The contract is judged by a fixed copy of the kit.** Check 3 runs the Form App Contract kit's checker from this
  repository's `kit/`, an unchanged copy of FormAnything's kit with the SHA-256 of every file in `kit/kit.sha256`,
  never a checker from the submission. `tools/check_kit.py` runs first in `verify` and `self-check` and fails when
  any file of the copy differs from that list, so a pull request cannot loosen the contract quietly. The kit is
  changed only in FormAnything and copied here whole; a way to change `kit/` past that check is a vulnerability.
- **A candidate build is started only by an owner.** The `candidate` workflow runs only when an owner starts it by
  hand for one submission, behind an environment that needs an owner's approval, and only in
  `nodemode-dev/formanything-registry`. It builds the pinned commit unsigned, with no secrets and a read-only token,
  and keeps the installers for seven days. Nothing it makes is signed, released or listed. The environment,
  `candidate`, with both owners as required reviewers, is made in the repository's settings before the workflow
  first runs: GitHub would otherwise make it on first use with no protection, so the workflow is not started
  until it exists.
- **Nothing here signs or releases.** This repository holds no signing key and no release credential. An approved
  app reaches people only through formcompiler, from the fork in nodemode-dev, after an owner merges each change
  to the fork.
- **Approval is a merge by a code owner.** `.github/CODEOWNERS` puts every file behind `@nodemode-ai` and
  `@gbarnai`, and `registry/approved.json`, `registry/licences.json` and `registry/blocklist.json` change only
  through a reviewed pull request.
- **Pinned actions.** Every third-party action in the workflows is pinned to a full commit SHA, and no `${{ }}`
  expression is put inside a `run:` script.

What counts as a vulnerability here:

- a way to get an app past any of the eight checks in [POLICY.md](POLICY.md) while breaking the rule it enforces;
- a way to make the checks run code from a submission, or to make a workflow give a submission a secret or a
  write token;
- a way to get an app built, listed or into `registry/approved.json` without an owner's approval;
- an approved app that sends a person's data anywhere they were not told about, hides what it does, or tries to
  reach another app, the build's secrets or the person's system beyond what it says.

An app that is merely broken, slow or ugly is an ordinary bug: open an issue on its fork.

## The block list

`registry/blocklist.json` lists ids and versions that are refused:

```json
{
  "format": "formanything-blocklist",
  "format_version": 1,
  "blocked": [
    { "id": "some-app", "versions": ["0.2.0"], "reason": "sends the open project to a third party", "date": "2026-12-20" }
  ]
}
```

`versions` names exact x.yy.z versions, or is `["*"]` for every version. A change to it is a pull request approved
by an owner. Check 8 then refuses a submission of that id and version. A blocked app that was already approved is
also yanked from formcompiler's catalogue and its entry there disabled, as [POLICY.md](POLICY.md) says, so
FormPortal stops offering it.
