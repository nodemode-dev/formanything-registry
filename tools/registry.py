from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBMISSIONS = ROOT / "submissions"
LICENCES = ROOT / "registry" / "licences.json"
BLOCKLIST = ROOT / "registry" / "blocklist.json"
APPROVED = ROOT / "registry" / "approved.json"
KIT = ROOT / "kit"
KIT_VALIDATOR = KIT / "tools" / "formapp.py"
KIT_REPORT_SCHEMA = KIT / "schema" / "contract-report.schema.json"
SCHEMA = KIT / "schema" / "submission.schema.json"
SCHEMA_MIRROR = ROOT / "schema" / "submission.schema.json"

REPO = "nodemode-dev/formanything-registry"
FORK_OWNER = "nodemode-dev"
SUBMISSION_FILES = ("submission.json", "README.md", "PROVENANCE.md", "CHANGELOG.md")
SCREENSHOT_TYPES = {"PNG": (".png",), "JPEG": (".jpg", ".jpeg"), "WebP": (".webp",)}
SCREENSHOT_EXT = {ext for exts in SCREENSHOT_TYPES.values() for ext in exts}
SCREENSHOT_MAX = 5 << 20
FOLDER_RULE = f"a submission folder holds only {', '.join(SUBMISSION_FILES)} and one screenshot (PNG, JPEG or WebP, at most {SCREENSHOT_MAX >> 20} MiB)"


def image_type(head: bytes) -> str | None:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if head.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "WebP"
    return None

ID_RE = re.compile(r"^[a-z][a-z0-9-]{1,31}$")
VERSION_RE = re.compile(r"^[0-9]\.(?:0|[1-9][0-9]?)\.[0-9]$")
LOOSE_VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
REPOSITORY_RE = re.compile(r"^https://github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9._-]{1,100})$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
HANDOFF_RE = re.compile(r"^[0-9a-f]{64}$")


def version_ok(version: str) -> bool:
    return bool(VERSION_RE.match(str(version)))


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in str(version).split("."))


def version_advice(version: str) -> str:
    m = LOOSE_VERSION_RE.match(str(version))
    if not m:
        return "a version is x.yy.z: x 0 to 9, yy 0 to 99, z 0 to 9, no zero padding"
    x, yy, z = (int(g) for g in m.groups())
    if x <= 9 and yy <= 99 and z <= 9:
        return f"write it without zero padding: {x}.{yy}.{z}"
    if z > 9:
        yy, z = yy + 1, 0
    if yy > 99:
        x, yy = x + 1, 0
    if x > 9:
        return "x is 0 to 9; the family rule has no version after 9.99.9"
    return f"the family rule never goes past z 9 or yy 99; the next version is {x}.{yy}.{z}"


def parse_repository(url: str) -> tuple[str, str] | None:
    m = REPOSITORY_RE.match(str(url))
    if not m:
        return None
    owner, repo = m.groups()
    if repo.endswith(".git"):
        repo = repo[:-4]
    return owner, repo


def fork_repository(url: str) -> str | None:
    parsed = parse_repository(url)
    return f"{FORK_OWNER}/{parsed[1]}" if parsed else None


def in_organisation(url: str) -> bool:
    parsed = parse_repository(url)
    return bool(parsed) and parsed[0].lower() == FORK_OWNER.lower()


def repository_problems(sub: dict) -> list[tuple[list[str], str]]:
    problems: list[tuple[list[str], str]] = []
    for keys, url in ((["repository"], sub["repository"]), (["origin", "repository"], sub["origin"]["repository"])):
        name = str(url).rpartition("/")[2]
        if name in (".", ".."):
            problems.append((keys, f"{'.'.join(keys)} is {url}, and {name} is not a repository name; write the repository's own address, https://github.com/<owner>/<name>"))
        elif name.lower().endswith(".git"):
            problems.append((keys, f"{'.'.join(keys)} is {url}; write the address without .git, {url[:-4]}, as GitHub shows it"))
    return problems


