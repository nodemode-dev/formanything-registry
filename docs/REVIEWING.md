# Reviewing a submission

The owners' checklist for one pull request that adds or changes `submissions/<id>/`. The rules are in
[POLICY.md](../POLICY.md); this page is the order to apply them in. Ask for changes in the pull request, naming the
rule, the file and the line.

## 1. The checks

- [ ] `verify` is green on the latest push, and the report in its job summary shows all eight checks. In 0.1.0
      `verify` is red for every submission because check 3 is NOT RUN: confirm that it is the only check not
      PASS in the report.
- [ ] In 0.1.0 check 3 is not run: open the repository at the pinned commit and confirm by reading that the
      launcher and its `.bat` twin, `src-tauri/tauri.conf.json`, `agents/manifest.json`, the skills folder,
      `.mcp.json`, `NOTICE.md`, `.github/workflows/ci.yml`, `CLAUDE.md`, `apps/<id>.json` and
      `apps/products-row.json` are there.
- [ ] Anything check 5 reported for the owners (a dependency licence) is understood and acceptable.
- [ ] The pull request changes only this one folder, and `commit` is the commit the author wants built.

## 2. Where it came from

- [ ] `PROVENANCE.md` names real public sources, and the clean-room sentence is there.
- [ ] The repository's history agrees: no imported blocks of foreign code, no assets that look lifted, no file
      names, strings or formats that only make sense copied from another product.
- [ ] Other products are named only in `alt_of`, in `PROVENANCE.md` or as a file format.
- [ ] `origin` credits the right repository and author, especially when the submitted repository is a fork.

## 3. What it does

- [ ] The README, the summary and the app agree. Nothing hidden.
- [ ] Start `candidate` for this id when the app is worth trying; install the unsigned builds on macOS, Windows and
      Linux within their seven days, and use the app.
- [ ] It starts, does its main job, saves and opens its files, and closes cleanly with nothing left running.
- [ ] Every network call is named in the README's Network section; first-run downloads ask first.
- [ ] No tracking, telemetry, advertising or updater of its own.
- [ ] It looks like the family: dark by default, tokens, inline icons, no flash on start, plain words.
- [ ] Its skills, MCP server and agent manifest describe what it really does.

## 4. Licence

- [ ] `licence` is on `registry/licences.json` and fits the app (POLICY.md, "Licences").
- [ ] A licence added to the list in this pull request is open source and has a reason.
- [ ] Form family code in the app keeps Apache-2.0 and its attribution to NodeAgentc, Inc.
- [ ] For a copyleft app, the approving review says in words that it cannot share code with the Apache-2.0 apps.

## 5. Decide

Decline: close the pull request with the rule or standard it does not meet.

Approve:

- [ ] On the pull request's branch run `python3 tools/handoff.py <id>`. Paste its
      `dist/handoff/<id>/registry/approved-row.json` into `registry/approved.json` in this pull request, with
      `approved_by` set to your login: `id`, `repository` (the fork, `nodemode-dev/<repo>`), `origin`, `commit`,
      `version`, `approved_by` and `date`. `python3 tools/registry.py check` refuses the row until `approved_by` is
      filled in.
- [ ] Approve and merge with a merge commit.
- [ ] Fork the repository into nodemode-dev. In the fork's README and `NOTICE.md`, credit the original repository
      and its author by name and describe the fork as "the forked build included with the Form family".
- [ ] Add the author as a maintainer of that one repository.
- [ ] Open the three pull requests from `dist/handoff/<id>/`, each with its `PR_BODY_<repo>.md`: formcompiler
      `apps/<app>.json` (the file name is the entry's `app`), FormPortal's row for `catalog/products.json`,
      formadaptor's row for `spec/ids.json`. The FormPortal row credits the author too.
- [ ] When formcompiler's entry is merged and the fork's checks are green, start the first build, try the draft,
      and publish it.
