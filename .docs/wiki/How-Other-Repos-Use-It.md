# How other repositories use it

The registry sits between FormAnything, which makes apps, and the three family repositories that build, list and describe them. Each relationship below is a contract: changing one side means changing the other.

| Repository | What it takes from the registry | What the registry takes from it |
|---|---|---|
| FormAnything | Its Submit step writes `submissions/<id>/`, runs `tools/check.py` (`--json`, `--source`, `--markdown`, the family options) and `tools/handoff.py --preview`, and fills the pull request template | The kit: `kit/` is a whole copy of FormAnything's, and `schema/submission.schema.json` of its submission schema |
| formcompiler | After approval, the app's `apps/<id>.json` from the hand-off, with `repository` set to the fork; then it builds, signs and drafts the release | Its own `scripts/registry.py check` (checks 4 and 7, and the hand-off), cloned at run time and run in a temporary copy; its registry for taken names |
| FormPortal | The products row and the app's hue from the hand-off, for its catalogue and its design/app-hues.json | Its products schema (check 4) and its hues and names |
| formadaptor | The ids row from the hand-off, for its spec/ids.json | Its agent manifest schema (check 3) |

## The FormAnything interface

FormAnything's Submit step stops working if any of these change without it (agent rule 14 in `CLAUDE.md`):

- `tools/check.py` with `--json`, `--source`, `--markdown` and the three family options, and its JSON report's fields.
- `tools/handoff.py` with `--preview`, `--folder`, `--source` and `--formcompiler`, and the three paths `--preview` writes.
- In `.github/pull_request_template.md`, the lines that begin `- [ ] A new app`, `- [ ] A change to an approved app`, `**What it does**`, `**Repository and commit**`, `**What it sends over the network**`, `**Licence**`, the line naming `tools/check.py`, `- [ ] This pull request changes only my app's folder`, and the heading `## For a change to the registry`, where Submit stops.

## Licences across the boundary

The registry is Apache-2.0. formcompiler and formadaptor are GPL-3.0-only, so their code is never copied here: they are cloned at run time and their checks and schemas used as they are.

## Changing it safely

1. A change to the contract starts in FormAnything's kit, then reaches here as a new kit copy ([[Kit-Copy]]).
2. A change to a tool's options or report goes in together with the FormAnything change that reads it.
3. A change to what the hand-off writes goes in together with the formcompiler, FormPortal or formadaptor change that reads it, and the pull request texts say so.

Related: [[Submission-Pipeline]] · [[Tools]] · [[Data-Formats]]