def origin_problems(sub: dict) -> list[tuple[str, str]]:
    problems: list[tuple[str, str]] = []
    origin = sub["origin"]
    fork = fork_repository(sub["repository"])
    if origin["fork"] != fork:
        if in_organisation(sub["repository"]):
            problems.append(("fork", f"origin.fork is {origin['fork']} but {sub['repository']} is already in {FORK_OWNER}, so no fork is made and origin.fork names the repository itself, {fork}"))
        else:
            problems.append(("fork", f"origin.fork is {origin['fork']} but the fork of {sub['repository']} is {fork}, kept under the original repository's name"))
    if in_organisation(origin["repository"]) and origin["repository"].lower() != sub["repository"].lower():
        problems.append(("repository", f"origin.repository is {origin['repository']}, in {FORK_OWNER}, but the submitted repository is {sub['repository']}; an app already in {FORK_OWNER} is submitted from that repository and names it in both fields, and an app from elsewhere credits the repository it was written in"))
    return problems


def normalise_name(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def load_doc(path: Path, fmt: str, key: str) -> tuple[list, list[str]]:
    where = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [], [f"{where}: {e}"]
    errs: list[str] = []
    if not isinstance(doc, dict):
        return [], [f"{where}: must be a JSON object"]
    if doc.get("format") != fmt or doc.get("format_version") != 1:
        errs.append(f'{where}: format must be "{fmt}" with format_version 1')
    rows = doc.get(key)
    if not isinstance(rows, list):
        return [], errs + [f"{where}: {key} must be a list"]
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            errs.append(f"{where}: {key}[{i}] must be an object")
    return [r for r in rows if isinstance(r, dict)], errs


def load_licences(path: Path = LICENCES) -> tuple[list[dict], list[str]]:
    rows, errs = load_doc(path, "formanything-licences", "licences")
    seen: set[str] = set()
    for i, row in enumerate(rows):
        where = f"registry/licences.json: licences[{i}]"
        for key, kind in (("id", str), ("name", str), ("copyleft", bool), ("markers", list), ("absent", list)):
            if not isinstance(row.get(key), kind):
                errs.append(f"{where}.{key} must be a {kind.__name__}")
        if not row.get("markers"):
            errs.append(f"{where}.markers must name at least one phrase")
        if row.get("id") in seen:
            errs.append(f"{where}: {row.get('id')} is listed twice")
        seen.add(row.get("id"))
    return rows, errs


def licence_row(licences: list[dict], spdx: str) -> dict | None:
    return next((r for r in licences if r.get("id") == spdx), None)


def licence_matches(text: str, row: dict) -> bool:
    body = collapse(text)
    return all(collapse(m) in body for m in row.get("markers") or []) and not any(collapse(a) in body for a in row.get("absent") or [])


def identify_licences(text: str, licences: list[dict]) -> list[str]:
    return [str(r.get("id")) for r in licences if licence_matches(text, r)]


def load_blocklist(path: Path = BLOCKLIST) -> tuple[list[dict], list[str]]:
    rows, errs = load_doc(path, "formanything-blocklist", "blocked")
    for i, row in enumerate(rows):
        where = f"registry/blocklist.json: blocked[{i}]"
        for key in ("id", "versions", "reason", "date"):
            if key not in row:
                errs.append(f"{where} needs {key}")
        versions = row.get("versions")
        if not isinstance(versions, list) or not versions or any(v != "*" and not version_ok(v) for v in versions):
            errs.append(f'{where}: versions must be a list of x.yy.z versions or ["*"]')
    return rows, errs


def blocked_reason(blocked: list[dict], app_id: str, version: str) -> str | None:
    for row in blocked:
        versions = row.get("versions") or []
        if row.get("id") == app_id and ("*" in versions or version in versions):
            return str(row.get("reason") or "blocked")
    return None


def load_approved(path: Path = APPROVED) -> tuple[list[dict], list[str]]:
    rows, errs = load_doc(path, "formanything-approved", "approved")
    seen: set[str] = set()
    for i, row in enumerate(rows):
        where = f"registry/approved.json: approved[{i}]"
        if str(row.get("id")) in seen:
            errs.append(f"{where}: {row.get('id')} is approved twice; keep one row per app, the one the hand-off wrote for its submission as it is now")
        seen.add(str(row.get("id")))
        for key in ("id", "repository", "origin", "commit", "version", "approved_by", "date"):
            if key not in row:
                errs.append(f"{where} needs {key}")
        if not HANDOFF_RE.match(str(row.get("handoff", ""))):
            errs.append(f"{where} ({row.get('id')}) has no hand-off record: run python3 tools/handoff.py {row.get('id')} on this pull request's branch and paste the dist/handoff/{row.get('id')}/registry/approved-row.json it writes, which carries one")
        if "commit" in row and not COMMIT_RE.match(str(row["commit"])):
            errs.append(f"{where}.commit must be 40 hex characters")
        if "version" in row and not version_ok(row["version"]):
            errs.append(f"{where}.version must be x.yy.z")
        if "approved_by" in row and not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", str(row["approved_by"])):
            errs.append(f"{where}.approved_by must be the GitHub login of the owner who approved")
        if "date" in row and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(row["date"])):
            errs.append(f"{where}.date must be YYYY-MM-DD")
        if "repository" in row and not re.fullmatch(rf"{FORK_OWNER}/[A-Za-z0-9._-]+", str(row["repository"])):
            errs.append(f"{where}.repository must be {FORK_OWNER}/<repo>")
        if not isinstance(row.get("forked"), bool):
            errs.append(f"{where}.forked must be true when {FORK_OWNER} forked the repository and false when it was already in {FORK_OWNER}; paste the row the hand-off writes")
    return rows, errs


