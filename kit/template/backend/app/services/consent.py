import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import uuid
from pathlib import Path

from app.core import config
from app.doc import events

WAIT = 120.0
STATE_FILE = "agents.json"
KEY_FILE = "agents.key"
CHOICES = ("ask", "allowed", "blocked")
NAME_MAX = 80


class Refused(PermissionError):
    pass


LINE_MAX = 200
LINES_MAX = 8


def plain_command(title: str, name: str) -> str:
    return "run %s (%s)" % (title, name)


def plain_arguments(params: dict) -> tuple:
    lines = []
    for key, value in list(params.items())[:LINES_MAX]:
        shown = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        line = "%s: %s" % (key, " ".join(str(shown).split()))
        lines.append(line if len(line) <= LINE_MAX else line[: LINE_MAX - 3] + "...")
    if len(params) > LINES_MAX:
        lines.append("and %d more" % (len(params) - LINES_MAX))
    return tuple(lines)


class Question:
    def __init__(self, client: str, tool: str, what: str = "", lines: tuple = ()) -> None:
        self.id = uuid.uuid4().hex[:16]
        self.client = client
        self.tool = tool
        self.what = what
        self.lines = list(lines)
        self.asked = time.time()
        self.event = threading.Event()
        self.allowed = False

    def view(self) -> dict:
        left = max(0, int(self.asked + WAIT - time.time()))
        return {"id": self.id, "tool": self.tool, "what": self.what, "lines": self.lines, "client": self.client, "wait": left}


_lock = threading.Lock()
_waiting: dict[str, Question] = {}
_state: dict = {"loaded": False, "choice": "ask", "clients": [], "broken": False}


def _private(path: Path, text: str) -> None:
    part = path.with_name(path.name + f".part-{os.getpid()}")
    with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(part, path)


def _key() -> bytes:
    path = config.data_dir() / KEY_FILE
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        value = ""
    if len(value) < 32:
        value = secrets.token_urlsafe(32)
        _private(path, value)
    return value.encode("utf-8")


def _seal(body: dict) -> str:
    text = json.dumps({"choice": body["choice"], "clients": body["clients"]}, sort_keys=True, separators=(",", ":"))
    return hmac.new(_key(), text.encode("utf-8"), hashlib.sha256).hexdigest()


def _load() -> None:
    if _state["loaded"]:
        return
    _state["loaded"] = True
    path = config.data_dir() / STATE_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return
    except (OSError, ValueError):
        _state["broken"] = True
        return
    choice = data.get("choice") if isinstance(data, dict) else None
    clients = data.get("clients") if isinstance(data, dict) else None
    if choice not in CHOICES or not isinstance(clients, list) or not all(isinstance(c, str) for c in clients):
        _state["broken"] = True
        return
    body = {"choice": choice, "clients": sorted(set(clients))}
    if not hmac.compare_digest(str(data.get("seal", "")), _seal(body)):
        _state["broken"] = True
        _state["choice"] = "blocked" if choice == "blocked" else "ask"
        _state["clients"] = []
        return
    _state.update(choice=choice, clients=body["clients"])


def _save() -> None:
    body = {"choice": _state["choice"], "clients": sorted(set(_state["clients"]))}
    body["seal"] = _seal(body)
    _private(config.data_dir() / STATE_FILE, json.dumps(body, indent=2) + "\n")
    _state["broken"] = False


def state() -> dict:
    with _lock:
        _load()
        return {"choice": _state["choice"], "blocked": _state["choice"] == "blocked", "allowedAgents": list(_state["clients"]),
                "sealBroken": _state["broken"], "waiting": len(_waiting)}


def allowed_without_asking(client: str) -> bool | None:
    with _lock:
        _load()
        if _state["choice"] == "blocked":
            return False
        if _state["choice"] == "allowed" or (client and client in _state["clients"]):
            return True
        return None


def _finish(question: Question, allowed: bool, reason: str) -> None:
    question.allowed = allowed
    question.event.set()
    events.publish({"type": "consent_done", "id": question.id, "allowed": allowed, "reason": reason})


def ask(client: str, tool: str, what: str = "", lines: tuple = ()) -> None:
    standing = allowed_without_asking(client)
    if standing is True:
        return
    if standing is False:
        raise Refused("The person has blocked outside agents in FormStarter. Nothing was changed.")
    question = Question(client[:NAME_MAX], tool, what, lines)
    with _lock:
        _waiting[question.id] = question
    events.publish({"type": "consent", **question.view()})
    answered = question.event.wait(WAIT)
    with _lock:
        _waiting.pop(question.id, None)
    if not answered:
        _finish(question, False, "timeout")
        raise Refused("Nobody answered in the FormStarter window within %d seconds, so nothing was changed. Ask the person to look at the window, then try again." % int(WAIT))
    if not question.allowed:
        raise Refused("The person declined this change in the FormStarter window. Do not retry it the same way; say what you wanted to do instead.")


def answer(qid: str, allowed: bool, always: bool = False) -> bool:
    with _lock:
        question = _waiting.pop(qid, None)
        if question is None:
            return False
        if allowed and always:
            _load()
            if question.client:
                _state["clients"] = sorted(set(_state["clients"]) | {question.client})
            else:
                _state["choice"] = "allowed"
            _save()
    _finish(question, allowed, "answered")
    return True


def questions() -> list[dict]:
    with _lock:
        return [q.view() for q in _waiting.values()]


def set_choice(value: str) -> dict:
    if value not in CHOICES:
        raise ValueError("The choice is ask, allowed or blocked.")
    with _lock:
        _load()
        _state["choice"] = value
        if value == "ask":
            _state["clients"] = []
        _save()
        held = list(_waiting.values()) if value != "ask" else []
        for question in held:
            _waiting.pop(question.id, None)
    for question in held:
        _finish(question, value == "allowed", "choice")
    return state()


def set_policy(client: str, policy: str) -> dict:
    if policy not in ("allow", "ask"):
        raise ValueError("The policy is allow or ask.")
    name = client.strip()[:NAME_MAX]
    if not name:
        raise ValueError("Name the agent.")
    with _lock:
        _load()
        clients = set(_state["clients"])
        if policy == "allow":
            clients.add(name)
        else:
            clients.discard(name)
        _state["clients"] = sorted(clients)
        _save()
    return state()


def withdraw_all() -> None:
    with _lock:
        held = list(_waiting.values())
        _waiting.clear()
    for question in held:
        _finish(question, False, "engine")
