# Notices

formanything-registry
Copyright 2026 NodeAgentc, Inc.
https://github.com/nodemode-dev/formanything-registry

This product is licensed under the Apache License 2.0 (see `LICENSE`, SPDX `Apache-2.0`).

## Third-party works

Every dependency, binary, font or asset gets a row here before it lands, with its license and where it lives.

| Component | Use | License | Where |
| --- | --- | --- | --- |
| jsonschema 4.26.0 | validates `submission.json` and the family schemas in the checks; installed to run them, not distributed | MIT | `tools/requirements.txt` |
| The registry's icon, dark and light, 256 px: FormAnything's icon, the owner's own art of 14 December 2026, resized from its 1024 px originals | the icon at the top of `README.md` | the owner's own work, Copyright 2026 NodeAgentc, Inc., used here by the owner | `assets/registry-icon-dark.png`, `assets/registry-icon-light.png` |
| GitHub Actions `actions/checkout` v7.0.1, `actions/setup-python` v7.1.0, `actions/setup-node` v7.1.0, `actions/setup-go` v7.1.0, `actions/upload-artifact` v7.0.2, `dtolnay/rust-toolchain` v1 | called by the workflows, each pinned to a full commit SHA; run on the runner, not distributed | MIT | `.github/workflows/` |
| The Form App Contract kit (the `kit/` of FormAnything 0.14.0; the SHA-256 of its `kit.sha256` begins `4ed5e0cb1778`): the contract, its schemas, `formapp.py`, `kit_hashes.py`, the licence texts `new` writes, the list of template fixes in `fixes.json`, the family's ids, hues and ports in `family.json`, the app template and the Python, Go, Rust and Web kits in `stacks/` | vendored unchanged from FormAnything (nodemode-dev/formanything) with its `kit.sha256`; check 3 runs its checker | Apache-2.0, Copyright 2026 NodeAgentc, Inc. | `kit/` |
| The standard texts of MIT, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0 and GPL-3.0, carried by the kit as data | written by the kit's `new` into an app made under that licence; they license nothing in this repository | each text is its steward's, copied verbatim as its own terms allow; the kit's log names where each was taken from | `kit/licences/` |
| Inter and the monospace font of `@fontsource/inter` 5.3.0 and `@fontsource/jetbrains-mono` 5.3.0, as `.woff2` files with their licence texts | carried by the kit's app template; never loaded by the registry's tools | OFL-1.1, Copyright 2016 The Inter Project Authors and Copyright 2020 the monospace font's project authors (each `LICENSE.txt`) | `kit/template/frontend/public/fonts/` |
| The Form family's shared agent dock module 2.3.1, listed file by file in its `MANIFEST.json` | carried by the kit's app template | Apache-2.0, Copyright 2026 NodeAgentc, Inc. | `kit/template/frontend/src/dock/` |

The kit's app template also names the packages an app made from it installs, with their licences, in
`kit/template/NOTICE.md`. Only their names, versions and lock files are in this repository; none of them is installed
or distributed by it.
