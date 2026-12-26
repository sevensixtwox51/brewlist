"""Find a commander: filters for colors, what one costs to get, and how much of its deck you could build."""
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
from brewlist import brewlist_core, research  # noqa: E402

# ---------- what the server sends ----------
rows = [{"name": "Mine", "scryfall_id": "m", "color_identity": ["U"], "print": {"offers": [["MP", 9.0, "https://m.example/mine"]]}},
        {"name": "Sold", "scryfall_id": "s", "color_identity": ["B"], "print": {"offers": [["TCGP", 4.0, "https://t.example/s"], ["MP", 3.0, "https://m.example/s"]]}},
        {"name": "Unsold", "scryfall_id": "u", "color_identity": [], "print": {"offers": []}}]
real = research._commander_rows, brewlist_core.active_price_stores, research._ranks
research._commander_rows = lambda: rows
research._ranks = lambda: {}
brewlist_core.active_price_stores = lambda: ["TCGP", "MP"]   # not whatever is ticked on this computer
try:
    mine, sold, unsold = research.commander_list({"mine": "m1"})
    check("a commander you don't own carries its price and stores, cheapest first",
          sold.get("price") == 3.0 and [o["label"] for o in sold.get("offers", [])] == ["ManaPool", "TCGplayer"], sold)
    check("one you own is not sold to you", "price" not in mine and "offers" not in mine, mine)
    check("one no store lists has no price", unsold.get("price") is None and not unsold.get("offers"), unsold)
    by_name = research.search_commanders("sold", {})
    check("a search by name carries the price too", any(c.get("price") == 3.0 for c in by_name), by_name)
finally:
    research._commander_rows, brewlist_core.active_price_stores, research._ranks = real

listed = [{"name": "Mine", "key": "mine", "owned": True}, {"name": "Also Mine", "key": "also mine", "owned": True},
          {"name": "Front // Back", "key": "front", "owned": True}, {"name": "Theirs", "key": "theirs", "owned": False}]
real_app = A.commander_list, A._owned_print_ids, A._display_scores, A._SCORES_JOB["running"]
A.commander_list = lambda owned_ids, window="2years": [dict(c) for c in listed]
A._owned_print_ids = lambda: {}
A._display_scores = lambda: ({"mine": {"pct": 87}, "front": {"pct": 40}, "theirs": {"pct": 99}}, None)
try:
    client = A.app.test_client()
    d = client.get("/research/all").get_json()
    got = {c["name"]: c.get("build") for c in d["commanders"]}
    check("an owned, scored commander says how much you could build", got == {"Mine": 87, "Also Mine": None, "Front // Back": 40, "Theirs": None}, got)
    check("the answer says whether scoring is still running", d.get("scoring") is False, d.get("scoring"))
    A._SCORES_JOB["running"] = True
    check("while it runs it says so", client.get("/research/all").get_json().get("scoring") is True)
finally:
    A.commander_list, A._owned_print_ids, A._display_scores, A._SCORES_JOB["running"] = real_app

# ---------- the page ----------
page = A.app.test_client().get("/research").get_data(as_text=True)
for what, mark in (("the six color gems", 'id="rs-colors"'), ("the Exact colors box", 'id="rs-exact"'), ("the price choice", 'id="rs-price"'),
                   ("the can-build choice", 'id="rs-build"')):
    check("the page has " + what, mark in page)
check("the gems are styled as the builder's are", ".color-pip.on {" in page and ".color-pip img {" in page)
check("the Deck Builder still gets the gem styles", ".color-pip.on {" in A.PAGE_STYLE and ".color-pip.must {" in A.BUILDER_STYLE)

node = shutil.which("node")
if not node:
    print("skip  node is not installed")
