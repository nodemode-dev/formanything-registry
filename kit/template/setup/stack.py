#!/usr/bin/env python3
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE_FOLDER = os.path.join(ROOT, "backend")
VENV = os.path.join(ENGINE_FOLDER, "venv", *(("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")))
ENGINE_ARGV = [VENV if os.name == "nt" or os.path.isfile(VENV) else sys.executable, os.path.join(ENGINE_FOLDER, "formstarter_engine.py")]
LOOKUP = os.path.join(ENGINE_FOLDER, "app", "services", "agent_lookup.py")
HTTP_ROUTE = (os.path.join(ENGINE_FOLDER, "app"), ".py")


def main(words):
    if words[:1] == ["run"]:
        return subprocess.call([*ENGINE_ARGV, *words[1:]], cwd=ENGINE_FOLDER)
    if words[:1] == ["python"] and len(words) > 1:
        return subprocess.call([sys.executable, *words[1:]], cwd=ROOT)
    print("[formstarter] error: setup/stack.py takes run or python", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
