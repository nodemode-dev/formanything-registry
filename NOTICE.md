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
| GitHub Actions `actions/checkout` v7.0.1, `actions/setup-python` v7.1.0, `actions/setup-node` v7.1.0, `actions/upload-artifact` v7.0.2, `dtolnay/rust-toolchain` v1 | called by the workflows, each pinned to a full commit SHA; run on the runner, not distributed | MIT | `.github/workflows/` |
