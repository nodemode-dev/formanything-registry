from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "kit"
KIT_TOOL = KIT / "tools" / "kit_hashes.py"
SCHEMA = KIT / "schema" / "submission.schema.json"
MIRROR = ROOT / "schema" / "submission.schema.json"
ADVICE = "copy the whole kit again from FormAnything's kit/ with its kit.sha256; kit/ is never edited here"


def check_kit() -> tuple[str, list[str]]:
    if not KIT_TOOL.is_file():
        return "", [f"kit/tools/kit_hashes.py: missing; {ADVICE}"]
    done = subprocess.run([sys.executable, "-I", str(KIT_TOOL), "--check", "--kit", str(KIT)], capture_output=True, text=True, timeout=300)
    if done.returncode == 0:
        return done.stdout.strip(), []
    lines = [f"kit/{line[len('error '):]}" for line in done.stdout.splitlines() if line.startswith("error ")]
    return "", lines or [done.stdout.strip() or done.stderr.strip() or f"kit_hashes.py exited {done.returncode}"]


def main() -> int:
    if not KIT.is_dir():
        print(f"error kit/: missing; {ADVICE}")
        return 1
    said, errs = check_kit()
    try:
        if MIRROR.read_bytes() != SCHEMA.read_bytes():
            errs.append("schema/submission.schema.json: differs from kit/schema/submission.schema.json, which it must copy byte for byte")
    except OSError as e:
        errs.append(f"schema/submission.schema.json: cannot be compared with the kit's ({e})")
    for e in errs:
        print(f"error {e}")
    if errs:
        print(f"the kit copy does not match kit/kit.sha256: {ADVICE}")
        return 1
    print(f"{said}; schema/submission.schema.json is the kit's")
    return 0


if __name__ == "__main__":
    sys.exit(main())
