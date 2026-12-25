from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry  # noqa: E402

PASS, FAIL, NOT_RUN = "PASS", "FAIL", "NOT RUN"
NAMES = {
    1: "Shape",
    2: "Repository",
    3: "The Form App Contract",
    4: "The proposed registry entry",
    5: "Dependencies",
    6: "Refusals",
    7: "Names",
    8: "Block list",
}


@dataclass
class Finding:
    rule: str
    message: str
    file: str = ""
    line: int = 0

    def where(self) -> str:
        if not self.file:
            return ""
        return f"{self.file}:{self.line}" if self.line else self.file

    def as_dict(self) -> dict:
        return {"rule": self.rule, "file": self.file, "line": self.line, "message": self.message}


@dataclass
class Outcome:
    number: int
    name: str
    errors: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    decisions: list[str] = field(default_factory=list)
    not_run: str = ""
    allowed: bool = False

    @property
    def status(self) -> str:
        if self.errors:
            return FAIL
        return NOT_RUN if self.not_run else PASS

    @property
    def failed(self) -> bool:
        return self.status == FAIL or (self.status == NOT_RUN and not self.allowed)

    def error(self, rule: str, message: str, file: str = "", line: int = 0) -> None:
        self.errors.append(Finding(rule, message, file, line))

    def as_dict(self) -> dict:
        return {
            "number": self.number,
            "name": self.name,
            "status": self.status,
            "reason": self.not_run,
            "allowed": self.allowed,
            "errors": [e.as_dict() for e in self.errors],
            "notes": self.notes,
            "decisions": self.decisions,
        }


@dataclass
class Context:
    folder: Path
    args: argparse.Namespace
    work: Path
    label: str = ""
    text: str = ""
    submission: dict = field(default_factory=dict)
    valid: bool = False
    tree: Path | None = None
    tree_label: str = ""
    entry: dict | None = None
    entry_rel: str = ""
    entry_text: str = ""
    screenshot: str = ""
    links: dict[str, str] = field(default_factory=dict)
    read_from: str = ""

    def sub_file(self, name: str) -> str:
        return f"{self.label}/{name}"

    def tree_file(self, rel: str) -> str:
        return f"{self.tree_label}:{rel}" if self.tree_label else rel


@dataclass
class Check:
    number: int
    run: Callable[[Context, Outcome], None]
    needs_tree: bool


CHECKS: dict[int, Check] = {}


def check(number: int, needs_tree: bool = False):
    def wrap(fn: Callable[[Context, Outcome], None]):
        CHECKS[number] = Check(number, fn, needs_tree)
        return fn

    return wrap


def json_line(text: str, *keys) -> int:
    pos = 0
    for key in keys:
        if isinstance(key, int):
            continue
        m = re.compile(r'"%s"\s*:' % re.escape(str(key))).search(text, pos)
        if not m:
            break
        pos = m.start()
    return text.count("\n", 0, pos) + 1


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def read_text(path: Path) -> str | None:
    if path.is_symlink():
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def file_head(path: Path, size: int = 16) -> bytes:
    if path.is_symlink() or not path.is_file():
        return b""
    try:
        with path.open("rb") as f:
            return f.read(size)
    except OSError:
        return b""


def load_submission(ctx: Context) -> None:
    path = ctx.folder / "submission.json"
    if not path.is_file():
        return
    ctx.text = read_text(path) or ""
    try:
        doc = json.loads(ctx.text)
    except ValueError:
        return
    if isinstance(doc, dict):
        ctx.submission = doc


ADDRESS_ADVICE = "write the repository's address as GitHub shows it, https://github.com/<owner>/<name>: https, no .git, no slash at the end, no query and no spaces"
SCHEMA_ADVICE = {
    "commit": "write the full commit, 40 lowercase hexadecimal characters, as git rev-parse HEAD prints it in the app's checkout; a branch, a tag or a short commit is not enough",
    "repository": ADDRESS_ADVICE,
    "origin.repository": ADDRESS_ADVICE,
    "origin.fork": "write nodemode-dev/ and the submitted repository's name",
    "origin.login": "write the GitHub login of the person who will maintain the app, without @",
}


@check(1)
def check_shape(ctx: Context, out: Outcome) -> None:
    folder = ctx.folder
    path = folder / "submission.json"
    for name in registry.SUBMISSION_FILES:
        if not (folder / name).is_file():
            out.error("shape.files", f"{name} is missing; a submission folder holds {', '.join(registry.SUBMISSION_FILES)}", ctx.sub_file(name))
    shots: list[Path] = []
    for p in sorted(folder.iterdir()):
        name = p.name
        if p.is_symlink():
            out.error("shape.files", f"{name} is a symbolic link, and links are never followed; remove it: {registry.FOLDER_RULE}", ctx.sub_file(name))
        elif p.is_dir():
            out.error("shape.files", f"{name}/ is a folder; remove it: {registry.FOLDER_RULE}", ctx.sub_file(name))
        elif name in registry.SUBMISSION_FILES:
            continue
        elif p.suffix.lower() in registry.SCREENSHOT_EXT or registry.image_type(file_head(p)):
            shots.append(p)
        else:
            out.error("shape.files", f"{name} does not belong here, and the app's code and files stay in its repository; remove it: {registry.FOLDER_RULE}", ctx.sub_file(name))
    if len(shots) > 1:
        out.error("shape.files", f"{len(shots)} screenshots ({', '.join(p.name for p in shots)}); keep the one README.md shows and remove the rest: {registry.FOLDER_RULE}", ctx.sub_file(shots[1].name))
    elif not shots:
        out.error("shape.files", f"the screenshot is missing; add the one README.md shows: {registry.FOLDER_RULE}", ctx.sub_file("screenshot.png"))
    else:
        ctx.screenshot = shots[0].name
        check_screenshot(ctx, out, shots[0])
    if not path.is_file():
        return
    try:
        json.loads(ctx.text)
    except ValueError as e:
        out.error("shape.json", f"submission.json is not JSON: {e.msg}", ctx.sub_file("submission.json"), getattr(e, "lineno", 0))
        return
    errors = sorted(registry.validator().iter_errors(ctx.submission), key=lambda e: [str(p) for p in e.absolute_path])
    for e in errors:
        keys = list(e.absolute_path)
        message = e.message
        extra = re.findall(r"'([^']+)'", message.rpartition("(")[2]) if e.validator == "additionalProperties" else []
        line_keys = keys + extra[:1]
        dotted = ".".join(str(k) for k in keys)
        if keys == ["version"] and isinstance(ctx.submission.get("version"), str):
            message = f"version {ctx.submission['version']!r} breaks the family rule: {registry.version_advice(ctx.submission['version'])}"
        elif dotted in SCHEMA_ADVICE and e.validator in ("pattern", "type"):
            value = e.instance if isinstance(e.instance, str) else json.dumps(e.instance)
            lower = f" (here, {value.lower()})" if dotted == "commit" and registry.COMMIT_RE.match(value.lower()) else ""
            message = f"{dotted} is {value[:120]!r}; {SCHEMA_ADVICE[dotted]}{lower}"
        elif keys:
            message = f"{'.'.join(str(k) for k in keys)}: {message}"
        out.error("shape.schema", message, ctx.sub_file("submission.json"), json_line(ctx.text, *line_keys))
    if errors:
        return
    sub = ctx.submission
    if sub["id"] != folder.name:
        out.error("shape.folder", f"the folder is named {folder.name} but the id is {sub['id']}; they must be the same", ctx.sub_file("submission.json"), json_line(ctx.text, "id"))
    if not registry.version_ok(sub["version"]):
        out.error("shape.version", f"version {sub['version']!r} is a pre-release; the registry takes a released version, x.yy.z with no suffix", ctx.sub_file("submission.json"), json_line(ctx.text, "version"))
    repository_problems = registry.repository_problems(sub)
    for keys, message in repository_problems:
        out.error("shape.repository", message, ctx.sub_file("submission.json"), json_line(ctx.text, *keys))
    for key, message in [] if repository_problems else registry.origin_problems(sub):
        out.error("shape.origin", message, ctx.sub_file("submission.json"), json_line(ctx.text, "origin", key))
    ctx.valid = not out.errors or all(f.rule in ("shape.files", "shape.screenshot") for f in out.errors)
    check_readme(ctx, out)
    check_changelog(ctx, out)
    provenance = read_text(folder / "PROVENANCE.md") if (folder / "PROVENANCE.md").is_file() else None
    if provenance is not None and len(re.sub(r"^#.*$", "", provenance, flags=re.M).strip()) < 100:
        out.error("shape.provenance", "PROVENANCE.md must state which public sources the behaviour was specified from and that no other product's code, binary, text, artwork or data was used", ctx.sub_file("PROVENANCE.md"), 1)


def check_screenshot(ctx: Context, out: Outcome, path: Path) -> None:
    name = path.name
    size = path.lstat().st_size
    if size > registry.SCREENSHOT_MAX:
        out.error("shape.screenshot", f"{name} is {size} bytes, over the {registry.SCREENSHOT_MAX >> 20} MiB ({registry.SCREENSHOT_MAX} bytes) a screenshot may be; save it smaller or as JPEG or WebP", ctx.sub_file(name))
    kind = registry.image_type(file_head(path))
    if kind is None:
        out.error("shape.screenshot", f"{name} is not a PNG, JPEG or WebP image by its first bytes, whatever its name says; save the screenshot as one of those", ctx.sub_file(name))
    elif path.suffix.lower() not in registry.SCREENSHOT_TYPES[kind]:
        out.error("shape.screenshot", f"{name} holds a {kind} image by its first bytes, so its name must end in {' or '.join(registry.SCREENSHOT_TYPES[kind])}; rename it to {path.stem}{registry.SCREENSHOT_TYPES[kind][0]}", ctx.sub_file(name))


