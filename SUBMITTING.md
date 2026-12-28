# Submitting an app

Every proposed app is a folder in this repository, `submissions/<id>/`, opened as a pull request. The folder does
not hold the app: it points at a public GitHub repository and one commit of it, and says what the app is, where its
behaviour came from and what changed. There are two ways to open one. Read [POLICY.md](POLICY.md) first: it says
what an app must be to be approved.

Any GitHub account may submit, a person's or an organisation's. The account that opens the pull request, the
account that owns the repository and the `origin.login` to be credited may all differ, for example a member
submitting an organisation's app; the owners then check that whoever submits may speak for the repository's owner,
and that `origin.login` names a person who will maintain the fork, since an organisation cannot be made a
maintainer of a repository. One app per pull request, and only that app's folder in it.

## With FormAnything

FormAnything's Submit step does the work for an app it made or opened:

1. It reads the app's project and writes `submissions/<id>/` in the layout below into a folder you choose: the
   fields of `submission.json` from the app's own files, the README, `PROVENANCE.md` and `CHANGELOG.md` from what you
   wrote in the app, and the screenshot.
2. It runs the same eight checks as `tools/check.py` on your machine, against the commit you pushed, and shows the
   report. Fix what it names in the app, push a new commit and submit again.
3. When the report is clean it shows the `git` and `gh` commands that fork this repository, commit the folder on a
   branch and open the pull request. Run them, then follow the pull request as described under
   [What happens next](#what-happens-next).

The commit you submit must be pushed to your public repository before you submit: the checks fetch it from there.
On your machine they read it from your clone instead, which must be at that commit with no uncommitted change to
its files; the report says so, and refuses otherwise. An app whose repository is already in nodemode-dev may still
be private: `verify` then cannot read it, and the owners choose whether the pull request waits until the
repository is public or an owner runs the checks from a local clone and posts the report
([docs/REVIEWING.md](docs/REVIEWING.md#a-private-app)).

## By hand

1. Make sure your app keeps the Form App Contract at the commit you will submit (POLICY.md, check 3), that its
   repository holds no secret, prebuilt binary, archive, source line over 1000 characters or link out of the
   repository (check 6), and push that commit to your public repository.
2. Fork `nodemode-dev/formanything-registry` and clone your fork.
3. Add `submissions/<id>/`, where `<id>` is your app's id:

   ```
   submissions/<id>/
     submission.json    what the app is and where it lives (below)
     README.md          what the app does, one screenshot, what it sends over the network
     PROVENANCE.md      the clean-room statement
     CHANGELOG.md       an entry for the submitted version
     screenshot.png     the one screenshot the README shows: PNG, JPEG or WebP, at most 5 MiB
   ```

   Nothing else: no second image, no folder, no link, no app source, no build output, no binaries. Check 1 refuses
   anything else by name. The screenshot may have any name, but its type is read from its first bytes and its name
   must end in that type's extension (`.png`, `.jpg` or `.jpeg`, `.webp`).
4. Run the checks:

   ```sh
   pip install -r tools/requirements.txt
   for r in formcompiler formadaptor formportal; do git clone --depth 1 "https://github.com/nodemode-dev/$r.git" "../$r"; done
   python3 tools/check.py --formcompiler ../formcompiler --formadaptor ../formadaptor --formportal ../formportal submissions/<id>
   ```

   They need Python 3.12, git and a network connection to GitHub, and they read the three family repositories the
   way the `verify` workflow does. Fix every error they print; [POLICY.md](POLICY.md) says what each check wants.
   Check 3 runs the Form App Contract kit copied in `kit/`; to see its whole report on your own checkout, with the
   SHOULD clauses and the clauses left to review, run `python3 -I kit/tools/formapp.py validate <your checkout>`.
5. Commit on a branch, push it to your fork and open a pull request against `main`. Fill in the pull request
   template: what the app does, what it sends over the network, and its licence.

## `submission.json`

The format is `formanything-submission`, version 1, and its schema is the Form App Contract kit's
[`kit/schema/submission.schema.json`](kit/schema/submission.schema.json), which
[`schema/submission.schema.json`](schema/submission.schema.json) copies exactly. Every field is required; a field
the schema does not list is refused.

```json
{
  "format": "formanything-submission",
  "format_version": 1,
  "id": "tidechart",
  "name": "TideChart",
  "kind": "charts",
  "summary": "Draws tide tables as charts you can print.",
  "licence": "Apache-2.0",
  "repository": "https://github.com/example-author/tidechart",
  "commit": "0123456789abcdef0123456789abcdef01234567",
  "version": "0.1.0",
  "identifier": "io.example.tidechart",
  "alt_of": "",
  "platforms": ["macos-arm64", "macos-x64", "linux-x64", "windows-x64"],
  "project_extensions": [".tide"],
  "minimum_os": { "macos": "macOS 13", "windows": "", "linux": "" },
  "author": "Example Author",
  "contact": "https://github.com/example-author",
  "origin": {
    "repository": "https://github.com/example-author/tidechart",
    "author": "Example Author",
    "login": "example-author",
    "fork": "nodemode-dev/tidechart"
  }
}
```

| Field | What it holds |
| --- | --- |
| `format`, `format_version` | Always `"formanything-submission"` and `1`. |
| `id` | The app's id: lower-case letters, digits and hyphens, starting with a letter, 2 to 32 characters. It is the folder name here, the catalogue id in FormPortal and the name of the app's file in formcompiler's `apps/`. It must not be taken there (check 7). |
| `name` | The display name, up to 40 characters. No other vendor's product or company name. |
| `kind` | The catalogue kind FormPortal groups apps by, for example `cad` or `bricks`: lower-case letters and hyphens, 2 to 24 characters. |
| `summary` | One sentence saying what the app does, up to 160 characters. FormPortal shows it. |
| `licence` | The SPDX id of the app's licence, for example `Apache-2.0`, matching the `LICENSE` at the repository's root (check 2). The accepted licences are the eight in [`registry/licences.json`](registry/licences.json); another is not refused but marked for the owners' decision, and it may affect whether the app is approved ([POLICY.md](POLICY.md), "Licences"). |
| `repository` | The public GitHub repository the commit is in, as `https://github.com/<owner>/<repo>`: as GitHub shows it, with no `.git` and no slash at the end. |
| `commit` | The full 40-character commit the submission is reviewed at, in lowercase, as `git rev-parse HEAD` prints it; not a branch, a tag or a short commit. The checks, the review and the first build all use this commit and no other. |
| `version` | The app's version at that commit, by the family rule x.yy.z (x 0 to 9, yy 0 to 99, z 0 to 9, no zero padding). It equals the version in `src-tauri/tauri.conf.json`. The kit's schema allows a `-beta.N` or `-rc.N` suffix, but the registry takes released versions only (check 1). |
| `identifier` | The bundle identifier in `src-tauri/tauri.conf.json`, in reverse domain form, for example `io.example.tidechart`. |
| `alt_of` | What the app is offered instead of, as FormPortal shows it, up to 60 characters; empty when nothing. This is the one field that may name other products. |
| `platforms` | The desktop targets, by formcompiler's platform names: `macos-arm64`, `macos-x64`, `macos-universal`, `linux-x64`, `linux-arm64`, `windows-x64`, `windows-x86`, `windows-arm64`. |
| `project_extensions` | The file extensions of the app's own project files, each with its leading dot, for example `[".tide"]`; empty when it has none. |
| `minimum_os` | The oldest system the app runs on, with all three of `macos`, `windows` and `linux`, for example `{"macos": "macOS 13", "windows": "", "linux": ""}`. Leave a value empty when there is nothing to say. |
| `author` | The person or organisation who made the app, as they want to be credited, up to 100 characters. An app made with FormAnything's New starts with the template's notice, which names NodeAgentc, Inc.; give your own name (FormAnything 0.12.1's Submit asks for it), or the owners ask in the review. |
| `contact` | An email address or a URL where the owners reach you during the review, 3 to 200 characters. |
| `origin` | The original repository and its author, who are credited by name when the app is forked into nodemode-dev: `repository` (as above), `author`, `login` (the GitHub login of the person added as a maintainer of the fork; for an organisation's app, a person who speaks for it, since an organisation cannot be a maintainer) and `fork` (`nodemode-dev/<repo>`, with the submitted repository's name). Usually `repository` is the same as above; it differs when the submitted repository is itself a fork of someone else's work. For an app whose repository is already in nodemode-dev, `fork` is that repository, nothing is forked, and an `origin.repository` in nodemode-dev must be the submitted repository. |

The fields are the ones FormPortal's catalogue row and formcompiler's entry need, so `tools/handoff.py` can write
both from this file and the app's own `apps/<id>.json` after approval.

## `README.md`

For the owners and for anyone reading the pull request, in plain words:

- what the app does and who it is for, in a few sentences;
- one screenshot, kept in the folder and shown with a relative link, of the app as it is at the submitted commit;
- a **Network** section: everything the app sends or fetches over the network, where it goes, when, and whether
  the person is asked first. If it sends nothing, say so.
- anything it downloads on first run (a parts library, a model, a font), from where, and under which licence.

## `PROVENANCE.md`

The clean-room statement. The Form family writes its apps from functional descriptions only, and this file says
how yours was written:

- the public sources the app's behaviour was specified from: manuals, published file format descriptions,
  standards, videos, your own use of a product, each named so the owners can look;
- the third-party code the app uses, as listed in its `NOTICE.md`, with licences;
- this sentence, or one that says the same: "No other product's source code, binary, help text, artwork or data was
  opened, copied or used to make this app."

Name another product here only to say what was studied or what file format is read or written. If something in
the app came from a source that does not fit the sentence, say what and why rather than leaving it out.

## `CHANGELOG.md`

An entry for the submitted version, headed with that version, saying what the app does at that version or what
changed since the last one. Later versions add an entry above it. The heading is a markdown heading that names the
version on its own, such as `## 1.2.0` or `## v1.2.0` followed by its date; a pre-release such as `1.2.0-rc.1`, or
a heading inside a code block, does not count. The entry may be as long as it needs, with lines as long as its
sentences.

## What happens next

- The `verify` workflow runs `tools/check.py --changed` and puts the report in the job summary. A red check is fixed
  in your app's repository: push the fix, put the new commit (and the new version, if it changed) into
  `submission.json` on your branch, and the checks run again. A red check 3 names the contract clause, its rule,
  the file and the line; a red step before the checks, the kit copy's own check, is not yours to fix.
- `@nodemode-ai` or `@gbarnai` reads the submission, the repository at the pinned commit and the clean-room
  statement, following [docs/REVIEWING.md](docs/REVIEWING.md), and asks for changes in the pull request where
  something does not meet [POLICY.md](POLICY.md).
- When the app is worth trying on all three systems, an owner starts the `candidate` workflow for your submission.
  It builds the pinned commit unsigned with your app's own launcher on macOS, Windows and Linux, with no secrets
  and a read-only token, and keeps the installers for seven days. While your pull request is
  open, the owner gives the workflow its number, and it takes only your `submission.json` from it. The owners
  install and use them; you may be asked to fix what they find.
- The owner approves: before merging, the owner runs `tools/handoff.py <id>` on your pull request's branch, which
  writes the files the family needs and your app's approved row, adds that row to `registry/approved.json` in the
  same pull request, and merges. Or the owner declines and closes the pull request, saying which rule or standard it does not meet. A declined app is
  not resubmitted under another id; a new pull request for the same id, once the reason is fixed, is welcome.

## What happens after approval

1. **nodemode-dev forks your repository.** The fork, `nodemode-dev/<repo>`, is what formcompiler builds; your own
   repository stays yours and is never changed by the family.
2. **You and your repository are credited by name.** The fork's README and `NOTICE.md` name the original
   repository and its author (from `origin` in `submission.json`), and so do `registry/approved.json` and the app's
   row in FormPortal. The fork is described as "the forked build included with the Form family".
3. **You become a maintainer of the fork.** Of that one repository only, so you keep developing your app where the
   family builds it.
4. **Three pull requests list the app.** The hand-off that ran before the merge wrote the files and their pull
   request texts into `dist/handoff/<id>/`, and an owner opens them: the app's entry in formcompiler's `apps/<id>.json`, with
   `repository` set to the fork; its row in FormPortal's `catalog/products.json`; and its row in formadaptor's
   `spec/ids.json`.
5. **formcompiler builds the fork.** Once the entry is merged and the fork's own checks pass on `main`, an owner
   starts the first build. formcompiler builds, signs and drafts the release `v<version>` on the fork for macOS,
   Windows and Linux, and an owner publishes it. FormPortal offers the app from its next catalogue refresh, and
   formadaptor proposes the app's skills and agent description to the family's agent repositories.

When the submitted repository already lives in nodemode-dev, as FormBlocks does at `nodemode-dev/formblocks`, it
names that repository as both `repository` and `origin.fork`, and nothing is forked: the repository is its own
origin and is what formcompiler builds, later updates are pull requests to it, the author in `origin` is still
credited by name and `origin.login` is a maintainer of it, the approved row says `forked: false`, and the
hand-off's pull requests say the app is already in the organisation instead of describing a fork.

## Updating an app

Every later update is a pull request to the fork, `nodemode-dev/<repo>`, not to this repository. Raise the version
by the x.yy.z rule at every place the app writes it, add a `CHANGELOG.md` entry, and let the fork's checks pass. An
owner reviews and merges it, and starts formcompiler's build of the new version. Work in your own repository reaches
the family only when it is proposed to the fork this way.

Come back here only when what the submission says changes: the name, the kind, the summary, the identifier or the
licence. That is a pull request that changes `submissions/<id>/`, checked and reviewed like the first one, because
it changes what the family lists. A change of licence is reviewed again against [POLICY.md](POLICY.md).

## Withdrawing an app

Before approval, close your pull request; nothing is kept.

After approval, open an issue here that says why. The owners disable the app's entry in formcompiler and remove its
FormPortal row, so it is no longer built or offered. Releases already published stay where they are, as
formcompiler keeps every published release; a version can be yanked from the catalogue. The licence you chose
already allows the family to keep what it released, and the owners decide with you whether the fork is archived.
