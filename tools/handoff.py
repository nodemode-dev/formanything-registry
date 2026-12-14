from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import registry  # noqa: E402

HUE_RE = re.compile(r"^#[0-9a-f]{6}\Z")
ROW_ORDER = ("id", "name", "alt_of", "note", "group", "status", "kind", "summary", "identifier", "repository", "licence", "project_extensions", "minimum_os")
NOTE_MAX = 80


def load_submission(folder: Path) -> dict:
    path = folder / "submission.json"
    if path.is_symlink() or not path.is_file():
        raise SystemExit(f"{path} is not there: the hand-off runs on the branch of the pull request that adds {registry.display(folder)}/, so check that branch out first, or name the folder with --folder")
    try:
        sub = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SystemExit(f"{path} could not be read as JSON ({e}); run tools/check.py on the folder first")
    errors = list(registry.validator().iter_errors(sub))
    if errors:
        raise SystemExit(f"{path} does not follow the schema: {errors[0].message}; run tools/check.py first")
    if sub["id"] != folder.name:
        raise SystemExit(f"{path}: the id {sub['id']} is not the folder name {folder.name}")
    for _, message in registry.repository_problems(sub) + registry.origin_problems(sub):
        raise SystemExit(f"{path}: {message}; run tools/check.py first")
    return sub


