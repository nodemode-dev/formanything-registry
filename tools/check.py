from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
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
IMAGE_EXT = {".png", ".webp", ".jpg", ".jpeg", ".gif"}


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
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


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


@check(1)
def check_shape(ctx: Context, out: Outcome) -> None:
    folder = ctx.folder
    path = folder / "submission.json"
    for name in registry.SUBMISSION_FILES:
        if not (folder / name).is_file():
            out.error("shape.files", f"{name} is missing; a submission folder holds {', '.join(registry.SUBMISSION_FILES)}", ctx.sub_file(name))
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if p.is_symlink():
            out.error("shape.files", "a symbolic link does not belong in a submission folder", ctx.sub_file(rel))
        elif p.is_file() and rel not in registry.SUBMISSION_FILES and p.suffix.lower() not in IMAGE_EXT:
            out.error("shape.files", "only the four files and the README's screenshots belong in a submission folder; the app's code stays in its repository", ctx.sub_file(rel))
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
        extra = re.findall(r"'([^']+)' (?:was|were) unexpected", message) or re.findall(r"'([^']+)'", message) if e.validator == "additionalProperties" else []
        line_keys = keys + extra[:1]
        if keys == ["version"] and isinstance(ctx.submission.get("version"), str):
            message = f"version {ctx.submission['version']!r} breaks the family rule: {registry.version_advice(ctx.submission['version'])}"
        elif keys:
            message = f"{'.'.join(str(k) for k in keys)}: {message}"
        out.error("shape.schema", message, ctx.sub_file("submission.json"), json_line(ctx.text, *line_keys))
    if errors:
        return
    sub = ctx.submission
    if sub["id"] != folder.name:
        out.error("shape.folder", f"the folder is named {folder.name} but the id is {sub['id']}; they must be the same", ctx.sub_file("submission.json"), json_line(ctx.text, "id"))
    ctx.valid = not out.errors or all(f.rule == "shape.files" for f in out.errors)
    check_readme(ctx, out)
    check_changelog(ctx, out)
    provenance = read_text(folder / "PROVENANCE.md") if (folder / "PROVENANCE.md").is_file() else None
    if provenance is not None and len(re.sub(r"^#.*$", "", provenance, flags=re.M).strip()) < 100:
        out.error("shape.provenance", "PROVENANCE.md must state which public sources the behaviour was specified from and that no other product's code, binary, text, artwork or data was used", ctx.sub_file("PROVENANCE.md"), 1)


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
        target = (ctx.folder / src).resolve()
        if not target.is_relative_to(ctx.folder.resolve()) or not target.is_file() or target.suffix.lower() not in IMAGE_EXT:
            out.error("shape.readme", f"the screenshot {src} is not an image in the submission folder", ctx.sub_file("README.md"), line_of(text, pos))
            continue
        local.append(src)
    if not local:
        out.error("shape.readme", "README.md must show one screenshot kept in the folder, for example ![FormBlocks](screenshot.png)", ctx.sub_file("README.md"), 1)
    if not re.search(r"^#{1,4}\s+.*\bnetwork\b", text, flags=re.M | re.I):
        out.error("shape.readme", "README.md needs a section whose heading names the network, saying what the app sends over it, or that it sends nothing", ctx.sub_file("README.md"), 1)


def check_changelog(ctx: Context, out: Outcome) -> None:
    path = ctx.folder / "CHANGELOG.md"
    text = read_text(path) if path.is_file() else None
    if text is None:
        return
    version = str(ctx.submission.get("version", ""))
    if not re.search(r"^#{1,4}\s.*(?<![\d.])%s(?![\d.])" % re.escape(version), text, flags=re.M):
        out.error("shape.changelog", f"CHANGELOG.md has no heading for the submitted version {version}", ctx.sub_file("CHANGELOG.md"), 1)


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
            "passed": not any(o.failed for o in outcomes),
            "checks": [o.as_dict() for o in outcomes],
        })
    return {
        "format": "formanything-check-report",
        "format_version": 1,
        "passed": not registry_problems and all(s["passed"] for s in subs),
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
            for n in c["notes"]:
                print(f"  note  {c['number']} {c['name']} · {n}")
    print()
    count = len(report["submissions"])
    failed = sum(not s["passed"] for s in report["submissions"])
    plural = "s" if count != 1 else ""
    print(f"{count} submission{plural} checked; {failed} failed" if failed else f"{count} submission{plural} checked; all passed")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(registry.ROOT), *args], capture_output=True, text=True)


def changed_folders(base: str, header: list[str]) -> list[Path]:
    out = git("diff", "--name-only", f"{base}...HEAD")
    if out.returncode != 0:
        raise SystemExit(f"git diff --name-only {base}...HEAD failed: {out.stderr.strip()}")
    names = [n for n in out.stdout.splitlines() if n]
    ids = sorted({n.split("/")[1] for n in names if n.startswith("submissions/") and n.count("/") >= 2})
    header.append(f"{len(names)} changed files against {base}; submissions changed: {', '.join(ids) or 'none'}")
    if any(n.startswith(("tools/", "schema/", "registry/", "kit/")) for n in names):
        header.append("tools/, schema/, registry/ or kit/ changed, so every submission is checked against the new rules")
        return registry.submission_dirs()
    folders = []
    for i in ids:
        f = registry.SUBMISSIONS / i
        if f.is_dir():
            folders.append(f)
        else:
            header.append(f"submissions/{i} was removed")
    return folders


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
    ap.add_argument("--allow-missing-kit", action="store_true", help="let check 3 report NOT RUN without failing the run while kit/ is not vendored")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    args = ap.parse_args()

    header: list[str] = []
    registry_problems = registry.load_licences()[1] + registry.load_blocklist()[1] + registry.load_approved()[1]
    if args.changed:
        if git("rev-parse", "--verify", "--quiet", args.base).returncode != 0:
            raise SystemExit(f"--changed needs {args.base}; fetch it first (git fetch origin main)")
        folders = changed_folders(args.base, header)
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
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
