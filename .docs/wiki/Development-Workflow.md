# Development workflow

How the registry's own tools, workflows and documents change, what CI runs, and how a version is released. The branch model is in `.docs/BRANCHING.md`; the full rules are in `CLAUDE.md` and `CONTRIBUTING.md`.

## Conventions

- **The checks read and never execute.** Nothing in `tools/check.py` or the `verify` workflow installs, builds, imports or runs anything from a submission or its repository, and no workflow uses `pull_request_target`.
- **Never weaken a check to let an app in.** The app is fixed in its own repository at a new commit.
- **No secrets anywhere.** Nothing here signs or releases; only `candidate` builds, started by an owner, with no secrets and a read-only token.
- **Pinned actions.** Every third-party action is pinned to a full commit SHA with its version as a trailing comment, and no `${{ }}` expression goes inside a `run:` script.
- **`kit/` is never edited here** ([[Kit-Copy]]).
- **Surgical edits** by hand; new files written whole.
- **No emoji; no em or en dash**; near-zero comments. Decisions go to `tools/HASHOUT_LOG.md` (newest first) in the same commit.
- **Versions** are `x.yy.z`, written by hand at every version site; the version follows FormAnything's.
- **No tests** until the owner asks in words; the planning sidecar holds the test plan. The dist folder is never committed.
- **Commits** are `type(scope): lowercase sentence describing the effect (x.yy.z)`, by `nodemode-ai <mackin@nodemode.ai>`, with no attribution trailers. Contributors leave `CHANGELOG.md` to the maintainers.

## What CI runs

| Workflow | When | What it does |
|---|---|---|
| `.github/workflows/verify.yml` | Every pull request | The kit copy's hash check, `tools/registry.py check`, the three family checkouts, `tools/check.py --changed`, and the report as the job summary |
| `.github/workflows/self-check.yml` | Every push, or by hand | The kit copy's hash check, the tools compile, every JSON file is well formed, `tools/registry.py check`, and every submission still passes |
| `.github/workflows/candidate.yml` | Started by an owner | Reads the submission (`tools/registry.py candidate`; with `pull_request`, only that pull request's `submission.json`, with the tools of `main`), checks the app out at its commit and builds it unsigned on macOS, Windows and Linux with its own launcher; installers kept seven days |
| `.github/workflows/wiki.yml` | Pushes to `main` touching `.docs/wiki`, or by hand | Publishes `.docs/wiki` to the GitHub wiki |

`wiki.yml` is the family's copy and uses actions/checkout@v4 by tag, which the pinning rule above does not allow; pinning it to the same commit `candidate.yml` uses is a one-line follow-up for the owner.

## Releasing

The registry releases no software; a version is a line in `CHANGELOG.md`, the only version site. The v0.12.1 release commit (`git show --stat 258634b`) changed `CHANGELOG.md` alone.

1. Land the work through pull requests merged with a merge commit.
2. The last commit is `chore(release): version X.Y.Z (X.Y.Z)`, adding `## vX.Y.Z · YYYY-MM-DD` (US Eastern) to `CHANGELOG.md` with what changed and two lists: what was run for this version, and what was not.
3. When the kit was copied again, `NOTICE.md` and `README.md` name the FormAnything version and the hash prefix in the same release.
4. The owner's `fpush` signs, pushes and merges.

Related: [[Troubleshooting]] · [[Checks]] · [[Kit-Copy]]
