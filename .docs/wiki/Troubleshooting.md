# Troubleshooting

Real failure modes from `CHANGELOG.md`, `tools/HASHOUT_LOG.md`, `docs/REVIEWING.md` and the tools, each with its fix.

| Symptom | Cause and fix |
|---|---|
| Checks 4 and 7 report NOT RUN and the run fails | The family checkouts were not given. Clone formcompiler, formadaptor and formportal beside this repository and pass `--formcompiler`, `--formadaptor` and `--formportal`. |
| Check 2 fails with `repository.access` | The repository is private or does not exist. For an app already in nodemode-dev, an owner runs the checks with `--source <clone>` and posts that report; re-run `verify` once the repository is public. |
| `self-check` is red at check 2 after a merge | A merged submission's repository is still private. Expected until it is public. |
| The kit step fails before the checks | `kit/` or `schema/submission.schema.json` differs from `kit/kit.sha256`. Never fix it by editing `kit/`: copy FormAnything's kit again whole ([[Kit-Copy]]). It is not the submitter's to fix. |
| Check 4 stopped at an import error in formcompiler's check | Fixed in v0.11.1: the check copies every Python file of formcompiler's scripts folder, since its `registry.py` imports `stage` from beside it. |
| Check 4 refuses the products row's `hue` | It must be lower-case `#rrggbb`; a hue another app already has is marked for the owners' decision, not failed. |
| A credit names NodeAgentc, Inc. for an app outside nodemode-dev | A note since v0.12.1: the author left the kit template's holder in the notice. Give your own name (FormAnything 0.12.1's Submit asks). |
| Check 6 refuses a file | A secret by pattern, a prebuilt binary, an archive, a line over 1000 characters, an encoded blob or a link outside the app. Fix it in the app's repository at a new commit. |
| A submission is refused for a file in its folder | Only submission.json, README.md, PROVENANCE.md, CHANGELOG.md and one screenshot are allowed; no folders and no links. |

## Known gaps

- None of the three workflows has been run on GitHub by the release author for the recent versions, and `candidate.yml` has never run (each CHANGELOG section lists what was not run).
- No app has been approved yet, so a whole hand-off of a real approval has not happened.
- `README.md` and `NOTICE.md` name the kit copy FormAnything 0.11.0's; the v0.11.1 CHANGELOG section calls it 0.11.1's, with the same hash.
- `.github/workflows/wiki.yml` is the family's copy with an unpinned actions/checkout@v4; this repository's rules ask for a pinned SHA.

Related: [[Checks]] · [[Development-Workflow]]
