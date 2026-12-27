"""The builder only puts your own cards in a deck. Cards to buy are offered in the swap box, beside yours, with store pills;
a made-up collection of real red cards."""
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import app as A  # noqa: E402
from brewlist import brewlist_core as core  # noqa: E402
from brewlist import deck_builder  # noqa: E402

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
tmp = tempfile.mkdtemp()


def collection_of(cards, mountains, filename):
    path = os.path.join(tmp, filename)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Name", "Set code", "Collector number", "Foil", "Quantity", "Scryfall ID", "Purchase price"])
        for c in cards:
            w.writerow([c["name"], "tst", "1", "normal", 1, c["scryfall_id"], "1"])
        w.writerow(["Mountain", "tst", "1", "normal", mountains, gameplay["mountain"]["scryfall_id"], "1"])
    return path


plenty = collection_of(red[300:520], 60, "plenty.csv")   # not the most played cards, so there is plenty to buy
few = collection_of(red[300:330], 5, "few.csv")
full = collection_of(red[:700], 60, "full.csv")
A.PROJECTS_DIR = os.path.join(tmp, "projects")
os.makedirs(A.PROJECTS_DIR)
client = A.app.test_client()
krenko = gameplay["krenko, mob boss"]
commander = {"name": "Krenko, Mob Boss", "type_line": krenko["type_line"], "scryfall_id": krenko["scryfall_id"], "color_identity": ["R"]}
body = {"commander": commander, "cards": [], "intended_bracket": "", "target_format": "standard"}
A.COLLECTION_PATH = plenty
mine = {core.normalize_name(c["name"]) for c in red[300:520]} | {"mountain"}
owns = lambda name: core.normalize_name(name) in mine
count = lambda picks: sum(p.get("quantity", 1) for p in picks)

plain = client.post("/builder/suggest", json=body).get_json()
stood = [p for p in plain["suggestions"] if p.get("stands_in")]
check("a job you have no more cards for is filled with other cards of yours",
      count(plain["suggestions"]) == 99 and not plain.get("short") and stood, (count(plain["suggestions"]), plain.get("short"), len(stood)))
check("...saying why, and marked slot filler unless good here anyway", stood and all(p["owned"] and f"no more {p['role']} cards" in p["reason"]
      and p["basis"] in ("filler", "combo", "synergy", "theme", "staple") for p in stood) and not [p for p in stood if p["basis"] == "filler"
      and deck_builder.is_common_staple(gameplay.get(core.normalize_name(p["name"])))], [(p["name"], p["basis"], p["reason"]) for p in stood][:3])
check("Suggest puts in only cards you own", plain["suggestions"] and all(owns(p["name"]) and p["owned"] for p in plain["suggestions"]),
      [p["name"] for p in plain["suggestions"] if not owns(p["name"])][:5])
A.COLLECTION_PATH = full
filled = client.post("/builder/suggest", json=body).get_json()
check("...and a deck it can fill says nothing about empty slots", count(filled["suggestions"]) == 99 and not filled.get("short"),
      (count(filled["suggestions"]), filled.get("short")))
A.COLLECTION_PATH = plenty
pools = client.post("/builder/suggest-pools", json=body).get_json()
ticked = [c for s in pools["steps"] for c in s["picks"] + s["alternates"]]
check("step by step ticks and lists only yours", ticked and all(owns(c["name"]) for c in ticked), [c["name"] for c in ticked if not owns(c["name"])][:5])

A.COLLECTION_PATH = few
mine_few = {core.normalize_name(c["name"]) for c in red[300:330]} | {"mountain"}
short = client.post("/builder/suggest", json=body).get_json()
check("too small a collection leaves slots empty instead of buying for you",
      short["suggestions"] and all(core.normalize_name(p["name"]) in mine_few for p in short["suggestions"]),
      [p["name"] for p in short["suggestions"] if core.normalize_name(p["name"]) not in mine_few][:5])
told = short.get("short") or {}
check("...and says how many, and for which jobs", told.get("total") == 99 - count(short["suggestions"]) and told.get("roles")
      and all(n > 0 for n in told["roles"].values()), (told, 99 - count(short["suggestions"])))
short_pools = client.post("/builder/suggest-pools", json=body).get_json()
to_buy = [c for s in short_pools["steps"] for c in s["unowned_alternates"]]
check("...and there are cards to buy for them, each with store pills", short_pools.get("short") and to_buy
      and all(c.get("links") and c["price"] == c["links"][0]["price"] and c["price_url"] == c["links"][0]["url"] for c in to_buy if c.get("price") is not None),
      to_buy[:1])

# --- the swap box: yours on one side, cards to buy on the other ---------------------------------
A.COLLECTION_PATH = plenty
deck = [{"name": p["name"], "quantity": p.get("quantity", 1), "scryfall_id": p.get("scryfall_id"), "type_line": p["type_line"],
         "category": p["category"], "color_identity": p["color_identity"]} for p in plain["suggestions"]]
