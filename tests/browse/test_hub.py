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
print("FAILURES:", fails if fails else "none")
