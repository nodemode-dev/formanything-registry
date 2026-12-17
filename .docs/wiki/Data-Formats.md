# Data formats

Every file the registry keeps or writes, with its format name and version. Each JSON file carries `format` and `format_version`, so a reader can refuse what it does not know.

## Layout

| Path | Format | What it holds |
|---|---|---|
| `submissions/<id>/submission.json` | `formanything-submission`, 1 | One proposed app (fields below) |
| README.md, PROVENANCE.md, CHANGELOG.md and one screenshot in `submissions/<id>/` | Markdown and an image | What the app does, the clean-room statement, the changelog with a heading for the submitted version, and the one picture the README shows |
| `schema/submission.schema.json` | JSON Schema | An exact copy of `kit/schema/submission.schema.json`, the authority for submission.json |
| `registry/approved.json` | `formanything-approved`, 1 | `approved`: one row per approved app; empty today |
| `registry/licences.json` | `formanything-licences`, 1 | `licences`: the eight accepted licences, each with `id`, `name`, `copyleft`, `markers` (text that must appear in a `LICENSE`) and `absent` (text that must not) |
| `registry/blocklist.json` | `formanything-blocklist`, 1 | `blocked`: ids and versions that are refused; empty today |
| `kit/` | The Form App Contract kit | See [[Kit-Copy]] |

## submission.json

Every field is required and no other field is allowed (the full table is in `SUBMITTING.md`):

| Field | Holds |
|---|---|
| `id` | Lower-case letters, digits and hyphens, starting with a letter, 2 to 32 characters; the folder name |
| `name`, `kind`, `summary` | The display name (up to 40), the catalogue kind, one sentence (up to 160) |
| `licence` | The SPDX id, matching the repository's `LICENSE` |
| `repository`, `commit` | The public GitHub repository and the full 40-character lower-case commit |
| `version` | The app's version at that commit, `x.yy.z`, equal to the one in the app's src-tauri/tauri.conf.json |
| `identifier` | The bundle identifier from the app's src-tauri/tauri.conf.json |
| `alt_of` | What the app is an alternative to (the one field that may name other products) |
| `platforms` | formcompiler's platform names (`macos-arm64`, `linux-x64`, `windows-x64` and the rest) |
| `project_extensions`, `minimum_os` | The app's own project file extensions; the oldest macOS, Windows and Linux it runs on |
| `author`, `contact`, `origin` | Who to credit, how to reach them during review, and the original repository, author, login and fork |

## The approved row

`tools/handoff.py` writes it, and the owner pastes it into `registry/approved.json` in the same pull request with `approved_by` set to their login:

`id`, `repository` (the fork), `forked` (false for an app already in nodemode-dev), `origin` (`repository`, `author`, `login`), `commit`, `version`, `approved_by`, `date` (ISO), and `handoff`: a SHA-256 over the id, commit, version and every file the hand-off wrote, so a later run can tell whether the row still matches.

## What the hand-off writes

Into `dist/handoff/<id>/` (never committed):

| File | For |
|---|---|
| `formcompiler/apps/<id>.json` | formcompiler's registry, with `repository` set to the fork |
| formportal/catalog/products-row.json | A row of FormPortal's catalogue, without the hue |
| formportal/design/app-hue.json | The app's hue for FormPortal's design/app-hues.json, when its products row names one |
| formadaptor/spec/ids-row.json | A row of formadaptor's spec/ids.json |
| registry/approved-row.json | The approved row above |
| three pull request texts | One `PR_BODY_<repo>.md` for each of formcompiler, FormPortal and formadaptor |

With `--preview <dir>` it writes only the family's files, into a new or empty folder, and no approved row or pull request texts.

## Changing a format

Raise `format_version` when a field changes meaning or is removed, change `tools/registry.py check` (which keeps the formats) in the same commit, and remember that FormAnything reads some of these files ([[How-Other-Repos-Use-It]]). The submission schema changes only in FormAnything's kit.

Related: [[Tools]] · [[Checks]] · [[Kit-Copy]]