else:
    fns = "".join(m.group(0) + "\n" for name in ("passesFilters", "tokenPills", "buyOffers", "buyPills", "tileHtml")
                  for m in [re.search(r"^function " + name + r"\(.*?^}$", page, re.S | re.M)] if m)
    stubs = ("const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/\"/g, '&quot;').replace(/</g, '&lt;');\nconst escapeHtml = esc;\n"
             "const money = (n) => '$' + n.toFixed(2); const fmt = String; const cpStar = () => ''; const icons = () => ''; const cardPic = () => '';\n"
             "const windowEl = { value: '2years' }; const WINDOW_LABEL = { '2years': 'past 2 years' };\n")
    cards = {"dimir": {"color_identity": ["U", "B"]}, "blue": {"color_identity": ["U"]}, "none": {"color_identity": []}, "esper": {"color_identity": ["W", "U", "B"]}}
    off = {"colors": [], "colorless": False, "exact": True, "under": 0, "build": 0}
    colors = {"nothing picked": {}, "exact UB": {"colors": ["U", "B"]}, "within UB": {"colors": ["U", "B"], "exact": False},
              "colorless": {"colorless": True}, "exact UB or colorless": {"colors": ["U", "B"], "colorless": True}}
    money_cards = {"mine": {"owned": True, "build": 87}, "cheap": {"owned": False, "price": 4.99}, "edge": {"owned": False, "price": 5},
                   "unpriced": {"owned": False, "price": None}, "weak": {"owned": True, "build": 40}, "unscored": {"owned": True}}
    mp = {"label": "ManaPool", "price": 3, "url": "https://m.example/a"}
    tiles = [{"name": "A", "id": "1", "owned": False, "price": 3, "offers": [mp]},
             {"name": "B", "id": "2", "owned": False, "price": 3, "offers": [mp], "artist": "Someone"},
             {"name": "C", "id": "3", "owned": False, "price": None},
             {"name": "D", "id": "4", "owned": True, "build": 87}]
    script = stubs + fns + (
        "const cards = %s, colors = %s, money_cards = %s, off = %s, tiles = %s;\n"
        "const pass = (set, f) => Object.keys(set).filter((k) => passesFilters(set[k], Object.assign({}, off, f)));\n"
        "console.log(JSON.stringify({ colors: Object.fromEntries(Object.entries(colors).map(([k, f]) => [k, pass(cards, f)])),\n"
        "  under: pass(money_cards, { under: 5 }), build: pass(money_cards, { build: 50 }),\n"
        "  tiles: tiles.map((t) => tileHtml(t)), withBuild: tileHtml(tiles[3], true) }));"
    ) % tuple(json.dumps(x) for x in (cards, colors, money_cards, off, tiles))
    run = subprocess.run([node, "-e", script], capture_output=True, text=True)
    out = json.loads(run.stdout) if run.returncode == 0 else None
    check("the filters can be run", out is not None, run.stderr[-600:])
    if out:
        c = out["colors"]
        check("no color picked shows every commander", c["nothing picked"] == ["dimir", "blue", "none", "esper"], c)
        check("exact colors means those colors and no others", c["exact UB"] == ["dimir"], c)
        check("unticked, anything that fits inside them", c["within UB"] == ["dimir", "blue", "none"], c)
        check("the colorless gem alone shows colorless commanders", c["colorless"] == ["none"], c)
        check("the colorless gem adds them to the picked colors", c["exact UB or colorless"] == ["dimir", "none"], c)
        check("under $5 keeps the ones you own and the cheaper ones", out["under"] == ["mine", "cheap", "weak", "unscored"], out["under"])
        check("can build 50%+ keeps only scored ones you own that reach it", out["build"] == ["mine"], out["build"])
        a, b, c_, d = out["tiles"]
        check("a commander you don't own has the store pill", ">MP $3.00</a>" in a and "the printing shown" in a, a)
        check("under an artist's picture the price is said to be the usual printing's", "usual printing" in b, b)
        check("no price is said so", "no price found" in c_, c_)
        check("one you own is not sold to you", "tk-pill" not in d and "no price" not in d, d)
        check("the build share shows when that filter is on, and not otherwise", "87%" in out["withBuild"] and "87%" not in d, out["withBuild"])
check("a store pill does not also pick the commander", "closest('a')" in page)

print("FAILURES:", failures or "none")
sys.exit(1 if failures else 0)
