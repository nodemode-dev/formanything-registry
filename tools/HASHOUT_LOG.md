# tools · HASHOUT_LOG

Why the registry's tools, schemas, data files and workflows are the way they are. Newest entry first.

## One pinned dependency · 0.1.0 (tools/requirements.txt)

The tools run on the Python standard library plus `jsonschema` 4.26.0 (MIT), pinned exactly. Nothing of a submission is built by the checks, so no Node, no Rust and no other package is needed. form.ext-registry pins `cryptography` for its signed index; this registry signs nothing, so it does not need it.
