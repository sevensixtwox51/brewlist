"""Commander Spellbook's combo list, kept on this computer so combos don't depend on their server being up.

Setup's "Download Combos" button fetches the file Spellbook publishes (every combo, about 34 MB compressed) and keeps what
the app uses in a small SQLite file. find_combos() then answers what their "find my combos" page would for a deck:
  - combos the deck has every named piece for, and ones it is exactly one card short of, most popular first;
  - only combos inside the commanders' color identity;
  - a piece that has to be your commander must be your commander;
  - ban lists are not applied (their server doesn't either).
Combos that also need "any card like ..." are left out: the app can't tell whether a deck has one.
"""
from __future__ import annotations

import datetime
import gzip
import json
import os
import re
import sqlite3
import urllib.error
import urllib.request
from collections import Counter

SOURCE_URL = "https://json.commanderspellbook.com/variants.json.gz"
FORMAT_VERSION = 1
MIN_COMBOS = 1000        # a download with fewer than this is not the file we expect, and doesn't replace a good one
_PUBLIC = ("OK", "E")    # the statuses their server answers with
_ID_RE = re.compile(r"[0-9]+(?:-[0-9]+)*")


def _variants(f, head: dict):
    """The file's combos one at a time: it is some 770 MB of JSON, far too much to hold at once. `head` gets "timestamp"."""
    decoder = json.JSONDecoder()
    text = f.read(1 << 20)
    start = re.search(r'"variants"\s*:\s*\[', text)
    if not start:
        raise ValueError("The combo file isn't in the expected form.")
    stamp = re.search(r'"timestamp"\s*:\s*"([^"]{1,40})"', text[:start.start()])
    head["timestamp"] = stamp.group(1) if stamp else ""
    pos = start.end()
    while True:
        while pos < len(text) and text[pos] in ", \n\t\r":
            pos += 1
        if pos < len(text) and text[pos] == "]":
            return
        try:
            item, pos = decoder.raw_decode(text, pos)
        except json.JSONDecodeError:
            more = f.read(1 << 20)
            if not more or len(text) - pos > 1 << 24:   # ran out, or one "combo" larger than any real one
                raise ValueError("The combo file is cut off or damaged.") from None
            text, pos = text[pos:] + more, 0
            continue
        yield item


def _row(variant: dict, key) -> tuple[dict, list] | None:
    """(what to keep of one combo, its pieces), or None when the app has no use for it."""
    if variant.get("status") not in _PUBLIC or any((r.get("template") or {}).get("name") for r in variant.get("requires") or []):
        return None
    combo_id = str(variant.get("id") or "")
    pieces = []
    for use in variant.get("uses") or []:
        name = str((use.get("card") or {}).get("name") or "")
        if not name:
            return None
        pieces.append([name, key(name), int(use.get("quantity") or 1), 1 if use.get("mustBeCommander") else 0,
                       use.get("usedFace")])
    if not pieces or not _ID_RE.fullmatch(combo_id):
        return None
    return ({"id": combo_id, "colors": "".join(c for c in str(variant.get("identity") or "") if c in "WUBRG"),
             "pop": int(variant.get("popularity") or 0), "notes": str(variant.get("notablePrerequisites") or ""),
             "produces": [str((p.get("feature") or {}).get("name") or "") for p in variant.get("produces") or []]}, pieces)


def build(path: str, key, on_progress=None, url: str = SOURCE_URL) -> int:
    """Downloads the combo file and rebuilds `path` from it; returns how many combos were kept. `key` turns a card name into
    the name decks are matched by. The old copy stays until the new one is complete."""
    download, building = path + ".download", path + ".building"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "brewlist/1.0 (personal use)"})
        try:
            with urllib.request.urlopen(request, timeout=60) as response, open(download, "wb") as out:
                total, done = int(response.headers.get("Content-Length") or 0), 0
                while chunk := response.read(1 << 16):
                    out.write(chunk)
                    done += len(chunk)
                    if on_progress:
                        on_progress(done, total, "downloading")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ValueError(f"Couldn't download the combo list from Commander Spellbook ({e}).") from e
        if total and done < total:
            raise ValueError("The combo download stopped early. Try again.")
        if os.path.exists(building):
            os.remove(building)
        db = sqlite3.connect(building)
        try:
            db.executescript("CREATE TABLE combos(n INTEGER PRIMARY KEY, data TEXT NOT NULL);"
                             "CREATE TABLE uses(card TEXT NOT NULL, combo INTEGER NOT NULL);"
                             "CREATE TABLE meta(name TEXT PRIMARY KEY, value TEXT NOT NULL);")
            head, kept, seen = {}, 0, 0
            try:
                with gzip.open(download, "rt", encoding="utf-8") as f:
                    for variant in _variants(f, head):
                        seen += 1
                        if on_progress and seen % 2000 == 0:
                            on_progress(seen, 0, "processing")
                        row = _row(variant, key)
                        if not row:
                            continue
                        combo, pieces = row
                        kept += 1
                        db.execute("INSERT INTO combos VALUES (?, ?)",
                                   (kept, json.dumps({**combo, "pieces": pieces}, separators=(",", ":"))))
                        db.executemany("INSERT INTO uses VALUES (?, ?)", [(k, kept) for k in {p[1] for p in pieces}])
            except (OSError, EOFError, UnicodeDecodeError, AttributeError, TypeError) as e:
                raise ValueError(f"The combo file is cut off or damaged ({e.__class__.__name__}).") from e
            if kept < MIN_COMBOS:
                raise ValueError(f"The combo file held only {kept} usable combos, so it was not used.")
            db.execute("CREATE INDEX uses_card ON uses(card)")
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            db.executemany("INSERT INTO meta VALUES (?, ?)", [("format", str(FORMAT_VERSION)), ("built_at", now),
                                                             ("source", head.get("timestamp") or ""), ("combos", str(kept))])
            db.commit()
        finally:
            db.close()
        os.replace(building, path)
        return kept
    finally:
        for leftover in (download, building):
            if os.path.exists(leftover):
                os.remove(leftover)


