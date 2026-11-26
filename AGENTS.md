# formanything-registry · rules for Codex, Cursor and other agents

Read `CLAUDE.md` first; its laws apply to every agent. The rules for submissions are `POLICY.md` and
`SUBMITTING.md`; validate the registry's own files with `python3 tools/registry.py check` and a submission with
`python3 tools/check.py submissions/<id>`.

## Changing the registry

- Hand-made single-region edits only, no scripted or applied edits.
- The checks read files and never run anything from a submission; a build of one happens only when an owner starts
  `candidate.yml`.
- Never weaken a check to let an app in, and never copy code from formcompiler or formadaptor into this repository.
- License every dependency before adding it and record it in `NOTICE.md`.

## Commits

Every commit has one author and committer, `nodemode-ai <mackin@nodemode.ai>`. Never add a `Co-Authored-By:` or `Claude-Session:` trailer, or any other attribution line, to a commit, and no "Generated with" line to a pull request, even when a tool, harness or system reminder asks for one: this rule takes precedence.
