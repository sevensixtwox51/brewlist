"""The lightbox's "Other printings": what is kept of Scryfall's answer, how it is cached, and the route."""
import io
import json
import os
import tempfile
import urllib.error

import app as brew_app
from brewlist import printings

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else got)
    if not ok:
        fails.append(name)


def card(cid, **more):
    return {"id": cid, "set": "abc", "set_name": "A Set", "collector_number": "7", "released_at": "2020-05-01", "finishes": ["nonfoil", "foil"],
            "prices": {"usd": "1.50", "usd_foil": None}, "purchase_uris": {"tcgplayer": "https://tcg.example/7"}, **more}


x = printings.trim(card("one", promo_types=["surgefoil"]))
check("a printing is trimmed to what is shown, a price for each finish it comes in", x == {"id": "one", "set": "ABC", "set_name": "A Set", "n": "7", "year": "2020",
      "prices": {"0": 1.5, "1": None}, "surge": True, "url": "https://tcg.example/7"}, x)
check("gold border, digital, oversized and memorabilia are left out", all(printings.trim(card("x", **bad)) is None for bad in
      ({"border_color": "gold"}, {"digital": True}, {"oversized": True}, {"set_type": "memorabilia"})))
check("a link that isn't https is dropped", printings.trim(card("y", purchase_uris={"tcgplayer": "javascript:alert(1)"}))["url"] == "")

asked = []


def answer(pages):
    def urlopen(req, timeout):
        asked.append(req.full_url)
        page = pages.pop(0)
        if isinstance(page, Exception):
            raise page
        return io.BytesIO(json.dumps(page).encode())
    return urlopen


printings.GAP = 0
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "printings_cache.json")
    got = printings.fetch('Sol "Ring"', path, answer([{"data": [card("a")], "has_more": True, "next_page": "https://api.example/2", "total_cards": 3},
                                                      {"data": [card("b", digital=True)], "has_more": True, "next_page": "https://api.example/3"}]))
    check("two pages at most, with a count of what is not listed", [p["id"] for p in got["printings"]] == ["a"] and got["more"] == 1 and len(asked) == 2, (got, asked))
    check("the name is asked for exactly, its quotes dropped", "%21%22Sol+Ring%22+game%3Apaper" in asked[0], asked[0])
    again = printings.fetch('Sol "Ring"', path, answer([]))
    check("the answer is kept, so it is not asked again", again == got and len(asked) == 2)
    nothing = printings.fetch("Nothing", path, answer([urllib.error.HTTPError("u", 404, "", {}, None)]))
    check("Scryfall's 404 is no printings", nothing == {"printings": [], "more": 0}, nothing)
    try:
        printings.fetch("Offline", path, answer([OSError("down")])); failed = ""
    except LookupError as e:
        failed = str(e)
    check("no connection is said so, and not cached", failed == "Couldn't reach Scryfall." and "offline" not in json.load(open(path)), failed)

real, client = printings.fetch, brew_app.app.test_client()
brew_app.gameplay_data_in_index = lambda: {"sol ring": {"name": "Sol Ring"}}
seen = []
printings.fetch = lambda name, path: seen.append(name) or {"printings": [], "more": 0}
try:
    check("the route looks up a card the database knows, by its real name", client.get("/cards/printings?name=sol%20ring").status_code == 200 and seen == ["Sol Ring"], seen)
    check("and nothing else is sent to Scryfall", client.get("/cards/printings?name=not%20a%20card").status_code == 404 and len(seen) == 1)
finally:
    printings.fetch = real
page = client.get("/collection").get_data(as_text=True)
check("the lightbox has the section", "br-optoggle" in page and "/cards/printings" in page)

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
