# FormAnything Registry

The FormAnything Registry is the public gate for whole apps in the Form family. Anyone proposes an app by pull request: a small folder under `submissions/` that points at a public GitHub repository and one commit of it. Read-only tools check the folder and the repository against the eight checks of `POLICY.md`, the owners review and try the app, and an approved app is handed to formcompiler (which builds and releases it), FormPortal (which lists it) and formadaptor (which describes it to agents). The registry builds nothing, signs nothing and holds no key. It is not an app: it is data (JSON), a copy of the Form App Contract kit, Python tools and GitHub workflows.

**Current version:** v0.12.1 (the newest section of `CHANGELOG.md`, the repository's only version site; the version follows FormAnything's) · **Stack:** Python 3.12 tools with one pinned package (`jsonschema`), JSON data and schemas, GitHub Actions · **Platforms:** no app of its own; the tools run wherever Python 3.12 and git run, and the workflows on GitHub's runners (the `candidate` build uses macOS, Windows and Linux runners)

## Status at a glance

| Area | State |
|---|---|
| The eight checks (`tools/check.py`) and the `verify` workflow | Working, run on every pull request; open for submissions |
| The kit copy and its hash check | Working; the SHA-256 of `kit/kit.sha256` begins `992d5bc6b237`, unchanged by 0.12.x. `README.md` and `NOTICE.md` call it FormAnything 0.11.0's kit, the v0.11.1 CHANGELOG section 0.11.1's · see [[Kit-Copy]] |
| The hand-off (`tools/handoff.py`) | Working; FormAnything's Submit step runs it with `--preview`. Not yet run for a real approval |
| The `candidate` build | Written; recorded in v0.11.0 as not yet run on GitHub |
| Approved apps | None yet: `registry/approved.json` is empty |
| Tests | None in the tree (the owner's rule); each release records what was run by hand |

## Where to go

- **Running the tools:** [[Getting-Started]]
- **How an app moves from pull request to release:** [[Submission-Pipeline]]
- **What each of the eight checks reads:** [[Checks]]
- **The files and their formats:** [[Data-Formats]]
- **The scripts and their options:** [[Tools]]
- **The copied Form App Contract kit:** [[Kit-Copy]]
- **Which other repositories read this one, and what they need from it:** [[How-Other-Repos-Use-It]]
- **Changing the registry safely, CI and releases:** [[Development-Workflow]], `.docs/BRANCHING.md`
- **Something failed:** [[Troubleshooting]]
- The person-facing documents stay in the repository root: `README.md`, `SUBMITTING.md`, `POLICY.md`, `docs/REVIEWING.md`, `SECURITY.md`.

## Editing this wiki

The source of truth is `.docs/wiki/` in this repository. Edit the pages there on a `docs/*` branch and merge through a pull request. The `wiki` workflow (`.github/workflows/wiki.yml`) publishes the folder to the GitHub wiki on every push to `main` that touches it, and can be run by hand. Direct edits in the GitHub wiki UI are overwritten by the next publish. The GitHub wiki must have one page created by hand once before the first publish; until then the workflow stops and says so.

Formatting rules for every page: no emoji, and no em or en dash (use the interpunct `·`, a comma, a colon or parentheses). Versions are written `v0.12.1`, times in US Eastern.
