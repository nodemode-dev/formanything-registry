# FormAnything Registry

The public gate for whole apps in the Form family. Anyone can propose an app here by pull request: the proposal is
a small folder under `submissions/<id>/` that points at a public repository and one commit of it. Tools check the
folder and the repository, the owners `@nodemode-ai` and `@gbarnai` review the app, and an approved app is handed to
formcompiler, FormPortal and formadaptor, which build it, list it and describe it to agents the way they do for
every Form app.

Nothing here builds a release, signs anything or holds a signing key. formcompiler stays the only place a Form app
is built and released. This repository records what was proposed, what was checked and who approved it.

## How an app gets in

1. You make the app. FormAnything, the family's app studio, makes a new app from its template and keeps it within
   the Form App Contract; an app made by hand must keep the same contract.
2. You open a pull request that adds `submissions/<id>/` ([SUBMITTING.md](SUBMITTING.md)). FormAnything's Submit
   step writes the folder and runs the same checks on your machine first.
3. The `verify` workflow runs `tools/check.py --changed` and writes its report into the job summary. Each of the
   eight checks in [POLICY.md](POLICY.md) must pass. The checks read the submission and the repository at the
   pinned commit; they never run anything from either.
4. An owner reads the app and its clean-room statement and tries it. When it is worth trying on all three systems,
   an owner starts the `candidate` workflow, which builds the pinned commit unsigned with the app's own launcher on
   macOS, Windows and Linux, with no secrets, and keeps the installers for seven days.
5. An owner approves and merges. In the same pull request the owner adds the app to `registry/approved.json`: the
   id, the repository, the commit, the version, who approved it and the date.
6. nodemode-dev forks the app's repository. `tools/handoff.py <id>` writes the three files the family needs: the
   app's entry for formcompiler's `apps/`, its row for FormPortal's catalogue and its row for formadaptor's
   `spec/ids.json`. An owner opens those three pull requests.
7. formcompiler builds the fork and drafts a release on it. An owner publishes the release, and FormPortal offers
   the app from its next catalogue refresh.

[SUBMITTING.md](SUBMITTING.md) says what happens to the app and its author after approval.
