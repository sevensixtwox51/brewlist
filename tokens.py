"""The tokens a deck can need: every token, emblem and game card (the Monarch, the Initiative) that the deck's cards make.

Scryfall links each card to the tokens it creates (its `all_parts`), so this asks Scryfall once per card and keeps the answer
in data/token_cache.json: a card's tokens never change, so a deck is only ever looked up once per new card, and a deck
whose cards were all seen before needs no network at all. Offline, whatever is not saved yet is reported as "not checked"
instead of failing.

  deck_tokens(cards, commander) -> {
      "tokens":  [{"name", "type_line", "pt", "colors", "text", "id", "makers": [card names]}],   # sorted: most makers first
      "emblems": [...same shape...], "markers": [...same shape...],
      "checked": n cards looked at, "unchecked": [card names that could not be looked up]}

Two tokens with the same name are different tokens when their size, colors or text differ (a 1/1 white Soldier and a 4/4
Soldier), so tokens are grouped on all of those, and several printings of the same token count once.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request

from brewlist_core import normalize_name

_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CACHE_PATH = os.path.join(_DATA_DIR, "token_cache.json")
_API = "https://api.scryfall.com/cards/collection"
_BATCH = 75                      # Scryfall's limit per request
_lock = threading.Lock()
_missed: set[str] = set()        # names Scryfall could not find, or that failed this session: do not ask again
# Game cards that are not tokens but a deck needs to track: part names Scryfall uses -> what to call them.
_MARKERS = {"the monarch": "The Monarch", "undercity // the initiative": "The Initiative", "city's blessing": "City's Blessing"}


def _front(name: str) -> str:
    return normalize_name((name or "").split(" // ")[0])


def _load() -> dict:
    try:
        with open(CACHE_PATH, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("cards"), dict) and isinstance(data.get("things"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"cards": {}, "things": {}}


def _save(data: dict) -> None:
    try:
        os.makedirs(_DATA_DIR, exist_ok=True)
        tmp = f"{CACHE_PATH}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, CACHE_PATH)
    except OSError:
        pass


def _ask(identifiers: list[dict]) -> dict | None:
    body = json.dumps({"identifiers": identifiers}).encode("utf-8")
    req = urllib.request.Request(_API, data=body, method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "brewlist/1.0 (personal use)"})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data if isinstance(data, dict) else None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None


def _thing(card: dict, kind: str) -> dict:
    """What one token (or emblem or marker) card looks like on the page."""
    faces = card.get("card_faces") or []
    face = faces[0] if faces else {}
    power = card.get("power") if card.get("power") is not None else face.get("power")
    tough = card.get("toughness") if card.get("toughness") is not None else face.get("toughness")
    text = card.get("oracle_text") if card.get("oracle_text") is not None else "\n".join(f.get("oracle_text") or "" for f in faces)
    return {
        "id": card.get("id"), "name": card.get("name") or "", "type_line": card.get("type_line") or "", "kind": kind,
        "pt": f"{power}/{tough}" if power is not None and tough is not None else "",
        "colors": card.get("colors") if card.get("colors") is not None else (face.get("colors") or []),
        "text": (text or "").strip(),
    }


def _kind_of(part: dict) -> str | None:
    """"token", "emblem", "marker", or None for a part the deck does not need to find a card for."""
    tl = part.get("type_line") or ""
    if part.get("component") == "token":
        return "emblem" if tl.startswith("Emblem") else "token"
    if part.get("component") == "combo_piece":
        if tl.startswith("Emblem"):
            return "emblem"
        if normalize_name(part.get("name") or "") in _MARKERS:
            return "marker"
    return None


def _lookup(names: list[str], data: dict) -> None:
    """Fills data["cards"] (what each card makes) and data["things"] (the token cards themselves) for the names not saved yet."""
    for i in range(0, len(names), _BATCH):
        batch = names[i:i + _BATCH]
        got = _ask([{"name": n} for n in batch])
        if got is None:
            continue  # offline or Scryfall busy: not remembered as missing, so the next Analyze tries again
        lost = {_front(x.get("name", "")) for x in got.get("not_found") or []}
        _missed.update(lost)
        wanted: dict[str, str] = {}
        for card in got.get("data") or []:
            key = _front(card.get("name") or "")
            parts = []
            for p in card.get("all_parts") or []:
                if p.get("id") == card.get("id"):
                    continue
                kind = _kind_of(p)
                if kind and p.get("id"):
                    parts.append({"id": p["id"], "kind": kind, "name": p.get("name") or ""})
                    if p["id"] not in data["things"]:
                        wanted[p["id"]] = kind
            data["cards"][key] = parts
        ids = list(wanted)
        for j in range(0, len(ids), _BATCH):
            time.sleep(0.1)
            sub = _ask([{"id": x} for x in ids[j:j + _BATCH]])
            if sub is None:
                # The tokens of these cards could not be read right now: forget the cards that needed them so the next try asks again.
                for k, parts in list(data["cards"].items()):
                    if any(p["id"] in ids[j:j + _BATCH] and p["id"] not in data["things"] for p in parts):
                        del data["cards"][k]
                continue
            for card in sub.get("data") or []:
                data["things"][card["id"]] = _thing(card, wanted.get(card["id"], "token"))
        time.sleep(0.1)


def deck_tokens(cards: list[dict], commander: dict | None = None) -> dict:
    deck = ([commander] if commander else []) + list(cards or [])
    by_key: dict[str, str] = {}
    for c in deck:
        if c.get("name"):
            by_key.setdefault(_front(c["name"]), c["name"].split(" // ")[0])
    with _lock:
        data = _load()
        todo = [n for k, n in by_key.items() if k not in data["cards"] and k not in _missed]
        if todo:
            _lookup(todo, data)
            _save(data)
    groups: dict[tuple, dict] = {}
    for key, name in by_key.items():
        for p in data["cards"].get(key) or []:
            t = data["things"].get(p["id"])
            if not t:
                continue
            ident = (t["kind"], t["name"], t["type_line"], t["pt"], tuple(t["colors"]), t["text"])
            g = groups.setdefault(ident, dict(t, makers=[]))
            if name not in g["makers"]:
                g["makers"].append(name)
    out: dict = {"tokens": [], "emblems": [], "markers": []}
    for g in groups.values():
        g["name"] = _MARKERS.get(normalize_name(g["name"]), g["name"]) if g["kind"] == "marker" else g["name"]
        out[{"token": "tokens", "emblem": "emblems", "marker": "markers"}[g["kind"]]].append(g)
    for k in out:
        out[k].sort(key=lambda g: (-len(g["makers"]), g["name"].lower()))
    out["checked"] = sum(1 for k in by_key if k in data["cards"])
    out["unchecked"] = sorted(n for k, n in by_key.items() if k not in data["cards"])
    return out
