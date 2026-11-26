# Contributing to formanything-registry

Thank you for helping. This repository is the public gate for whole apps in the Form family: every outside app
formcompiler builds was proposed, checked and approved here. It is not an app's codebase, so contributing here works
differently from the Form apps: almost every contribution is a submission, and the registry's own tools change
rarely and carefully.

## Which contribution you are making

| You want to | How |
| --- | --- |
| Propose your app | A pull request that adds `submissions/<id>/`. Follow [SUBMITTING.md](SUBMITTING.md); FormAnything's Submit step writes the folder for you. |
| Update your approved app | A pull request to its fork in nodemode-dev, not here ([SUBMITTING.md](SUBMITTING.md), "Updating an app"). Come here only when the name, kind, summary, identifier or licence changes. |
| Fix or improve someone else's app | An issue or pull request on that app's fork in nodemode-dev. A pull request here that changes another author's `submissions/<id>/` is accepted only with that author's approval on it, or from a maintainer. |
| Report a harmful app, or a way past the checks | Privately, as [SECURITY.md](SECURITY.md) says. Not a public issue. |
| Withdraw your app | Close your pull request, or after approval open an issue here that says why. |
| Propose a licence for the list | Add it to `registry/licences.json` in the pull request of the app that needs it, with a reason ([POLICY.md](POLICY.md), "Licences"). |
| Improve the registry itself: the checks, the hand-off, the schema, the workflows, the documents | A pull request as described under [Changing the registry itself](#changing-the-registry-itself). |
| Change the Form App Contract: the launcher, the files an app must have | **Not here.** The contract is FormAnything's `kit/`, and from 0.2.0 this repository keeps an unchanged copy of it. Open an issue on FormAnything; once the kit changes, the maintainers copy the whole kit here again. |

## Submitting an app

[SUBMITTING.md](SUBMITTING.md) has the steps and the folder, and [POLICY.md](POLICY.md) says what an app must be to
get in and stay in. Some things the maintainers ask of every submission, beyond the checks:

- One app per pull request, and only that app's folder in it.
- The commit you pin is the commit you want reviewed and built. Pin a new one when you push a fix.
- The app's source is readable, not minified or generated past recognition, and its lock files say exactly what
  it is built with.
- Everything the app sends over the network is named in the submission's README.
- Your own words, pictures and code, or ones you have the right to share under the licence you chose, credited in
  the app's `NOTICE.md`.
- Other products' names appear only in `alt_of`, in `PROVENANCE.md` to say what was studied, or to name a file
  format; never in the app's name, identifier or commands.

A submission that fails a check stays open while you fix it. A submission that breaks the policy is closed with the
rule it breaks, and a declined app is not resubmitted under another id.
