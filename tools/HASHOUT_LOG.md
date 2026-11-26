# tools · HASHOUT_LOG

Why the registry's tools, schemas, data files and workflows are the way they are. Newest entry first.

## Check 2, Repository, and how the app is read · 0.1.0 (tools/check.py)

The app is read at its commit without a checkout: a bare repository fetches the one commit (`--depth 1`, no tags, no submodules), and the tree is written out blob by blob from `git ls-tree` and `git cat-file --batch`. That way no hook, no clean or smudge filter, no LFS download and no `export-ignore` attribute of the submission has any effect, symbolic links and submodules are listed as not read instead of followed, and a path with `..` is refused. `git archive` was not used because a repository's own `.gitattributes` can hide files from it. `--source` reads the same commit from a local checkout's object store the same way, so the offline result is the result for the pinned commit, not for whatever is in the working tree. `GH_TOKEN` is passed to git as an extra header appended after any `GIT_CONFIG_*` entries already in the environment, never in a URL or an argument. A private repository is refused unless it is in nodemode-dev (the family's own apps are private until launch), and then it is a note. When GitHub cannot be asked, whether it is public is a note: the fetch with a token scoped to this registry already fails for a repository the public cannot read. The LICENSE at the root must read as the declared licence by the marker phrases in `registry/licences.json`; the declared licence must be on that list. Run here: the unauthenticated fetch of a public family repository by commit worked through the sandbox's proxy, while the sandbox's placeholder `GH_TOKEN` made the same fetch fail, which is what a wrong token does.

## The checker's frame and check 1, Shape · 0.1.0 (tools/check.py)

`check.py` takes `--changed`, `--all` or folders, and runs the eight checks in the plan's order under the plan's names. Each check is a function that registers itself with `@check(n)`, so a check lands as one new region and the runner never changes. A check reports findings as rule, file, line and message, and has one of three results: PASS, FAIL, or NOT RUN with the reason. NOT RUN fails the run, because a check that did not run has not passed; the one exception is check 3 while the kit is not vendored, and only with `--allow-missing-kit`. When Shape finds `submission.json` unreadable or off the schema, checks 2 to 8 are NOT RUN, because every one of them reads its fields; a missing README or an extra file does not stop them. Line numbers in `submission.json` are found by walking the error's key path through the text, which is exact for the flat files a submission is. Shape also refuses anything in the folder beyond the four files and images, so no app code is copied into this repository, asks the README for one screenshot kept in the folder and a section whose heading names the network, asks the changelog for a heading with the submitted version, and asks `PROVENANCE.md` for a statement of real length. The report format and the `Result` idea follow form.ext-registry's `check.py` (Apache-2.0); the code is new.

## The registry's own check · 0.1.0 (tools/registry.py)

`python3 tools/registry.py check` is what the self-check workflow runs before it checks any submission: the submission schema is a valid draft 2020-12 schema, the three registry files have their format headers and well-formed rows, every approved id still has its submission folder, and every folder under `submissions/` is named as a catalogue id. It reads only this repository and needs no network, so it fails fast and on its own when a pull request breaks the registry's data rather than a submission.

## The shared helpers · 0.1.0 (tools/registry.py)

One module holds what `check.py`, `handoff.py` and the workflows agree on: the paths, the four files a submission folder holds, the loaders of the three registry files with their format checks, the licence matching, the block list lookup, the name normaliser and the family version rule. The structure follows form.ext-registry's `tools/registry.py` (Apache-2.0), written new here. The version rule is a regular expression, `^[0-9]\.(?:0|[1-9][0-9]?)\.[0-9]$`, the same rule formcompiler's registry enforces; `version_advice` names the version to use instead when a submission breaks it, as formcompiler's gate does. The fork of an approved app is always `nodemode-dev/<repo>` with the original repository's name, which is the form formcompiler's `repository` field takes.

## The approved list · 0.1.0 (registry/approved.json)

The record of who approved what, in a plain file in the tree, because nothing here is signed. Each row is `{"id", "repository", "origin", "commit", "version", "approved_by", "date"}`: `repository` is the fork in nodemode-dev that formcompiler builds, `origin` is the original repository and author credited for it (the owner's answer of 26 November 2026), and `approved_by` is the GitHub login of the owner who merged. The owner who approves writes the row in the same pull request; `tools/handoff.py` prints it ready to paste. It starts empty.

## The block list · 0.1.0 (registry/blocklist.json)

The same shape as form.ext-registry's block list: a format header and a list `blocked` of rows `{"id", "versions", "reason", "date"}`, where `versions` is a list of x.yy.z versions or `["*"]` for every version. It starts empty. A row is added by an owner's pull request, and check 8 then refuses a submission of that id and version.

## Telling the GPL from the AGPL and LGPL · 0.1.0 (registry/licences.json)

The GPL's own text names the GNU Affero and GNU Lesser licences (section 13 and the closing note), so "absent" phrases built on those names refused every real GPL-3.0 `LICENSE`. The phrases now are the AGPL's date line, `Version 3, 19 November 2007`, and the LGPL's opening sentence that it incorporates version 3 of the GPL, which neither appears in the GPL itself.

## The licence list · 0.1.0 (registry/licences.json)

The eight licences the plan proposes: Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0, GPL-3.0-only and GPL-3.0-or-later. Another open-source licence is accepted by an owner adding a row here in the same pull request, so the list is data and not code. Each row carries `markers`, phrases that must all appear in the repository's `LICENSE` (compared case-blind with whitespace collapsed), and `absent`, phrases that must not, which is how BSD-2-Clause is told from BSD-3-Clause and the GPL from the AGPL and LGPL. The text of a licence cannot say "only" or "or later", so both GPL-3.0 rows share their markers and the declared id decides. `copyleft` marks the licences after which the review must say the app cannot share code with the Apache-2.0 apps.

## The submission schema · 0.1.0 (schema/submission.schema.json)

A submission names its format as `format` and `format_version`, the way formadaptor's `ids.json` and FormPortal's `products.json` do, because `version` is taken by the app's own version. The `id` follows FormPortal's catalogue id pattern, since it becomes the catalogue id, the folder name and, for a new app, the formcompiler file name. `kind`, `identifier`, `project_extensions` and `minimum_os` use FormPortal's and formcompiler's own patterns so a submission that passes here cannot be refused there for shape. `version` is the family rule x.yy.z with no zero padding. `origin` holds the original repository and author, so the hand-off can credit them when the app is forked into nodemode-dev (the owner's answer of 26 November 2026); it is usually the same as `repository`, and differs when the submitted repository is itself someone else's fork. `licence` is an SPDX id by pattern only; whether it is accepted is a registry decision kept in `registry/licences.json`, not in the schema.

## One pinned dependency · 0.1.0 (tools/requirements.txt)

The tools run on the Python standard library plus `jsonschema` 4.26.0 (MIT), pinned exactly. Nothing of a submission is built by the checks, so no Node, no Rust and no other package is needed. form.ext-registry pins `cryptography` for its signed index; this registry signs nothing, so it does not need it.
