"""Every page that crops card art says who drew it and whose it is."""
import io
import json
import os
import tempfile

import app as brew_app
from brewlist import art_credit
from brewlist import brewlist_core as core

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else got)
    if not ok:
        fails.append(name)


ONE, TWO, GONE = ("11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222",
                  "33333333-3333-3333-3333-333333333333")
asked = []


def fake_scryfall(req, timeout=None):
    ids = [i["id"] for i in json.loads(req.data)["identifiers"]]
    asked.append(ids)
    cards = [{"id": ONE, "artist": "Ada <Painter>"}, {"id": TWO, "artist": "Front & Back", "card_faces": [{"artist": "Front"}, {"artist": "Back"}]}]
    return io.BytesIO(json.dumps({"data": [c for c in cards if c["id"] in ids]}).encode())


real_path, real_open = core.PRINTING_INFO_PATH, core.urllib.request.urlopen
with tempfile.TemporaryDirectory() as folder:
    core.PRINTING_INFO_PATH = os.path.join(folder, "printing_info.json")
    core._printing_info_cache.update(mtime=None, data={})
    core.urllib.request.urlopen = fake_scryfall
    try:
        # one saved by an older version has no artist yet and is asked about again
        with open(core.PRINTING_INFO_PATH, "w") as f:
            json.dump({ONE: {"b": "black", "fn": "", "pt": [], "rel": "2020-01-01"}}, f)
        got = core.artists_for([ONE, TWO, GONE, ONE])
        check("names come back, a two-faced card's from its front", got == {ONE: "Ada <Painter>", TWO: "Front"}, got)
        check("asked once, each id once", asked == [[ONE, TWO, GONE]], asked)
        check("and remembered, the unknown one too", core.artists_for([ONE, TWO, GONE]) == got and len(asked) == 1, asked)
        client = brew_app.app.test_client()
        reply = client.post("/art-credits", json={"ids": [ONE, "../etc", 7, TWO]}).get_json()
        check("the page's question is answered, anything that isn't a card id ignored", reply == {"credits": got}, reply)
    finally:
        core.PRINTING_INFO_PATH, core.urllib.request.urlopen = real_path, real_open
        core._printing_info_cache.update(mtime=None, data={})

written = art_credit.line(ONE, "Ada <Painter>")
check("a saved report's own line: artist, escaped, and the copyright", "Ada &lt;Painter&gt;" in written and "&copy; Wizards of the Coast" in written, written)
page = "<body><div style=\"background-image:url('/img/art_crop/front/a/b/x.jpg')\"></div></body>"
check("a page with cropped art gets the script", "/art-credits" in art_credit.add_art_credit(page))
check("a page without any is left alone", art_credit.add_art_credit("<body>hello</body>") == "<body>hello</body>")
client = brew_app.app.test_client()
for where in ("/", "/decks", "/builder"):
    check(f"{where} carries it", "/art-credits" in client.get(where).get_data(as_text=True))

# the card search: a printing you own brings its artist with it, whichever picture is shown
saved = brew_app.artists_in_cache
brew_app.artists_in_cache = lambda: {ONE: "Ada Painter", TWO: "Bo Brush"}
try:
    cards = [{"name": "Twice", "print_ids": [ONE, TWO, ONE]}, {"name": "Unknown", "print_ids": [GONE]}]
    brew_app._add_artists(cards)
finally:
    brew_app.artists_in_cache = saved
check("every printing's artist, once each, and the ids are not sent on", cards == [{"name": "Twice", "artist": "Ada Painter; Bo Brush"},
      {"name": "Unknown", "artist": ""}], cards)
from brewlist.searchsyntax import SEARCH_SYNTAX_JS
check("the search knows a: and artist:", "a: 'artist'" in SEARCH_SYNTAX_JS and "key === 'artist'" in SEARCH_SYNTAX_JS)
check("a name alone finds an artist too", "(c.artist || '')" in client.get("/builder").get_data(as_text=True))

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
