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
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from brewlist_core import load_store_prefs, normalize_name, token_prices_in_index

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
        # v3 added each token's oracle id and where each printing sits in its set (for the store links); an older file is asked for again
        if isinstance(data, dict) and data.get("v") == 3 and isinstance(data.get("cards"), dict) and isinstance(data.get("things"), dict) and isinstance(data.get("prints"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"v": 3, "cards": {}, "things": {}, "prints": {}}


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
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        logging.getLogger("brewlist").warning("Scryfall token lookup failed: %s", e.__class__.__name__)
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
        "set": card.get("set") or "", "cn": card.get("collector_number") or "", "tcg": card.get("tcgplayer_id"),
        "oid": card.get("oracle_id") or face.get("oracle_id") or "",
    }


def _plain(t: dict) -> bool:
    """An ordinary printing of a token: Scryfall's token sets are "t" plus the set code (tmh3, tsoc)."""
    return len(t.get("set") or "") >= 4 and t["set"].startswith("t")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("'", "").replace("\u2019", "")).strip("-")


def _where(sid: str, data: dict) -> tuple[str, str] | None:
    """(set code, collector number) of a token printing, as Scryfall numbers it (what ManaPool's addresses use)."""
    t = data["things"].get(sid)
    if t and t.get("set"):
        return t["set"], t["cn"]
    p = data["prints"].get(sid)
    return (p[0], p[1]) if p else None


def _learn_prints(sids: list[str], data: dict) -> None:
    """Looks up where printings sit in their sets (Scryfall's set code and collector number), for the ones not known yet."""
    todo = [x for x in dict.fromkeys(sids) if x and not _where(x, data) and x not in _missed]
    for i in range(0, len(todo), _BATCH):
        got = _ask([{"id": x} for x in todo[i:i + _BATCH]])
        if got is None:
            continue
        for card in got.get("data") or []:
            data["prints"][card["id"]] = [card.get("set") or "", card.get("collector_number") or ""]
        _missed.update(x["id"] for x in got.get("not_found") or [] if x.get("id"))
        time.sleep(0.1)


def store_links(t: dict, stores: list[str], prices: dict, data: dict) -> list[dict]:
    """Where to buy one token, for the stores picked in the store preferences: [{"label", "url", "exact", "price"}].
    `prices` is the cheapest nonfoil price per store across every printing of the token (the price index). exact = the link
    goes to that very card; otherwise it is a search for it (Card Kingdom and Cardmarket cannot be linked any closer, and
    TCGplayer only when its product id is known). ManaPool and TCGplayer link to the cheapest printing when it is known."""
    q = urllib.parse.quote_plus(t["name"] + (" token" if t["kind"] == "token" else ""))
    out = []
    for label in stores:
        price = prices.get(label)
        if label == "MP":
            where = (_where(price[1], data) if price else None) or ((t.get("set"), t.get("cn")) if t.get("set") and t.get("cn") else None)
            if where:
                out.append({"label": "ManaPool", "url": f"https://manapool.com/card/{where[0]}/{where[1]}/{_slug(t['name'])}", "exact": True,
                            "price": price[0] if price else None})
        elif label == "TCGP":
            product = (price[2] if price and len(price) > 2 and price[2] else None) or t.get("tcg")
            if product:
                out.append({"label": "TCGplayer", "url": f"https://www.tcgplayer.com/product/{product}", "exact": True, "price": price[0] if price and price[2:] and price[2] else None})
            else:
                out.append({"label": "TCGplayer", "url": f"https://www.tcgplayer.com/search/magic/product?productLineName=magic&q={q}&view=grid", "exact": False, "price": None})
        elif label == "CK":
            out.append({"label": "Card Kingdom", "url": f"https://www.cardkingdom.com/catalog/search?search=header&filter%5Bname%5D={q}", "exact": False,
                        "price": price[0] if price else None})
        elif label == "CM":
            out.append({"label": "Cardmarket", "url": f"https://www.cardmarket.com/en/Magic/Products/Search?searchString={q}", "exact": False, "price": None})
    return out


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
            if not _plain(g) and _plain(t):   # show and link an ordinary token printing, not a Secret Lair or promo one
                g.update({k: t[k] for k in ("id", "set", "cn", "tcg")})
            if name not in g["makers"]:
                g["makers"].append(name)
    out: dict = {"tokens": [], "emblems": [], "markers": []}
    try:
        stores = load_store_prefs()
        index_prices = token_prices_in_index()
    except Exception:  # noqa: BLE001 -- links are a convenience
        stores, index_prices = [], {}
    for g in groups.values():
        g["prices"] = index_prices.get(g.get("oid") or "") or {} if g["kind"] != "marker" else {}
    where = {"things": {}, "prints": {}}
    if "MP" in stores:
        with _lock:
            where = _load()
            _learn_prints([g["prices"]["MP"][1] for g in groups.values() if g["prices"].get("MP")], where)
            _save(where)
    for g in groups.values():
        g["links"] = store_links(g, stores, g.pop("prices"), where) if g["kind"] != "marker" else []
        g["name"] = _MARKERS.get(normalize_name(g["name"]), g["name"]) if g["kind"] == "marker" else g["name"]
        out[{"token": "tokens", "emblem": "emblems", "marker": "markers"}[g["kind"]]].append(g)
    for k in out:
        out[k].sort(key=lambda g: (-len(g["makers"]), g["name"].lower()))
    out["checked"] = sum(1 for k in by_key if k in data["cards"])
    out["unchecked"] = sorted(n for k, n in by_key.items() if k not in data["cards"])
    return out
