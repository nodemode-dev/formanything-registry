from __future__ import annotations

import json
import os
import secrets
import subprocess
import threading
import time
from pathlib import Path

from app.core import config, guard
from app.services import agent_lookup, terminal

CONTRACT = "2.3.1"
KINDS = ("claude", "codex", "cursor", "antigravity", "grok")
OVERRIDES = {"claude": ("FORMSTARTER_CLAUDE_BIN",), "codex": ("FORMSTARTER_CODEX_BIN",), "cursor": ("FORMSTARTER_CURSOR_BIN",), "antigravity": ("FORMSTARTER_ANTIGRAVITY_BIN",), "grok": ("FORMSTARTER_GROK_BIN",)}
SHELL_WAIT = 10.0
CHECK_WAIT = 15.0
CACHE_SECONDS = 60.0
SERVER = "formstarter_tab"
TOKEN_VAR = "FORMSTARTER_TAB_TOKEN"
MCP_URL_VAR = "FORMSTARTER_MCP_URL"
HEADER = "X-FormStarter-Token"
SCOPE = ("/mcp",)
OWN_FOLDER = ("cursor", "antigravity", "grok")
TAB_FILES = {"antigravity": (".agents", "mcp_config.json"), "grok": (".mcp.json",)}
SKILL = "formstarter-driving"
SKIP_FILES = {".DS_Store"}
TITLES = {"claude": "Claude Code", "codex": "Codex", "cursor": "Cursor", "antigravity": "Antigravity", "grok": "Grok"}
NOTE = ("You are running in a tab of the agent dock inside FormStarter, the app open on this computer. "
        "The formstarter_tab MCP server is the engine of that window: its formstarter_* tools act on the notes shown there, and the person sees every change. "
        "Use the formstarter-driving skill when it is available.")
BESIDE = ".formstarter-tab"
_cache: dict = {"at": 0.0, "value": None}
_open_lock = threading.Lock()
_files: dict[str, list[Path]] = {}


def mcp_url(port: int) -> str:
    return f"http://127.0.0.1:{port}/mcp"


def child_env(path: str | None = None) -> dict:
    return agent_lookup.child_env(path, shell_timeout=SHELL_WAIT)


def located(kind: str, fresh: bool = False) -> agent_lookup.Found:
    found = agent_lookup.find(kind, setting=None, override_vars=OVERRIDES.get(kind, ()), shell_timeout=SHELL_WAIT, fresh=fresh)
    return agent_lookup.check(found, child_env(found.path), CHECK_WAIT, fresh)


def usable(kind: str) -> agent_lookup.Found:
    found = located(kind)
    return found if found.state == "runs" else located(kind, fresh=True)


def said(found: agent_lookup.Found) -> str:
    return agent_lookup.sentence(found, agent_lookup.install(found.program), "")


def signed_in(path: str) -> bool | None:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return True
    try:
        out = agent_lookup.run([path, "auth", "status"], child_env(path), CHECK_WAIT)
        data = json.loads(out.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return bool(data.get("loggedIn")) if isinstance(data, dict) and "loggedIn" in data else None


def brief(found: agent_lookup.Found) -> str:
    if found.state == "broken":
        return f"{found.title} is at {agent_lookup.short(found.path or '')} but does not start: {found.error}."
    var = OVERRIDES.get(found.program, ("",))[0]
    return (f"{found.title} was not found on this computer. FormStarter looked on its own PATH, in the usual install folders and on your shell's PATH; "
            f"for a copy kept elsewhere, start FormStarter with {var} set to its path.")


def codex_signed_in(path: str) -> bool | None:
    try:
        out = agent_lookup.run([path, "login", "status"], child_env(path), CHECK_WAIT)
    except (OSError, subprocess.SubprocessError):
        return None
    text = (out.stdout + "\n" + out.stderr).lower()
    if out.returncode == 0 and "logged in" in text and "not logged in" not in text:
        return True
    return False if "not logged in" in text else None


def report(fresh: bool = False) -> dict:
    if not fresh and _cache["value"] is not None and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["value"]
    out = {}
    for kind in KINDS:
        found = located(kind, fresh)
        install = agent_lookup.install(kind)
        ask = {"claude": signed_in, "codex": codex_signed_in}.get(kind)
        signed = ask(found.path) if ask and found.state == "runs" and found.path else None
        out[kind] = agent_lookup.answer(found, install, "") | {"signedIn": signed, "install": install, "title": found.title}
        if found.state != "runs":
            out[kind]["note"] = brief(found)
    _cache.update(at=time.time(), value=out)
    return out


def tab_folder(kind: str) -> Path:
    folder = config.data_dir() / "agent-tabs" / kind
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(folder, 0o700)
    return folder


def _write_private(path: Path, data: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    part = path.with_name(path.name + f".part-{os.getpid()}")
    with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, indent=2) + "\n")
    os.replace(part, path)


