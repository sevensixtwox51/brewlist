"""The Legalizer's saved work: the swaps made on a deck, kept per deck and per bracket so a later load picks up where it left off.

One file for every deck: {"decks": {deck link: {"name", "last": bracket last worked on, "brackets": {bracket: {"swaps": [...], "updated"}}}}}.
A swap is {out, inn, src, price, store, url, why}: the card taken out, the card put in, and where it comes from. The deck itself is
never changed on the site: the swaps are laid over the list the site gives each time (the page drops one whose card is no longer in
the deck, so a deck you have since edited over there doesn't keep a swap that has already happened).

Pure logic over a file path; app.py supplies the path.
"""

import json
import os
import threading
import time

LOCK = threading.Lock()
MAX_SWAPS = 200
BRACKETS = ("1-2", "3", "4", "5")


def load(path: str) -> dict:
    """{deck link: entry}. {} when there is no file; raises ValueError when the file is there but not something this module wrote."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError(f"{os.path.basename(path)} can't be read ({type(e).__name__})") from e
    decks = data.get("decks") if isinstance(data, dict) else None
    if not isinstance(decks, dict):
        raise ValueError(f"{os.path.basename(path)} is not saved Legalizer work")
    return decks


def save(path: str, decks: dict) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"decks": decks}, f, indent=1)
    os.replace(path + ".tmp", path)


def clean_swap(swap) -> dict | None:
    if not isinstance(swap, dict):
        return None
    out, inn = str(swap.get("out") or "").strip()[:100], str(swap.get("inn") or "").strip()[:100]
    if not out or not inn:
        return None
    price = swap.get("price")
    url = str(swap.get("url") or "")
    return {"out": out, "inn": inn, "src": "buy" if swap.get("src") == "buy" else "owned",
            "price": round(float(price), 2) if isinstance(price, (int, float)) and not isinstance(price, bool) else None,
            "store": str(swap.get("store") or "")[:60], "url": url[:300] if url.startswith("https://") else "",
            "why": [str(w)[:300] for w in (swap.get("why") or [])[:6] if isinstance(w, str)]}


def set_swaps(decks: dict, url: str, name: str, bracket: str, swaps: list) -> dict:
    """Records the swaps made on a deck for a bracket (none removes that bracket's record, and the deck once it has none)."""
    if bracket not in BRACKETS:
        raise ValueError("unknown bracket")
    decks = {k: dict(v) for k, v in decks.items()}
    entry = decks.get(url) or {"name": name, "last": bracket, "brackets": {}}
    entry["brackets"] = dict(entry.get("brackets") or {})
    kept = [s for s in (clean_swap(x) for x in swaps[:MAX_SWAPS]) if s]
    if kept:
        entry["brackets"][bracket] = {"swaps": kept, "updated": time.strftime("%Y-%m-%d")}
        entry["name"], entry["last"] = name or entry.get("name", ""), bracket
    else:
        entry["brackets"].pop(bracket, None)
        if entry.get("last") == bracket:
            entry["last"] = next(iter(entry["brackets"]), bracket)
    if entry["brackets"]:
        decks[url] = entry
    else:
        decks.pop(url, None)
    return decks
