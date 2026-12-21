"""A small file the app keeps one list or table in, as {"<key>": <that>}: read it back carefully, write it safely.

The card list and the Legalizer's saved work are both kept this way. Reading says so when the file is there but not something
this app wrote (the caller then leaves it alone rather than replace someone's work with an empty one); writing goes through a
temporary file, so a crash half way never leaves a half-written one.
"""
from __future__ import annotations

import json
import os


def load_wrapped(path: str, key: str, kind: type, what: str):
    """The `kind` (list or dict) stored under `key`. An empty one when there is no file; ValueError when the file can't be read or
    holds something else (`what` is how the message names it: "a card list")."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return kind()
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError(f"{os.path.basename(path)} can't be read ({type(e).__name__})") from e
    found = data.get(key) if isinstance(data, dict) else None
    if not isinstance(found, kind):
        raise ValueError(f"{os.path.basename(path)} is not {what}")
    return found


def save_wrapped(path: str, key: str, value) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump({key: value}, f, indent=1)
    os.replace(path + ".tmp", path)
