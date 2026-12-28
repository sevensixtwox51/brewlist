"""Fastest table kill on a budget: every deck is made from the cheapest copies you own and costs no more than the budget, the
swapping keeps it there, and each result says what it costs. A made-up collection of real red cards."""
import csv
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from brewlist import brewlist_core as core  # noqa: E402
from brewlist import fastest  # noqa: E402
from brewlist.deck_builder import brew_to_card_entries  # noqa: E402

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


check("a budget's results have a file of their own", fastest.results_path("d", "3", budget=100) != fastest.results_path("d", "3")
      and fastest.results_path("d", "3", budget=100) != fastest.results_path("d", "3", budget=50)
      and fastest.results_path("d", "3", budget=None) == fastest.results_path("d", "3"))

gameplay = core.gameplay_data_in_index()
prices = core.scryfall_prices_in_index()
red = sorted((c for c in gameplay.values() if set(c.get("color_identity") or []) <= {"R"} and c.get("scryfall_id") in prices
              and prices[c["scryfall_id"]].get("usd") and c.get("edhrec_rank") and "Basic" not in (c.get("type_line") or "")
              and (c.get("legalities") or {}).get("commander") == "Legal"), key=lambda c: c["edhrec_rank"])
red = [c for c in red[:260] + [c for c in red if c["edhrec_rank"] > 1500][:240] if c["name"] != "Krenko, Mob Boss"]
krenko = gameplay["krenko, mob boss"]
tmp = tempfile.mkdtemp()
with open(os.path.join(tmp, "collection.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Name", "Set code", "Collector number", "Foil", "Quantity", "Scryfall ID", "Purchase price"])
    for c in [krenko, *red]:
        w.writerow([c["name"], "tst", "1", "normal", 1, c["scryfall_id"], "999"])     # a purchase price that must not matter
    w.writerow(["Mountain", "tst", "1", "normal", 60, gameplay["mountain"]["scryfall_id"], "999"])

KEY = "krenko, mob boss"


def built_cost(commander, cards):
    return fastest._cost(commander, cards)


fastest.BUDGET = None
fastest._load(tmp)
free = fastest._build(KEY, "3", set(), combos=False)
free_cost = fastest._price(brew_to_card_entries({"commander": free[0], "cards": free[1]}))
check("an unrestricted deck says what it costs today", free_cost is not None and free_cost > 0, free_cost)

budget = round(free_cost * 0.5, 2)
fastest.BUDGET = budget
fastest._load(tmp)
tight = fastest._build(KEY, "3", set(), combos=False)
check("a budget deck is still 99 cards", tight is not None and sum(c["quantity"] for c in tight[1]) == 99, tight and len(tight[1]))
check("and costs no more than the budget", tight is not None and built_cost(*tight) <= budget + 0.005, tight and (built_cost(*tight), budget))
check("the price written on it is that cost",
      tight is not None and fastest._price(brew_to_card_entries({"commander": tight[0], "cards": tight[1]})) == built_cost(*tight))

fastest.BUDGET = round((prices[krenko["scryfall_id"]] and float(prices[krenko["scryfall_id"]]["usd"])) / 2, 2)
fastest._load(tmp)
check("a commander that costs more than the budget gets no deck", fastest._build(KEY, "3", set(), combos=False) is None)

# Mostly creatures and Mountains: ramp, card draw and removal run short. Suggest fills those slots with other cards of yours,
# and both sides have to do the same, or the unrestricted one drops commanders the budget one can build.
creatures = [c for c in red if "Creature" in c["type_line"]][-150:]
thin = tempfile.mkdtemp()
with open(os.path.join(thin, "collection.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Name", "Set code", "Collector number", "Foil", "Quantity", "Scryfall ID", "Purchase price"])
    for c in [krenko, *creatures]:
        w.writerow([c["name"], "tst", "1", "normal", 1, c["scryfall_id"], "1"])
    w.writerow(["Mountain", "tst", "1", "normal", 60, gameplay["mountain"]["scryfall_id"], "1"])
fastest.BUDGET = None
fastest._load(thin)
short = fastest._build(KEY, "3", set(), combos=False)
check("unrestricted, a job you run out of cards for is filled with others of yours",
      short is not None and sum(c["quantity"] for c in short[1]) == 99, short and sum(c["quantity"] for c in short[1]))
print("FAILURES:", failures or "none")