def check_readme(ctx: Context, out: Outcome) -> None:
    path = ctx.folder / "README.md"
    text = read_text(path) if path.is_file() else None
    if text is None:
        return
    body = re.sub(r"^#.*$", "", text, flags=re.M).strip()
    if len(body) < 200:
        out.error("shape.readme", "README.md must say what the app does", ctx.sub_file("README.md"), 1)
    shots = [(m.start(), m.group(1)) for m in re.finditer(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)", text)]
    shots += [(m.start(), m.group(1)) for m in re.finditer(r"<img[^>]+src=\"([^\"]+)\"", text, flags=re.I)]
    local = []
    for pos, src in shots:
        if re.match(r"^[a-z]+:", src) or src.startswith("//"):
            out.error("shape.readme", f"the screenshot {src} must be kept in the submission folder, not fetched from elsewhere", ctx.sub_file("README.md"), line_of(text, pos))
            continue
        if ctx.screenshot and src.removeprefix("./") != ctx.screenshot:
            out.error("shape.readme", f"README.md shows {src}, but it may show only the folder's screenshot, {ctx.screenshot}", ctx.sub_file("README.md"), line_of(text, pos))
            continue
        local.append(src)
    if not local and ctx.screenshot:
        out.error("shape.readme", f"README.md must show the folder's screenshot with a relative link, for example ![FormBlocks]({ctx.screenshot or 'screenshot.png'})", ctx.sub_file("README.md"), 1)
    if not re.search(r"^#{1,4}\s+.*\bnetwork\b", text, flags=re.M | re.I):
        out.error("shape.readme", "README.md needs a section whose heading names the network, saying what the app sends over it, or that it sends nothing", ctx.sub_file("README.md"), 1)


def markdown_headings(text: str) -> list[tuple[int, str]]:
    lines = text.removeprefix("﻿").splitlines()
    found: list[tuple[int, str]] = []
    fence = ""
    for n, line in enumerate(lines):
        mark = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence:
            if mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence) and not line.strip(" `~"):
                fence = ""
            continue
        if mark:
            fence = mark.group(1)
            continue
        atx = re.match(r"^ {0,3}#{1,6}(?:[ \t](.*))?$", line)
        if atx:
            found.append((n + 1, (atx.group(1) or "").rstrip(" \t#")))
        elif line.strip() and n + 1 < len(lines) and re.match(r"^ {0,3}(?:=+|-+)[ \t]*$", lines[n + 1]) and not re.match(r"^ {0,3}(?:[-*+]|\d+[.)])(?:\s|$)", line):
            found.append((n + 1, line.strip()))
    return found


VERSION_IN_TEXT = r"(?<![\w.])v?%s(?!\d|\.\d|-[0-9A-Za-z])"


def check_changelog(ctx: Context, out: Outcome) -> None:
    path = ctx.folder / "CHANGELOG.md"
    text = read_text(path) if path.is_file() else None
    if text is None:
        return
    version = str(ctx.submission.get("version", ""))
    headings = markdown_headings(text)
    if any(re.search(VERSION_IN_TEXT % re.escape(version), h) for _, h in headings):
        return
    named = [m.group(1) for _, h in headings for m in [re.search(r"(?<![\w.])v?(\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?)", h)] if m]
    seen = f"; its headings name {', '.join(dict.fromkeys(named[:3]))}" if named else "; it has no heading that names a version"
    loose = re.search(VERSION_IN_TEXT % re.escape(version), text)
    where = line_of(text, loose.start()) if loose else 1
    also = f", and the first mention of {version}, on line {where}, is not in a heading" if loose else ""
    out.error("shape.changelog", f"CHANGELOG.md needs a heading for the submitted version {version}, a line such as `## {version}` or `## v{version}` and its date, above that version's entry{seen}{also}", ctx.sub_file("CHANGELOG.md"), where)


LICENCE_FILES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENCE.md", "LICENCE.txt", "COPYING")
MAX_TREE_FILES = 100_000
MAX_TREE_BYTES = 1 << 30
LINK_TARGET_MAX = 4096
FETCH_SECONDS = 900


def git_env() -> dict:
    env = dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1", GIT_CONFIG_NOSYSTEM="1")
    token = os.environ.get("GH_TOKEN")
    if token:
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode("ascii")
        n = int(env.get("GIT_CONFIG_COUNT", "0") or 0)
        env.update({"GIT_CONFIG_COUNT": str(n + 1), f"GIT_CONFIG_KEY_{n}": "http.https://github.com/.extraheader", f"GIT_CONFIG_VALUE_{n}": f"AUTHORIZATION: basic {basic}"})
    return env


def git_at(gitdir: Path, *args: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-C", str(gitdir), *args], capture_output=True, env=git_env(), **kw)


def export_commit(gitdir: Path, commit: str, dest: Path, links: dict[str, str] | None = None) -> tuple[int, list[str], str]:
    listed = git_at(gitdir, "ls-tree", "-r", "-l", "-z", "--full-tree", commit)
    if listed.returncode != 0:
        return 0, [], listed.stderr.decode("utf-8", "replace").strip()
    blobs: list[tuple[str, str]] = []
    link_blobs: list[tuple[str, str]] = []
    skipped: list[str] = []
    executable: set[str] = set()
    total = 0
    for item in listed.stdout.split(b"\0"):
        if not item:
            continue
        meta, _, raw = item.partition(b"\t")
        mode, kind, sha, size = meta.decode().split()
        rel = raw.decode("utf-8", "replace")
        parts = Path(rel).parts
        if rel.startswith("/") or ".." in parts or ".git" in parts:
            skipped.append(f"{rel} (an unsafe path)")
        elif mode == "120000":
            skipped.append(f"{rel} (a symbolic link)")
            link_blobs.append((sha, rel))
            total += int(size)
        elif kind != "blob":
            skipped.append(f"{rel} (a submodule)")
        else:
            blobs.append((sha, rel))
            total += int(size)
            if mode == "100755":
                executable.add(rel)
    if len(blobs) + len(link_blobs) > MAX_TREE_FILES or total > MAX_TREE_BYTES:
        return 0, skipped, f"{len(blobs) + len(link_blobs)} files and {total} bytes at the commit, more than the checks read ({MAX_TREE_FILES} files, {MAX_TREE_BYTES} bytes)"
    if links is None:
        link_blobs = []
    shas = dest.parent / f"{dest.name}.shas"
    shas.write_text("".join(f"{sha}\n" for sha, _ in blobs + link_blobs), encoding="ascii")
    with shas.open("rb") as feed:
        proc = subprocess.Popen(["git", "-c", "core.hooksPath=/dev/null", "-C", str(gitdir), "cat-file", "--batch"], stdin=feed, stdout=subprocess.PIPE, env=git_env())
        assert proc.stdout is not None
        for n, (sha, rel) in enumerate(blobs + link_blobs):
            head = proc.stdout.readline().split()
            if len(head) != 3 or head[1] != b"blob":
                proc.kill()
                return 0, skipped, f"git cat-file gave no blob for {rel}"
            data = proc.stdout.read(int(head[2]))
            proc.stdout.read(1)
            if n >= len(blobs):
                assert links is not None
                links[rel] = data[:LINK_TARGET_MAX].decode("utf-8", "replace")
                continue
            target = dest / rel
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                target.chmod(0o755 if rel in executable else 0o644)
            except OSError:
                skipped.append(f"{rel} (could not be written out)")
        proc.wait()
    shas.unlink()
    return len(blobs), skipped, ""


def repository_visibility(owner: str, repo: str) -> tuple[bool | None, str, str]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "formanything-registry-check"}
    token = os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"https://api.github.com/repos/{owner}/{repo}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, "it answered that the repository does not exist, which it also says of a private repository the request cannot see", ""
        return None, f"it answered {e.code}", ""
    except (urllib.error.URLError, OSError, ValueError) as e:
        return None, f"it could not be reached: {e}", ""
    if not isinstance(data, dict):
        return None, "its answer was not an object", ""
    account = data.get("owner") if isinstance(data.get("owner"), dict) else {}
    kind = {"Organization": "an organisation", "User": "a person's account"}.get(str(account.get("type")), "")
    return bool(data.get("private", True)), "", kind


