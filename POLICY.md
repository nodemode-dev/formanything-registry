# Registry policy

What an app must be to be approved here and to stay in the Form family. It follows form.ext-registry's policy for
extensions, adapted to whole apps: a whole app is too large to review as a diff and too dangerous to build on every
pull request, so a submission points at one commit of a public repository, the checks only read it, and a build of
it starts only when an owner starts one. `tools/check.py` checks every rule it can; the owners review the rest.

## The checks

Each changed `submissions/<id>/` must pass all eight. The report names each check, and for a failure the rule, the
file and the line. What a check cannot settle by itself, such as a licence off the list, it marks for the owners'
decision: that never fails the check, and the owners decide it before approving.

1. **Shape.** `submission.json` follows the kit's `kit/schema/submission.schema.json` (`schema/submission.schema.json`
   is the same file). Its `version` is a release, x.yy.z with no suffix, and `origin.fork` is `nodemode-dev/<repo>`
   with the submitted repository's name: for an app whose repository is already in nodemode-dev, that is the
   repository itself. An `origin.repository` in nodemode-dev must be the submitted repository. Both addresses are
   written as GitHub shows them, without `.git`. The folder name is its `id`. `CHANGELOG.md` has a markdown
   heading that names the submitted version on its own (not a pre-release of it, not inside a code block). The
   four files `submission.json`,
   `README.md`, `PROVENANCE.md` and `CHANGELOG.md` exist, beside one screenshot and nothing else: any other file,
   any folder and any link is refused by name. The screenshot is a PNG, JPEG or WebP image by its first bytes,
   whatever its name says, named with that type's extension, at most 5 MiB, and it is the one image the README
   shows.
2. **Repository.** The repository is a public GitHub repository and the commit exists in it; a repository already
   in nodemode-dev may still be private, which the report notes, until its release. While it is private, `verify`
   cannot read it and fails this check with the reason. The owners then choose: the pull request waits until the
   repository is public, or an owner reads it from a local clone at the commit with no uncommitted change
   (`--source`) and that report, posted in the pull request, stands in for `verify`'s until the repository is
   public (docs/REVIEWING.md, "A private app"). When GitHub cannot say whether a fetched repository outside
   nodemode-dev is public, that is marked for the owners' decision. A `LICENSE` is at its root,
   and when its text reads as one of the accepted licences it is the declared SPDX id. A declared licence that is
   not accepted is not refused: it is marked for the owners' decision (see Licences). A commit of more than 100000 files or
   1 GiB of content is not read and fails this check.
3. **The Form App Contract.** The kit's checker, `kit/tools/formapp.py validate <folder> --json` run from this
   repository's copy of the kit, finds no broken MUST clause of `kit/CONTRACT.md` in the repository at that commit:
   among them the launcher and its `.bat` twin, the launcher commands the contract names,
   `src-tauri/tauri.conf.json` with an x.yy.z version and the identifier, `agents/manifest.json`, the skill packs,
   `.mcp.json`, `NOTICE.md`, `.github/workflows/ci.yml`, `CLAUDE.md`, `apps/<id>.json` and
   `apps/products-row.json`. Each broken MUST clause is a line of the report with the clause, its rule, the file and
   the line. SHOULD clauses that do not hold are notes, and the clauses the kit leaves to people are listed for the
   owners' review. What the kit's report marks for the owners' decision, such as a licence it does not recognise
   or one off the registry's list (clause 8.1), is marked for their decision here too. A refusal under clause 4.11 that
   rests only on `--hash` values or lines joined by a backslash in `backend/requirements.txt` does not count: check 5
   reads those lines. `agents/manifest.json` must also be valid against formadaptor's agent manifest schema. The
   contract changes only in FormAnything; its kit then reaches this repository as a whole new copy with its hash
   list, never by an edit here (see the [README](README.md)).