out = next(c for c in deck if "Creature" in c["type_line"])
both = client.post("/builder/replace", json=dict(body, cards=deck, card_name=out["name"], category=out["category"])).get_json()
have, buy = both.get("replacements") or [], both.get("buy") or []
check("the left side is cards of yours not already in the deck",
      have is not None and all(owns(r["name"]) for r in have) and not {r["name"] for r in have} & {c["name"] for c in deck}, [r["name"] for r in have][:5])
check("the right side is cards you don't own", buy and not any(owns(r["name"]) for r in buy), [r["name"] for r in buy if owns(r["name"])][:5])
linked = [r for r in buy if r.get("links")]
check("...each priced, with a pill per store, cheapest first", linked and len(linked) == len(buy)
      and all([x["price"] for x in r["links"]] == sorted(x["price"] for x in r["links"]) and r["price"] == r["links"][0]["price"]
              and all(x["url"].startswith("https://") and x["label"] for x in r["links"]) for r in linked), buy[:1])

if stood:
    ask = dict(body, cards=deck, card_name=stood[0]["name"], category=stood[0]["category"])
    own_job = client.post("/builder/replace", json=ask).get_json()["buy"]
    missing_job = client.post("/builder/replace", json=dict(ask, role=stood[0]["role"])).get_json()["buy"]
    check("swapping a stand-in offers cards for the job it is standing in for",
          missing_job and {r["name"] for r in missing_job} != {r["name"] for r in own_job},
          (stood[0]["name"], stood[0]["role"], [r["name"] for r in missing_job][:5]))

loose = client.post("/builder/replace", json=dict(body, card_name=out["name"], category=out["category"])).get_json()
tracked = deck_builder.edhrec_commander_view("Krenko, Mob Boss", None)["synergy_data"]
obscure = [r["name"] for r in loose["buy"] if core.normalize_name(r["name"]) not in tracked
           and not deck_builder.is_common_staple(gameplay.get(core.normalize_name(r["name"])))]
check("...only popular ones: played with this commander, or a Commander staple", loose["buy"] and not obscure, obscure[:8])
check("a card being swapped out of the suggestions is not offered back",
      out["name"] not in [r["name"] for r in loose["replacements"] + loose["buy"]])
taken = [r["name"] for r in (loose["replacements"] + loose["buy"])][:3]
again = client.post("/builder/replace", json=dict(body, card_name=out["name"], category=out["category"], skip=taken)).get_json()
check("...nor is one already being suggested", not set(taken) & {r["name"] for r in again["replacements"] + again["buy"]}, taken)
capped = client.post("/builder/replace", json=dict(body, cards=deck, card_name=out["name"], category=out["category"], price_limit={"card": 1})).get_json()
check("a price limit holds for both sides", capped["buy"] and all(r["price"] <= 1 for r in capped["buy"] + capped["replacements"]),
      [(r["name"], r.get("price")) for r in capped["buy"] + capped["replacements"] if not r.get("price") or r["price"] > 1][:5])

# --- "does the same job" is not said of an answer that only works against one color ---------------
tags = core.budget_alt_data_in_index()
job = lambda target, other: deck_builder._function_match(target, [other], tags["groups"], tags["tag_labels"])
tier, why = job("ugin, the ineffable", "pyroblast")
check("Pyroblast only hits blue, so it isn't the same job as Ugin's removal", tier.get("pyroblast", 0) < 2 and "pyroblast" not in why, (tier, why))
tier, why = job("pyroblast", "red elemental blast")
check("...while two blue-only answers still are", tier.get("red elemental blast", 0) >= 2 and why.get("red elemental blast"), (tier, why))

# --- the page --------------------------------------------------------------
page = A.render_builder_page()
check("one swap box, with both headings", 'id="swap-modal"' in page and "'From your collection'" in page and "'Popular, to buy'" in page)
check("...and asks for the missing job when the card is standing in", "const role = card.basis === 'filler' ? card.role : (card.filler ? card.fill_role : '');" in page
      and "category: card.category, role, cards: brew.cards" in page)
check("...using the shared store pills and load-more list", "tokenPills(r.links)" in page and "pagedList(col, cards, 6, 12," in page)
check("the small popups it replaces are gone", "openReplacePopup" not in page and "openBuyPopup" not in page and "buy-popup" not in page)
check("both ⇄ and the Slot filler tag open it", page.count("openSwapBox(") >= 3, page.count("openSwapBox("))
check("step by step no longer offers cards to buy", "strong options you could buy" not in page and "Other purchase ideas" not in page)
check("a bought card is marked in the deck list", "notOwnedTagHtml(c)" in page)
node = shutil.which("node")
if not node:
    print("skip  node is not installed")
else:
    bad = []
    for i, script in enumerate(re.findall(r"<script>(.*?)</script>", page, re.S)):
        js = os.path.join(tmp, f"page{i}.js")
        with open(js, "w", encoding="utf-8") as f:
            f.write(script)
        done = subprocess.run([node, "--check", js], capture_output=True, text=True)
        if done.returncode:
            bad.append(done.stderr[-400:])
    check("the page's scripts parse", not bad, bad)

print("FAILURES:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
