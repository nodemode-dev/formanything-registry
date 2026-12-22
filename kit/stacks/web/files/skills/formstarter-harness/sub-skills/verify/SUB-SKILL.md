---
name: verify
description: Proves a FormStarter change with the checks that already exist, cheapest first, and mirrors CI. Use for doctor, compile, selfcheck, typecheck, the window build, the health probe, the MCP smoke, agents sync --check and the Form App Contract check.
---

# Verify

The owner forbids self-written tests until asked: no test file, harness, fixture runner or `tests/` folder. Verification is the set of checks that already exist, run for real, with what they printed reported.

## Tiers, cheapest first

1. Toolchain: `./formstarter doctor`. Exit 0 means no FAIL line.
2. Compile: from `src-tauri/agent/`, `cargo clippy --locked --all-targets -- -D warnings` and `cargo build --release --locked` succeed.
3. Selfcheck: `src-tauri/agent/target/release/formstarter-agent --selfcheck` prints one JSON object with the command and tool counts and exits 0.
4. Boot: `./formstarter`, open the window, add a note, undo it and redo it, then reload: the note is still there. Do the same on the built page with `./formstarter serve`.
5. Window: from `frontend/`, `npm run typecheck` and `npm run build`. For a change to the window also reload it under 4x CPU and network throttling in a real browser and watch the first frame (law 2); say what you saw, or say it was not run.
6. MCP: `./formstarter run mcp --check` prints the tool count. Reading works with the app closed; a change needs the open desktop window, which asks the person.
7. Catalogue drift: `./formstarter agents sync --check` exits 1 when `agents/manifest.json`, the generated references or the skill mirrors no longer match the catalogue and the `skills/` folder. Run `./formstarter agents sync` after adding a command or a sub-skill, then check again.
8. The contract: `python3 -I <kit>/tools/formapp.py validate .` from FormAnything's kit reports every MUST clause that failed with its file and line and a sentence on what to change, and exits 0 when none did. A SHOULD that does not hold is reported and stops nothing. `validate . --explain <clause>` prints the clause's whole text, what the checker read and what it found here.
9. Text: no U+2014 in markdown and no emoji in any text file; shell scripts parse with `bash -n` and keep their executable bit.

## What CI runs

`.github/workflows/ci.yml` runs on pull requests and on pushes to `main` and `compile_v*`: the window's install, typecheck and build, the MCP program's lint, build and selfcheck, the desktop shell's check, the agents drift check and the text checks. Match these locally before calling a change verified.

## Reporting

Say which tiers ran and which did not, with the literal exit codes and the lines you relied on. A tier you could not run (no browser for the throttling check, no macOS or Windows computer, no WebKitGTK for a desktop build) is reported as not run, never as passed.