def local_checkout_state(src: Path, commit: str) -> tuple[str, list[str]]:
    head = git_at(src, "rev-parse", "--verify", "--quiet", "HEAD^{commit}").stdout.decode("utf-8", "replace").strip()
    if head != commit:
        at = f"at {head}" if head else "at no commit"
        return f"the checkout {src} is {at}, not at the submitted commit {commit}; check out that commit there (git -C {src} checkout {commit}) or clone the repository afresh at it, and run again", []
    status = git_at(src, "-c", "core.untrackedCache=false", "status", "--porcelain=v1", "-z", "--untracked-files=normal", "--ignore-submodules=all")
    if status.returncode != 0:
        return f"git status could not be read in {src}: {status.stderr.decode('utf-8', 'replace').strip()}", []
    items = [item for item in status.stdout.decode("utf-8", "replace").split("\0") if len(item) > 3 and item[2] == " "]
    changed = [item[3:] for item in items if not item.startswith("??")]
    untracked = [item[3:] for item in items if item.startswith("??")]
    if changed:
        shown = ", ".join(changed[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
        return f"the checkout {src} is at {commit} but has {len(changed)} uncommitted change{'s' if len(changed) != 1 else ''} to its files ({shown}); the checks read the commit, so a report from this checkout would not be about what is on disk: discard the changes, or commit them and submit the new commit, or use a fresh clone at the submitted commit, and run again", []
    return "", untracked


NO_COMMIT_SAID = ("not our ref", "unadvertised object", "couldn't find remote ref", "no such remote ref", "not a valid object")
NO_ACCESS_SAID = ("repository not found", "not found", "could not read username", "could not read password", "authentication failed", "terminal prompts disabled", "error: 401", "error: 403", "error: 404")
NO_NETWORK_SAID = ("could not resolve host", "failed to connect", "connection timed out", "operation timed out", "connection reset", "connection refused", "ssl", "proxy", "unable to access")


def fetch_failure(owner: str, repo: str, commit: str, stderr: str) -> tuple[str, str, str]:
    lines = [line.strip() for line in stderr.strip().splitlines() if line.strip()]
    said = " | ".join(lines[-2:]) or "nothing"
    text = stderr.lower()
    name = f"{owner}/{repo}"
    if any(s in text for s in NO_COMMIT_SAID):
        return "repository.commit", f"GitHub gave this run {name}, but commit {commit} is not in it: push that commit to {name} (a commit that is only on your machine or on another fork cannot be fetched), or name a commit that is there (git said: {said})", "commit"
    if any(s in text for s in NO_ACCESS_SAID):
        if owner.lower() == registry.FORK_OWNER:
            later = f"an owner runs the checks from a local checkout instead and puts the report in the pull request (docs/REVIEWING.md, \"A private app\"), or this check is run again once {name} is public"
            return "repository.access", f"GitHub did not let this run read {name}: it does not exist, or it is private and this run's read-only token cannot see it. A repository already in {registry.FORK_OWNER} may stay private until its release: {later} (git said: {said})", "repository"
        return "repository.access", f"GitHub did not let this run read {name}: it does not exist, or it is private. A submission points at a public repository: make {name} public, or correct repository in submission.json (git said: {said})", "repository"
    if any(s in text for s in NO_NETWORK_SAID):
        return "repository.fetch", f"GitHub could not be reached to fetch {commit} from {name}, so nothing about the repository is known yet; run the check again (git said: {said})", "commit"
    return "repository.commit", f"commit {commit} could not be fetched from {name} (git said: {said})", "commit"


def obtain_tree(ctx: Context, out: Outcome) -> None:
    sub = ctx.submission
    owner, repo = registry.parse_repository(sub["repository"]) or ("", "")
    commit = sub["commit"]
    dest = ctx.work / "tree"
    dest.mkdir()
    sub_line = json_line(ctx.text, "commit")
    if ctx.args.source:
        src = ctx.args.source.resolve()
        if git_at(src, "rev-parse", "--git-dir").returncode != 0:
            out.error("repository.source", f"--source {src} is not a git checkout, so the commit cannot be read from it")
            return
        if git_at(src, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
            out.error("repository.commit", f"commit {commit} is not in the local checkout {src}; fetch it there, or clone the repository afresh, and run again", ctx.sub_file("submission.json"), sub_line)
            return
        problem, untracked = local_checkout_state(src, commit)
        if problem:
            out.error("repository.source", problem, ctx.sub_file("submission.json"), sub_line)
            return
        gitdir = src
        ctx.read_from = f"a local checkout, {src}, at commit {commit}: its HEAD is the submitted commit and none of its files differs from it"
        out.notes.append(f"read from {ctx.read_from}; the files were read from the commit in its object store, nothing was fetched, and whether the repository is public was not asked")
        if untracked:
            shown = ", ".join(untracked[:5]) + (f" and {len(untracked) - 5} more" if len(untracked) > 5 else "")
            out.notes.append(f"the checkout also holds {len(untracked)} untracked file{'s' if len(untracked) != 1 else ''} that no commit has ({shown}), not read")
    else:
        gitdir = ctx.work / "git"
        git_at(ctx.work, "init", "-q", "--bare", str(gitdir))
        url = f"https://github.com/{owner}/{repo}.git"
        try:
            fetched = git_at(gitdir, "fetch", "-q", "--depth", "1", "--no-tags", "--no-recurse-submodules", url, commit, timeout=FETCH_SECONDS)
        except subprocess.TimeoutExpired:
            out.error("repository.commit", f"fetching commit {commit} from {url} took more than {FETCH_SECONDS // 60} minutes", ctx.sub_file("submission.json"), sub_line)
            return
        if fetched.returncode != 0:
            rule, message, key = fetch_failure(owner, repo, commit, fetched.stderr.decode("utf-8", "replace"))
            out.error(rule, message, ctx.sub_file("submission.json"), json_line(ctx.text, key))
            return
        ctx.read_from = f"GitHub, {owner}/{repo} at commit {commit}, fetched by this run"
        private, problem, kind = repository_visibility(owner, repo)
        if kind:
            out.notes.append(f"{owner} is {kind} on GitHub; any account may submit, and the review checks who speaks for it (docs/REVIEWING.md)")
        elif owner.lower() != registry.FORK_OWNER.lower():
            out.notes.append(f"whether {owner} is a person's account or an organisation was not learned, since GitHub's API gave no answer to use ({problem}); the owners see it at https://github.com/{owner} before deciding who speaks for it")
        if kind == "an organisation" and sub["origin"]["login"].lower() == owner.lower():
            out.notes.append(f"origin.login is the organisation {owner}, which cannot be made a maintainer of {sub['origin']['fork']}; the owners ask it to name the people who will be")
        if private is None and owner.lower() == registry.FORK_OWNER.lower():
            out.notes.append(f"whether {owner}/{repo} is public is not known ({problem}); it is in {registry.FORK_OWNER}, which may keep it private until its release")
        elif private is None:
            out.decisions.append(f"whether {owner}/{repo} is public is not known: the commit was fetched, but GitHub's API gave no answer to use ({problem}), and a fetch alone does not prove a repository public when git has credentials; open https://github.com/{owner}/{repo} signed out, or run the check again, before approving")
        elif private and owner != registry.FORK_OWNER:
            out.error("repository.public", f"{owner}/{repo} is private; a submission points at a public repository: make it public and run the check again", ctx.sub_file("submission.json"), json_line(ctx.text, "repository"))
        elif private:
            out.notes.append(f"{owner}/{repo} is private in {registry.FORK_OWNER}; it must be public before the release")
    count, skipped, problem = export_commit(gitdir, commit, dest, ctx.links)
    if problem:
        out.error("repository.commit", f"the tree at {commit} could not be read: {problem}", ctx.sub_file("submission.json"), sub_line)
        return
    ctx.tree = dest
    ctx.tree_label = f"{owner}/{repo}@{commit[:7]}"
    out.notes.append(f"{count} files read at {commit[:12]}")
    if skipped:
        shown = ", ".join(skipped[:5]) + (f" and {len(skipped) - 5} more" if len(skipped) > 5 else "")
        out.notes.append(f"not read: {shown}")


def template_holder() -> str:
    try:
        data = json.loads((registry.KIT / "template" / "TEMPLATE.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    block = data.get("licence") if isinstance(data, dict) else None
    holder = block.get("holder") if isinstance(block, dict) else None
    return holder.strip() if isinstance(holder, str) else ""


@check(2)
def check_repository(ctx: Context, out: Outcome) -> None:
    sub = ctx.submission
    origin = sub["origin"]["repository"]
    kept = sub["origin"]["fork"]
    if registry.in_organisation(sub["repository"]):
        own = ", the repository is its own origin" if origin.lower() == sub["repository"].lower() else ""
        out.notes.append(f"{kept} is already in {registry.FORK_OWNER}: no fork is made{own}, it is what formcompiler builds, and the credit still names {sub['origin']['author']} ({sub['origin']['login']})")
    if origin != sub["repository"]:
        out.notes.append(f"the submitted repository is {sub['repository']}; the credit goes to {origin} and {sub['origin']['author']}")
    origin_owner = (registry.parse_repository(origin) or ("", ""))[0]
    if origin_owner.lower() != sub["origin"]["login"].lower():
        out.notes.append(f"origin.login is {sub['origin']['login']} and {origin} belongs to {origin_owner}: the owners confirm that {sub['origin']['login']} speaks for {origin_owner} before maintainer access to {kept} goes to {sub['origin']['login']}")
    holder = template_holder()
    credited = {str(sub["author"]).strip().casefold(), str(sub["origin"]["author"]).strip().casefold()}
    if holder and holder.casefold() in credited and not registry.in_organisation(sub["repository"]):
        out.notes.append(f"for the owners' review: the credit names {holder}, the name the kit's template is written with, and {sub['repository']} is not in {registry.FORK_OWNER}; ask the submitter who made the app before the fork credits it")
    licences, _ = registry.load_licences()
    spdx = sub["licence"]
    row = registry.licence_row(licences, spdx)
    if row is None:
        accepted = ", ".join(str(r.get("id")) for r in licences)
        out.decisions.append(f"{spdx} is not one of the accepted licences in registry/licences.json ({accepted}); the checks do not refuse it, and it may affect whether the app is approved")
    elif row.get("copyleft"):
        out.notes.append(f"{spdx} is copyleft: if approved, the app cannot share code with the Apache-2.0 apps, and the review says so")
    obtain_tree(ctx, out)
    if ctx.tree is None:
        return
    found = [n for n in LICENCE_FILES if (ctx.tree / n).is_file()]
    if not found:
        out.error("repository.licence-file", f"no LICENSE at the root of the repository ({', '.join(LICENCE_FILES)}): add the declared licence's own text as LICENSE", ctx.tree_file("LICENSE"))
        return
    text = read_text(ctx.tree / found[0]) or ""
    matched = registry.identify_licences(text, licences)
    if not matched and row is None:
        out.notes.append(f"{found[0]} was not compared with {spdx}, which the checks do not know; the owners read it")
    elif not matched:
        out.error("repository.licence-file", f"the text does not read as {spdx}, which submission.json declares; put the licence's own text in {found[0]}", ctx.tree_file(found[0]), 1)
    elif spdx not in matched:
        out.error("repository.licence-match", f"the text reads as {' or '.join(matched)} but submission.json declares {spdx}; declare the licence the text is, or put {spdx}'s own text in {found[0]}", ctx.tree_file(found[0]), 1)


def check_agent_manifest(ctx: Context, out: Outcome) -> None:
    if not ctx.args.formadaptor:
        out.notes.append("agents/manifest.json was not checked against formadaptor's schema: no --formadaptor checkout")
        return
    import jsonschema

    schema_path = ctx.args.formadaptor.resolve() / "spec" / "agent-manifest.schema.json"
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        out.error("contract.agent-manifest", f"formadaptor's schema could not be read: {e}", str(schema_path))
        return
    path = ctx.tree / "agents" / "manifest.json"
    rel = "agents/manifest.json"
    if not path.is_file():
        out.error("contract.agent-manifest", "agents/manifest.json is missing", ctx.tree_file(rel))
        return
    text = read_text(path) or ""
    try:
        doc = json.loads(text)
    except ValueError as e:
        out.error("contract.agent-manifest", f"not JSON: {e.msg}", ctx.tree_file(rel), getattr(e, "lineno", 0))
        return
    for e in sorted(jsonschema.Draft202012Validator(schema).iter_errors(doc), key=lambda e: [str(p) for p in e.absolute_path]):
        if e.context:
            e = max([c for c in e.context if c.validator != "type"] or list(e.context), key=lambda c: len(c.absolute_path))
        keys = list(e.absolute_path)
        message = e.message
        if message.startswith(repr(e.instance)) and len(repr(e.instance)) > 60:
            message = "the value" + message[len(repr(e.instance)):]
        message = message if len(message) <= 240 else message[:200] + " ..."
        if e.validator == "additionalProperties":
            keys += re.findall(r"'([^']+)'", e.message.rpartition("(")[2])[:1]
        out.error("contract.agent-manifest", f"{'.'.join(str(k) for k in e.absolute_path) + ': ' if e.absolute_path else ''}{message} (formadaptor's agent-manifest schema)", ctx.tree_file(rel), json_line(text, *keys))


@check(3, needs_tree=True)
def check_contract(ctx: Context, out: Outcome) -> None:
    assert ctx.tree is not None
    check_agent_manifest(ctx, out)
    if not registry.KIT_VALIDATOR.is_file():
        out.not_run = "this checkout has no kit/tools/formapp.py"
        out.allowed = bool(ctx.args.allow_missing_kit)
        return
    try:
        done = subprocess.run([sys.executable, "-I", str(registry.KIT_VALIDATOR), "validate", str(ctx.tree), "--json"], capture_output=True, text=True, cwd=ctx.work, timeout=600)
    except subprocess.TimeoutExpired:
        out.error("contract.kit", "the kit's validator did not finish in ten minutes", "kit/tools/formapp.py")
        return
    import jsonschema

    try:
        data = json.loads(done.stdout)
        jsonschema.Draft202012Validator(json.loads(registry.KIT_REPORT_SCHEMA.read_text(encoding="utf-8"))).validate(data)
    except (OSError, ValueError, jsonschema.ValidationError) as e:
        said = (done.stderr.strip().splitlines() or [str(e)])[-1]
        out.error("contract.kit", f"kit/tools/formapp.py validate --json exited {done.returncode} without a report the kit's report schema accepts: {said}", "kit/tools/formapp.py")
        return
    musts = [p for p in data["problems"] if p["level"] == "MUST"]
    kept = [p for p in musts if not only_hashed_or_joined(ctx, p)]
    for p in kept:
        out.error(f"contract.{p['clause']}", f"{p['rule']}: {p['message']}", ctx.tree_file(p["file"]) if p["file"] else ctx.tree_label, p["line"] or 0)
    if len(kept) < len(musts):
        out.notes.append(f"the kit's clause 4.11 does not read hashed or joined requirement lines, so {len(musts) - len(kept)} of its refusals that rest only on that are not counted; check 5 reads those lines")
    if bool(musts) == data["ok"] or (done.returncode == 0) != data["ok"]:
        out.error("contract.kit", f"the kit's report is not consistent: ok is {data['ok']}, {len(musts)} MUST problems, exit {done.returncode}", "kit/tools/formapp.py")
    for m in data.get("marked") or []:
        where = f" ({ctx.tree_file(m['file'])}:{m['line']})" if m["file"] and m["line"] else f" ({ctx.tree_file(m['file'])})" if m["file"] else ""
        out.decisions.append(f"the kit marks clause {m['clause']}: {m['message']}{where}")
    c = data["counts"]
    out.notes.append(f"Form App Contract {data['contract']} on {data['app'] or '(no app found)'} {data['version'] or ''}: {c['checked']} clauses checked, {len({p['clause'] for p in kept})} MUST failed, {c['should_failed']} SHOULD not held, {c['review']} left to the owners' review".replace("  ", " "))
    for p in data["problems"]:
        if p["level"] == "SHOULD":
            where = f" ({p['file']}:{p['line']})" if p["file"] and p["line"] else f" ({p['file']})" if p["file"] else ""
            out.notes.append(f"SHOULD {p['clause']} {p['rule']}: {p['message']}{where}")
    if data["review"]:
        out.notes.append("for the owners' review: " + "; ".join(f"{r['clause']} {r['rule']}" for r in data["review"]))


def locate_entry(ctx: Context) -> str:
    if ctx.entry is not None:
        return ""
    assert ctx.tree is not None
    rel, doc, text, problem = registry.find_entry(ctx.tree, ctx.submission["id"])
    ctx.entry_rel, ctx.entry_text = rel, text
    if not problem:
        ctx.entry = doc
    return problem


def bare_platforms(items) -> set[str]:
    return {str(p).rstrip("?").partition("=")[0] for p in items or []}


def compare_entry(ctx: Context, out: Outcome) -> None:
    sub, entry, text = ctx.submission, ctx.entry or {}, ctx.entry_text
    where = ctx.tree_file(ctx.entry_rel)
    catalog = entry.get("catalog") if isinstance(entry.get("catalog"), dict) else {}
    for field_name, key in (("id", "id"), ("kind", "kind"), ("identifier", "identifier"), ("licence", "licence")):
        if catalog.get(key) != sub[field_name]:
            out.error("entry.matches", f"catalog.{key} is {catalog.get(key)!r} but submission.json says {sub[field_name]!r}", where, json_line(text, "catalog", key))
    if "project_extensions" in catalog and sorted(catalog.get("project_extensions") or []) != sorted(sub["project_extensions"]):
        out.error("entry.matches", f"catalog.project_extensions is {catalog.get('project_extensions')} but submission.json says {sub['project_extensions']}", where, json_line(text, "catalog", "project_extensions"))
    systems = catalog.get("minimum_os")
    if isinstance(systems, dict):
        for key, want in sub["minimum_os"].items():
            if systems.get(key, "") != want:
                out.error("entry.matches", f"catalog.minimum_os.{key} is {systems.get(key, '')!r} but submission.json says {want!r}; they name the same oldest system", where, json_line(text, "catalog", "minimum_os", key))
    if isinstance(entry.get("platforms"), list) and bare_platforms(entry["platforms"]) != set(sub["platforms"]):
        out.error("entry.matches", f"platforms is {entry['platforms']} but submission.json says {sub['platforms']}", where, json_line(text, "platforms"))
    if catalog.get("name") != sub["name"]:
        out.notes.append(f"catalog.name is {catalog.get('name')!r} and submission.json's name is {sub['name']!r}")
    if ctx.entry_rel != f"apps/{sub['id']}.json":
        out.notes.append(f"the entry is {ctx.entry_rel}, found by its catalog.id; the hand-off keeps that file name")
    spec = entry.get("version")
    if isinstance(spec, dict):
        found, problem = registry.read_version(ctx.tree, spec)
        if problem:
            out.error("entry.version", problem, where, json_line(text, "version"))
        elif found != sub["version"]:
            out.error("entry.version", f"{spec.get('file')} gives {found} at the commit but submission.json says {sub['version']}", ctx.tree_file(str(spec.get("file"))), 1)


def check_products_row(ctx: Context, out: Outcome) -> None:
    assert ctx.tree is not None
    rel = "apps/products-row.json"
    path = ctx.tree / rel
    if not path.is_file():
        out.error("entry.products-row", "apps/products-row.json is missing; it is the app's row for FormPortal's catalog/products.json", ctx.tree_file(rel))
        return
    text = read_text(path) or ""
    try:
        row = json.loads(text)
    except ValueError as e:
        out.error("entry.products-row", f"not JSON: {e.msg}", ctx.tree_file(rel), getattr(e, "lineno", 0))
        return
    if not isinstance(row, dict):
        out.error("entry.products-row", "must be a JSON object", ctx.tree_file(rel), 1)
        return
    for key in ("id", "kind", "identifier", "licence"):
        if row.get(key) != ctx.submission[key]:
            out.error("entry.products-row", f"{key} is {row.get(key)!r} but submission.json says {ctx.submission[key]!r}", ctx.tree_file(rel), json_line(text, key))
    systems = row.get("minimum_os") if isinstance(row.get("minimum_os"), dict) else {}
    for key, want in ctx.submission["minimum_os"].items():
        have = systems.get(key, "")
        if have and have != want:
            out.error("entry.products-row", f"minimum_os.{key} is {have!r} but submission.json says {want!r}; they name the same oldest system", ctx.tree_file(rel), json_line(text, "minimum_os", key))
        elif want and not have:
            out.notes.append(f"apps/products-row.json gives no minimum_os.{key}; the hand-off writes submission.json's {want!r} into FormPortal's row")
    if not ctx.args.formportal:
        out.notes.append("apps/products-row.json was not checked against FormPortal's products schema: no --formportal checkout")
        return
    import jsonschema

    try:
        schema = json.loads((ctx.args.formportal.resolve() / "catalog" / "schema" / "products.schema.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        out.error("entry.products-row", f"FormPortal's products schema could not be read: {e}")
        return
    proposed = dict(row, repository=f"https://github.com/{registry.fork_repository(ctx.submission['repository'])}")
    hue = proposed.pop("hue", None)
    if hue is not None:
        check_hue(ctx, out, hue, rel, text)
    doc = {"format": "formai-products", "format_version": 1, "products": [proposed]}
    for e in jsonschema.Draft202012Validator(schema).iter_errors(doc):
        keys = [k for k in list(e.absolute_path)[2:]]
        out.error("entry.products-row", f"{'.'.join(str(k) for k in keys) + ': ' if keys else ''}{e.message} (FormPortal's products schema)", ctx.tree_file(rel), json_line(text, *keys))


def check_hue(ctx: Context, out: Outcome, hue: object, rel: str, text: str) -> None:
    if not isinstance(hue, str) or not re.fullmatch(r"#[0-9a-f]{6}", hue):
        out.error("entry.products-row", f"hue is {hue!r}: write it #rrggbb in lower case, the app's own colour (FormPortal's design/app-hues.json takes nothing else)", ctx.tree_file(rel), json_line(text, "hue"))
        return
    try:
        hues = json.loads((ctx.args.formportal.resolve() / "design" / "app-hues.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        out.notes.append("the app's hue was not compared with the family's: FormPortal's design/app-hues.json could not be read")
        return
    taken = [k for k, v in (hues.items() if isinstance(hues, dict) else []) if k != ctx.submission["id"] and isinstance(v, str) and v.lower() == hue]
    if taken:
        out.notes.append(f"for the owners' decision: the hue {hue} in apps/products-row.json is already {', '.join(taken)}'s in FormPortal's design/app-hues.json; ask the author for one of the app's own")


def run_formcompiler_check(ctx: Context, out: Outcome) -> None:
    assert ctx.entry is not None
    fc = ctx.args.formcompiler.resolve()
    script = fc / "scripts" / "registry.py"
    if not script.is_file():
        out.error("entry.formcompiler", f"{script} is missing; --formcompiler must be a checkout of formcompiler")
        return
    app = ctx.entry.get("app")
    if not isinstance(app, str) or not registry.APP_FILE_RE.match(app):
        out.error("entry.formcompiler", f"app {app!r} must be a plain repository name: write the repository's own name, with no slash, as {registry.fork_repository(ctx.submission['repository']).partition('/')[2]}", ctx.tree_file(ctx.entry_rel), json_line(ctx.entry_text, "app"))
        return
    if ctx.entry_rel != f"apps/{app}.json":
        out.error("entry.formcompiler", f"app is {app!r}, so the file must be apps/{app}.json", ctx.tree_file(ctx.entry_rel), json_line(ctx.entry_text, "app"))
    copy = ctx.work / "formcompiler"
    (copy / "scripts").mkdir(parents=True)
    (copy / "apps").mkdir()
    for p in sorted((fc / "scripts").glob("*.py")):
        shutil.copyfile(p, copy / "scripts" / p.name)
    for p in sorted((fc / "apps").glob("*.json")):
        shutil.copyfile(p, copy / "apps" / p.name)
    proposed = registry.proposed_entry(ctx.entry, ctx.submission)
    (copy / "apps" / f"{app}.json").write_text(json.dumps(proposed, indent=2) + "\n", encoding="utf-8")
    done = subprocess.run([sys.executable, "-I", str(copy / "scripts" / "registry.py"), "check"], capture_output=True, text=True, cwd=copy, timeout=300)
    lines = [line for line in (done.stdout + "\n" + done.stderr).splitlines() if line.strip()]
    mine = f"apps/{app}.json: "
    ours = [line[len(mine):] for line in lines if line.startswith(mine)]
    for problem in ours:
        key = re.match(r"^([a-z_]+)(?:\.([a-z_]+))?", problem.split(" ", 1)[0].removeprefix("entry."))
        keys = [k for k in (key.groups() if key else ()) if k]
        out.error("entry.formcompiler", f"{problem} (formcompiler's scripts/registry.py check, with repository {proposed['repository']})", ctx.tree_file(ctx.entry_rel), json_line(ctx.entry_text, *keys))
    summary = lines[-1] if lines else f"exited {done.returncode}"
    out.notes.append(f"formcompiler's scripts/registry.py check on the proposed entry, with repository {proposed['repository']}: {summary}")
    if done.returncode != 0 and not ours and "Traceback (most recent call last)" in done.stderr:
        out.error("entry.formcompiler", f"formcompiler's scripts/registry.py check did not run ({summary}), and a check that does not run does not pass: make --formcompiler a whole, current checkout of formcompiler and run again")
    elif done.returncode != 0 and not ours:
        out.notes.append("formcompiler's check failed on other entries, not on this one")


@check(4, needs_tree=True)
def check_entry(ctx: Context, out: Outcome) -> None:
    problem = locate_entry(ctx)
    if problem:
        out.error("entry.missing", problem, ctx.tree_file(ctx.entry_rel))
        return
    compare_entry(ctx, out)
    toolchain = ctx.entry.get("toolchain") if isinstance(ctx.entry.get("toolchain"), dict) else {}
    packages = str(toolchain.get("linux_packages") or "")
    if "webkit2gtk" in packages and "libwebkit2gtk-4.1-dev" not in packages.split():
        out.decisions.append(f"{ctx.entry_rel} sets linux_packages to {packages!r}, which names a WebKitGTK package and so replaces the default list, but leaves out libwebkit2gtk-4.1-dev, so a Linux build is likely to fail")
    check_products_row(ctx, out)
    if not ctx.args.formcompiler:
        out.not_run = "no formcompiler checkout (--formcompiler), so its own registry check was not run"
        return
    run_formcompiler_check(ctx, out)


SKIP_DIRS = {".git", "node_modules", "dist", "target", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache"}
NPM_SECTIONS = ("dependencies", "devDependencies", "optionalDependencies")
CARGO_SECTIONS = ("dependencies", "build-dependencies", "dev-dependencies")
PY_LOCKS = ("uv.lock", "poetry.lock", "pdm.lock", "Pipfile.lock")
REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*(.*)$")
PIP_HASH = re.compile(r"\s+--hash[=\s]\s*[a-z0-9]+:[0-9a-fA-F]+(?=\s|$)")
KIT_PINNED = re.compile(r"^[A-Za-z0-9._\-\[\],]+\s*==\s*[0-9A-Za-z.+!\-]+(\s*;.*)?$")
NAME_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+")
FLAGGED_LICENCE = re.compile(r"\b(AGPL|GPL|LGPL|SSPL|EUPL|CC-BY-NC)", re.I)
MANIFEST_MAX = 1 << 20
LOCK_MAX = 64 << 20


def walk(root: Path, skip: set[str] = SKIP_DIRS):
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).parts
        if any(part in skip for part in rel[:-1]) or p.is_symlink() or not p.is_file():
            continue
        yield p


def notice_rows(text: str) -> str:
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("|") and not re.fullmatch(r"[|:\s-]+", line):
            rows.append(line[1:].split("|", 1)[0])
        elif re.match(r"^(?:[-*+]|\d+[.)])\s", line):
            rows.append(line)
    return "\n".join(rows)


def notice_names(text: str) -> set[str]:
    return {m.lower() for m in re.findall(r"@?[A-Za-z0-9][A-Za-z0-9._/-]*", text)}


def named_in_notice(name: str, names: set[str], body: str) -> bool:
    low = name.lower()
    variants = {low, low.replace("_", "-"), low.replace("-", "_")}
    return bool(variants & names) or any(re.search(r"(?<![\w@/.-])%s(?![\w/-])" % re.escape(v), body) for v in variants)


def read_manifest(ctx: Context, path: Path, out: Outcome, limit: int = MANIFEST_MAX) -> str | None:
    assert ctx.tree is not None
    size = path.lstat().st_size
    if size > limit:
        out.error("deps.manifest", f"{size} bytes, more than the {limit >> 20} MiB the checks read of this file, so its dependencies cannot be judged; keep it to what the app needs", ctx.tree_file(path.relative_to(ctx.tree).as_posix()))
        return None
    return read_text(path)


def npm_dependencies(ctx: Context, path: Path, out: Outcome) -> list[tuple[str, str, int, str]]:
    text = read_manifest(ctx, path, out)
    if text is None:
        return []
    try:
        doc = json.loads(text)
    except ValueError as e:
        out.error("deps.manifest", f"not JSON: {e.msg}", ctx.tree_file(path.relative_to(ctx.tree).as_posix()), getattr(e, "lineno", 0))
        return []
    found = []
    for section in NPM_SECTIONS:
        deps = doc.get(section) if isinstance(doc, dict) else None
        for name in deps if isinstance(deps, dict) else {}:
            found.append((name, path.relative_to(ctx.tree).as_posix(), json_line(text, section, name), section))
    return found


def npm_flagged(ctx: Context, lock: Path, out: Outcome) -> None:
    text = read_manifest(ctx, lock, out, LOCK_MAX)
    try:
        doc = json.loads(text or "")
    except ValueError:
        return
    if not isinstance(doc, dict):
        return
    rel = lock.relative_to(ctx.tree).as_posix()
    flagged = []
    for key, pkg in (doc.get("packages") or {}).items():
        if not key or not isinstance(pkg, dict) or pkg.get("dev") or pkg.get("devOptional"):
            continue
        licence = str(pkg.get("license") or "")
        if FLAGGED_LICENCE.search(licence):
            flagged.append(f"{key.rpartition('node_modules/')[2]} ({licence})")
    if flagged:
        out.decisions.append(f"{rel} ships packages under licences the family limits in a distributed build: {', '.join(sorted(flagged))}")


def requirement_lines(text: str) -> list[tuple[int, int, str]]:
    lines: list[tuple[int, int, str]] = []
    held, start, n = "", 0, 0
    for n, raw in enumerate(text.splitlines(), 1):
        start = start or n
        if raw.endswith("\\") and not raw.lstrip().startswith("#"):
            held += raw[:-1] + " "
            continue
        lines.append((start, n, held + raw))
        held, start = "", 0
    if held:
        lines.append((start, n, held))
    return [(first, last, PIP_HASH.sub("", raw.split(" #", 1)[0].split("\t#", 1)[0].strip()).strip()) for first, last, raw in lines]


def only_hashed_or_joined(ctx: Context, problem: dict) -> bool:
    if problem["clause"] != "4.11" or problem["file"] != "backend/requirements.txt" or not problem["line"]:
        return False
    for first, last, line in requirement_lines(read_text(ctx.tree / problem["file"]) or ""):
        if first <= problem["line"] <= last:
            return bool(KIT_PINNED.match(line))
    return False


def python_dependencies(ctx: Context, path: Path, out: Outcome) -> list[tuple[str, str, int, str]]:
    rel = path.relative_to(ctx.tree).as_posix()
    found = []
    for n, _, line in requirement_lines(read_manifest(ctx, path, out) or ""):
        if not line or line.startswith("#") or line.startswith(("-r ", "-c ", "--requirement", "--constraint")):
            continue
        if line.startswith("-"):
            out.error("deps.pinned", f"the option {line.split()[0]} is not allowed in a requirements file: list each package as name==version", ctx.tree_file(rel), n)
            continue
        m = REQUIREMENT.match(line)
        if not m:
            continue
        spec = m.group(3).split(";", 1)[0].strip()
        if not re.match(r"^===?\s*[A-Za-z0-9.+!-]+$", spec):
            out.error("deps.pinned", f"{m.group(1)} is not pinned to one version with ==: write {m.group(1)}==<the version you use>", ctx.tree_file(rel), n)
        found.append((m.group(1), rel, n, "requirements"))
    return found


def cargo_dependencies(ctx: Context, path: Path, out: Outcome, crates: set[Path]) -> tuple[list[tuple[str, str, int, str]], bool]:
    import tomllib

    rel = path.relative_to(ctx.tree).as_posix()
    text = read_manifest(ctx, path, out)
    if text is None:
        return [], False
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        out.error("deps.manifest", f"not TOML: {e}", ctx.tree_file(rel))
        return [], False
    targets = doc.get("target") if isinstance(doc.get("target"), dict) else {}
    tables = [doc] + [t for t in targets.values() if isinstance(t, dict)]
    found = []
    for table in tables:
        for section in CARGO_SECTIONS:
            deps = table.get(section)
            for name in deps if isinstance(deps, dict) else {}:
                spec = deps[name]
                if isinstance(spec, dict) and isinstance(spec.get("path"), str) and "git" not in spec and "registry" not in spec and (path.parent / spec["path"]).resolve() in crates:
                    continue
                m = re.search(r"^\s*(?:\[[^\]]*dependencies\.)?%s\b" % re.escape(name), text, flags=re.M)
                found.append((name, rel, line_of(text, m.start()) if m else 1, section))
    return found, "workspace" in doc


def go_dependencies(ctx: Context, path: Path, out: Outcome) -> tuple[list[tuple[str, str, int, str]], bool]:
    rel = path.relative_to(ctx.tree).as_posix()
    found = []
    required = block = False
    for n, raw in enumerate((read_manifest(ctx, path, out) or "").splitlines(), 1):
        code, _, comment = raw.partition("//")
        words = code.split()
        if block:
            if words[:1] == [")"]:
                block = False
                continue
        elif words[:1] == ["require"] or code.strip().startswith("require("):
            words = code.strip()[len("require"):].split()
            if words[:1] == ["("]:
                block = True
                continue
        else:
            continue
        if not words:
            continue
        required = True
        if not re.match(r"\s*indirect\b", comment):
            found.append((words[0].strip('"`'), rel, n, "require"))
    return found, required


@check(5, needs_tree=True)
def check_dependencies(ctx: Context, out: Outcome) -> None:
    assert ctx.tree is not None
    tree = ctx.tree
    locate_entry(ctx)
    toolchain = (ctx.entry or {}).get("toolchain") if isinstance((ctx.entry or {}).get("toolchain"), dict) else {}
    files = list(walk(tree))
    deps: list[tuple[str, str, int, str]] = []
    package_jsons = [p for p in files if p.name == "package.json"]
    for p in package_jsons:
        lock = next((p.parent / n for n in ("package-lock.json", "npm-shrinkwrap.json") if (p.parent / n).is_file()), None)
        if lock is None:
            out.error("deps.lockfile", "package.json has no package-lock.json beside it: commit the lock file npm install writes", ctx.tree_file(p.relative_to(tree).as_posix()))
        else:
            npm_flagged(ctx, lock, out)
        deps += npm_dependencies(ctx, p, out)
    if toolchain.get("node") and not package_jsons:
        out.notes.append(f"the entry asks for Node {toolchain.get('node')} but the repository has no package.json")
    requirements = [p for p in files if re.fullmatch(r"requirements[\w.-]*\.txt", p.name)]
    for p in requirements:
        deps += python_dependencies(ctx, p, out)
    if toolchain.get("python") and not requirements and not any(p.name in PY_LOCKS for p in files):
        out.error("deps.lockfile", f"the entry asks for Python {toolchain.get('python')} but there is no pinned requirements file or lock file", ctx.tree_file(ctx.entry_rel), json_line(ctx.entry_text, "toolchain", "python"))
    cargo_tomls = [p for p in files if p.name == "Cargo.toml"]
    crates = {p.parent.resolve() for p in cargo_tomls}
    for p in cargo_tomls:
        found, _ = cargo_dependencies(ctx, p, out, crates)
        deps += found
        if not any((d / "Cargo.lock").is_file() for d in [p.parent, *p.parent.parents] if d.is_relative_to(tree)):
            out.error("deps.lockfile", "Cargo.toml has no Cargo.lock beside it or above it: commit the lock file cargo writes", ctx.tree_file(p.relative_to(tree).as_posix()))
    if toolchain.get("rust") and not cargo_tomls:
        out.notes.append("the entry asks for Rust but the repository has no Cargo.toml")
    go_mods = [p for p in files if p.name == "go.mod"]
    for p in go_mods:
        found, required = go_dependencies(ctx, p, out)
        deps += found
        if required and not (p.parent / "go.sum").is_file():
            out.error("deps.lockfile", "go.mod has no go.sum beside it: commit the file go writes", ctx.tree_file(p.relative_to(tree).as_posix()))
    if toolchain.get("go") and not go_mods:
        out.notes.append("the entry asks for Go but the repository has no go.mod")
    notice = tree / "NOTICE.md"
    if not notice.is_file():
        out.error("deps.notice", "NOTICE.md is missing; it has a row for every direct dependency", ctx.tree_file("NOTICE.md"))
        return
    notice_text = read_manifest(ctx, notice, out)
    if notice_text is None:
        return
    body = notice_rows(notice_text).lower()
    names = notice_names(body)
    seen: set[str] = set()
    for name, rel, line, section in deps:
        if name.lower() in seen:
            continue
        seen.add(name.lower())
        if not named_in_notice(name, names, body):
            out.error("deps.notice", f"{name}, in {section} of {rel}, has no row in NOTICE.md; add one with its licence and where it is used, since every direct dependency needs one, build tools included", ctx.tree_file(rel), line)
    out.notes.append(f"{len(seen)} direct dependencies in {len(package_jsons)} package.json, {len(requirements)} requirements, {len(cargo_tomls)} Cargo.toml and {len(go_mods)} go.mod files")


SOURCE_EXT = {
    ".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx", ".vue", ".svelte", ".py", ".rs", ".go", ".c", ".h", ".cc", ".cpp",
    ".hpp", ".m", ".mm", ".swift", ".kt", ".java", ".cs", ".sh", ".bash", ".bat", ".cmd", ".ps1", ".css", ".scss",
    ".html", ".htm", ".lua", ".rb", ".pl", ".php",
}
BINARY_EXT = {
    ".exe", ".dll", ".so", ".dylib", ".a", ".lib", ".o", ".obj", ".node", ".wasm", ".jar", ".class", ".pyd", ".pyc",
    ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".appimage", ".apk", ".ipa", ".bin", ".elf",
}
ARCHIVE_EXT = {
    ".zip", ".tar", ".tgz", ".tbz", ".tbz2", ".txz", ".gz", ".bz2", ".xz", ".zst", ".lz", ".lzma", ".7z", ".rar", ".cab",
    ".whl", ".egg", ".nupkg", ".vsix", ".crx", ".xpi",
}
MAGIC = [
    (b"\x7fELF", "an ELF executable or library"),
    (b"\xfe\xed\xfa\xce", "a Mach-O binary"),
    (b"\xfe\xed\xfa\xcf", "a Mach-O binary"),
    (b"\xce\xfa\xed\xfe", "a Mach-O binary"),
    (b"\xcf\xfa\xed\xfe", "a Mach-O binary"),
    (b"\xca\xfe\xba\xbe", "a Mach-O universal binary or a Java class"),
    (b"\x00asm", "a WebAssembly module"),
]
SECRETS = [
    (re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"), "a private key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "a cloud access key"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "a GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{60,}\b"), "a GitHub token"),
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"), "a model provider API key"),
    (re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b"), "a model provider API key"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "a cloud API key"),
    (re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"), "a chat service token"),
    (re.compile(r"\b[rs]k_live_[A-Za-z0-9]{20,}\b"), "a payment service key"),
    (re.compile(r"\bhf_[A-Za-z0-9]{34,}\b"), "a model hub token"),
    (re.compile(r"""(?i)\b(?:api[_-]?key|secret|access[_-]?token|auth[_-]?token|password)\b\s*[:=]\s*['"][A-Za-z0-9+/_=-]{24,}['"]"""), "a hard-coded credential"),
]
LONG_LINE = 1000
BLOB = re.compile(r"[A-Za-z0-9+/]{256,}={0,2}")
ESCAPES = re.compile(r"(?:\\x[0-9a-fA-F]{2}|\\u[0-9a-fA-F]{4}){32,}")
SHOWN_PER_RULE = 40


def binary_kind(path: Path, head: bytes) -> str:
    suffixes = [s.lower() for s in path.suffixes]
    if path.suffix.lower() in BINARY_EXT or ".so" in suffixes:
        return f"a prebuilt {path.suffix.lower() or 'binary'} file"
    for magic, what in MAGIC:
        if head.startswith(magic):
            return what
    if head.startswith(b"MZ") and len(head) >= 64:
        offset = int.from_bytes(head[60:64], "little")
        if offset + 4 <= len(head) and head[offset:offset + 4] == b"PE\0\0":
            return "a Windows executable or library"
    return ""


def is_source(path: Path, text: str) -> bool:
    return path.suffix.lower() in SOURCE_EXT or (not path.suffix and text.startswith("#!"))


def link_leaves_app(rel: str, target: str) -> bool:
    target = target.replace("\\", "/")
    if not target or target.startswith("/") or re.match(r"^[A-Za-z]:", target) or len(target.encode()) >= LINK_TARGET_MAX:
        return True
    parts: list[str] = []
    for part in [*Path(rel).parent.parts, *target.split("/")]:
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return True
            parts.pop()
        else:
            parts.append(part)
    return False


@check(6, needs_tree=True)
def check_refusals(ctx: Context, out: Outcome) -> None:
    assert ctx.tree is not None
    found: list[Finding] = []
    inside = 0
    for rel, target in sorted(ctx.links.items()):
        if link_leaves_app(rel, target):
            found.append(Finding("refusals.link", f"a symbolic link to {target[:200]!r}, which is outside the app; links are never followed, and one that leaves the app refuses the submission: commit the file itself or remove the link", ctx.tree_file(rel)))
        else:
            inside += 1
    if inside:
        out.notes.append(f"{inside} symbolic link{'s' if inside != 1 else ''} inside the app {'were' if inside != 1 else 'was'} not followed; what {'they point' if inside != 1 else 'it points'} at is read as its own file")
    for path in walk(ctx.tree, set()):
        rel = path.relative_to(ctx.tree).as_posix()
        where = ctx.tree_file(rel)
        try:
            with path.open("rb") as f:
                head = f.read(4096)
        except OSError:
            continue
        if path.suffix.lower() in ARCHIVE_EXT:
            found.append(Finding("refusals.archive", f"an archive ({path.suffix.lower()}); neither the checks nor the review read what an archive holds, so none is kept in the tree: commit the files it holds instead, or remove it", where))
            continue
        kind = binary_kind(path, head)
        if kind:
            found.append(Finding("refusals.binary", f"{kind}; prebuilt executables and libraries are not kept in the tree: remove it, and let the app's build make it from source", where))
            continue
        if b"\0" in head:
            continue
        text = read_text(path)
        if text is None:
            continue
        for pattern, what in SECRETS:
            for m in pattern.finditer(text):
                found.append(Finding("refusals.secret", f"looks like {what}: remove it and revoke it, since the repository's history keeps it; if it is a placeholder, write it so it no longer looks like one", where, line_of(text, m.start())))
        if not is_source(path, text):
            continue
        long_lines = [(n, len(line)) for n, line in enumerate(text.splitlines(), 1) if len(line) > LONG_LINE]
        if long_lines:
            more = f"; {len(long_lines)} such lines, the longest {max(c for _, c in long_lines)} characters" if len(long_lines) > 1 else ""
            found.append(Finding("refusals.long-line", f"a {long_lines[0][1]}-character line{more}; source lines over {LONG_LINE} characters are refused as minified or generated: commit the source it was made from, or break the line up", where, long_lines[0][0]))
        blobs = [(m.start(), f"an encoded blob of {len(m.group(0))} characters") for m in BLOB.finditer(text)]
        blobs += [(m.start(), "a long run of escaped characters") for m in ESCAPES.finditer(text)]
        if blobs:
            pos, what = min(blobs)
            more = f"; {len(blobs)} in this file" if len(blobs) > 1 else ""
            found.append(Finding("refusals.blob", f"{what}{more}; what is reviewed must be what runs: keep what it encodes as a file of its own, or remove it", where, line_of(text, pos)))
    counts: dict[str, int] = {}
    for f in found:
        counts[f.rule] = counts.get(f.rule, 0) + 1
        if counts[f.rule] <= SHOWN_PER_RULE:
            out.errors.append(f)
    for rule, count in counts.items():
        if count > SHOWN_PER_RULE:
            out.notes.append(f"{rule}: {count - SHOWN_PER_RULE} more not shown")


def taken_names(ctx: Context, approved: str, selves: list[str]) -> list[dict]:
    sub_id = ctx.submission["id"]
    own = registry.fork_repository(ctx.submission["repository"]).lower() if registry.in_organisation(ctx.submission["repository"]) else ""

    def mine(where: str, app_id, repository) -> bool:
        if approved and app_id == sub_id and str(repository or "").lower().removeprefix("https://github.com/") == approved:
            return True
        if own and app_id == sub_id and str(repository or "").lower().removeprefix("https://github.com/") == own:
            selves.append(where)
            return True
        return False

    taken: list[dict] = []
    fc = ctx.args.formcompiler.resolve()
    for p in sorted((fc / "apps").glob("*.json")):
        try:
            e = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(e, dict):
            continue
        cat = e.get("catalog") if isinstance(e.get("catalog"), dict) else {}
        if mine(f"formcompiler apps/{p.name}", cat.get("id"), e.get("repository")):
            continue
        taken.append({"where": f"formcompiler apps/{p.name}", "ids": [e.get("app"), cat.get("id")], "names": [e.get("title"), cat.get("name")], "identifier": cat.get("identifier"), "repository": e.get("repository")})
    if ctx.args.formadaptor:
        try:
            rows = json.loads((ctx.args.formadaptor.resolve() / "spec" / "ids.json").read_text(encoding="utf-8")).get("apps") or []
        except (OSError, ValueError, AttributeError):
            rows = []
        for r in rows:
            if isinstance(r, dict) and not mine(f"formadaptor spec/ids.json ({r.get('app')})", r.get("catalog"), f"{registry.FORK_OWNER}/{r.get('repo')}"):
                taken.append({"where": f"formadaptor spec/ids.json ({r.get('app')})", "ids": [r.get("app"), r.get("catalog"), r.get("site")], "names": [], "identifier": None, "repository": f"{registry.FORK_OWNER}/{r.get('repo')}"})
    for r in portal_products(ctx):
        if not mine(f"formportal catalog/products.json ({r.get('id')})", r.get("id"), r.get("repository")):
            taken.append({"where": f"formportal catalog/products.json ({r.get('id')})", "ids": [r.get("id")], "names": [r.get("name")], "identifier": r.get("identifier"), "repository": None})
    return taken


def portal_products(ctx: Context) -> list[dict]:
    if not ctx.args.formportal:
        return []
    try:
        rows = json.loads((ctx.args.formportal.resolve() / "catalog" / "products.json").read_text(encoding="utf-8")).get("products") or []
    except (OSError, ValueError, AttributeError):
        return []
    return [r for r in rows if isinstance(r, dict)]


def vendor_names(ctx: Context) -> set[str]:
    texts = [ctx.submission.get("alt_of", "")] + [str(r.get("alt_of") or "") for r in portal_products(ctx)]
    names = set()
    for text in texts:
        for part in re.split(r"[,/;&]| and ", text):
            norm = registry.normalise_name(part)
            if len(norm) >= 4:
                names.add(norm)
    return names


@check(7)
def check_names(ctx: Context, out: Outcome) -> None:
    if not ctx.args.formcompiler:
        out.not_run = "no formcompiler checkout (--formcompiler), so the names already taken are not known"
        return
    if not (ctx.args.formcompiler.resolve() / "apps").is_dir():
        out.error("names.taken", f"{ctx.args.formcompiler} has no apps/; --formcompiler must be a checkout of formcompiler")
        return
    sub = ctx.submission
    rows = getattr(ctx.args, "approved_rows", None)
    row = registry.approved_row(registry.load_approved()[0] if rows is None else rows, sub["id"])
    approved = str(row.get("repository") or "").lower() if row else ""
    if approved:
        out.notes.append(f"{sub['id']} is on registry/approved.json, so its own entries in the family are not counted as taken")
    fork = registry.fork_repository(sub["repository"]) or ""
    sub_file = ctx.sub_file("submission.json")
    sub_id, sub_name = registry.normalise_name(sub["id"]), registry.normalise_name(sub["name"])
    selves: list[str] = []
    taken = taken_names(ctx, approved, selves)
    if selves:
        out.notes.append(f"{', '.join(selves)} already list {sub['id']} as {fork}, the submitted repository, so they are this app's own entries and not names taken by another")
    for t in taken:
        if sub_id in {registry.normalise_name(i) for i in t["ids"] if i}:
            out.error("names.taken", f"the id {sub['id']} is taken by {t['where']}", sub_file, json_line(ctx.text, "id"))
        if sub_name in {registry.normalise_name(n) for n in t["names"] if n}:
            out.error("names.taken", f"the name {sub['name']} is taken by {t['where']}", sub_file, json_line(ctx.text, "name"))
        if t["identifier"] and t["identifier"] == sub["identifier"]:
            out.error("names.taken", f"the identifier {sub['identifier']} is taken by {t['where']}", sub_file, json_line(ctx.text, "identifier"))
        if t["repository"] and str(t["repository"]).lower() == fork.lower():
            said = f"{fork} is already in {registry.FORK_OWNER}, and {t['where']} already uses it; the repository" if registry.in_organisation(sub["repository"]) else f"the fork would be {fork}, which {t['where']} already uses; the original repository"
            out.error("names.taken", f"{said} needs another name", sub_file, json_line(ctx.text, "repository"))
    vendors = vendor_names(ctx)
    fields = {"id": sub["id"], "name": sub["name"], "identifier": sub["identifier"], "repository": fork.partition("/")[2]}
    for key, value in fields.items():
        norm = registry.normalise_name(value)
        words = [w.lower() for w in NAME_WORD.findall(value)]
        runs = {"".join(words[i:j]) for i in range(len(words)) for j in range(i + 1, len(words) + 1)}
        for vendor in sorted(vendors):
            if vendor in runs:
                out.error("names.vendor", f"{key} {value!r} holds another vendor's product or company name", sub_file, json_line(ctx.text, key))
            elif vendor in norm:
                out.decisions.append(f"{key} {value!r} has the letters {vendor!r} inside a longer word; the owners decide whether it reads as another vendor's name")
    if not ctx.args.formadaptor or not ctx.args.formportal:
        out.notes.append("formadaptor's ids.json and FormPortal's products.json are also read when --formadaptor and --formportal are given")


@check(8)
def check_blocklist(ctx: Context, out: Outcome) -> None:
    blocked, problems = registry.load_blocklist()
    for p in problems:
        out.error("blocklist.format", p, "registry/blocklist.json")
    sub = ctx.submission
    reason = registry.blocked_reason(blocked, sub["id"], sub["version"])
    if reason:
        out.error("blocklist.blocked", f"{sub['id']} {sub['version']} is on the block list: {reason}", ctx.sub_file("submission.json"), json_line(ctx.text, "version"))


def run_submission(folder: Path, args: argparse.Namespace) -> tuple[Context, list[Outcome]]:
    with tempfile.TemporaryDirectory(prefix="formanything-check-") as tmp:
        ctx = Context(folder=folder, args=args, work=Path(tmp), label=registry.display(folder))
        load_submission(ctx)
        outcomes: list[Outcome] = []
        for number, name in NAMES.items():
            out = Outcome(number, name)
            outcomes.append(out)
            item = CHECKS.get(number)
            if item is None:
                out.not_run = "this check is not written yet"
            elif number > 1 and not ctx.valid:
                out.not_run = "submission.json must pass Shape first"
            elif item.needs_tree and ctx.tree is None:
                out.not_run = "the repository was not read at the commit (see Repository)"
            else:
                item.run(ctx, out)
        return ctx, outcomes


def report_dict(results: list[tuple[Context, list[Outcome]]], header: list[str], registry_problems: list[str]) -> dict:
    subs = []
    for ctx, outcomes in results:
        sub = ctx.submission if ctx.valid else {}
        subs.append({
            "folder": ctx.label,
            "id": sub.get("id"),
            "version": sub.get("version"),
            "repository": sub.get("repository"),
            "commit": sub.get("commit"),
            "read_from": ctx.read_from,
            "passed": not any(o.failed for o in outcomes),
            "checks": [o.as_dict() for o in outcomes],
        })
    return {
        "format": "formanything-check-report",
        "format_version": 1,
        "passed": not registry_problems and all(s["passed"] for s in subs),
        "decisions": sum(len(c["decisions"]) for s in subs for c in s["checks"]),
        "notes": header,
        "registry_problems": registry_problems,
        "submissions": subs,
    }


def print_report(report: dict) -> None:
    print("FormAnything Registry checks")
    for line in report["notes"]:
        print(f"note: {line}")
    for p in report["registry_problems"]:
        print(f"error registry · {p}")
    width = max(len(n) for n in NAMES.values())
    for sub in report["submissions"]:
        print()
        title = sub["folder"]
        if sub["id"]:
            title += f" ({sub['id']} {sub['version']} at {sub['repository']} {str(sub['commit'])[:12]})"
        print(f"{title}: {'passed' if sub['passed'] else 'FAILED'}")
        for c in sub["checks"]:
            reason = f"  {c['reason']}" if c["status"] == NOT_RUN else ""
            if c["status"] == NOT_RUN and c["allowed"]:
                reason += " (allowed by --allow-missing-kit)"
            print(f"  {c['number']} {c['name']:<{width}}  {c['status']}{reason}")
        for c in sub["checks"]:
            for e in c["errors"]:
                where = f"{e['file']}:{e['line']}" if e["file"] and e["line"] else e["file"]
                print(f"  error {c['number']} {c['name']} · {e['rule']} · {where + ' · ' if where else ''}{e['message']}")
        for c in sub["checks"]:
            for d in c["decisions"]:
                print(f"  decide {c['number']} {c['name']} · for the owners' decision: {d}")
        for c in sub["checks"]:
            for n in c["notes"]:
                print(f"  note  {c['number']} {c['name']} · {n}")
    print()
    count = len(report["submissions"])
    failed = sum(not s["passed"] for s in report["submissions"])
    plural = "s" if count != 1 else ""
    decide = sum(len(c["decisions"]) for s in report["submissions"] for c in s["checks"])
    tail = f"; {decide} point{'s' if decide != 1 else ''} marked for the owners' decision" if decide else ""
    print((f"{count} submission{plural} checked; {failed} failed" if failed else f"{count} submission{plural} checked; all passed") + tail)


MD_SPECIAL = re.compile(r"([\\`*_\[\]#|~])")


HOME = str(Path.home()).rstrip("/\\")


def md(text) -> str:
    text = str(text)
    if len(HOME) > 1:
        text = text.replace(HOME, "~")
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\r", " ").replace("\n", " ")
    return MD_SPECIAL.sub(r"\\\1", text)


def markdown_report(report: dict) -> str:
    count = len(report["submissions"])
    failed = sum(not s["passed"] for s in report["submissions"])
    decide = report["decisions"]
    verdict = "**All passed**" if report["passed"] else "**Failed**"
    tail = f", {decide} point{'s' if decide != 1 else ''} marked for the owners' decision" if decide else ""
    out = ["## FormAnything Registry checks", "", f"{verdict}: {count} submission{'s' if count != 1 else ''} checked, {failed} failed{tail}.", ""]
    out += [f"- {md(n)}" for n in report["notes"]]
    out += [f"- registry problem: {md(p)}" for p in report["registry_problems"]]
    for sub in report["submissions"]:
        title = f"{md(sub['id'])} {md(sub['version'])}" if sub["id"] else md(sub["folder"])
        out += ["", f"### {title} · {'passed' if sub['passed'] else 'FAILED'}", ""]
        if sub["id"]:
            out.append(f"Submitted: {md(sub['repository'])} at commit `{sub['commit']}`, in {md(sub['folder'])}.")
            out.append("")
        out.append(f"Read from: {md(sub['read_from'])}." if sub["read_from"] else "Read from: nothing; the app was not read at the commit (see check 2).")
        out += ["", "| # | Check | Result |", "| --- | --- | --- |"]
        for c in sub["checks"]:
            result = c["status"]
            if c["status"] == NOT_RUN:
                result += f": {md(c['reason'])}" + (" (allowed by --allow-missing-kit)" if c["allowed"] else "")
            out.append(f"| {c['number']} | {c['name']} | {result} |")
        errors = [(c, e) for c in sub["checks"] for e in c["errors"]]
        if errors:
            out += ["", "Errors:", ""]
            for c, e in errors:
                where = f"{e['file']}:{e['line']}" if e["file"] and e["line"] else e["file"]
                out.append(f"- {c['number']} {c['name']} · {md(e['rule'])} · {md(where) + ' · ' if where else ''}{md(e['message'])}")
        decisions = [(c, d) for c in sub["checks"] for d in c["decisions"]]
        if decisions:
            out += ["", "For the owners' decision:", ""]
            out += [f"- {c['number']} {c['name']} · {md(d)}" for c, d in decisions]
        notes = [(c, n) for c in sub["checks"] for n in c["notes"]]
        if notes:
            out += ["", f"<details><summary>Notes ({len(notes)})</summary>", ""]
            out += [f"- {c['number']} {c['name']} · {md(n)}" for c, n in notes]
            out += ["", "</details>"]
    out += ["", "Written by tools/check.py. The checks read files and run nothing from a submission or its repository.", ""]
    return "\n".join(out)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(registry.ROOT), *args], capture_output=True, text=True)


def approved_at(base: str) -> list[dict]:
    shown = git("show", f"{base}:registry/approved.json")
    try:
        rows = json.loads(shown.stdout).get("approved") or [] if shown.returncode == 0 else []
    except (ValueError, AttributeError):
        return []
    return [r for r in rows if isinstance(r, dict)]


def changed_folders(base: str, header: list[str], problems: list[str]) -> list[Path]:
    out = git("diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD")
    if out.returncode != 0:
        raise SystemExit(f"git diff --name-only {base}...HEAD failed: {out.stderr.strip()}")
    names = [n for n in out.stdout.split("\0") if n]
    ids = sorted({n.split("/")[1] for n in names if n.startswith("submissions/") and n != "submissions/README.md"})
    header.append(f"{len(names)} changed files against {base}; submissions changed: {', '.join(ids) or 'none'}")
    for i in ids:
        f = registry.SUBMISSIONS / i
        if f.is_symlink() or (f.exists() and not f.is_dir()):
            problems.append(f"submissions/{i} is not a folder; a submission is a folder of plain files")
    if "registry/approved.json" in names:
        before = approved_at(base)
        for row in registry.load_approved()[0]:
            if row not in before and row.get("id") not in ids:
                problems.append(f"registry/approved.json approves {row.get('id')} in this change, but submissions/{row.get('id')}/ is not part of it: the approved row goes into the pull request that adds or changes the submission, after the hand-off has run on its branch")
    if any(n.startswith(("tools/", "schema/", "registry/", "kit/")) for n in names):
        header.append("tools/, schema/, registry/ or kit/ changed, so every submission is checked against the new rules")
        return registry.submission_dirs()
    folders = []
    for i in ids:
        f = registry.SUBMISSIONS / i
        if f.is_dir() and not f.is_symlink():
            folders.append(f)
        elif not f.exists() and not f.is_symlink():
            header.append(f"submissions/{i} was removed")
    return folders


def judged_by(args: argparse.Namespace) -> list[str]:
    lines = []
    head = git("rev-parse", "--verify", "--quiet", "HEAD").stdout.strip()
    changed = git("status", "--porcelain=v1", "--untracked-files=normal", "--", "tools", "kit", "schema", "registry").stdout.splitlines()
    if not head:
        lines.append("judged by a copy of the registry's tools that is not a git checkout, so which rules judged it is not known")
    elif changed:
        shown = ", ".join(line[3:] for line in changed[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
        lines.append(f"judged by the registry at {head[:12]} with local changes to {shown}: these are not the registry's own rules at that commit")
    else:
        lines.append(f"judged by the registry at {head[:12]}, with no local change to tools/, kit/, schema/ or registry/")
    hashes = registry.KIT / "kit.sha256"
    if hashes.is_file():
        lines.append(f"the kit copy is the one whose kit/kit.sha256 has a SHA-256 beginning {hashlib.sha256(hashes.read_bytes()).hexdigest()[:12]}")
    for name in ("formcompiler", "formadaptor", "formportal"):
        path = getattr(args, name)
        if not path:
            lines.append(f"{name}: no checkout given")
            continue
        rev = subprocess.run(["git", "-C", str(path), "rev-parse", "--verify", "--quiet", "HEAD"], capture_output=True, text=True).stdout.strip()
        lines.append(f"{name} at {rev[:12] or 'a commit git could not name'} ({path})")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(prog="check", description="The FormAnything Registry's eight checks for a submission folder. Reads files; runs nothing from a submission.")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--all", action="store_true", help="check every folder under submissions/")
    mode.add_argument("--changed", action="store_true", help="check the submissions `git diff --name-only <base>...HEAD` changes")
    ap.add_argument("folders", nargs="*", type=Path, help="submission folders to check")
    ap.add_argument("--base", default="origin/main", help="the branch --changed compares with (default origin/main)")
    ap.add_argument("--source", type=Path, help="read the app from this local checkout instead of fetching it (one folder only)")
    ap.add_argument("--formcompiler", type=Path, help="a checkout of formcompiler, for checks 4 and 7")
    ap.add_argument("--formadaptor", type=Path, help="a checkout of formadaptor, for the agent manifest schema in check 3")
    ap.add_argument("--formportal", type=Path, help="a checkout of formportal, for the products schema and names")
    ap.add_argument("--allow-missing-kit", action="store_true", help="let check 3 report NOT RUN without failing the run in a copy of the tools that has no kit/; this repository always has it")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("--markdown", type=Path, metavar="FILE", help="also write the report as markdown to FILE, for the job summary or to paste into the pull request")
    args = ap.parse_args()

    header: list[str] = judged_by(args)
    registry_problems =registry.load_licences()[1] + registry.load_blocklist()[1] + registry.load_approved()[1]
    if args.changed:
        if git("rev-parse", "--verify", "--quiet", args.base).returncode != 0:
            raise SystemExit(f"--changed needs {args.base}; fetch it first (git fetch origin main)")
        folders = changed_folders(args.base, header, registry_problems)
        args.approved_rows = approved_at(args.base)
    elif args.all:
        folders = registry.submission_dirs()
    elif args.folders:
        folders = [f.resolve() for f in args.folders]
        for f in folders:
            if not f.is_dir():
                raise SystemExit(f"{f} is not a folder")
    else:
        ap.error("name a submission folder, or give --all or --changed")
    if args.source and len(folders) != 1:
        raise SystemExit("--source reads one app, so name exactly one submission folder")
    if not folders:
        header.append("no submission to check")

    results = [run_submission(f, args) for f in folders]
    report = report_dict(results, header, registry_problems)
    if args.markdown:
        args.markdown.write_text(markdown_report(report), encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