4. **The proposed registry entry.** `apps/<id>.json` from the repository, with `repository` set to
   `nodemode-dev/<repo>`, is accepted by formcompiler's own `scripts/registry.py check`, cloned at run time. The
   entry and `apps/products-row.json` agree with `submission.json` on the id, kind, identifier and licence (the
   entry also on the platforms, the project extensions and, through its version file, the version), both agree on
   each oldest system they give in `minimum_os`, and the row passes FormPortal's products schema. The row's `hue`,
   which the kit writes from 0.11.0 and FormPortal keeps apart in `design/app-hues.json`, is set aside before that
   schema reads the row: it must be `#rrggbb` in lower case, and one another app already has there is marked for the
   owners' decision. In a candidate build, a `toolchain.linux_packages` that names no `webkit2gtk` package is added to
   the default Linux list; one that names such a package is taken as it is.
5. **Dependencies.** A lock file is present for each toolchain the entry names: `package-lock.json` for Node, a
   pinned requirements file for Python (with or without `--hash` values), `Cargo.lock` for Rust, `go.sum` for a
   Go module that requires anything. `NOTICE.md` has a row for every direct dependency,
   build tools included: the `dependencies`, `devDependencies` and `optionalDependencies` of every `package.json`
   (the window's), every requirement of every `requirements*.txt` (the engine's), and the `dependencies`,
   `build-dependencies` and `dev-dependencies` of every `Cargo.toml` with its `target` tables (the desktop
   shell's), and every `require` line of every `go.mod` that is not marked `// indirect`. A crate the app keeps in
   a folder of its own, named by `path` alone, needs no row; its own `Cargo.toml` is read. A row is a table row whose first cell names the dependency, or a list item that names it; each one
   without a row is reported by name, section and file. The manifests are read, never installed or run, and only
   up to 1 MiB each (64 MiB for `package-lock.json`); a larger one fails this check. Shipped (non-development)
   packages in `package-lock.json` whose `license` names the GPL, AGPL, LGPL or a similar licence the family
   limits in a distributed build are marked for the owners' decision, not failed; Python and Rust lock files
   carry no licence, so those are for the review.
6. **Refusals.** No secrets, found by pattern anywhere in the tree. No prebuilt executables or libraries in the
   tree, and no archives (a file named as a zip, tar, gzip, 7z or similar archive, or a package such as a wheel),
   since neither the checks nor the review read what one holds; an app's own file format that happens to be a zip
   inside, under its own extension, is not an archive here. No source lines over 1000 characters and no long encoded
   blobs, so what is reviewed is what runs.
   Symbolic links in the app are never followed, by the checks or the review, and a link whose target is outside
   the app (an absolute path, or one that climbs above the repository's root) refuses the submission; commit the
   file itself instead.
7. **Names.** The `id`, the `name` and the `identifier` are not taken in formcompiler's registry, and none of them
   holds another vendor's product or company name. The one field that may name other products is `alt_of`, which
   says what the app is an alternative to, for FormPortal. A vendor's name standing as a word of its own fails;
   the same letters inside a longer word are left to the owners' decision.
8. **Block list.** The id and version are not on `registry/blocklist.json`.

The checks never install, build or run anything from the submission or its repository. They read files. That is
what makes them safe to run on anyone's pull request, with a read-only token and no secrets.

## Standards the owners review

- **The clean-room statement is believable.** `PROVENANCE.md` names the public sources the app's behaviour was
  specified from, and says that no other product's code, binary, text, artwork or data was used. The app and its
  history agree with it. An app that copies another product, in code or in look, is declined.
- **It does what it says.** The README, the summary and the behaviour match. No hidden features.
- **It respects the person.** No tracking, no telemetry, no advertising, no collecting data the app's job does not
  need. Anything it sends over the network is named in the submission's README, with where it goes and when, and
  anything it fetches on first run is fetched only with the person's consent.
- **It is safe to leave installed.** No crypto mining, no background work after the person closes it, no updater of
  its own: updates come through formcompiler's signed releases like every Form app.
- **It is lawful and kind.** No malware, no content or code the author has no right to distribute, nothing hateful
  or sexual, no impersonation of another app, author or company.
- **It looks like it belongs.** It follows the family's interface rules: dark by default and themeable, colours and
  spacing from tokens, inline icons, no layout flash when it starts, plain words in its interface.
- **It keeps the family's agent surface.** Its skills, its MCP server (when it has one) and its agent manifest
  describe what the app really does, so formadaptor can describe it to agents.
- **Its licence fits** (below).

## Licences

- **Apache-2.0 is the default path.** FormAnything writes a new app under the Apache License 2.0, and most of the
  family's apps are under it. An Apache-2.0 app can share code with them both ways.
- **The accepted licences are Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0, GPL-3.0-only and
  GPL-3.0-or-later.** `registry/licences.json` is that list, the one the checks read; the owners change it, not a
  submission. An app under another licence may still be submitted: the checks do not refuse it, they mark it for
  the owners' decision, and the licence may affect whether the app is approved.
- **The licence is weighed at review.** It is one of the standards above, not only a check: the owners ask whether
  it lets the family build, sign and redistribute the app, and what it means for the apps around it.
- **A copyleft app can be approved, and then cannot share code with the Apache-2.0 apps.** Code from an app under
  the GPL, for example, never goes into an Apache-2.0 app, and the review says so when it approves one.
- **Form code keeps its licence.** Anything in the app that came from the Form family's template or other Form
  family code stays under the Apache License 2.0 with its attribution to NodeAgentc, Inc., whatever licence the app
  itself declares.
- **Dependencies follow the family's licence rule.** Permissive licences anywhere; MPL unedited; LGPL only as
  separate, replaceable, unpatched libraries; GPL and AGPL never in a distributed build of an app that is not under
  that licence itself. Every direct dependency has a row in the app's `NOTICE.md`.

## What the registry does in return

- Hands the app off before it merges the approval. The approving owner runs `tools/handoff.py <id>` on the
  submission's pull request branch and puts the approved row it writes, which carries its hand-off record, into
  `registry/approved.json` in that same pull request; then merges. The tools refuse an approved row without its
  record, a row whose commit or version is not the submission's, and a row added in a pull request that does not
  carry its submission.
- Forks the approved repository into nodemode-dev and credits the original repository and its author by name in
  the fork's README and `NOTICE.md`, in `registry/approved.json` and in the app's FormPortal row. The fork is
  described as the forked build included with the Form family.
- Forks nothing when the submitted repository already lives in nodemode-dev, as FormBlocks does: the repository is
  its own origin, formcompiler builds it, later updates are pull requests to it, and the author named in `origin`
  is still credited in its README and `NOTICE.md`, in `registry/approved.json` (whose row says `forked: false`) and
  in the hand-off's pull requests, which say the app is already in the organisation.
- Makes the author a maintainer of that one repository, so the app keeps being theirs to develop.
- Hands the app to the family's pipeline: its entry in formcompiler, which builds, signs and releases it on macOS,
  Windows and Linux; its row in FormPortal's catalogue, so people can install and update it; its row in
  formadaptor's ids, so agents and the family's skills know it.
- Keeps every review in the open, in the pull request, with the rule, the file and the line for each request.

## Breaking the rules after approval

An app found breaking a rule after approval is handled on the fork and in the family's lists, not in the author's
own repository:

- **Malicious behaviour** (malware, data sent where the person was not told, an attempt to reach another app or
  the build's secrets): at once and without waiting for the author, every version is yanked from formcompiler's
  catalogue, the app's entry is disabled, its FormPortal row is removed, its id is added to
  `registry/blocklist.json` for every version, and the author's maintainer access to the fork ends.
- **Anything else** (a broken licence, an unnamed network call, a missing credit, a provenance problem found
  later): an issue on the fork that names the rule, and a reasonable time to fix it with a new version. Until it is
  fixed the owners may yank the affected versions and stop building new ones.
- A blocked id or version cannot come back under another id. A fixed app returns through a new pull request here.

Published release files are never deleted or replaced; a yanked version leaves the catalogue and FormPortal stops
offering it, which is formcompiler's own rule.