def read_tree(sub: dict, source: Path | None, work: Path) -> Path:
    tree = work / "tree"
    tree.mkdir()
    commit = sub["commit"]
    if source:
        gitdir = source.resolve()
        if check.git_at(gitdir, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
            raise SystemExit(f"commit {commit} is not in {gitdir}")
        problem, _ = check.local_checkout_state(gitdir, commit)
        if problem:
            raise SystemExit(problem)
        print(f"reading {sub['id']} from a local checkout, {gitdir}, at commit {commit}: its HEAD is the submitted commit and none of its files differs from it")
    else:
        owner, repo = registry.parse_repository(sub["repository"]) or ("", "")
        gitdir = work / "git"
        check.git_at(work, "init", "-q", "--bare", str(gitdir))
        fetched = check.git_at(gitdir, "fetch", "-q", "--depth", "1", "--no-tags", "--no-recurse-submodules", f"https://github.com/{owner}/{repo}.git", commit)
        if fetched.returncode != 0:
            raise SystemExit(check.fetch_failure(owner, repo, commit, fetched.stderr.decode("utf-8", "replace"))[1] + "; the hand-off reads the same commit from a clean local checkout with --source <checkout>")
    _, _, problem = check.export_commit(gitdir, commit, tree)
    if problem:
        raise SystemExit(f"the tree at {commit} could not be read: {problem}")
    return tree


def credit(sub: dict) -> dict:
    origin = sub["origin"]
    owner, repo = registry.parse_repository(origin["repository"]) or ("", "")
    return {
        "forked": not registry.in_organisation(sub["repository"]),
        "credited": f"{owner}/{repo}".lower() != origin["fork"].lower(),
        "origin": f"{owner}/{repo}",
        "origin_url": origin["repository"],
        "author": origin["author"],
        "login": origin["login"],
        "author_url": f"https://github.com/{origin['login']}",
        "fork": origin["fork"],
    }


def products_row(sub: dict, tree: Path, who: dict) -> dict:
    path = tree / "apps" / "products-row.json"
    row = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(row, dict):
        row = {}
    row.update({k: sub[k] for k in ("id", "kind", "identifier", "licence")})
    row.setdefault("name", sub["name"])
    row.setdefault("summary", sub["summary"])
    row.setdefault("alt_of", sub["alt_of"])
    row.setdefault("group", "other")
    row.setdefault("status", "in-development")
    if sub["project_extensions"]:
        row.setdefault("project_extensions", sub["project_extensions"])
    given = row.get("minimum_os") if isinstance(row.get("minimum_os"), dict) else {}
    systems = {k: given.get(k) or v for k, v in sub["minimum_os"].items() if given.get(k) or v}
    systems |= {k: v for k, v in given.items() if k not in systems and v}
    if systems:
        row["minimum_os"] = systems
    row["repository"] = f"https://github.com/{who['fork']}"
    if who["credited"]:
        note = f"Forked build of {who['origin']} by {who['author']}"
        row["note"] = note if len(note) <= NOTE_MAX else f"Forked build of {who['origin']}"[:NOTE_MAX]
    if not row.get("alt_of"):
        row.pop("alt_of", None)
    row.pop("hue", None)
    return {k: row[k] for k in ROW_ORDER if k in row} | {k: v for k, v in row.items() if k not in ROW_ORDER}


def app_hue(tree: Path) -> str | None:
    path = tree / "apps" / "products-row.json"
    try:
        row = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        return None
    hue = row.get("hue") if isinstance(row, dict) else None
    return hue if isinstance(hue, str) and HUE_RE.match(hue) else None


def ids_row(sub: dict, app: str, who: dict) -> dict:
    return {"app": app, "repo": who["fork"].partition("/")[2], "catalog": sub["id"], "site": sub["id"]}


def handoff_record(sub: dict, files: dict[str, str]) -> str:
    digest = hashlib.sha256(f"{sub['id']}\n{sub['commit']}\n{sub['version']}\n".encode())
    for rel in sorted(files):
        data = files[rel].encode("utf-8")
        digest.update(f"{rel}\n{len(data)}\n".encode())
        digest.update(data)
    return digest.hexdigest()


def approved_row(sub: dict, who: dict, record: str) -> dict:
    origin = {"repository": who["origin_url"], "author": who["author"], "login": who["login"]}
    return {
        "id": sub["id"],
        "repository": who["fork"],
        "forked": who["forked"],
        "origin": origin,
        "commit": sub["commit"],
        "version": sub["version"],
        "approved_by": "",
        "date": datetime.date.today().isoformat(),
        "handoff": record,
    }


def row_in_tree(sub: dict, folder: Path, record: str, expected: dict) -> tuple[bool, str]:
    rows, errs = registry.load_approved()
    row = registry.approved_row(rows, sub["id"])
    here = folder.resolve() == (registry.SUBMISSIONS / sub["id"]).resolve()
    paste = f"paste dist/handoff/{sub['id']}/registry/approved-row.json into registry/approved.json, with approved_by set to your login, in the same pull request as submissions/{sub['id']}/, before it is merged"
    if not here:
        return True, f"the submission folder is not this registry's submissions/{sub['id']}/; its approved row goes into the pull request that adds that folder"
    if row is None:
        return True, f"next: {paste}"
    if (row.get("commit"), row.get("version")) != (sub["commit"], sub["version"]):
        return False, f"registry/approved.json approves {sub['id']} {row.get('version')} at {str(row.get('commit'))[:12]}, but submissions/{sub['id']}/submission.json is {sub['version']} at {sub['commit'][:12]}; the row and the submission change together, so {paste}, replacing the old row"
    if row.get("handoff") != record:
        return False, f"registry/approved.json's row for {sub['id']} carries the hand-off record {str(row.get('handoff') or 'none')[:12]}, not this run's {record[:12]}: the row was written by another run of the hand-off, so {paste}, replacing the old row"
    changed = [k for k, v in expected.items() if k not in ("approved_by", "date") and row.get(k) != v] + sorted(k for k in row if k not in expected)
    if changed:
        return False, f"registry/approved.json's row for {sub['id']} carries this run's record but differs from the row it writes in {', '.join(changed)}: {paste}, replacing the old row, and change only approved_by"
    if errs:
        return False, f"registry/approved.json holds this hand-off's row for {sub['id']}, but the file has problems: {'; '.join(errs)}; fix them and run the hand-off again"
    return True, f"registry/approved.json already holds this hand-off's row for {sub['id']}"


def credit_lines(sub: dict, who: dict) -> list[str]:
    author = f"{who['author']} ([{who['login']}]({who['author_url']}))"
    if not who["forked"]:
        return [
            f"{sub['name']} was written by {author} in [{who['origin']}]({who['origin_url']}). "
            f"`{who['fork']}` is already in the organisation, so no fork is made: formcompiler builds that repository, every later update is made there by pull request, "
            f"and `{who['login']}` is a maintainer of that one repository.",
        ]
    return [
        f"{sub['name']} was written by {author} in [{who['origin']}]({who['origin_url']}). "
        f"`{who['fork']}` is the forked build included with the Form family: formcompiler builds the fork, every later update is made on the fork by pull request, "
        f"and `{who['login']}` is a maintainer of that one repository.",
    ]


def pr_texts(sub: dict, app: str, entry_rel: str, who: dict, row: dict, hue: str | None = None) -> dict[str, str]:
    systems = row.get("minimum_os") or {}
    labels = {"macos": "macOS", "windows": "Windows", "linux": "Linux"}
    oldest = " and ".join(v if v.lower().startswith(k) else f"{labels.get(k, k)} {v}" for k, v in systems.items()) or "none given"
    short = sub["commit"][:12]
    source = f"submissions/{sub['id']}/ in nodemode-dev/formanything-registry, reviewed at {sub['repository']} commit `{sub['commit']}`"
    credit_text = "\n".join(credit_lines(sub, who))
    forked_word = "the forked build included with the Form family" if who["forked"] else "already in the organisation"
    if who["forked"]:
        exists = f", forked from `{who['origin']}`, with its README and `NOTICE.md` crediting {who['author']}."
    elif who["credited"]:
        exists = f" already, so no fork is made; its README and `NOTICE.md` credit `{who['origin']}` and {who['author']} by name."
    else:
        exists = f" already, so no fork is made; its README and `NOTICE.md` name {who['author']} as its author."
    texts = {
        "formcompiler": [
            f"# feat(apps): add {app} {sub['version']}, {forked_word}",
            "",
            f"Adds `apps/{app}.json` for {sub['name']} {sub['version']}, approved in {source}.",
            "",
            credit_text,
            "",
            "## What changes",
            "",
            f"- `apps/{app}.json`: the app's own `{entry_rel}` at `{short}` with `repository` set to `{who['fork']}`. Its release starts as `draft`.",
            "",
            "## Checks",
            "",
            "- `python3 scripts/registry.py check` passes with the file in place.",
            f"- The registry's eight checks passed on `{short}` before approval.",
            "",
            "## Before the first build",
            "",
            f"- `{who['fork']}` exists in nodemode-dev" + exists,
            f"- formcompiler's release credential reaches `{who['fork']}`.",
        ],
        "formportal": [
            f"# feat(catalog): list {sub['name']} in products.json",
            "",
            f"Adds the row for {sub['name']} to `catalog/products.json`, approved in {source}.",
            "",
            credit_text,
            "",
            "## What changes",
            "",
            f"- `catalog/products.json`: one row for `{sub['id']}`, with `repository` `https://github.com/{who['fork']}`" + (" and a `note` that credits the original repository and author." if who["credited"] else ", the repository itself: it is already in the organisation, so the row carries no forked build's `note`."),
            f"- The row's kind is `{row.get('kind')}`, its identifier `{row.get('identifier')}`, its oldest systems {oldest}, its group `{row.get('group')}` and its status `{row.get('status')}`, which the owners change at release.",
            (f"- `design/app-hues.json`: `\"{sub['id']}\": \"{hue}\"`, the app's own hue from its products row (the hand-off's `formportal/design/app-hue.json`)." if hue else "- `design/app-hues.json`: the app's products row names no hue; ask the author for one no family app has before the row is added."),
            "",
            "## Checks",
            "",
            "- `catalog/products.json` still validates against `catalog/schema/products.schema.json`.",
        ],
        "formadaptor": [
            f"# feat(spec): add {app} to ids.json",
            "",
            f"Adds {sub['name']} to `spec/ids.json`, approved in {source}.",
            "",
            credit_text,
            "",
            "## What changes",
            "",
            f"- `spec/ids.json`: `{{\"app\": \"{app}\", \"repo\": \"{who['fork'].partition('/')[2]}\", \"catalog\": \"{sub['id']}\", \"site\": \"{sub['id']}\"}}`, in its place by `app`.",
            "",
            "## Checks",
            "",
            f"- `python3 scripts/registry.py ids --compiler <formcompiler> --check` is in step once formcompiler's `apps/{app}.json` is merged; before that it names `{app}` as in `spec/ids.json` and not in the registry, so this pull request follows formcompiler's.",
        ],
    }
    return {k: "\n".join(v) + "\n" for k, v in texts.items()}


def formcompiler_accepts(fc: Path, app: str, entry: dict) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="formanything-handoff-fc-") as tmp:
        copy = Path(tmp)
        (copy / "scripts").mkdir()
        shutil.copytree(fc / "apps", copy / "apps")
        for p in sorted((fc / "scripts").glob("*.py")):
            shutil.copyfile(p, copy / "scripts" / p.name)
        (copy / "apps" / f"{app}.json").write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
        done = subprocess.run([sys.executable, "-I", str(copy / "scripts" / "registry.py"), "check"], capture_output=True, text=True, cwd=copy)
        ours = [line for line in done.stdout.splitlines() if line.startswith(f"apps/{app}.json:")]
        last = done.stdout.strip().splitlines()[-1] if done.stdout.strip() else done.stderr.strip()
        if "Traceback (most recent call last)" in done.stderr:
            return False, f"the check did not run: {done.stderr.strip().splitlines()[-1]}"
        return not ours, "; ".join(ours) or last


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(prog="handoff", description="Write the files and pull request texts the family needs for an approved submission.")
    ap.add_argument("id", help="the submission id")
    ap.add_argument("--folder", type=Path, help="the submission folder (default submissions/<id>)")
    ap.add_argument("--source", type=Path, help="read the app from this local checkout instead of fetching it")
    ap.add_argument("--out", type=Path, default=registry.ROOT / "dist" / "handoff", help="where to write (default dist/handoff)")
    ap.add_argument("--formcompiler", type=Path, help="a formcompiler checkout: its registry check is run on the written entry in a temporary copy")
    ap.add_argument("--preview", type=Path, metavar="DIR", help="write only the three family files into DIR (new or empty), and nothing else: no approved row, no record, no pull request text, nothing under dist/")
    args = ap.parse_args()
    if args.preview and args.out != ap.get_default("out"):
        ap.error("--preview writes into its own folder, so give it without --out")
    if args.preview and args.preview.exists() and (not args.preview.is_dir() or any(args.preview.iterdir())):
        raise SystemExit(f"{args.preview} is not an empty folder; --preview writes into a new or empty folder and never replaces anything")

    folder = (args.folder or registry.SUBMISSIONS / args.id).resolve()
    sub = load_submission(folder)
    if sub["id"] != args.id:
        raise SystemExit(f"{folder} holds {sub['id']}, not {args.id}")
    who = credit(sub)
    with tempfile.TemporaryDirectory(prefix="formanything-handoff-") as tmp:
        tree = read_tree(sub, args.source, Path(tmp))
        entry_rel, entry, _, problem = registry.find_entry(tree, sub["id"])
        if problem or entry is None:
            raise SystemExit(f"{entry_rel}: {problem}")
        row = products_row(sub, tree, who)
        hue = app_hue(tree)
    app = str(entry.get("app"))
    if not registry.APP_FILE_RE.match(app):
        raise SystemExit(f"{entry_rel}: app {app!r} is not a plain repository name")
    proposed = registry.proposed_entry(entry, sub)
    proposed["repository"] = who["fork"]
    proposed["release"] = "draft"

    family = {
        f"formcompiler/apps/{app}.json": json.dumps(proposed, indent=2, ensure_ascii=False) + "\n",
        "formportal/catalog/products-row.json": json.dumps(row, indent=2, ensure_ascii=False) + "\n",
        "formadaptor/spec/ids-row.json": json.dumps(ids_row(sub, app, who), ensure_ascii=False) + "\n",
    }
    if hue:
        family["formportal/design/app-hue.json"] = json.dumps({sub["id"]: hue}, ensure_ascii=False) + "\n"
    record = handoff_record(sub, family)
    if args.preview:
        dest = args.preview.resolve()
        for rel, text in family.items():
            write(dest / rel, text)
        print(f"preview of the hand-off for {sub['id']} {sub['version']} written to {dest}; nothing else was written or changed")
        for rel in family:
            print(f"  {rel}")
        if args.formcompiler:
            ok, said = formcompiler_accepts(args.formcompiler.resolve(), app, proposed)
            print(f"formcompiler's scripts/registry.py check: {'accepts' if ok else 'refuses'} apps/{app}.json ({said})")
            return 0 if ok else 1
        return 0
    out = args.out.resolve() / sub["id"]
    if out.exists():
        shutil.rmtree(out)
    for rel, text in family.items():
        write(out / rel, text)
    expected = approved_row(sub, who, record)
    write(out / "registry" / "approved-row.json", json.dumps(expected, indent=2, ensure_ascii=False) + "\n")
    for repo, text in pr_texts(sub, app, entry_rel, who, row, hue).items():
        write(out / f"PR_BODY_{repo}.md", text)

    print(f"hand-off for {sub['id']} {sub['version']} written to {registry.display(out)}, record {record[:12]}")
    for p in sorted(out.rglob("*")):
        if p.is_file():
            print(f"  {p.relative_to(out).as_posix()}")
    in_order, said = row_in_tree(sub, folder, record, expected)
    print(said if in_order else f"refused: {said}")
    status = 0 if in_order else 1
    if args.formcompiler:
        ok, said = formcompiler_accepts(args.formcompiler.resolve(), app, proposed)
        print(f"formcompiler's scripts/registry.py check: {'accepts' if ok else 'refuses'} apps/{app}.json ({said})")
        status = status or (0 if ok else 1)
    return status


if __name__ == "__main__":
    sys.exit(main())