def _servers(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8") or "{}") if path.exists() else {}
    if not isinstance(data, dict) or not isinstance(data.get("mcpServers", {}), dict):
        raise OSError(f"{path} is not an MCP servers file FormStarter can read, so it was left alone")
    return data


def tab_file(kind: str, folder: Path) -> Path:
    return folder.joinpath(*TAB_FILES[kind])


def tab_entry(kind: str, port: int, token: str) -> dict:
    if kind == "grok":
        return {"type": "http", "url": mcp_url(port), "headers": {HEADER: token}}
    return {"serverUrl": mcp_url(port), "headers": {HEADER: token}}


def write_tab_file(kind: str, folder: Path, port: int, token: str) -> None:
    path = tab_file(kind, folder)
    data = _servers(path)
    data.setdefault("mcpServers", {})[SERVER] = tab_entry(kind, port, token)
    _write_private(path, data)


def remove_tab_file(kind: str, folder: Path, token: str) -> None:
    path = tab_file(kind, folder)
    try:
        data = _servers(path)
        entry = data.get("mcpServers", {}).get(SERVER)
        if not isinstance(entry, dict) or (entry.get("headers") or {}).get(HEADER) != token:
            return
        del data["mcpServers"][SERVER]
        _write_private(path, data)
    except (OSError, ValueError):
        return


def write_cursor(folder: Path) -> None:
    path = folder / ".cursor" / "mcp.json"
    entry = {"url": "${env:" + MCP_URL_VAR + "}", "headers": {HEADER: "${env:" + TOKEN_VAR + "}"}}
    data = _servers(path)
    if data.get("mcpServers", {}).get(SERVER) == entry and (path.stat().st_mode & 0o077) == 0:
        return
    data.setdefault("mcpServers", {})[SERVER] = entry
    _write_private(path, data)


def _write_text(path: Path, text: str) -> None:
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + f".part-{os.getpid()}")
    part.write_text(text, encoding="utf-8")
    os.replace(part, path)


def _copy_tree(source: Path, target: Path) -> None:
    wanted = {p.relative_to(source): p for p in source.rglob("*") if p.is_file() and p.name not in SKIP_FILES}
    if target.is_dir():
        for p in sorted(target.rglob("*"), reverse=True):
            if p.is_file() and p.relative_to(target) not in wanted:
                p.unlink()
    for rel, p in wanted.items():
        _write_text(target / rel, p.read_text(encoding="utf-8"))


def guide_text(kind: str) -> str:
    skill = ".agents/skills/" + SKILL + "/SKILL.md"
    lines = [f"# {TITLES.get(kind, kind)} in FormStarter's agent dock", "", NOTE, "",
             f"Read `{skill}` before the first change when it is here; it routes to the right sub-skill for each task."]
    return "\n".join(lines) + "\n"


