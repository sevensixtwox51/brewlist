"""Every paper printing of one card with its market price, for the lightbox's "Other printings". The local card database has
a price for each printing but not which printings a card has, so Scryfall is asked when someone looks, and the answer is kept
for a day. Gold-bordered, oversized and digital copies are left out, as they are everywhere else.

Also who painted which commander (Commander research's artist search): the database has no artists, so Scryfall answers that too."""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .brewlist_core import normalize_name

SEARCH_URL = "https://api.scryfall.com/cards/search"
HEADERS = {"User-Agent": "brewlist/1.0 (personal use)", "Accept": "application/json"}
KEEP_SECONDS = 24 * 3600        # Scryfall's prices are updated once a day
KEEP_CARDS = 300                # card printing lists kept
KEEP_LOOKUPS = 100              # set and artist lookups kept, apart from those so typing a name doesn't push cards out
FAIL_SECONDS = 30               # a failed lookup is not asked again for this long (typing while offline)
PAGES = 2                       # 175 a page; only basic lands have more than this
LOOKUP_PAGES = 8                # for a set's or an artist's commanders (a set as big as Secret Lair has a lot)
GAP = 0.5                       # seconds between searches, as Scryfall asks
FINISHES = {"nonfoil": ("0", "usd"), "foil": ("1", "usd_foil"), "etched": ("2", "usd_etched")}
_lock = threading.Lock()        # the cache file and the two notes below; never held while waiting on Scryfall
_gap = threading.Lock()         # one search at a time starts its wait, so two threads can't both go at once
_last = [0.0]
_flying: dict = {}              # (file, key) -> set when the thread asking Scryfall for it is done
_failed: dict = {}              # (file, key) -> (when, message)


