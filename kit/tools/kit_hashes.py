from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
LIST_NAME = "kit.sha256"
SKIPPED_DIRS = {"__pycache__", "node_modules", "venv", ".venv", "dist", "target", "dist-engine", ".vite", ".git"}
SKIPPED_PATHS = {"template/src-tauri/engine", "template/src-tauri/gen", "template/src-tauri/permissions", "template/backend/build", "template/src-tauri/binaries", "stacks/go/files/engine/bin"}
SKIPPED_NAMES = {"tauri.linux.conf.json", "tauri.macos.conf.json", "tauri.windows.conf.json", ".DS_Store"}


def tracked_files(kit: Path) -> list[str] | None:
    try:
        top = subprocess.run(["git", "-C", str(kit), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=30)
        if top.returncode != 0:
            return None
        listed = subprocess.run(["git", "-C", str(kit), "ls-files", "-z", "--full-name", "--", "."], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if listed.returncode != 0:
        return None
    root = Path(top.stdout.strip()).resolve()
    prefix = kit.resolve().relative_to(root).as_posix()
    found = []
    for raw in listed.stdout.decode("utf-8", errors="surrogateescape").split("\0"):
        if not raw:
            continue
        if prefix not in ("", ".") and not raw.startswith(prefix + "/"):
            continue
        rel = raw[len(prefix) + 1:] if prefix not in ("", ".") else raw
        path = kit / rel
        if rel == LIST_NAME or path.is_symlink() or not path.is_file():
            continue
        found.append(rel)
    return sorted(found)


def walked_files(kit: Path) -> list[str]:
    found = []
    for top, dirs, names in os.walk(kit, followlinks=False):
        base = Path(top)
        dirs[:] = [d for d in dirs if d not in SKIPPED_DIRS and (base / d).relative_to(kit).as_posix() not in SKIPPED_PATHS]
        for n in names:
            path = base / n
            rel = path.relative_to(kit).as_posix()
            if rel == LIST_NAME or path.is_symlink() or not path.is_file() or n.endswith(".pyc") or n in SKIPPED_NAMES:
                continue
            found.append(rel)
    return sorted(found)


def kit_files(kit: Path) -> list[str]:
    tracked = tracked_files(kit)
    return tracked if tracked is not None else walked_files(kit)


CRLF_SUFFIXES = (".bat", ".cmd", ".ps1")


def sha256_of(path: Path) -> str:
    data = path.read_bytes()
    if path.name.lower().endswith(CRLF_SUFFIXES):
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def listing(kit: Path) -> str:
    return "".join(f"{sha256_of(kit / name)}  {name}\n" for name in kit_files(kit))


def read_list(path: Path) -> tuple[dict[str, str], list[str]]:
    listed: dict[str, str] = {}
    errs: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as e:
        return listed, [f"{LIST_NAME}: cannot be read ({e})"]
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        digest, _, name = line.partition("  ")
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest) or not name:
            errs.append(f"{LIST_NAME}:{number}: not a `<sha256>  <path>` line")
        elif name in listed:
            errs.append(f"{LIST_NAME}:{number}: {name} is listed twice")
        else:
            listed[name] = digest
    return listed, errs


def problems(kit: Path) -> list[str]:
    listed, errs = read_list(kit / LIST_NAME)
    present = kit_files(kit)
    for name in present:
        if name not in listed:
            errs.append(f"{name}: in the kit but not in {LIST_NAME}")
        elif sha256_of(kit / name) != listed[name]:
            errs.append(f"{name}: differs from {LIST_NAME}")
    for name in listed:
        if name not in present:
            errs.append(f"{name}: listed in {LIST_NAME} but missing from the kit")
    return errs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kit_hashes", description="Write or check kit.sha256, the SHA-256 of every file of the Form App Contract kit but itself. Batch files (.bat, .cmd, .ps1) are hashed with CRLF read as LF, so a checkout with either line ending gives the same list.")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write kit.sha256 for the files now in the kit")
    mode.add_argument("--check", action="store_true", help="exit 1 when a file differs from kit.sha256, is missing, or is not listed")
    ap.add_argument("--kit", type=Path, default=KIT, help="the kit folder (default: the folder above this tool)")
    args = ap.parse_args(argv)
    kit = args.kit.resolve()
    if args.write:
        (kit / LIST_NAME).write_text(listing(kit), encoding="utf-8")
        print(f"{LIST_NAME}: {len(kit_files(kit))} files")
        return 0
    errs = problems(kit)
    for e in errs:
        print(f"error {e}")
    if errs:
        print(f"the kit does not match {LIST_NAME}: copy the whole kit again, or after a deliberate change run kit_hashes.py --write in the same commit")
        return 1
    print(f"kit: {len(kit_files(kit))} files match {LIST_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
