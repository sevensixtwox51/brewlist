"""Commander research: a card you don't own says where to buy it, not just what it costs."""
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


import app as A  # noqa: E402
from brewlist import brewlist_core, matchups  # noqa: E402

pictured = {"print": {"offers": [["TCGP", 4.0, "https://t.example/a"], ["MP", 3.0, "https://m.example/a"]]}, "scryfall_id": "p1"}
real = matchups.gameplay_data_in_index, matchups.prices_data_in_index, matchups._load_prints, matchups._fetch_default_prints
real_stores = brewlist_core.active_price_stores
brewlist_core.active_price_stores = lambda: ["TCGP", "CK", "MP"]   # not whatever is ticked on this computer
matchups.gameplay_data_in_index = lambda: {"pictured card": pictured}
matchups.prices_data_in_index = lambda: {"old card": {"nonfoil": [["CK", 2.0, "https://c.example/b"]]}}
matchups._load_prints = lambda: {"old card": "p2", "priceless": "p3"}
matchups._fetch_default_prints = lambda names: {}
try:
    result = {"cards": [{"name": n, "id": "x"} for n in ("Pictured Card", "Old Card", "Priceless", "Mine")]}
    matchups._use_best_printings(result, {"mine": "m1"})
    a, b, c, d = result["cards"]
    check("the card pictured carries its cheapest store and link", (a.get("price"), a.get("store"), a.get("url")) == (3.0, "ManaPool", "https://m.example/a"), a)
    check("a card priced the old way does too", (b.get("price"), b.get("store"), b.get("url")) == (2.0, "Card Kingdom", "https://c.example/b"), b)
    check("a card no store lists has no link", c.get("price") is None and not c.get("url"), c)
    check("a card you own is not sold to you", "url" not in d and "price" not in d, d)
finally:
    matchups.gameplay_data_in_index, matchups.prices_data_in_index, matchups._load_prints, matchups._fetch_default_prints = real
    brewlist_core.active_price_stores = real_stores

page = A.app.test_client().get("/research").get_data(as_text=True)
node = shutil.which("node")
if not node:
    print("skip  node is not installed")
else:
    esc = "const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/\"/g, '&quot;').replace(/</g, '&lt;');\n"
    fns = "".join(m.group(0) + "\n" for name in ("buyLink", "cardTile") for m in [re.search(r"^function " + name + r"\(.*?^}$", page, re.S | re.M)] if m)
    stubs = esc + "const money = (n) => '$' + n.toFixed(2); const cpStar = () => ''; let seen; const cardPic = (id, o) => { seen = o.info; return ''; };\n"
    cards = [{"name": "A", "id": "1", "inclusion": 50, "price": 3, "store": "ManaPool", "url": "https://m.example/a"},
             {"name": "B", "id": "2", "inclusion": 50, "price": 2, "store": "Card Kingdom", "url": "javascript:alert(1)"},
             {"name": "C", "id": "3", "inclusion": 50, "price": None}]
    script = stubs + fns + "console.log(JSON.stringify(" + json.dumps(cards) + ".map((c) => ({ html: cardTile(c, true), offer: seen.offer }))));"
    run = subprocess.run([node, "-e", script], capture_output=True, text=True)
    out = json.loads(run.stdout) if run.returncode == 0 else None
    check("the tiles can be drawn", out is not None, run.stderr[-600:])
    if out:
        a, b, c = out
        check("a missing card links to the store, opening apart", 'href="https://m.example/a"' in a["html"] and 'target="_blank"' in a["html"] and "ManaPool" in a["html"], a["html"])
        check("the enlarged card gets the same link", a["offer"] == {"price": 3, "store": "ManaPool", "url": "https://m.example/a"}, a["offer"])
        check("an address that is not https is never linked", "href=" not in b["html"] and "$2.00" in b["html"], b["html"])
        check("no price, no link", "href=" not in c["html"] and "no price found" in c["html"], c["html"])
check("the commander's To buy box links too", "buyLink(c, 'Buy at ')" in page)

print("FAILURES:", failures or "none")
sys.exit(1 if failures else 0)