def approved_row(approved: list[dict], app_id: str) -> dict | None:
    return next((r for r in approved if r.get("id") == app_id), None)


def load_schema() -> dict:
    return json.loads(SCHEMA.read_text(encoding="utf-8"))


def validator():
    import jsonschema

    return jsonschema.Draft202012Validator(load_schema())


def submission_dirs() -> list[Path]:
    if not SUBMISSIONS.is_dir():
        return []
    return sorted(p for p in SUBMISSIONS.iterdir() if p.is_dir() and not p.is_symlink() and not p.name.startswith("."))


APP_FILE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9.-]{1,40}$")
APP_SIDE_FILES = ("products-row.json", "form-app.json")


def find_entry(tree: Path, app_id: str) -> tuple[str, dict | None, str, str]:
    apps = tree / "apps"
    direct = apps / f"{app_id}.json"
    found = [direct] if direct.is_file() else []
    if not found and apps.is_dir():
        for p in sorted(apps.glob("*.json")):
            if p.name in APP_SIDE_FILES:
                continue
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(doc, dict) and isinstance(doc.get("catalog"), dict) and doc["catalog"].get("id") == app_id:
                found.append(p)
    if not found:
        return f"apps/{app_id}.json", None, "", f"apps/{app_id}.json is missing, and no other file in apps/ has catalog.id {app_id}"
    if len(found) > 1:
        return found[0].relative_to(tree).as_posix(), None, "", f"more than one file in apps/ has catalog.id {app_id}: {', '.join(p.name for p in found)}"
    path = found[0]
    rel = path.relative_to(tree).as_posix()
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        doc = json.loads(text)
    except ValueError as e:
        return rel, None, text, f"not JSON: {e}"
    if not isinstance(doc, dict):
        return rel, None, text, "must be a JSON object"
    return rel, doc, text, ""


def proposed_entry(entry: dict, submission: dict) -> dict:
    proposed = json.loads(json.dumps(entry))
    proposed["repository"] = fork_repository(submission["repository"])
    return proposed


