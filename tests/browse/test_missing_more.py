"""Collection's "popular cards you don't own" lists load more, and their search box looks through the whole list."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


import app as A  # noqa: E402
from brewlist import collection_insights as I  # noqa: E402

pool = [{"name": f"Card {i:03}", "scryfall_id": f"s{i}", "type_line": "Creature — Elf" if i % 50 == 0 else "Artifact", "edhrec_rank": i + 1,
         "print": {"set": "abc", "offers": [["MP", 1.0, "https://m.example/a"]]}} for i in range(150)]
before = dict(I._cache)
I._cache.update(missing={"color:W": pool})
try:
    first = I.missing_for("color:W") or []
    check("the first look is sixty, most popular first", [c["name"] for c in first[:2]] == ["Card 000", "Card 001"] and len(first) == 60, len(first))
    page = I.missing_page("color:W", 60) if hasattr(I, "missing_page") else None
    cards, total = page or ([], 0)
    check("the next sixty follow on, with the full count", [cards[0]["name"] if cards else None, len(cards), total] == ["Card 060", 60, 150], (len(cards), total))
    cards, total = (I.missing_page("color:W", 120) if page else ([], 0))
    check("the last ones", len(cards) == 30 and total == 150, (len(cards), total))
    cards, total = (I.missing_page("color:W", 0, "elf") if page else ([], 0))
    check("a search looks through all of them, not the sixty on screen", total == 3 and [c["name"] for c in cards] == ["Card 000", "Card 050", "Card 100"], (total, cards[:1]))
    check("a key with nothing behind it", page is not None and I.missing_page("color:X", 0) is None)

    real = A.get_insights, A.COLLECTION_PATH
    A.get_insights, A.COLLECTION_PATH = (lambda *a: {}), __file__
    try:
        d = A.app.test_client().get("/collection/cards?key=color:W&missing=1&from=120&q=").get_json()
    finally:
        A.get_insights, A.COLLECTION_PATH = real
    check("the page is told how many there are", d.get("total") == 150 and len(d.get("cards", [])) == 30, (d.get("total"), len(d.get("cards", []))))
finally:
    I._cache.clear()
    I._cache.update(before)

html = A.app.test_client().get("/collection").get_data(as_text=True)
check("the list has the show-more button", 'data-more="missing"' in html)
check("and asks for the next ones", "&missing=1&from=" in html)

print("FAILURES:", failures or "none")
sys.exit(1 if failures else 0)
