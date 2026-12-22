import json
import os
import re
import threading
from pathlib import Path

from app.core import config
from app.doc import events

FILE_NAME = "preferences.json"
NAME = re.compile(r"[a-z][A-Za-z0-9.]{0,63}")
VALUE_MAX = 2000
COUNT_MAX = 200
_lock = threading.Lock()


def _path() -> Path:
    return config.data_dir() / FILE_NAME


def _read() -> dict:
    try:
        found = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _fits(value) -> bool:
    return value is None or isinstance(value, (bool, int, float)) or isinstance(value, str) and len(value) <= VALUE_MAX


def read() -> dict:
    with _lock:
        return _read()


def change(values: dict) -> dict:
    for name, value in values.items():
        if not NAME.fullmatch(name):
            raise ValueError("A preference's name is a letter followed by letters, digits and dots, 64 at most.")
        if not _fits(value):
            raise ValueError("A preference is a yes or no, a number, or a text of at most %d characters." % VALUE_MAX)
    with _lock:
        before = _read()
        after = {name: value for name, value in {**before, **values}.items() if value is not None}
        if len(after) > COUNT_MAX:
            raise ValueError("There is room for %d preferences." % COUNT_MAX)
        if after != before:
            path = _path()
            part = path.with_name(path.name + f".part-{os.getpid()}")
            part.write_text(json.dumps(after, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
            os.replace(part, path)
    if after != before:
        events.publish({"type": "preferences", "values": values})
    return after
