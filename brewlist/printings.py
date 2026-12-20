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
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

SEARCH_URL = "https://api.scryfall.com/cards/search"
HEADERS = {"User-Agent": "brewlist/1.0 (personal use)", "Accept": "application/json"}
KEEP_SECONDS = 24 * 3600        # Scryfall's prices are updated once a day
KEEP_CARDS = 300
PAGES = 2                       # 175 a page; only basic lands have more than this
LOOKUP_PAGES = 8                # for a set's or an artist's commanders (a set as big as Secret Lair has a lot)
GAP = 0.5                       # seconds between searches, as Scryfall asks
FINISHES = {"nonfoil": ("0", "usd"), "foil": ("1", "usd_foil"), "etched": ("2", "usd_etched")}
_lock = threading.Lock()
_last = [0.0]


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
    wait = _last[0] + GAP - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    try:
        with urlopen(urllib.request.Request(url, headers=HEADERS), timeout=12) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        if e.code == 404:       # Scryfall's way of saying nothing matched
            return {"data": []}
        raise LookupError(f"Scryfall answered {e.code}. Try again in a moment.") from e
    except (OSError, ValueError) as e:
        raise LookupError("Couldn't reach Scryfall.") from e
    finally:
        _last[0] = time.monotonic()


def _kept(key: str, path: str, work):
    """work()'s answer, remembered under `key` for a day in the small cache file at `path`."""
    with _lock:
        try:
            with open(path, encoding="utf-8") as f:
                kept = json.load(f)
        except (OSError, ValueError):
            kept = {}           # only a cache: asked again
        kept = kept if isinstance(kept, dict) else {}
        found = kept.get(key)
        if isinstance(found, dict) and time.time() - found.get("at", 0) < KEEP_SECONDS:
            return {k: v for k, v in found.items() if k != "at"}
        result = work()
        kept[key] = {"at": time.time(), **result}
        for old in sorted(kept, key=lambda k: kept[k].get("at", 0))[:-KEEP_CARDS]:
            del kept[old]
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(kept, f)
            os.replace(path + ".tmp", path)
        except OSError:
            pass
        return result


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
    return str(card.get("name") or "").split(" // ")[0].lower()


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


def _plain(text: str) -> str:
    """Lower case without accents, so "rebecca" finds Rébecca."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))


def commanders_by_artist(words: list[str], path: str, word_starts: bool = False, urlopen=urllib.request.urlopen) -> dict[str, dict]:
    """{front-face name, lower case: {"id": the newest printing they painted, "artist"}} for the commanders painted by an artist
    whose name has all these words (`word_starts`: each must begin a word of it, for words that were not marked as an artist)."""
    words = [w for w in (re.sub(r"[^\w.'-]", "", w) for w in words) if w][:6]
    if not words or sum(map(len, words)) < 2:
        return {}
    wanted = [re.compile((r"\b" if word_starts else "") + re.escape(_plain(w))) for w in words]

    def work():
        cards, _ = _search(COMMANDERS + " ".join('a:"%s"' % w for w in words), urlopen, LOOKUP_PAGES)
        found: dict[str, dict] = {}
        for card in cards:
            if not trim(card):
                continue
            faces = card.get("card_faces") or []
            for artist in [card.get("artist")] + [f.get("artist") for f in faces]:
                if artist and all(w.search(_plain(artist)) for w in wanted):
                    found.setdefault(_front_name(card), {"id": card["id"], "artist": artist})
                    break
        return {"by": found}
    return _kept("artist:" + str(int(word_starts)) + " ".join(words).casefold(), path, work)["by"]
