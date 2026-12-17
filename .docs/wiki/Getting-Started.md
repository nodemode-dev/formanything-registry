# Getting Started

The registry has no app to install. What you run are its tools, on macOS, Linux or Windows, with Python 3.12 and git.

## Set up

```shell
git clone https://github.com/nodemode-dev/formanything-registry.git
cd formanything-registry
pip install -r tools/requirements.txt
for r in formcompiler formadaptor formportal; do git clone --depth 1 "https://github.com/nodemode-dev/$r.git" "../$r"; done
```

On Windows use `py -3.12` for `python3`, and clone the three repositories one by one.

## Check

```shell
python3 -I tools/check_kit.py          # the kit copy matches kit/kit.sha256
python3 tools/registry.py check         # the schema loads and the registry files keep their formats
F="--formcompiler ../formcompiler --formadaptor ../formadaptor --formportal ../formportal"
python3 tools/check.py $F --all         # every submission, as the self-check workflow runs it
python3 tools/check.py $F submissions/<id>
```

The report exits 0 only when every check passed. Without the three family checkouts, checks 4 and 7 report NOT RUN and the run fails.

## Submit an app

Most people should use FormAnything's Submit step, which writes `submissions/<id>/` and runs the same checks before the pull request exists. By hand, follow `SUBMITTING.md`. See [[Submission-Pipeline]].

## Hand off an approved app (owners)

```shell
python3 tools/handoff.py <id> --formcompiler ../formcompiler
```

It writes `dist/handoff/<id>/` (never committed); paste the approved row into `registry/approved.json` in the same pull request, with `approved_by` set to your login. See [[Data-Formats]].

Related: [[Tools]] · [[Development-Workflow]]
