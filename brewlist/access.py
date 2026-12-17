"""Optional password for Brewlist, for when it is opened to other devices (HOST=0.0.0.0).

Set BREWLIST_PASSWORD and every page and request needs it; leave it unset and nothing changes. The browser is given a cookie that is only
worth something to someone who knew the password (an HMAC of it under a random per-install salt kept in the data folder), so changing the
password signs everyone out. A wrong guess is slowed down, and a run of them locks that address out for a minute.

Pure logic; app.py wires it into the request hook and the /login page.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time

COOKIE = "brewlist_auth"
COOKIE_DAYS = 30
MAX_FAILS = 5          # wrong guesses from one address ...
WINDOW = 60.0          # ... within this many seconds lock it out until they have aged out
LOOPBACK = ("127.0.0.1", "localhost", "::1")


def password() -> str:
    """The password asked for, read each time so it can be set or changed without touching the code ('' = none)."""
    return os.environ.get("BREWLIST_PASSWORD", "")


def is_loopback(host: str) -> bool:
    return host in LOOPBACK


def salt(path: str) -> str:
    """The install's random salt, made on first use and kept (readable by this user only)."""
    try:
        with open(path, encoding="utf-8") as f:
            value = f.read().strip()
        if value:
            return value
    except OSError:
        pass
    value = secrets.token_hex(16)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(value)
    return value


def token(salt_value: str, pw: str) -> str:
    return hmac.new(salt_value.encode(), pw.encode(), hashlib.sha256).hexdigest()


def cookie_ok(value: str | None, salt_value: str, pw: str) -> bool:
    return bool(value) and bool(pw) and hmac.compare_digest(value.encode(), token(salt_value, pw).encode())


def password_ok(given: str, pw: str) -> bool:
    return bool(pw) and hmac.compare_digest(given.encode(), pw.encode())


def safe_next(target: str | None) -> str:
    """Where to go after signing in: only a path on this server, never another site."""
    t = target or "/"
    return t if t.startswith("/") and not t.startswith("//") and "\\" not in t and "\n" not in t and "\r" not in t else "/"


class Throttle:
    """Wrong guesses per address: MAX_FAILS inside WINDOW seconds locks that address out until the oldest has aged out."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._fails: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, who: str) -> list[float]:
        now = self._clock()
        recent = [t for t in self._fails.get(who, []) if now - t < WINDOW]
        self._fails[who] = recent
        return recent

    def locked(self, who: str) -> bool:
        with self._lock:
            return len(self._recent(who)) >= MAX_FAILS

    def fail(self, who: str) -> None:
        with self._lock:
            self._recent(who).append(self._clock())

    def clear(self, who: str) -> None:
        with self._lock:
            self._fails.pop(who, None)
