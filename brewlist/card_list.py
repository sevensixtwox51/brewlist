"""The Legalizer's card list: cards picked to get hold of, kept on disk so you can come back and mark them off.

One list for every deck. An entry is a card for a deck: {id, name, quantity, deck, deck_url, replaces, replaces_as, status, added}, replaces being the card it takes the place of in that deck ("" when
it isn't a swap), replaces_as the other name that deck's copy of it is printed with ("" when it has its own), and status is
"need" (still to get) or "obtained". The same card wanted by two decks is two entries (so each deck's cards can be marked
off on their own) and one line in an export, with the quantities added up.

Pure logic over a file path: app.py supplies the path and the card names it recognises, and the Legalizer page draws the list.
"""

import re
import threading
import time
import uuid

from .jsonstore import load_wrapped, save_wrapped

STATUSES = ("need", "obtained")
_OLD_STATUSES = {"printed": "obtained", "bought": "obtained"}   # lists saved when the two were marked apart
MAX_QUANTITY = 99
LOCK = threading.Lock()


def _key(name: str, deck: str) -> tuple[str, str]:
    return name.casefold(), deck.casefold()


def load(path: str) -> list[dict]:
    """The saved entries. [] when there is no file; raises ValueError when the file is there but is not a list this module wrote
    (the caller leaves it alone rather than replace someone's list with an empty one)."""
    items = load_wrapped(path, "items", list, "a card list")
    out = []
    for x in items:
        if isinstance(x, dict) and isinstance(x.get("name"), str) and x["name"] and isinstance(x.get("id"), str):
            status = _OLD_STATUSES.get(str(x.get("status")), x.get("status"))
            out.append({"id": x["id"], "name": x["name"], "quantity": _quantity(x.get("quantity")), "deck": str(x.get("deck") or ""),
                        "deck_url": str(x.get("deck_url") or ""), "replaces": str(x.get("replaces") or ""), "replaces_as": str(x.get("replaces_as") or ""), "status": status if status in STATUSES else "need",
                        "added": str(x.get("added") or "")})
    return out


def save(path: str, items: list[dict]) -> None:
    save_wrapped(path, "items", items)


def _quantity(value) -> int:
    try:
        return max(1, min(MAX_QUANTITY, int(value)))
    except (TypeError, ValueError):
        return 1


def add(items: list[dict], cards: list[dict], deck: str = "", deck_url: str = "") -> tuple[list[dict], int]:
    """Puts cards ({name, quantity, replaces}) on the list for a deck. A card already listed for that deck is left as it is (a mark you made
    stays) unless more copies are asked for. Returns the new list and how many entries were new."""
    items = [dict(x) for x in items]
    have = {_key(x["name"], x["deck"]): x for x in items}
    new = 0
    for c in cards:
        name, qty = str(c.get("name") or "").strip(), _quantity(c.get("quantity"))
        if not name:
            continue
        found = have.get(_key(name, deck))
        replaces = str(c.get("replaces") or "").strip()
        replaces_as = str(c.get("replaces_as") or "").strip()[:100] if replaces else ""
        if found:
            found["quantity"] = max(found["quantity"], qty)
            if replaces and not found.get("replaces"):
                found["replaces"], found["replaces_as"] = replaces, replaces_as
            continue
        entry = {"id": uuid.uuid4().hex[:12], "name": name, "quantity": qty, "deck": deck, "deck_url": deck_url, "replaces": replaces, "replaces_as": replaces_as, "status": "need",
                 "added": time.strftime("%Y-%m-%d")}
        items.append(entry)
        have[_key(name, deck)] = entry
        new += 1
    return items, new


def name_replaced(items: list[dict], deck_url: str, printed: dict[str, str]) -> list[dict]:
    """The entries for one deck, told what its copies of the replaced cards are printed as ({card name: printed name})."""
    return [{**x, "replaces_as": printed.get(x["replaces"], "")} if x["deck_url"] == deck_url and x["replaces"] else dict(x) for x in items]


def set_status(items: list[dict], ids: list[str], status: str) -> list[dict]:
    if status not in STATUSES:
        raise ValueError("status must be need or obtained")
    wanted = set(ids)
    return [{**x, "status": status} if x["id"] in wanted else dict(x) for x in items]


def set_quantity(items: list[dict], entry_id: str, quantity) -> list[dict]:
    return [{**x, "quantity": _quantity(quantity)} if x["id"] == entry_id else dict(x) for x in items]


def remove(items: list[dict], ids: list[str]) -> list[dict]:
    gone = set(ids)
    return [dict(x) for x in items if x["id"] not in gone]


def parse_lines(text: str) -> list[dict]:
    """"2 Sol Ring" / "2x Sol Ring" / "Sol Ring" lines (a set code and number after the name, as a deck export has, are dropped)."""
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("//", "#")):
            continue
        m = re.match(r"^(\d+)\s*x?\s+(.+)$", line, re.I)
        qty, name = (int(m.group(1)), m.group(2)) if m else (1, line)
        name = re.sub(r"\s*\([A-Za-z0-9]{2,6}\)\s*\S*\s*(\*[A-Za-z]\*)?$", "", name).strip()
        if name:
            out.append({"name": name, "quantity": qty})
    return out


def shown(items: list[dict], status: str = "need", deck: str | None = None) -> list[dict]:
    """The entries a view or an export covers: a status ("need", "obtained" or "all") and a deck (None is every deck)."""
    return [x for x in items if (status == "all" or x["status"] == status) and (deck is None or x["deck"] == deck)]


def export_text(entries: list[dict], keep_whole: frozenset | set = frozenset()) -> str:
    """One "2 Sol Ring" line for each card, copies added up across decks, in name order. A two-faced card is written as its front
    face (bulk-entry boxes read that); names in keep_whole (lower case: split cards) keep both halves."""
    total: dict[str, list] = {}
    for x in entries:
        at = total.setdefault(x["name"].casefold(), [x["name"], 0])
        at[1] += x["quantity"]
    lines = []
    for name, qty in sorted(total.values(), key=lambda v: v[0].casefold()):
        lines.append(f"{qty} {name.split(' // ')[0] if ' // ' in name and name.casefold() not in keep_whole else name}")
    return "\n".join(lines)


def counts(items: list[dict]) -> dict:
    out = {"need": 0, "obtained": 0}
    for x in items:
        out[x["status"]] += x["quantity"]
    return out