def write_guide(kind: str, folder: Path) -> None:
    source = config.PACKS_DIR / SKILL
    if source.is_dir():
        _copy_tree(source, folder / ".agents" / "skills" / SKILL)
    _write_text(folder / "AGENTS.md", guide_text(kind))
    if kind == "cursor":
        _write_text(folder / ".cursor" / "rules" / "formstarter.mdc", "---\ndescription: FormStarter's agent dock tab\nalwaysApply: true\n---\n\n" + guide_text(kind))


def toml_text(value: str) -> str:
    return f"'{value}'" if "'" not in value and "\n" not in value else json.dumps(value)


def codex_args(port: int, note: bool = True) -> list[str]:
    args = ["-c", f"mcp_servers.{SERVER}.url={toml_text(mcp_url(port))}",
            "-c", f"mcp_servers.{SERVER}.env_http_headers={{{toml_text(HEADER)}={toml_text(TOKEN_VAR)}}}"]
    return [*args, "-c", f"developer_instructions={toml_text(NOTE)}"] if note else args


def _new_private(path: Path, text: str) -> Path:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def private_file(token: str, suffix: str, text: str) -> str:
    path = _new_private(config.data_dir() / "agent-tabs" / "files" / f"{secrets.token_hex(8)}{suffix}", text)
    _files.setdefault(token, []).append(path)
    return str(path)


def mcp_file(token: str, port: int) -> str:
    entry = {"type": "http", "url": mcp_url(port), "headers": {HEADER: "${" + TOKEN_VAR + "}"}}
    return private_file(token, ".json", json.dumps({"mcpServers": {SERVER: entry}}, indent=2) + "\n")


def beside(folder: Path, token: str, *paths: str) -> list[str]:
    out = []
    for path in paths:
        copy = _new_private(folder / BESIDE / f"{secrets.token_hex(8)}{Path(path).suffix}", Path(path).read_text(encoding="utf-8"))
        _files.setdefault(token, []).append(copy)
        out.append(os.path.join(BESIDE, copy.name))
    return out


def drop_files(token: str) -> None:
    for path in _files.pop(token, []):
        try:
            path.unlink()
            if path.parent.name == BESIDE:
                path.parent.rmdir()
        except OSError:
            continue


def claude_argv(path: str, before: list[str], after: list[str], port: int, token: str, note: str, folder: Path, env: dict | None) -> list[str]:
    def words(mcp: str, how: list[str]) -> list[str]:
        return [path, *before, "--mcp-config", mcp, "--allowedTools", f"mcp__{SERVER}", *how, *after]

    mcp = mcp_file(token, port)
    try:
        return agent_lookup.start_argv(words(mcp, ["--append-system-prompt", note]), env)
    except agent_lookup.CommandLineRefused:
        pass
    filed = private_file(token, ".txt", note)
    try:
        return agent_lookup.start_argv(words(mcp, ["--append-system-prompt-file", filed]), env)
    except agent_lookup.CommandLineRefused:
        mcp, filed = beside(folder, token, mcp, filed)
    return agent_lookup.start_argv(words(mcp, ["--append-system-prompt-file", filed]), env)


def claude_tab(path: str, port: int, token: str, prompt: str | None, resume: str | None, folder: Path, env: dict) -> tuple[list[str], list[str], str | None]:
    tail = ["--resume", resume] if resume else []
    again = claude_argv(path, [], tail, port, token, NOTE, folder, env)
    if not prompt:
        return again, again, None
    try:
        return claude_argv(path, [], [*tail, "--", prompt], port, token, NOTE, folder, env), again, None
    except agent_lookup.CommandLineRefused:
        return again, again, prompt


def codex_tab(path: str, port: int, env: dict) -> list[str]:
    try:
        return start_words(path, codex_args(port), env)
    except agent_lookup.CommandLineRefused:
        return start_words(path, codex_args(port, note=False), env)


TYPE_QUIET, TYPE_LIMIT = 0.8, 30.0
PASTE = ("\x1b[200~", "\x1b[201~")


