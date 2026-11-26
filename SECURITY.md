# Security policy

## Reporting a problem

If an approved app does something harmful, leaks data or reaches further than it says, or the registry's own
checks or workflows are at fault, tell the owners privately: use GitHub's **Report a vulnerability** on this
repository (Security, Advisories), or email `mackin@nodemode.ai`. Please do not open a public issue for something
that could be abused before it is fixed. Say which app, which version or commit, what happens and how to see it
happen.

You get an answer within three working days. A harmful app is stopped first and investigated after. We keep you
informed while it is fixed and credit you in the changelog, unless you would rather not be named.

A problem in an approved app's own code belongs to its fork in nodemode-dev, reported privately there the same
way. A problem in how apps are built, signed or released belongs to
[formcompiler's security policy](https://github.com/nodemode-dev/formcompiler/security), and a problem in
FormAnything itself (the studio on your own machine) to FormAnything's.

## Supported versions

The registry has no releases to install: what counts is `main`. Fixes go into `main`.

| What | Supported |
| --- | --- |
| The registry's tools, schema, workflows and lists on `main` | Yes |
| The newest released version of each approved app | Yes, on its fork |
| Older versions of an approved app | Yanked or blocked if affected; not fixed in place |