def read_version(tree: Path, spec: dict) -> tuple[str | None, str]:
    rel = str(spec.get("file") or "")
    pattern = str(spec.get("pattern") or "")
    path = (tree / rel).resolve()
    if not rel or not path.is_relative_to(tree.resolve()) or not path.is_file():
        return None, f"the version file {rel or '(none)'} is not in the repository: name a file of the repository by its path from the root, src-tauri/tauri.conf.json for a Form app"
    text = path.read_text(encoding="utf-8", errors="replace")
    found: str | None = None
    if pattern:
        try:
            m = re.search(pattern, text, flags=re.M)
        except re.error as e:
            return None, f"the version pattern does not compile: {e}"
        found = m.group(1) if m and m.groups() else None
    elif path.suffix == ".json":
        try:
            doc = json.loads(text)
        except ValueError as e:
            return None, f"{rel} is not JSON: {e}"
        found = doc.get("version") if isinstance(doc, dict) and isinstance(doc.get("version"), str) else None
    elif path.suffix == ".toml":
        section = re.search(r"^\[(?:workspace\.)?package\]\s*$(.*?)(?=^\[|\Z)", text, flags=re.M | re.S)
        m = re.search(r'^version\s*=\s*"([^"]+)"', section.group(1), flags=re.M) if section else None
        found = m.group(1) if m else None
    if not found:
        return None, f"no version was found in {rel}"
    return found[1:] if found.startswith("v") else found, ""


def display(path: Path) -> str:
    path = path.resolve()
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


def self_check() -> int:
    import jsonschema

    problems: list[str] = []
    try:
        jsonschema.Draft202012Validator.check_schema(load_schema())
    except (OSError, ValueError) as e:
        problems.append(f"kit/schema/submission.schema.json: {e}")
    except jsonschema.SchemaError as e:
        problems.append(f"kit/schema/submission.schema.json: not a valid schema: {e.message}")
    for loader in (load_licences, load_blocklist, load_approved):
        problems.extend(loader()[1])
    licences, _ = load_licences()
    try:
        licence_schema = jsonschema.Draft202012Validator(load_schema()["properties"]["licence"])
    except (OSError, ValueError, KeyError, TypeError):
        licence_schema = None
        problems.append("kit/schema/submission.schema.json: properties.licence is missing, so the licence list cannot be held to it")
    for row in licences if licence_schema else []:
        if not licence_schema.is_valid(row.get("id")):
            problems.append(f"registry/licences.json: {row.get('id')!r} is not a licence id submission.json can declare under the kit's schema")
    for row in load_approved()[0]:
        path = SUBMISSIONS.joinpath(str(row.get("id")), "submission.json")
        if path.is_symlink() or not path.is_file():
            problems.append(f"registry/approved.json: {row.get('id')} has no submissions/{row.get('id')}/submission.json; an approved row goes in the pull request that adds its submission, so add the folder in this one or remove the row")
            continue
        try:
            sub = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            sub = {}
        sub = sub if isinstance(sub, dict) else {}
        if (sub.get("commit"), sub.get("version")) != (row.get("commit"), row.get("version")):
            problems.append(f"registry/approved.json approves {row.get('id')} {row.get('version')} at {str(row.get('commit'))[:12]}, but submissions/{row.get('id')}/submission.json is {sub.get('version')} at {str(sub.get('commit'))[:12]}: the approved row and the submission change together in one pull request, so run the hand-off on that branch and paste the row it writes")
        elif (row.get("repository"), row.get("forked")) != (fork_repository(str(sub.get("repository"))), not in_organisation(str(sub.get("repository")))):
            problems.append(f"registry/approved.json gives {row.get('id')} the repository {row.get('repository')} with forked {json.dumps(row.get('forked'))}, but submissions/{row.get('id')}/submission.json submits {sub.get('repository')}: run the hand-off on that branch and paste the row it writes")
    for folder in submission_dirs():
        if not ID_RE.match(folder.name):
            problems.append(f"submissions/{folder.name}: a folder name must be a catalogue id, {ID_RE.pattern}")
    for p in sorted(SUBMISSIONS.iterdir()) if SUBMISSIONS.is_dir() else []:
        if p.name != "README.md" and (p.is_symlink() or not p.is_dir()):
            problems.append(f"submissions/{p.name}: only submission folders and README.md belong in submissions/")
    for p in problems:
        print(p)
    print(f"registry: schema, {len(licences)} licences, block list and approved list checked; {len(problems)} problem{'s' if len(problems) != 1 else ''}")
    return 1 if problems else 0


