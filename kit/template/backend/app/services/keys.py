import os
from dataclasses import dataclass

from app.core import config, form_secrets, key_index

VALUE_MAX = 8000


@dataclass(frozen=True)
class Key:
    id: str
    title: str
    note: str = ""
    url: str = ""
    env: tuple[str, ...] = ()


KEYS: tuple[Key, ...] = ()


class Unknown(LookupError):
    pass


def configure() -> None:
    form_secrets.configure(config.APP_ID, config.data_dir())


def _key(kid: str) -> Key:
    for key in KEYS:
        if key.id == kid:
            return key
    raise Unknown("FormStarter keeps no key called %s." % kid)


def _from_env(key: Key) -> str:
    return next((value for value in (os.environ.get(name, "").strip() for name in key.env) if value), "")


def get(kid: str) -> str | None:
    key = _key(kid)
    return _from_env(key) or key_index.get(key.id)


def _view(key: Key) -> dict:
    given = _from_env(key)
    kept, last4 = key_index.summary(key.id)
    if given:
        kept, last4 = True, given[-4:] if len(given) >= 8 else ""
    return {"id": key.id, "title": key.title, "note": key.note, "url": key.url, "set": kept, "last4": last4,
            "source": "environment" if given else "store" if kept else None}


def state() -> dict:
    return {"store": key_index.store(), "keys": [_view(key) for key in KEYS]}


def put(kid: str, value) -> dict:
    key = _key(kid)
    text = value.strip() if isinstance(value, str) else ""
    if not text or len(text) > VALUE_MAX or not text.isprintable():
        raise ValueError("A key is one line of text, %d characters at most." % VALUE_MAX)
    key_index.put(key.id, text)
    return state()


def delete(kid: str) -> dict:
    key_index.delete(_key(kid).id)
    return state()