def _price(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def trim(card: dict) -> dict | None:
    """What the lightbox shows of one of Scryfall's cards, or None for a copy nobody buys to play with. "prices" is
    {finish number (0 nonfoil, 1 foil, 2 etched): market price or None} for the finishes this printing comes in."""
    if card.get("digital") or card.get("oversized") or card.get("border_color") == "gold" or card.get("set_type") == "memorabilia":
        return None
    listed = card.get("prices") or {}
    prices = {number: _price(listed.get(key)) for name, (number, key) in FINISHES.items() if name in (card.get("finishes") or [])}
    if not card.get("id") or not prices:
        return None
    url = str((card.get("purchase_uris") or {}).get("tcgplayer") or "")
    return {"id": card["id"], "set": str(card.get("set") or "").upper(), "set_name": card.get("set_name") or "",
            "n": str(card.get("collector_number") or ""), "year": str(card.get("released_at") or "")[:4], "prices": prices,
            "surge": "surgefoil" in (card.get("promo_types") or []), "url": url if url.startswith("https://") else ""}


def _ask(url: str, urlopen) -> dict:
    with _gap:
        wait = _last[0] + GAP - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.monotonic()
    try:
        with urlopen(urllib.request.Request(url, headers=HEADERS), timeout=12) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        if e.code == 404:       # Scryfall's way of saying nothing matched
            return {"data": []}
        raise LookupError(f"Scryfall answered {e.code}. Try again in a moment.") from e
    except (OSError, ValueError) as e:
        raise LookupError("Couldn't reach Scryfall.") from e


def _read(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            kept = json.load(f)
    except (OSError, ValueError):
        return {}               # only a cache: asked again
    return kept if isinstance(kept, dict) else {}


def _fresh(kept: dict, key: str):
    found = kept.get(key)
    if isinstance(found, dict) and time.time() - found.get("at", 0) < KEEP_SECONDS:
        return {k: v for k, v in found.items() if k != "at"}
    return None


def _keep(path: str, key: str, result: dict) -> None:
    kept = _read(path)
    kept[key] = {"at": time.time(), **result}
    for lookups, limit in ((False, KEEP_CARDS), (True, KEEP_LOOKUPS)):
        same = [k for k in kept if k.startswith(("set:", "artist:")) == lookups]
        for old in sorted(same, key=lambda k: kept[k].get("at", 0))[:-limit]:
            del kept[old]
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(kept, f)
        os.replace(path + ".tmp", path)
    except OSError:
        pass


def _kept(key: str, path: str, work):
    """work()'s answer, remembered under `key` for a day in the small cache file at `path`. Only the thread that finds nothing
    kept goes to Scryfall; others asking for the same thing wait for it, and others asking for something else carry on."""
    mark = (path, key)
    while True:
        with _lock:
            found = _fresh(_read(path), key)
            if found is not None:
                return found
            failed = _failed.get(mark)
            if failed and time.time() - failed[0] < FAIL_SECONDS:
                raise LookupError(failed[1])
            waiting = _flying.get(mark)
            if waiting is None:
                _flying[mark] = threading.Event()
                break
        waiting.wait()          # someone else is asking: look again when they are done
    try:
        result = work()
        with _lock:
            _failed.pop(mark, None)
            _keep(path, key, result)
        return result
    except LookupError as e:
        with _lock:
            now = time.time()
            for old in [m for m, (at, _) in _failed.items() if now - at >= FAIL_SECONDS]:
                del _failed[old]
            _failed[mark] = (now, str(e))
        raise
    finally:
        with _lock:
            _flying.pop(mark).set()


def _search(query: str, urlopen, pages: int = PAGES) -> tuple[list[dict], int]:
    """Scryfall's cards for this search, newest printing first (PAGES pages at most), and how many there are in all."""
    url = SEARCH_URL + "?" + urllib.parse.urlencode({"q": query, "unique": "prints", "order": "released"})
    cards, total = [], 0
    for _ in range(pages):
        page = _ask(url, urlopen)
        cards += page.get("data") or []
        total = total or page.get("total_cards") or 0
        url = page.get("next_page")
        if not page.get("has_more") or not url:
            break
    return cards, total


def fetch(name: str, path: str, urlopen=urllib.request.urlopen) -> dict:
    """{"printings": [...], "more": how many older ones are not listed} for the card with this exact name, newest first."""
    def work():
        cards, total = _search('!"%s" game:paper' % name.replace('"', ""), urlopen)
        return {"printings": [x for x in map(trim, cards) if x], "more": max(0, total - len(cards))}   # total: as the first page counted
    return _kept(name.casefold(), path, work)


COMMANDERS = "is:commander legal:commander game:paper "


def _front_name(card: dict) -> str:
    return normalize_name(str(card.get("name") or "").split(" // ")[0])


def commanders_in_set(code: str, path: str, urlopen=urllib.request.urlopen) -> dict[str, dict]:
    """{front-face name, lower case: {"id": its newest printing in that set}} for the commanders printed in it."""
    code = code.strip().lower()
    if not re.fullmatch(r"[a-z0-9]{2,8}", code):
        return {}

    def work():
        cards, _ = _search(COMMANDERS + "s:" + code, urlopen, LOOKUP_PAGES)
        found: dict[str, dict] = {}
        for card in cards:
            if trim(card):
                found.setdefault(_front_name(card), {"id": card["id"]})
        return {"by": found}
    return _kept("set:" + code, path, work)["by"]


def commanders_by_artist(words: list[str], path: str, word_starts: bool = False, urlopen=urllib.request.urlopen) -> dict[str, dict]:
    """{front-face name, lower case: {"id": the newest printing they painted, "artist"}} for the commanders painted by an artist
    whose name has all these words (`word_starts`: each must begin a word of it, for words that were not marked as an artist)."""
    words = [w for w in (re.sub(r"[^\w.'-]", "", w) for w in words) if w][:6]
    if not words or sum(map(len, words)) < 2:
        return {}
    wanted = [re.compile((r"\b" if word_starts else "") + re.escape(normalize_name(w))) for w in words]

    def work():
        cards, _ = _search(COMMANDERS + " ".join('a:"%s"' % w for w in words), urlopen, LOOKUP_PAGES)
        found: dict[str, dict] = {}
        for card in cards:
            if not trim(card):
                continue
            faces = card.get("card_faces") or []
            for artist in [card.get("artist")] + [f.get("artist") for f in faces]:
                if artist and all(w.search(normalize_name(artist)) for w in wanted):
                    found.setdefault(_front_name(card), {"id": card["id"], "artist": artist})
                    break
        return {"by": found}
    return _kept("artist:" + str(int(word_starts)) + " ".join(words).casefold(), path, work)["by"]
