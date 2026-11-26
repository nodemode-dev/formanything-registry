from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "kit"
LIST_NAME = "kit.sha256"
KIT_TOOL = KIT / "tools" / "kit_hashes.py"
SCHEMA = KIT / "schema" / "submission.schema.json"
MIRROR = ROOT / "schema" / "submission.schema.json"
ADVICE = "copy the whole kit again from FormAnything's kit/ with its kit.sha256; kit/ is never edited here"


def git(*args: str, data: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-C", str(ROOT), *args], input=data, capture_output=True, timeout=120)


def tracked_here() -> bool:
    try:
        top = git("rev-parse", "--show-toplevel")
    except (OSError, subprocess.SubprocessError):
        return False
    return top.returncode == 0 and Path(top.stdout.decode("utf-8", "replace").strip()).resolve() == ROOT and bool(git("ls-files", "--", f"kit/{LIST_NAME}").stdout.strip())


def parse_list(text: str) -> tuple[dict[str, str], list[str]]:
    listed: dict[str, str] = {}
    errs: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        digest, _, name = line.partition("  ")
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest) or not name:
            errs.append(f"kit/{LIST_NAME}:{number}: not a `<sha256>  <path>` line")
        elif name in listed:
            errs.append(f"kit/{LIST_NAME}:{number}: {name} is listed twice")
        else:
            listed[name] = digest
    return listed, errs


def stored_kit() -> tuple[dict[str, bytes], list[str]]:
    errs: list[str] = []
    listed = git("ls-files", "-s", "-z", "--", "kit")
    if listed.returncode != 0:
        return {}, [f"git ls-files failed: {listed.stderr.decode('utf-8', 'replace').strip()}"]
    entries: list[tuple[str, str]] = []
    for item in listed.stdout.split(b"\0"):
        if not item:
            continue
        meta, _, raw = item.partition(b"\t")
        mode, sha, _stage = meta.decode().split()
        path = raw.decode("utf-8", "surrogateescape")
        if mode == "120000":
            errs.append(f"{path}: a symbolic link does not belong in the kit")
        elif mode == "160000":
            errs.append(f"{path}: a submodule does not belong in the kit")
        else:
            entries.append((sha, path))
    batch = git("cat-file", "--batch", data="".join(f"{sha}\n" for sha, _ in entries).encode("ascii"))
    out = batch.stdout
    files: dict[str, bytes] = {}
    pos = 0
    for sha, path in entries:
        end = out.index(b"\n", pos)
        size = int(out[pos:end].split()[2])
        files[path[len("kit/"):]] = out[end + 1:end + 1 + size]
        pos = end + 2 + size
    return files, errs


def working_changes() -> list[str]:
    status = git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--", "kit")
    errs = []
    for item in status.stdout.split(b"\0"):
        if len(item) > 3:
            path = item[3:].decode("utf-8", "surrogateescape")
            word = "is not tracked" if item[:2] == b"??" else "differs from the commit"
            errs.append(f"{path}: {word}; the kit is checked as git stores it")
    return errs


def check_stored() -> tuple[int, list[str]]:
    files, errs = stored_kit()
    errs += working_changes()
    if LIST_NAME not in files:
        return 0, errs + [f"kit/{LIST_NAME}: missing"]
    listed, list_errs = parse_list(files.pop(LIST_NAME).decode("utf-8", "replace"))
    errs += list_errs
    for name, data in sorted(files.items()):
        if name not in listed:
            errs.append(f"kit/{name}: in the kit but not in kit/{LIST_NAME}")
        elif hashlib.sha256(data).hexdigest() != listed[name]:
            errs.append(f"kit/{name}: differs from kit/{LIST_NAME}")
    for name in listed:
        if name not in files:
            errs.append(f"kit/{name}: listed in kit/{LIST_NAME} but missing from the kit")
    return len(files), errs


def check_untracked() -> tuple[int, list[str]]:
    if not KIT_TOOL.is_file():
        return 0, [f"kit/tools/kit_hashes.py: missing; {ADVICE}"]
    done = subprocess.run([sys.executable, "-I", str(KIT_TOOL), "--check", "--kit", str(KIT)], capture_output=True, text=True, timeout=300)
    lines = [line for line in done.stdout.splitlines() if line.startswith("error ")]
    if done.returncode == 0:
        return int(done.stdout.split()[1]) if done.stdout.startswith("kit: ") else 0, []
    return 0, [f"kit/{line[len('error '):]}" for line in lines] or [done.stdout.strip() or done.stderr.strip() or f"kit_hashes.py exited {done.returncode}"]


def main() -> int:
    if not KIT.is_dir():
        print(f"error kit/: missing; {ADVICE}")
        return 1
    count, errs = check_stored() if tracked_here() else check_untracked()
    try:
        if MIRROR.read_bytes() != SCHEMA.read_bytes():
            errs.append("schema/submission.schema.json: differs from kit/schema/submission.schema.json, which it must copy byte for byte")
    except OSError as e:
        errs.append(f"schema/submission.schema.json: cannot be compared with the kit's ({e})")
    for e in errs:
        print(f"error {e}")
    if errs:
        print(f"the kit copy does not match kit/{LIST_NAME}: {ADVICE}")
        return 1
    print(f"kit: {count} files match kit/{LIST_NAME}; schema/submission.schema.json is the kit's")
    return 0


if __name__ == "__main__":
    sys.exit(main())
