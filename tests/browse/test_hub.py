"""The launch page is a hub: a tile for each part of Brewlist, Setup lives at /setup, and the page script is valid."""
import os
import re
import subprocess
import tempfile

import app as A
from brewlist import hub_page

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


c = A.app.test_client()
page = c.get("/")
html = page.get_data(as_text=True)
check("the home page loads", page.status_code == 200)
for href in ("/decks", "/collection", "/research", "/fastest", "/legalizer"):
    check(f"it has a tile to {href}", f'class="hub-tile' in html and f'href="{href}"' in html)
check("it has the cursor glow layer", 'id="hub-glow"' in html)
check("Setup is its own page now", c.get("/setup").status_code == 200 and "Upload Collection" in c.get("/setup").get_data(as_text=True))
check("the Setup page has the tab row with the gear lit", 'class="site-gear on"' in c.get("/setup").get_data(as_text=True))
check("the wordmark goes home", 'class="wordmark" href="/"' in c.get("/decks").get_data(as_text=True))

scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "hub.js")
    with open(path, "w") as f:
        f.write(hub_page.HUB_SCRIPT)
    done = subprocess.run(["node", "--check", path], capture_output=True, text=True)
check("the hub script has no syntax error", done.returncode == 0, done.stderr[:300])

# the tiles say the right thing with and without a collection
base = {"has_collection": True, "decks": 0, "brews": 0, "list_need": 0}
ready = hub_page.render_hub_page("", "", "", "", {**base, "decks": 61, "brews": 47, "list_need": 3, "collection_line": "Collection: x.csv", "prices_line": "Prices updated 2026-12-16"})
check("a saved-deck count shows", "61 decks saved" in ready and "47 brewed here" in ready)
check("the list count shows", "3 cards on your list" in ready)
check("a ready collection has no setup tile", "first-run" not in ready.split("</style>", 2)[-1])
bare = hub_page.render_hub_page("", "", "", "", {**base, "has_collection": False})
check("no collection puts a glowing setup tile first", bare.split('class="hub-grid">')[1].startswith('<a class="hub-tile first-run" href="/setup"'))
check("and dims the tiles that need a collection", bare.count("hub-tile dim") + bare.count("hub-tile wide dim") >= 3)
check("a deck count of one is singular", "1 deck saved" in hub_page.render_hub_page("", "", "", "", {**base, "decks": 1}))
check("the shared scripts sit inside a script tag, not on the page as text", "shutdown-btn" not in re.sub(r"<script>.*?</script>", "", html, flags=re.S).replace('id="shutdown-btn"', ""))

ids = ["0123abcd-0123-4abc-8def-0123456789ab", "fedcba98-7654-4321-8abc-fedcba987654"]
body = lambda h: h.split("</style>", 2)[-1]
art = hub_page.render_hub_page("", "", "", "", {**base, "art": ids})
check("card art is put behind the first tiles", body(art).count('class="hub-bg"') == 2 and "/img/art_crop/front/0/1/" + ids[0] in art and "/img/art_crop/front/f/e/" + ids[1] in art)
css = hub_page.HUB_STYLE
check("the art is only dimmed: no colour laid over it and no filter on it (Scryfall's rules for card pictures)",
      "hub-tint" not in art and "mix-blend-mode" not in css and "saturate(" not in css and ".hub-bg img.in { opacity:.5; }" in css)
check("the art is framed on the face like the banners (bwFocal on each tile's picture)", "window.bwFocal" in art and "bwFocal.apply(img, m[1])" in art and ".hub-bg img" in art)
check("bwFocal can frame an <img> (object-position) as well as a background", "objectPosition" in __import__("brewlist.focal", fromlist=["x"]).FOCAL_JS)
check("no art means no art layer", 'class="hub-bg"' not in body(ready))
check("an id that isn't a picture id is ignored", 'class="hub-bg"' not in body(hub_page.render_hub_page("", "", "", "", {**base, "art": ["../../x"]})))
with tempfile.TemporaryDirectory() as tmp:
    csv_path = os.path.join(tmp, "c.csv")
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("Name,Scryfall ID\nForest,11111111-1111-4111-8111-111111111111\nSol Ring," + ids[0] + "\nSol Ring," + ids[1] + "\nArcane Signet," + ids[1] + "\nBad Row,nope\n")
    got = hub_page.art_ids(csv_path)
    check("art is drawn from non-basic cards with real ids, one per card", sorted(got) == sorted([ids[0], ids[1]]), got)
    check("a draw never repeats and never asks for more than there is", sorted(hub_page.random_art(csv_path, 5)) == sorted(got))
    check("a missing file draws nothing", hub_page.random_art(os.path.join(tmp, "none.csv"), 5) == [])
    check("each picture's card name is known, spelled as the export has it", hub_page.art_names(csv_path) == {ids[0]: "Sol Ring", ids[1]: "Arcane Signet"}, hub_page.art_names(csv_path))

# hovering a tile names the card in its art, in the artist line
from brewlist import art_credit
named = hub_page.render_hub_page("", "", "", "", {**base, "art": ids, "art_names": {ids[0]: "Kozilek's <Return>"}})
check("a tile carries its card's name", 'data-card="Kozilek&#x27;s &lt;Return&gt;"' in named)
check("a picture with no known name carries none", body(named).count("data-card=") == 1)
check("the artist line starts with it, shown when the line opens on hover",
      "box.getAttribute('data-card')" in art_credit.SCRIPT and "className: 'ac-more', textContent: card" in art_credit.SCRIPT)
check("and there is no second label elsewhere on the tile", "hub-card" not in named)
check("a named tile keeps room under its text for a credit that runs to two lines", ".hub-tile[data-card] { padding-bottom:32px; }" in css)

real = A.random_hub_art, A.hub_art_names, A.flavor_names_in_cache, A.ensure_printing_info_async
A.random_hub_art = lambda path, n: ids
A.hub_art_names = lambda path: {ids[0]: "Pyrohemia", ids[1]: "Sol Ring"}
A.flavor_names_in_cache = lambda: {ids[0]: "Kratos' Rage"}
A.ensure_printing_info_async = lambda wanted, **kw: None
try:
    got_names = A._hub_facts()["art_names"]
finally:
    A.random_hub_art, A.hub_art_names, A.flavor_names_in_cache, A.ensure_printing_info_async = real
check("a printing with another name says both, as the Legalizer does",
      got_names == {ids[0]: "Kratos' Rage (Pyrohemia)", ids[1]: "Sol Ring"}, got_names)
print("FAILURES:", fails if fails else "none")
