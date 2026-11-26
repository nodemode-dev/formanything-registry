# tools · HASHOUT_LOG

Why the registry's tools, schemas, data files and workflows are the way they are. Newest entry first.

## The submission schema · 0.1.0 (schema/submission.schema.json)

A submission names its format as `format` and `format_version`, the way formadaptor's `ids.json` and FormPortal's `products.json` do, because `version` is taken by the app's own version. The `id` follows FormPortal's catalogue id pattern, since it becomes the catalogue id, the folder name and, for a new app, the formcompiler file name. `kind`, `identifier`, `project_extensions` and `minimum_os` use FormPortal's and formcompiler's own patterns so a submission that passes here cannot be refused there for shape. `version` is the family rule x.yy.z with no zero padding. `origin` holds the original repository and author, so the hand-off can credit them when the app is forked into nodemode-dev (the owner's answer of 26 November 2026); it is usually the same as `repository`, and differs when the submitted repository is itself someone else's fork. `licence` is an SPDX id by pattern only; whether it is accepted is a registry decision kept in `registry/licences.json`, not in the schema.

## One pinned dependency · 0.1.0 (tools/requirements.txt)

The tools run on the Python standard library plus `jsonschema` 4.26.0 (MIT), pinned exactly. Nothing of a submission is built by the checks, so no Node, no Rust and no other package is needed. form.ext-registry pins `cryptography` for its signed index; this registry signs nothing, so it does not need it.
