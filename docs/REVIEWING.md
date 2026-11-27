# Reviewing a submission

The owners' checklist for one pull request that adds or changes `submissions/<id>/`. The rules are in
[POLICY.md](../POLICY.md); this page is the order to apply them in. Ask for changes in the pull request, naming the
rule, the file and the line.

## 1. The checks

- [ ] `verify` is green on the latest push: its first step, the kit copy's check, passed, and the report in its job
      summary shows all eight checks PASS.
- [ ] Check 3's notes are read: each SHOULD clause that does not hold is understood, and every clause listed "for
      the owners' review" is judged against `kit/CONTRACT.md` at the pinned commit. Ask for the ones that fail.
- [ ] Every `decide` line of the report, the points marked for the owners' decision, is decided and the decision
      said in the pull request: a licence off the list (checks 2 and 3), a shipped package under a licence the
      family limits (check 5).
- [ ] The pull request changes only this one folder, and `commit` is the commit the author wants built. A pull
      request that also changes `kit/` is refused: the kit is changed in FormAnything and copied here whole.

## 2. Where it came from

- [ ] `PROVENANCE.md` names real public sources, and the clean-room sentence is there.
- [ ] The repository's history agrees: no imported blocks of foreign code, no assets that look lifted, no file
      names, strings or formats that only make sense copied from another product.
- [ ] Other products are named only in `alt_of`, in `PROVENANCE.md` or as a file format.
- [ ] `origin` credits the right repository and author, especially when the submitted repository is a fork.
- [ ] Any account may submit, organisations included. When the pull request's author, the repository's owner and
      `origin.login` are not the same account (check 2 notes it, and whether the owner is an organisation), the
      author shows they may speak for the owner (a member of the organisation, or a word from the owner in the
      pull request or the repository), and `origin.login` is a person who will maintain the fork.

## 3. What it does

- [ ] The README, the summary and the app agree. Nothing hidden.
- [ ] Start `candidate` for this id when the app is worth trying; install the unsigned builds on macOS, Windows and
      Linux within their seven days, and use the app. It needs an environment named `candidate` in this
      repository's settings with both owners as required reviewers, made before its first run, since GitHub
      otherwise makes the environment on first use with no protection.
- [ ] It starts, does its main job, saves and opens its files, and closes cleanly with nothing left running.
- [ ] Every network call is named in the README's Network section; first-run downloads ask first.
- [ ] No tracking, telemetry, advertising or updater of its own.
- [ ] It looks like the family: dark by default, tokens, inline icons, no flash on start, plain words.
- [ ] Its skills, MCP server and agent manifest describe what it really does.

## 4. Licence

- [ ] `licence` fits the app (POLICY.md, "Licences"). One of the eight on `registry/licences.json` is accepted; any
      other was marked for your decision, and you decide whether the app can be approved under it.
- [ ] The pull request does not change `registry/licences.json`: the list changes only when the owners decide it,
      in a pull request of its own.
- [ ] Form family code in the app keeps Apache-2.0 and its attribution to NodeAgentc, Inc.
- [ ] For a copyleft app, the approving review says in words that it cannot share code with the Apache-2.0 apps.

## 5. Decide

Decline: close the pull request with the rule or standard it does not meet.

Approve:

- [ ] Before merging, on the pull request's branch, run `python3 tools/handoff.py <id>`. Paste its
      `dist/handoff/<id>/registry/approved-row.json` into `registry/approved.json` in this pull request, with
      `approved_by` set to your login: `id`, `repository` (the fork, `nodemode-dev/<repo>`), `forked` (false when the
      repository was already in nodemode-dev and nothing is forked), `origin`, `commit`,
      `version`, `approved_by`, `date` and `handoff`, the hand-off's record. Commit it on the branch and run the
      hand-off again: it confirms the row is its own. `python3 tools/registry.py check` refuses a row without
      `approved_by` or without its record, or at another commit, repository or `forked` than the submission; the hand-off refuses a row
      written by another run, and `verify` refuses a row whose submission is not in this pull request.
- [ ] Approve and merge with a merge commit.
- [ ] Fork the repository into nodemode-dev. In the fork's README and `NOTICE.md`, credit the original repository
      and its author by name and describe the fork as "the forked build included with the Form family". When the
      repository is already in nodemode-dev (check 2 notes it), fork nothing: confirm its README and `NOTICE.md`
      credit the author named in `origin`; the hand-off's texts say the app is already in the organisation.
- [ ] Add the author as a maintainer of that one repository.
- [ ] Open the three pull requests from `dist/handoff/<id>/`, each with its `PR_BODY_<repo>.md`: formcompiler
      `apps/<app>.json` (the file name is the entry's `app`), FormPortal's row for `catalog/products.json`,
      formadaptor's row for `spec/ids.json`. The FormPortal row credits the author too.
- [ ] When formcompiler's entry is merged and the fork's checks are green, start the first build, try the draft,
      and publish it.
