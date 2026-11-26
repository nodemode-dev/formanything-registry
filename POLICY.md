# Registry policy

What an app must be to be approved here and to stay in the Form family. It follows form.ext-registry's policy for
extensions, adapted to whole apps: a whole app is too large to review as a diff and too dangerous to build on every
pull request, so a submission points at one commit of a public repository, the checks only read it, and a build of
it starts only when an owner starts one. `tools/check.py` checks every rule it can; the owners review the rest.

## The checks

Each changed `submissions/<id>/` must pass all eight. The report names each check, and for a failure the rule, the
file and the line.

1. **Shape.** `submission.json` follows `schema/submission.schema.json`. The folder name is its `id`. The four files
   `submission.json`, `README.md`, `PROVENANCE.md` and `CHANGELOG.md` exist.
2. **Repository.** The repository is a public GitHub repository and the commit exists in it. A `LICENSE` is at its
   root and matches the declared SPDX id, and that id is on `registry/licences.json`.
3. **The Form App Contract.** The kit's checker passes on the repository at that commit: the launcher and its `.bat`
   twin, the launcher commands the contract names, `src-tauri/tauri.conf.json` with an x.yy.z version equal to the
   submission's `version` and an identifier equal to its `identifier`, `agents/manifest.json` valid against
   formadaptor's agent manifest schema, a skills folder whose packs have valid `SKILL.md` front matter, `.mcp.json`,
   `NOTICE.md`, `.github/workflows/ci.yml`, `CLAUDE.md`, `apps/<id>.json` and `apps/products-row.json`. In 0.1.0
   the kit copy is not here yet, and this check reports that it was not run (see the [README](README.md)).
4. **The proposed registry entry.** `apps/<id>.json` from the repository, with `repository` set to
   `nodemode-dev/<repo>`, is accepted by formcompiler's own `scripts/registry.py check`, cloned at run time.
5. **Dependencies.** A lock file is present for each toolchain the entry names: `package-lock.json` for Node, a
   pinned requirements file for Python, `Cargo.lock` for Rust. `NOTICE.md` has a row for every direct dependency.
   A dependency under a licence the family never puts in a distributed build (GPL or AGPL in an app that is not
   itself under that licence, or anything without an open-source licence) is reported for the owners.
6. **Refusals.** No secrets, found by pattern anywhere in the tree. No prebuilt executables or libraries in the
   tree. No source lines over 1000 characters and no long encoded blobs, so what is reviewed is what runs.
7. **Names.** The `id`, the `name` and the `identifier` are not taken in formcompiler's registry, and none of them
   holds another vendor's product or company name. The one field that may name other products is `alt_of`, which
   says what the app is an alternative to, for FormPortal.
8. **Block list.** The id and version are not on `registry/blocklist.json`.

The checks never install, build or run anything from the submission or its repository. They read files. That is
what makes them safe to run on anyone's pull request, with a read-only token and no secrets.