def start_words(path: str, extra: list[str], env: dict | None = None) -> list[str]:
    return agent_lookup.start_argv([path, *extra], env)


def as_typed(prompt: str) -> str:
    return PASTE[0] + prompt.replace("\r\n", "\n").replace("\r", "\n") + PASTE[1] + "\r"


def type_when_ready(session, prompt: str) -> None:
    def wait() -> None:
        start = time.monotonic()
        seen, still = -1, start
        while time.monotonic() - start < TYPE_LIMIT and session.alive and terminal.SESSIONS.get(session.id) is session:
            if session.size != seen:
                seen, still = session.size, time.monotonic()
            elif seen > 0 and time.monotonic() - still >= TYPE_QUIET:
                terminal.write(session.id, as_typed(prompt))
                return
            time.sleep(0.1)

    threading.Thread(target=wait, name=f"first-message-{session.id}", daemon=True).start()


def open_terminal(kind: str, port: int, cols: int, rows: int, prompt: str | None = None, resume: str | None = None) -> dict:
    if kind not in KINDS:
        raise ValueError(f"No agent program called {kind}")
    with _open_lock:
        if kind == "claude" and prompt and not resume:
            running = terminal.live("claude")
            if running is not None:
                terminal.write(running.id, as_typed(prompt))
                return running.describe()
        found = usable(kind)
        if found.state != "runs" or not found.path:
            raise LookupError(said(found))
        own = tab_folder(kind) if kind in OWN_FOLDER else None
        folder = own or Path(terminal.workdir())
        token = guard.issue_run_token(SCOPE, kind)
        env = agent_lookup.child_env(found.path, base=terminal.base_env(), extra={TOKEN_VAR: token, MCP_URL_VAR: mcp_url(port)}, shell_timeout=SHELL_WAIT)
        filed = kind in TAB_FILES
        typed = None
        try:
            try:
                if kind == "claude":
                    argv, again, typed = claude_tab(found.path, port, token, prompt, resume, folder, env)
                else:
                    argv = again = codex_tab(found.path, port, env) if kind == "codex" else start_words(found.path, [], env)
            except agent_lookup.CommandLineRefused as exc:
                raise ValueError(str(exc)) from None
            if own:
                write_guide(kind, own)
            if kind == "cursor":
                write_cursor(own)
            if filed:
                write_tab_file(kind, own, port, token)
            session = terminal.open_session(str(folder), cols, rows, found.title, argv, env, kind)
        except BaseException:
            guard.revoke_run_token(token)
            drop_files(token)
            if filed:
                remove_tab_file(kind, own, token)
            raise
        session.argv = again
        if typed:
            type_when_ready(session, typed)
        session.on_close.append(lambda: guard.revoke_run_token(token))
        session.on_close.append(lambda: drop_files(token))
        if filed:
            session.on_close.append(lambda: remove_tab_file(kind, own, token))
        return session.describe()


def _forget_when_done(session) -> None:
    def wait() -> None:
        while session.alive:
            time.sleep(1.0)
        agent_lookup.forget()
        _cache["value"] = None

    threading.Thread(target=wait, name=f"install-{session.id}", daemon=True).start()


def install_tab(kind: str, cols: int, rows: int) -> dict:
    if kind not in KINDS:
        raise ValueError(f"No agent program called {kind}")
    argv = agent_lookup.install_argv(kind, terminal.base_env())
    if not argv:
        raise LookupError(f"FormStarter has no install command for {TITLES[kind]} on this computer.")
    title = f"Install {TITLES[kind]}"
    with _open_lock:
        running = next((s for s in terminal.SESSIONS.values() if s.kind == "shell" and s.alive and s.title == title), None)
        if running is not None:
            return running.describe()
        session = terminal.open_session(str(Path.home()), cols, rows, title, argv, terminal.base_env(), "shell")
    _forget_when_done(session)
    return session.describe() | {"install": agent_lookup.install(kind)}
