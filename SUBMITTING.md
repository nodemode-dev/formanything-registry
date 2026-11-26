# Submitting an app

Every proposed app is a folder in this repository, `submissions/<id>/`, opened as a pull request. The folder does
not hold the app: it points at a public GitHub repository and one commit of it, and says what the app is, where its
behaviour came from and what changed. There are two ways to open one. Read [POLICY.md](POLICY.md) first: it says
what an app must be to be approved.

Anyone with a GitHub account may submit. One app per pull request, and only that app's folder in it.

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

## By hand

1. Make sure your app keeps the Form App Contract at the commit you will submit (POLICY.md, check 3) and push that
   commit to your public repository.
2. Fork `nodemode-dev/formanything-registry` and clone your fork.
3. Add `submissions/<id>/`, where `<id>` is your app's id:

   ```
   submissions/<id>/
     submission.json    what the app is and where it lives (below)
     README.md          what the app does, one screenshot, what it sends over the network
     PROVENANCE.md      the clean-room statement
     CHANGELOG.md       an entry for the submitted version
     screenshot.png     the screenshot the README shows (any name, kept in the folder)
   ```

   Nothing else: no app source, no build output, no binaries.
4. Run the checks:

   ```sh
   python3 tools/check.py submissions/<id>
   ```

   They need Python 3.12 with the `jsonschema` package, git and a network connection to GitHub. Fix every error
   they print; [POLICY.md](POLICY.md) says what each check wants.
5. Commit on a branch, push it to your fork and open a pull request against `main`. Fill in the pull request
   template: what the app does, what it sends over the network, and its licence.