CANDIDATE_SAFE = {
    "cli": re.compile(r"^[A-Za-z0-9._-]+$"),
    "node": re.compile(r"^[0-9.x]*$"),
    "python": re.compile(r"^[0-9.]*$"),
    "go": re.compile(r"^(go\.mod|[0-9.]*)$"),
    "rust": re.compile(r"^(true|false)$"),
    "linux_packages": re.compile(r"^[a-z0-9.+: -]*$"),
    "windows_shell": re.compile(r"^(cmd|bash)$"),
}

DEFAULT_LINUX_PACKAGES = "libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev libxdo-dev patchelf"


def linux_packages(own: str) -> str:
    extra = own.split()
    if any("webkit2gtk" in name for name in extra):
        return own
    return " ".join(dict.fromkeys(DEFAULT_LINUX_PACKAGES.split() + extra))


def candidate(app_id: str, app_folder: str | None) -> int:
    import os

    if not ID_RE.match(app_id):
        print(f"::error::{app_id!r} is not a submission id")
        return 1
    path = SUBMISSIONS / app_id / "submission.json"
    try:
        sub = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"::error::submissions/{app_id}/submission.json: {e}")
        return 1
    errors = list(validator().iter_errors(sub))
    if errors or sub.get("id") != app_id or repository_problems(sub):
        print(f"::error::submissions/{app_id}/submission.json does not pass Shape; run tools/check.py on it")
        return 1
    owner, repo = parse_repository(sub["repository"]) or ("", "")
    values = {"repository": f"{owner}/{repo}", "commit": sub["commit"], "version": sub["version"], "id": app_id}
    if app_folder:
        rel, entry, _, problem = find_entry(Path(app_folder), app_id)
        if problem or entry is None:
            print(f"::error::{rel}: {problem}")
            return 1
        build = entry.get("build") if isinstance(entry.get("build"), dict) else {}
        toolchain = entry.get("toolchain") if isinstance(entry.get("toolchain"), dict) else {}
        if build.get("mode") != "contract":
            print(f"::error::{rel}: a candidate is built with the app's own launcher, so build.mode must be contract")
            return 1
        values.update({
            "cli": str(build.get("cli") or ""),
            "node": str(toolchain.get("node") or ""),
            "python": str(toolchain.get("python") or ""),
            "go": str(toolchain.get("go") or ""),
            "rust": "true" if toolchain.get("rust") else "false",
            "linux_packages": linux_packages(str(toolchain.get("linux_packages") or "")),
            "windows_shell": str(build.get("windows_shell") or "bash"),
        })
        for key, pattern in CANDIDATE_SAFE.items():
            if not pattern.match(values[key]) or (key == "cli" and not values[key]):
                print(f"::error::{rel}: {key} {values[key]!r} is not allowed in a candidate build")
                return 1
    lines = "".join(f"{k}={v}\n" for k, v in values.items())
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(lines)
    print(lines, end="")
    return 0


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="registry", description="The registry's shared helpers and its own consistency check.")
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="the schema loads and the registry files are well formed")
    cand = sub.add_parser("candidate", help="the values the candidate workflow needs, written to GITHUB_OUTPUT")
    cand.add_argument("id")
    cand.add_argument("--app", help="the app's checkout at the commit, to read its formcompiler entry")
    args = ap.parse_args()
    if args.command == "check":
        return self_check()
    if args.command == "candidate":
        return candidate(args.id, args.app)
    return 2


if __name__ == "__main__":
    sys.exit(main())
