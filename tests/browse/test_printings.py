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

# who painted which commander
from brewlist import research

painted = [{"data": [card("p1", name="Teysa // Back", artist="Karla Ortiz"), card("p2", name="Other", artist="Viktor Titov"),
                     card("p3", name="Gone", artist="Karla Ortiz", digital=True), card("p4", name="Teysa // Back", artist="Karla Ortiz"),
                     card("p5", name="Two Faces", card_faces=[{"artist": "Someone"}, {"artist": "Rébecca Guay"}])], "has_more": False}]
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "printings_cache.json")
    del asked[:]
    got = printings.commanders_by_artist(["ortiz"], path, urlopen=answer(list(painted)))
    check("only cards whose artist really matches, the newest printing of each", got == {"teysa": {"id": "p1", "artist": "Karla Ortiz"}}, got)
    check("asked as commanders by artist", "is%3Acommander" in asked[0] and "a%3A%22ortiz%22" in asked[0], asked[0])
    check("kept for next time", printings.commanders_by_artist(["ortiz"], path, urlopen=answer([])) == got and len(asked) == 1)
    got = printings.commanders_by_artist(["rebecca"], path, urlopen=answer(list(painted)))
    check("accents don't matter, and a back face's artist counts", got == {"two faces": {"id": "p5", "artist": "Rébecca Guay"}}, got)
    check("a word not marked as an artist must start one of the artist's words", printings.commanders_by_artist(["rtiz"], path, word_starts=True, urlopen=answer(list(painted))) == {})
    check("nothing is asked for one letter or symbols alone", printings.commanders_by_artist(["a", '"'], path, urlopen=answer([])) == {})

rows = [{"name": "Teysa Karlov", "type_line": "Legendary Creature", "scryfall_id": "own"}, {"name": "Krenko, Mob Boss", "type_line": "Legendary Creature", "scryfall_id": "k"}]
research._commander_rows, research._ranks = (lambda: rows), (lambda: {})
by = {"teysa karlov": {"id": "art1", "artist": "Karla Ortiz"}, "krenko, mob boss": {"id": "art2", "artist": "Karla Ortiz"}}
got = research.painted_commanders(by, {})
check("painted commanders show the artist's printing", sorted((c["name"], c["id"]) for c in got) == [("Krenko, Mob Boss", "art2"), ("Teysa Karlov", "art1")], got)
listed = research.commander_list({"teysa karlov": "mine"})
check("the list for coded searches carries what the codes read", listed[0]["key"] == "teysa karlov" and listed[0]["owned"] and listed[0]["id"] == "mine"
      and set(listed[0]) >= {"type_line", "oracle", "cost", "cmc", "color_identity", "rank"}, listed[0])

del asked[:]
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "printings_cache.json")
    got = printings.commanders_in_set("MH3", path, urlopen=answer([{"data": [card("s1", name="Teysa // Back"), card("s2", name="Gone", digital=True)], "has_more": False}]))
    check("a set's commanders, each with its printing there", got == {"teysa": {"id": "s1"}} and "s%3Amh3" in asked[0], (got, asked))
    check("only a set code is sent", printings.commanders_in_set('x" or a:', path, urlopen=answer([])) == {} and len(asked) == 1)
    got = printings.commanders_in_set("ltr", path, urlopen=answer([{"data": [card("e1", name="Éowyn // Back")], "has_more": False}]))
    check("front names are normalized the way the app's own are (no accents)", got == {"eowyn": {"id": "e1"}}, got)

# typing while offline, one slow lookup, and the cache's two limits
import threading

del asked[:]
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "printings_cache.json")
    for _ in range(3):
        try:
            printings.commanders_in_set("zzz", path, urlopen=answer([OSError("down")])); failed = ""
        except LookupError as e:
            failed = str(e)
    check("a lookup that failed is not asked again straight away", failed == "Couldn't reach Scryfall." and len(asked) == 1, (failed, asked))
    printings._failed.clear()
    check("but is asked again later", printings.commanders_in_set("zzz", path, urlopen=answer([{"data": [], "has_more": False}])) == {} and len(asked) == 2)

    release, started = threading.Event(), threading.Event()

    def slow(req, timeout):
        started.set()
        release.wait(5)
        return io.BytesIO(json.dumps({"data": [card("s1", name="Slow")], "has_more": False}).encode())

    out = {}
    worker = threading.Thread(target=lambda: out.setdefault("slow", printings.commanders_in_set("slo", path, urlopen=slow)))
    worker.start()
    started.wait(5)
    quick = {}
    other = threading.Thread(target=lambda: quick.setdefault("by", printings.commanders_in_set("qck", path, urlopen=answer([{"data": [card("q1", name="Quick")], "has_more": False}]))))
    other.start(); other.join(3)
    check("a slow lookup does not hold up a different one", not other.is_alive() and quick.get("by") == {"quick": {"id": "q1"}}, quick)
    same = threading.Thread(target=lambda: out.setdefault("same", printings.commanders_in_set("slo", path, urlopen=answer([]))))
    same.start()
    release.set(); worker.join(5); same.join(5)
    check("asking for the same thing meanwhile waits for it, not a second Scryfall call", out.get("slow") == out.get("same") == {"slow": {"id": "s1"}}, out)

    printings.KEEP_LOOKUPS = 2
    try:
        printings.fetch("Keep Me", path, answer([{"data": [card("k")], "has_more": False}]))
        for code in ("aa1", "aa2", "aa3"):
            printings.commanders_in_set(code, path, urlopen=answer([{"data": [], "has_more": False}]))
    finally:
        printings.KEEP_LOOKUPS = 100
    kept = json.load(open(path))
    check("set and artist lookups are capped on their own, so typing doesn't push a card's printings out",
          "keep me" in kept and sorted(k for k in kept if k.startswith("set:")) == ["set:aa2", "set:aa3"], sorted(kept))

asked_by = []
brew_app.printings.commanders_by_artist = lambda words, path, word_starts=False: asked_by.append((words, word_starts)) or by
brew_app.printings.commanders_in_set = lambda code, path: {"teysa karlov": {"id": "s1"}}
brew_app.search_commanders = lambda *a, **k: []
client.get("/research/search?q=karla%20ortiz&by=artist")
check("plain words are tried as an artist, whole words from the start", asked_by[-1] == (["karla", "ortiz"], True), asked_by)
check("two letters are not worth asking about", client.get("/research/search?q=ka").get_json()["artist"] is False)
check("an artist code is looked up as typed", client.get("/research/printed?artist=ortiz").get_json() == {"by": by} and asked_by[-1] == (["ortiz"], False), asked_by)
check("a set code is looked up", client.get("/research/printed?set=mh3").get_json() == {"by": {"teysa karlov": {"id": "s1"}}})
check("the whole list is served", [c["name"] for c in client.get("/research/all").get_json()["commanders"]] == ["Teysa Karlov", "Krenko, Mob Boss"])
page = client.get("/research").get_data(as_text=True)
check("the research box reads search codes", "bwSearch.compile(text" in page and "bwSearch.help(document.getElementById('rs-search'))" in page)

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
