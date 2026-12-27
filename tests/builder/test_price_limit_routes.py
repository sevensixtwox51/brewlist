"""The price limit through the builder's own routes: suggest, the step-by-step lists, swaps and saving, with a made-up
collection of real red cards."""
import csv
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import app as A  # noqa: E402
from brewlist import brewlist_core as core  # noqa: E402
from brewlist import deck_builder  # noqa: E402
from brewlist import price_limit as pl  # noqa: E402
from brewlist.deck_builder import brew_to_card_entries  # noqa: E402

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


gameplay = core.gameplay_data_in_index()
prices = core.scryfall_prices_in_index()
red = sorted((c for c in gameplay.values() if set(c.get("color_identity") or []) <= {"R"} and c.get("scryfall_id") in prices
              and c.get("edhrec_rank") and "Basic" not in (c.get("type_line") or "") and (c.get("legalities") or {}).get("commander") == "Legal"),
             key=lambda c: c["edhrec_rank"])
red = red[:150] + [c for c in red if c["edhrec_rank"] > 1500][:70]
tmp = tempfile.mkdtemp()
collection = os.path.join(tmp, "collection.csv")
with open(collection, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Name", "Set code", "Collector number", "Foil", "Quantity", "Scryfall ID", "Purchase price"])
    for c in red:
        w.writerow([c["name"], "tst", "1", "normal", 1, c["scryfall_id"], "999"])   # a purchase price that must not matter
    mountain = gameplay["mountain"]
    w.writerow(["Mountain", "tst", "1", "normal", 3, mountain["scryfall_id"], "999"])
    dearer = max(prices, key=lambda sid: float(prices[sid].get("usd") or 0) if float(prices[sid].get("usd") or 0) <= 4 else 0)
    w.writerow(["Mountain", "tst", "2", "normal", 60, dearer, "999"])
A.COLLECTION_PATH = collection
A.PROJECTS_DIR = os.path.join(tmp, "projects")
os.makedirs(A.PROJECTS_DIR)
client = A.app.test_client()

krenko = gameplay["krenko, mob boss"]
commander = {"name": "Krenko, Mob Boss", "type_line": krenko["type_line"], "scryfall_id": krenko["scryfall_id"], "color_identity": ["R"]}
body = {"commander": commander, "cards": [], "intended_bracket": "", "target_format": "standard"}
live = pl.Prices(core.load_collection(collection), prices, core.prices_data_in_index())


def total_of(picks, commander_counts=True):
    cards = [{"name": p["name"], "quantity": p.get("quantity", 1), "scryfall_id": p.get("scryfall_id"), "type_line": p.get("type_line", "")} for p in picks]
    return live.deck_cost(brew_to_card_entries({"commander": commander if commander_counts else None, "cards": cards}))[0]


def count(picks):
    return sum(p.get("quantity", 1) for p in picks)


plain = client.post("/builder/suggest", json=body).get_json()
check("with no limit the reply has no price note", "suggestions" in plain and not plain.get("price_limit"), list(plain))
free_total = total_of(plain["suggestions"])

capped = client.post("/builder/suggest", json=dict(body, price_limit={"card": 2})).get_json()
picks = capped["suggestions"]
over = [(p["name"], p.get("price")) for p in picks if "Basic" not in p["type_line"] and (p.get("price") is None or p["price"] > 2)]
check("a per-card limit: nothing suggested costs more", picks and not over, over)
check("...the deck is still filled", count(picks) == count(plain["suggestions"]), (count(picks), count(plain["suggestions"])))
check("every suggestion says what it costs", all(isinstance(p.get("price"), float) for p in picks), [p["name"] for p in picks if p.get("price") is None])

target = round(free_total * 0.35, 2)
fitted = client.post("/builder/suggest", json=dict(body, price_limit={"total": target})).get_json()
note = fitted.get("price_limit") or {}
check("a total limit: the whole deck fits under it", total_of(fitted["suggestions"]) <= target + 0.005, (total_of(fitted["suggestions"]), target, free_total))
check("...filled", count(fitted["suggestions"]) >= count(plain["suggestions"]) - 2, (count(fitted["suggestions"]), count(plain["suggestions"])))
check("...spending most of it", total_of(fitted["suggestions"]) >= target * 0.6, (total_of(fitted["suggestions"]), target))
check("...and the reply says what it came to", abs(note.get("cost", -1) - total_of(fitted["suggestions"])) < 0.01 and note.get("over") == 0
      and note.get("total") == target, note)

apart = client.post("/builder/suggest", json=dict(body, price_limit={"total": target, "commander": False})).get_json()
check("the commander can be left out of the total", apart["price_limit"]["commander"] is False
      and abs(apart["price_limit"]["cost"] - total_of(apart["suggestions"], False)) < 0.01, apart["price_limit"])

low = client.post("/builder/suggest", json=dict(body, price_limit={"total": 0.5})).get_json()
check("a total that can't be met says by how much", low["price_limit"]["over"] > 0 and low["suggestions"], low.get("price_limit"))

pools = client.post("/builder/suggest-pools", json=dict(body, price_limit={"card": 3, "total": target})).get_json()
every = [c for s in pools["steps"] for k in ("picks", "alternates", "unowned_alternates") for c in s[k]]
basics = [b for s in pools["steps"] for b in s.get("basics", [])]
check("step by step: every card shown is within the per-card limit and priced",
      every and all(isinstance(c.get("price"), float) and c["price"] <= 3 for c in every), [(c["name"], c.get("price")) for c in every if not c.get("price") or c["price"] > 3][:5])
check("...basic lands are priced too", basics and all(isinstance(b.get("price"), float) for b in basics), basics[:1])
chosen = [c for s in pools["steps"] for c in s["picks"]]
# the page's footer: what is in the deck, plus what is ticked, each at the count ticked
footer = pools["price_limit"]["held"] + sum(c["costs"][c.get("quantity", 1)] if c.get("costs") else c["price"] * c.get("quantity", 1)
                                             for c in chosen if c.get("basis") != "basic")
footer += sum((b.get("costs") or [b["price"] * n for n in range(b["owned_quantity"] + 1)])[b["quantity"]] for b in basics)
check("...and the footer's sum is what the server counted, fancier basic copies included", abs(footer - pools["price_limit"]["cost"]) < 0.02,
      (round(footer, 2), pools["price_limit"]["cost"], [(b["quantity"], b["price"]) for b in basics]))
check("...and there are dearer cards to choose than the ones picked", pools["price_limit"]["total"] == target
      and sum(len(s["alternates"]) for s in pools["steps"]) > 0 and chosen, pools.get("price_limit"))

deck = [{"name": p["name"], "quantity": p.get("quantity", 1), "scryfall_id": p.get("scryfall_id"), "type_line": p["type_line"],
         "category": p["category"], "color_identity": p["color_identity"]} for p in picks]
swap_from = next(c for c in deck if "Creature" in c["type_line"])
swaps = client.post("/builder/replace", json=dict(body, cards=deck, card_name=swap_from["name"], category=swap_from["category"],
                                                  price_limit={"card": 1})).get_json()["replacements"]
check("swaps offered for a card obey the limit and show a price", all(isinstance(r.get("price"), float) and r["price"] <= 1 for r in swaps),
      [(r["name"], r.get("price")) for r in swaps][:5])

saved = client.post("/builder/save", json=dict(body, deck_name="Budget", cards=deck, price_limit={"card": 2, "total": 90, "commander": False})).get_json()
page = A.render_builder_page(saved["deck_id"])
check("the limit is saved with the deck", '"price_limit": {"card": 2, "total": 90, "commander": false}' in page)
check("a new deck starts with the limit off", '"price_limit": {"card": null, "total": null, "commander": true}' in A.render_builder_page())

# --- a widely played staple is never slot filler -------------------------
rank = lambda name: (gameplay.get(core.normalize_name(name)) or {}).get("edhrec_rank") or 10**9
filler_names = [p["name"] for p in plain["suggestions"] if p["basis"] == "filler"]
check("none of the 500 most played cards is called slot filler", filler_names and all(rank(n) > 500 for n in filler_names),
      [(n, rank(n)) for n in filler_names if rank(n) <= 500])
staples = [p for p in plain["suggestions"] if p["basis"] == "staple"]
check("...those are marked staples, and say so", staples and all(rank(p["name"]) <= 500 and "staple" in p["reason"] for p in staples),
      [(p["name"], p["reason"]) for p in staples][:3])
swaps = client.post("/builder/suggest", json=dict(body, price_limit={"card": 50})).get_json()["suggestions"]
stood_in = [p["instead_of"] for p in swaps if p.get("instead_of")]
check("...and none is swapped out to buy something else", stood_in and all(rank(n) > 500 for n in stood_in), [(n, rank(n)) for n in stood_in if rank(n) <= 500])
check("the line: Sign in Blood is a staple, Tezzeret's Gambit is not", deck_builder.is_common_staple(gameplay["sign in blood"])
      and not deck_builder.is_common_staple(gameplay["tezzeret's gambit"]))
# a deck saved before this still carries the old mark
os.makedirs(A.PROJECTS_DIR, exist_ok=True)
old = [{"name": n, "quantity": 1, "type_line": gameplay[core.normalize_name(n)]["type_line"], "filler": True, "fill_role": "Draw", "fill_note": "picked to fill Draw"}
       for n in ("Sign in Blood", filler_names[0])]
with open(os.path.join(A.PROJECTS_DIR, "brew-oldmarks.json"), "w", encoding="utf-8") as f:
    json.dump({"deck_id": "brew-oldmarks", "type": "brew", "deck_name": "Old marks", "source_url": "builder", "format": "commander", "commander": commander, "cards": old}, f)
opened = client.get("/builder?id=brew-oldmarks").get_data(as_text=True)
in_page = json.loads(re.search(r"^let brew = (\{.*\});$", opened, re.M).group(1))
state = {c["name"]: bool(c.get("filler")) for c in in_page["cards"]}
check("opening an old deck drops the mark from a staple only", state == {"Sign in Blood": False, filler_names[0]: True}, state)

# --- a cheap card that suits the commander beats filler you own ------------
fillers = lambda reply: sum(1 for p in reply["suggestions"] if p["basis"] == "filler")
check("with no limit, no slot filler is bought over", not any(p.get("instead_of") for p in plain["suggestions"]) and fillers(plain) > 0, fillers(plain))
roomy = client.post("/builder/suggest", json=dict(body, price_limit={"card": 50})).get_json()
swapped = [p for p in roomy["suggestions"] if p.get("instead_of")]
check("with a limit, slot fillers make way for cards to buy", swapped and fillers(roomy) < fillers(plain), (fillers(plain), fillers(roomy), len(swapped)))
check("...only ones played with this commander, so the step-by-step screen ticks them", all(p["supported"] and not p["owned"] for p in swapped),
      [p["name"] for p in swapped if not p["supported"]])
check("...and cheap ones: $3 at most, whatever the per-card limit", all(p["price"] <= 3 for p in swapped), [(p["name"], p["price"]) for p in swapped if p["price"] > 3])
check("...each saying which card of yours it stands in for", all(p["instead_of"] in p["reason"] for p in swapped), [p["reason"] for p in swapped][:5])
check("...and that card is no longer picked", not {p["instead_of"] for p in swapped} & {p["name"] for p in roomy["suggestions"]},
      {p["instead_of"] for p in swapped} & {p["name"] for p in roomy["suggestions"]})
check("...the deck stays the same size", count(roomy["suggestions"]) == count(plain["suggestions"]), (count(roomy["suggestions"]), count(plain["suggestions"])))
told = roomy["price_limit"]
bought = [p for p in roomy["suggestions"] if not p["owned"]]
check("the reply says how many to buy and what they come to", told["buy"] == len(bought) and abs(told["buy_cost"] - sum(p["price"] for p in bought)) < 0.02,
      (told.get("buy"), told.get("buy_cost")))
tight = client.post("/builder/suggest", json=dict(body, price_limit={"card": 1})).get_json()
check("a lower per-card limit is the most a bought card costs", all(p["price"] <= 1 for p in tight["suggestions"] if not p["owned"]),
      [(p["name"], p["price"]) for p in tight["suggestions"] if not p["owned"] and p["price"] > 1])

# --- the page --------------------------------------------------------------
import shutil  # noqa: E402
import subprocess  # noqa: E402

html_page = A.render_builder_page()
check("a step-by-step tile names the card a buy stands in for, in full (a phone has no hover)", "card.instead_of" in open(os.path.join(os.path.dirname(A.__file__), "app.py"), encoding="utf-8").read()
      and ".wz-instead {" in client.get("/builder").get_data(as_text=True))
# the price boxes share a grid with Deck mix targets, whose boxes are narrower: that style once cut "no limit" off
check("the mix targets' narrow box style stays on their own boxes",
      ".mix-targets-grid label input[type=number]" in html_page and ".mix-targets-grid input[type=number]" not in html_page)
# wide enough for "no limit" and $1,234.56 beside the arrows a desktop browser keeps room for, in every theme
widths = [int(w) for w in re.findall(r"\.price-range input\[type=number\] \{ width:(\d+)px", html_page)]
check("the shared price box is wide enough to read", widths and widths[0] >= 104 and min(widths) >= 96, widths)
check("the builder has the Price limit box, off to start", 'id="price-limit-field"' in html_page and 'id="pl-card"' in html_page and 'id="pl-total"' in html_page)
check("every request that suggests cards sends the limit", html_page.count("price_limit: brew.price_limit") == 6, html_page.count("price_limit: brew.price_limit"))
node = shutil.which("node")
if not node:
    print("skip  node is not installed")
else:
    bad = []
    for i, script in enumerate(re.findall(r"<script>(.*?)</script>", html_page, re.S)):
        js = os.path.join(tmp, f"page{i}.js")
        with open(js, "w", encoding="utf-8") as f:
            f.write(script)
        done = subprocess.run([node, "--check", js], capture_output=True, text=True)
        if done.returncode:
            bad.append(done.stderr[-400:])
    check("the page's scripts parse", not bad, bad)

print("FAILURES:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
