# Reviewing a submission

The owners' checklist for one pull request that adds or changes `submissions/<id>/`. The rules are in
[POLICY.md](../POLICY.md); this page is the order to apply them in. Ask for changes in the pull request, naming the
rule, the file and the line.

## 1. The checks

- [ ] `verify` is green on the latest push: its first step, the kit copy's check, passed, and the report in its job
      summary shows all eight checks PASS. For an app in nodemode-dev whose repository is still private, `verify`
      fails check 2 with `repository.access` and cannot do more; then the owners choose: the pull request waits until
      the repository is public and `verify` is run again, or an owner's local report, posted in the pull request,
      stands in for it until then ([A private app](#a-private-app)).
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
- [ ] `origin` credits the right repository and author, especially when the submitted repository is a fork. An app
      made with FormAnything's New starts with the template's notice, which names NodeAgentc, Inc.: when the credit
      still says so and the repository is not in nodemode-dev, check 2 notes it for this review. Ask the submitter
      who made the app, and have the name put right in `submission.json` before approving.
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
- [ ] For an open pull request, from a fork or not, start `candidate` on `main` with the id and the pull request's
      number in `pull_request`. It takes the tools from `main` and only `submissions/<id>/submission.json` from the
      pull request. The first job prints the pull request's head commit and the app's commit: check that both are the
      ones you reviewed. Never push the pull request's own branch here to build it: a run started on that branch runs
      its tools.
- [ ] It starts, does its main job, saves and opens its files, and closes cleanly with nothing left running.
- [ ] Every network call is named in the README's Network section; first-run downloads ask first.
- [ ] No tracking, telemetry, advertising or updater of its own.
- [ ] It looks like the family: dark by default, tokens, inline icons, no flash on start, plain words. From the kit of FormAnything 0.11.0, check 3's notes say it plainly: 4.23 (the family's shell: menu bar, sidebar with the brand, Home, Preferences and Help), 4.19 (the 26 themes with FORM-DARK, the accent with readable text), 4.20 (interface size), 1.7 (a hue and ports of its own, not another app's), 6.21 and 6.22 (dock 2.3.1, finder 1.2.0, Grok). A note on any of these is a question for the author before approval; the app's screens beside a family app's settle the rest.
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
      `approved_by` or without its record, a second row for the same id, or one at another commit, repository or
      `forked` than the submission; the hand-off refuses a row written by another run and one that differs from its
      own in anything but `approved_by` and `date`, and `verify` refuses a row whose submission is not in this pull
      request.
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

## A private app

An app already in nodemode-dev may keep its repository private until its release. What the workflows can do for it:

- `verify` runs with this repository's own token, read only, which GitHub limits to this repository. It cannot read
  another private repository, and nothing is added to let it: no secret, no wider permission, no
  `pull_request_target`. So check 2 fails with `repository.access`, whose sentence in the job summary says the
  repository does not exist or is private to this run, and checks 3 to 6 report NOT RUN. Checks 1, 7 and 8 still
  run, since they read only the submission folder and the family's lists.
- `candidate` checks the app out with the same kind of token, so it cannot build a private app either.
- `self-check` checks every merged submission on each push, so a submission merged while its repository is private
  turns `self-check` red at check 2 until the repository is public. That is expected, not a broken registry.
- Once the repository is public, re-running the failed `verify` job (or `self-check`) reads it with no change to any
  file.

So the owners choose one of two paths for the pull request, neither of them the default, and say which in it:

- **Wait.** Nothing more is run until the repository is public. Then `verify` is run again, and the review, the
  hand-off (which can then fetch the app, so it needs no `--source`) and the merge follow as for any app, and
  `self-check` never goes red for it.
- **A local report.** An owner runs the checks on their own machine, where their own git credentials can read the
  repository, and posts the report in the pull request as the record, as below. The review, the hand-off with
  `--source` and the merge can then happen while the repository is private, and `self-check` stays red at check 2
  for the app until it is public.

The local report:

```sh
gh pr checkout <number>
C=$(python3 -c "import json; print(json.load(open('submissions/<id>/submission.json'))['commit'])")
git clone -q https://github.com/nodemode-dev/<repo>.git ../<repo>-check && git -C ../<repo>-check checkout -q "$C"
python3 tools/check.py submissions/<id> --source ../<repo>-check \
  --formcompiler ../formcompiler --formadaptor ../formadaptor --formportal ../formportal --markdown ../<id>-report.md
gh pr comment <number> --body-file ../<id>-report.md
```

The family checkouts are fresh clones, as in the [README](../README.md#tools). `--source` reads the submitted
commit from the checkout's object store and refuses a checkout whose `HEAD` is another commit or whose files have
uncommitted changes, so use a fresh clone at the commit, as above. `--markdown` writes the report for the pull
request; the tools never post anything, so the last line is yours to run or the file is yours to paste. Before
relying on a posted report, read its first lines: "judged by the registry at ... with no local change to tools/,
kit/, schema/ or registry/", the kit copy and the three family commits, and per submission "Read from: a local
checkout, ..., at commit ...: its HEAD is the submitted commit and none of its files differs from it", where the
commit must be the one in `submission.json` on the pull request's latest push. A report with local changes to the
tools is not the registry's judgement. A new push to the pull request needs a new report. The hand-off reads the
app the same way: `python3 tools/handoff.py <id> --source ../<repo>-check`.

## The first submission

FormBlocks, `nodemode-dev/formblocks`, is the first app through this gate. It is already in nodemode-dev, so
nothing is forked for it, and its credited login is `nodemode-ai`. FormBlocks is private on the day, so the two
paths of [A private app](#a-private-app) apply, and which one is taken is the owners' choice, not this page's.

What must exist before the day:

1. The environment `candidate` in this repository's settings, with both owners as required reviewers. It must
   exist before `candidate` first runs, or GitHub makes it on first use with no protection. It is not used for
   FormBlocks while FormBlocks is private, since `candidate` cannot check it out.
2. The owners' choice between waiting and a local report, agreed between them and said in the pull request.
3. This registry's `main` at the version that carries this page, so `verify`, Submit and an owner's local run
   judge with the same tools and the same kit copy (the report's first lines name both).
4. For a local report, on the reviewing owner's machine: Python 3.12 or newer with `jsonschema` 4.26.0
   (`tools/requirements.txt`), git credentials that can read `nodemode-dev/formblocks`, a fresh clone of it at the
   submitted commit, and fresh clones of formcompiler, formadaptor and formportal beside the registry clone.
   Waiting needs nothing more.

On the day, and after it:

1. FormBlocks' author opens the pull request that adds `submissions/formblocks/`, from FormAnything's Submit step.
   GitHub does not let the author of a pull request approve it, so the other owner reviews and approves.
2. `verify` runs on it. Its summary shows checks 1, 7 and 8 PASS, check 2 FAIL with `repository.access` (GitHub
   did not let the run read the repository: it does not exist, or it is private to the run's token) and checks 3
   to 6 NOT RUN. That is the truth while FormBlocks is private, on either path; nothing in the submission changes
   for it.
3. On the local path, the reviewing owner runs the local report and posts it as a comment, and sections 1 to 4
   above apply to it as for any app. On the waiting path, the review waits until the repository is public and
   `verify`, run again, passes all eight. Either way the owners try the app on the three systems from its own
   builds, or start `candidate` once it is public.
4. The approving owner runs the hand-off on the branch (with `--source` on the local path, without it once the
   repository is public), pastes the approved row with their login and changes nothing else in it, commits it on
   the branch, runs the hand-off again to see the row confirmed, and runs `python3 tools/registry.py check`. The
   row says `forked: false`; its `date` is the day the hand-off ran, by the owner's own clock.
5. The approving owner merges. On the local path that is before the repository is public, so `self-check` stays
   red at check 2 for FormBlocks until it is, and is re-run then.
6. An owner opens the three pull requests from `dist/handoff/formblocks/` with their texts: formcompiler's entry
   first, then formadaptor's row, whose own check is in step only once formcompiler's entry is merged, and
   FormPortal's row. Nothing is forked; check that FormBlocks' README and `NOTICE.md` name its author.
7. On the local path, once the repository is public, re-run the pull request's `verify` (or `self-check` on
   `main`) so the registry's own run is on record beside the local report.
