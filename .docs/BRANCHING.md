# Branching and release model

The registry is owned by the nodemode-dev organisation, `@nodemode-ai` and `@gbarnai`, who own every file through `.github/CODEOWNERS`. `main` is protected and always consistent: every submission on it passes, and the kit copy matches its hash list.

## The branches

```
main ──●──────────────●────────────────●──────  protected; self-check runs on every push
        \            /  \              /
         submission     fix/... feat/...         short-lived, deleted after merge
```

| Branch | Role | Rules |
|---|---|---|
| `main` | The registry as it stands | Only a maintainer pushes, and only through a pull request. `verify` must pass. The last commit of a release is `chore(release): version X.Y.Z (X.Y.Z)`. |
| a contributor's fork branch | A submission (`submissions/<id>/` only) | Opened from a fork by anyone; FormAnything's Submit step makes one |
| `feat/<topic>`, `fix/<topic>`, `chore/<topic>` | A change to the registry's tools, workflows or documents | Branch from `main`; `tools/check.py --all` must still pass |
| `docs/<topic>` | README, guides, wiki | Branch from `main` |
| a kit branch | A new kit copy from FormAnything | Nothing else changes in that commit (see the wiki's Kit-Copy page) |

## Workflow

1. Fork, or `git switch -c fix/<topic>` from `main`.
2. Commit as `type(scope): lowercase sentence describing the effect (x.yy.z)`, by `nodemode-ai <mackin@nodemode.ai>` for the maintainers, with no attribution trailers and no emoji.
3. Open a pull request into `main`. It merges when its checks pass on an up-to-date branch and a maintainer approved it after its last push, with a merge commit, so the history of every submission is kept. Never squash.

## Versions and tags

Versions are `x.yy.z` with dots, written `vX.Y.Z` in headings, and follow FormAnything's. The only version site is `CHANGELOG.md`. Tags, when made, read `vX.Y.Z` with dots and belong to `main`. Nothing here is built or released by formcompiler.

## Wiki

Edit pages in `.docs/wiki/`, never in the GitHub wiki UI. `.github/workflows/wiki.yml` publishes the folder when it changes on `main`. The GitHub wiki must have one page created by hand once before the first publish.

## GitHub protection settings

For `main`: require a pull request, require one code owner's approval after the last push, require `verify` and `self-check`, block force pushes and deletions.