def _open(path: str) -> sqlite3.Connection | None:
    """The combo database, read only; None when there isn't a usable one."""
    if not os.path.exists(path):
        return None
    try:
        db = sqlite3.connect(f"file:{urllib.request.pathname2url(os.path.abspath(path))}?mode=ro", uri=True)
        if db.execute("SELECT value FROM meta WHERE name='format'").fetchone() != (str(FORMAT_VERSION),):
            db.close()
            return None
        return db
    except sqlite3.Error:
        return None


def status(path: str) -> dict | None:
    """{"built_at": datetime, "combos": how many, "published": the date on Spellbook's file, or ""} for the saved copy,
    or None."""
    db = _open(path)
    if not db:
        return None
    try:
        meta = dict(db.execute("SELECT name, value FROM meta"))
        published = re.match(r"\d{4}-\d{2}-\d{2}", meta.get("source") or "")
        return {"built_at": datetime.datetime.fromisoformat(meta["built_at"]), "combos": int(meta["combos"]),
                "published": published.group(0) if published else ""}
    except (sqlite3.Error, KeyError, ValueError):
        return None
    finally:
        db.close()


def find_combos(path: str, have: Counter, commanders: set, identity: set) -> tuple[list, list] | None:
    """(combos the deck holds, combos it is one card short of) for `have` {card key: copies}, most popular first; None when
    there is no saved copy to ask. Each is a stored combo with "missing": the names of the pieces it lacks."""
    db = _open(path)
    if not db:
        return None
    try:
        cards = list(have)
        touched: set[int] = set()
        for i in range(0, len(cards), 500):
            part = cards[i:i + 500]
            touched.update(n for (n,) in db.execute(f"SELECT combo FROM uses WHERE card IN ({','.join('?' * len(part))})", part))
        ids = sorted(touched)
        included, almost = [], []
        for i in range(0, len(ids), 500):
            part = ids[i:i + 500]
            for (data,) in db.execute(f"SELECT data FROM combos WHERE n IN ({','.join('?' * len(part))})", part):
                combo = json.loads(data)
                if not set(combo["colors"]) <= identity or any(cmd and k not in commanders for _, k, _, cmd, _ in combo["pieces"]):
                    continue
                missing = [name for name, k, qty, _, _ in combo["pieces"] if have[k] < qty]
                if not missing:
                    included.append({**combo, "missing": []})
                elif len(missing) == 1 and len(combo["pieces"]) > 1:
                    almost.append({**combo, "missing": missing})
        for found in (included, almost):
            found.sort(key=lambda c: (-c["pop"], c["id"]))
        return included, almost
    except (sqlite3.Error, ValueError, KeyError):
        return None
    finally:
        db.close()


def pair_partners(path: str, key: str, identity: set, commanders: set) -> list[tuple[str, list]] | None:
    """The two-card combos `key` is in, as [(the other card's key, what the combo produces)], for a deck of this color identity and
    these commanders; None when there is no saved copy to ask."""
    db = _open(path)
    if not db:
        return None
    try:
        out = []
        ids = [n for (n,) in db.execute("SELECT combo FROM uses WHERE card = ?", (key,))]
        for i in range(0, len(ids), 500):
            part = ids[i:i + 500]
            for (data,) in db.execute(f"SELECT data FROM combos WHERE n IN ({','.join('?' * len(part))})", part):
                combo = json.loads(data)
                if len(combo["pieces"]) != 2 or not set(combo["colors"]) <= identity:
                    continue
                if any(cmd and k not in commanders for _, k, _, cmd, _ in combo["pieces"]):
                    continue
                others = [k for _, k, _, _, _ in combo["pieces"] if k != key]
                if len(others) == 1:
                    out.append((others[0], combo["produces"]))
        return out
    except (sqlite3.Error, ValueError, KeyError):
        return None
    finally:
        db.close()
