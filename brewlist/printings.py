"""Every paper printing of one card with its market price, for the lightbox's "Other printings". The local card database has
a price for each printing but not which printings a card has, so Scryfall is asked when someone looks, and the answer is kept
for a day. Gold-bordered, oversized and digital copies are left out, as they are everywhere else."""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

SEARCH_URL = "https://api.scryfall.com/cards/search"
HEADERS = {"User-Agent": "brewlist/1.0 (personal use)", "Accept": "application/json"}
KEEP_SECONDS = 24 * 3600        # Scryfall's prices are updated once a day
KEEP_CARDS = 300
PAGES = 2                       # 175 a page; only basic lands have more than this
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


def fetch(name: str, path: str, urlopen=urllib.request.urlopen) -> dict:
    """{"printings": [...], "more": how many older ones are not listed} for the card with this exact name, newest first."""
    key = name.casefold()
    with _lock:
        try:
            with open(path, encoding="utf-8") as f:
                kept = json.load(f)
        except (OSError, ValueError):
            kept = {}           # only a cache: asked again
        kept = kept if isinstance(kept, dict) else {}
        found = kept.get(key)
        if isinstance(found, dict) and time.time() - found.get("at", 0) < KEEP_SECONDS:
            return {"printings": found["printings"], "more": found.get("more", 0)}
        query = '!"%s" game:paper' % name.replace('"', "")
        url = SEARCH_URL + "?" + urllib.parse.urlencode({"q": query, "unique": "prints", "order": "released"})
        cards, total = [], 0
        for _ in range(PAGES):
            page = _ask(url, urlopen)
            cards += page.get("data") or []
            total = total or page.get("total_cards") or 0
            url = page.get("next_page")
            if not page.get("has_more") or not url:
                break
        result = {"printings": [x for x in map(trim, cards) if x], "more": max(0, total - len(cards))}   # total: as the first page counted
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
