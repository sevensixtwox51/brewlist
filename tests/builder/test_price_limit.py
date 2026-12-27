"""The Deck Builder's price limit: what a card costs (the copy you own, else the cheapest to buy, always today's price), the
per-card cap, and getting a whole deck under a total."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from brewlist import brewlist_core as core  # noqa: E402
from brewlist import price_limit as pl  # noqa: E402

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


# --- the settings ---------------------------------------------------------
check("nothing filled in means no limit", pl.parse_limit(None) is None and pl.parse_limit({"card": "", "total": None}) is None)
got = pl.parse_limit({"card": "5", "total": ""})
check("one box is enough, and the commander counts unless unticked", got and got.card == 5 and got.total is None and got.commander is True, got)
got = pl.parse_limit({"total": 80, "commander": False, "card": -1})
check("a negative or junk number is ignored", got and got.card is None and got.total == 80 and got.commander is False
      and pl.parse_limit({"card": "lots", "total": "nan"}) is None, got)


# --- a made-up collection -------------------------------------------------
def offers(price):
    return [[label, price, "https://example.test/" + label] for label in core.STORE_LABELS]


def copy(sid, quantity=1, foil=False):
    return core.OwnedPrinting(sid, foil, False, quantity, set_code="TST", collector_number=sid)


def card(*printings):
    return core.OwnedCard(total=sum(p.quantity for p in printings), printings=list(printings))


PRINTED = {"dear-20": {"usd": "20"}, "two-20": {"usd": "20"}, "two-1": {"usd": "1"}, "cheap": {"usd": "0.5"},
           "isle-3": {"usd": "6"}, "isle-dime": {"usd": "0.1"}, "in-deck": {"usd": "30"}}
OWNED = {"dear": card(copy("dear-20")), "two": card(copy("two-20"), copy("two-1")), "cheap": card(copy("cheap")),
         "nopriced": card(copy("unknown")), "island": card(copy("isle-3"), copy("isle-dime", 40)), "indeck": card(copy("in-deck"))}
BY_NAME = {"buycheap": {"nonfoil": offers(1.0)}, "buydear": {"nonfoil": offers(9.0)}, "foilonly": {"foil": offers(2.0)},
           "dear": {"nonfoil": offers(0.25)}}
prices = pl.Prices(OWNED, PRINTED, BY_NAME)


def row(name, sid, kind="Creature — Test"):
    return {"name": name, "scryfall_id": sid, "set_code": "TST", "collector_number": sid or "", "type_line": kind, "foil": False}


VIEW = [row("dear", "dear-20"), row("two", "two-20"), row("cheap", "cheap"), row("nopriced", "unknown"),
        row("island", "isle-3", "Basic Land — Island"), row("indeck", "in-deck")]
NAMES = ["dear", "two", "cheap", "nopriced", "island", "indeck", "buycheap", "buydear", "foilonly", "buynone"]

check("a card you own costs your copy, not the cheapest one in a shop", prices.deck_price("dear", 1, "dear-20") == 20.0)
check("a card you don't own costs the cheapest one to buy", prices.deck_price("buycheap") == 1.0 and prices.deck_price("foilonly") == 2.0)
check("copies past what you own are bought", prices.deck_price("buycheap", 3) == 3.0)
check("no price anywhere is none, not zero", prices.deck_price("buynone") is None and prices.deck_price("nopriced", 1, "unknown") is None)

# --- the cap on one card --------------------------------------------------
view, left_out = pl.apply_card_limit(pl.Limit(card=5), prices, VIEW, NAMES, in_deck={"indeck"})
by = {c["name"]: c for c in view}
check("your only copy is over the cap: the card is left out", "dear" in left_out, left_out)
check("...and it does not come back as something to buy", prices.deck_price("dear", 1, "dear-20") == 20.0 and "dear" in left_out)
check("a cheaper copy you own is used instead", "two" not in left_out and by["two"]["scryfall_id"] == "two-1" and by["two"]["collector_number"] == "two-1", by["two"])
check("a copy under the cap stays as it was", by["cheap"]["scryfall_id"] == "cheap" and "cheap" not in left_out)
check("cards to buy over the cap, or with no price, are left out",
      {"buydear", "buynone", "nopriced"} <= left_out and not {"buycheap", "foilonly"} & left_out, left_out)
check("basic lands are never left out", "island" not in left_out and by["island"]["scryfall_id"] == "isle-dime", by["island"])
check("a card already in the deck is not touched", "indeck" not in left_out and by["indeck"]["scryfall_id"] == "in-deck")
check("the view you passed in is not changed", VIEW[1]["scryfall_id"] == "two-20")


# --- getting a deck under a total -----------------------------------------
def fake(cards, ranked):
    """A builder that takes the first three names it is allowed, in order, at whatever printing the view shows."""
    owned = {n: card(copy(n)) for n in cards}
    pr = pl.Prices(owned, {n: {"usd": str(p)} for n, p in cards.items()}, {})
    seen = []

    def build(view, left_out, pools):
        seen.append(set(left_out))
        rows = {c["name"]: c for c in view}
        picks = [{"name": n, "scryfall_id": rows[n]["scryfall_id"], "owned": True, "quantity": 1} for n in ranked if n not in left_out and n in rows][:3]
        if pools is not None:
            pools["steps"] = [{"picks": picks}]
        return picks

    return pr, [row(n, n) for n in cards], build, seen


CARDS = {"a": 10, "b": 8, "c": 6, "d": 1, "e": 1, "f": 1}
pr, view, build, seen = fake(CARDS, list("abcdef"))


def fit(total, base=0.0, card_cap=None):
    seen.clear()
    return pl.fit_total(pl.Limit(card=card_cap, total=total), pr, view, set(), list(CARDS), set(), base, build)


out = fit(100)
check("a deck already under the total is built once and left alone", [s["name"] for s in out.picks] == ["a", "b", "c"] and len(seen) == 1 and out.cost == 24, out)
out = fit(20)
check("over the total, the priciest picks give way and the best one that still fits is bought back",
      [s["name"] for s in out.picks] == ["a", "c", "d"] and out.cost == 17 and out.over == 0, (out.picks, out.cost))
out = fit(20, base=12)
check("cards already in the deck count toward the total", out.cost + 12 <= 20 and out.over == 0, (out.picks, out.cost))
out = fit(2)
check("a total nothing can meet gives the cheapest build and says by how much it is over",
      sorted(s["name"] for s in out.picks) == ["d", "e", "f"] and out.over == 1, (out.picks, out.over))

# --- one swap at a time -----------------------------------------------------
kept = pl.affordable(prices, row("cheap", "cheap"), 5.0)
check("a card that fits is offered as it is, with its price", kept and kept["price"] == 0.5 and kept["scryfall_id"] == "cheap", kept)
kept = pl.affordable(prices, row("two", "two-20"), 5.0)
check("...as your cheaper copy when only that fits", kept and kept["price"] == 1.0 and kept["scryfall_id"] == "two-1", kept)
check("...and not at all when no copy does", pl.affordable(prices, row("dear", "dear-20"), 5.0) is None)


def entry(name, sid, quantity=1, section="mainboard", kind="Creature — Test"):
    return core.CardEntry(name=name, quantity=quantity, type_line=kind, is_foil=False, section=section, scryfall_id=sid)


deck = [entry("indeck", "in-deck", section="commander"), entry("cheap", "cheap"), entry("dear", "dear-20")]
check("the deck's total counts the commander only when asked to",
      prices.deck_total(pl.Limit(total=50), deck)[0] == 50.5 and prices.deck_total(pl.Limit(total=50, commander=False), deck)[0] == 20.5)
check("...and what would be added to it", prices.deck_total(pl.Limit(total=50, commander=False), deck, [{"name": "buycheap"}])[0] == 21.5)

swaps = [{"add": row("two", "two-20"), "remove": {"name": "cheap", "scryfall_id": "cheap"}},
         {"add": row("dear", "dear-20"), "remove": {"name": "cheap", "scryfall_id": "cheap"}}]
left, dropped = pl.swaps_within(pl.Limit(total=52, commander=True), prices, deck, swaps)
check("swaps that would break the total are dropped and counted", [p["add"]["name"] for p in left] == ["two"] and dropped == 1
      and left[0]["add"]["scryfall_id"] == "two-1", (left, dropped))
left, dropped = pl.swaps_within(pl.Limit(total=10), prices, deck, [{"add": row("cheap", "cheap"), "remove": {"name": "dear", "scryfall_id": "dear-20"}}])
check("a deck already over still takes a swap that makes it cheaper", len(left) == 1 and dropped == 0, (left, dropped))

# --- the step-by-step lists under a total -----------------------------------
fitted = pl.Fit([], 0, 0, [], set(), {"steps": [{"role": "Ramp", "picks": [{"name": "a", "owned": True}], "alternates": [{"name": "d", "owned": True}],
                                                 "unowned_alternates": []}]})
fitted.ideal = pl.Fit([], 0, 0, [], set(), {"steps": [{"role": "Ramp", "picks": [{"name": "a", "owned": True}, {"name": "b", "owned": True}, {"name": "u", "owned": False}],
                                                       "alternates": [{"name": "d", "owned": True}], "unowned_alternates": [{"name": "v", "owned": False}]}]})
step = pl.merge_pools(fitted)["steps"][0]
check("the dearer picks a total threw out can still be chosen by hand",
      [c["name"] for c in step["picks"]] == ["a"] and [c["name"] for c in step["alternates"]] == ["b", "d"]
      and [c["name"] for c in step["unowned_alternates"]] == ["u", "v"], step)

# --- what Deck value will say ---------------------------------------------
data = core.scryfall_prices_in_index()
game = core.gameplay_data_in_index()
ids = sorted((sid for sid, v in data.items() if v.get("usd")), key=lambda s: float(data[s]["usd"]))
low, high = ids[len(ids) // 4], ids[len(ids) * 3 // 4]
real = {"sol ring": core.OwnedCard(total=2, printings=[core.OwnedPrinting(low, False, False, 1), core.OwnedPrinting(high, False, False, 1)]),
        "island": core.OwnedCard(total=2, printings=[core.OwnedPrinting(low, False, False, 2)])}
entries = [core.CardEntry(name=n, quantity=q, type_line=game[n.lower()]["type_line"], is_foil=False, section="mainboard", scryfall_id=sid)
           for n, q, sid in (("Sol Ring", 1, high), ("Arcane Signet", 1, None), ("Island", 5, low))]
_, _, totals = core.build_comparison(entries, real, ignore_basics=False, is_commander_format=False)
live = pl.Prices(real, data, core.prices_data_in_index())
ours, unpriced = live.deck_cost(entries)
check("the limit counts a deck exactly as Deck value does", abs(ours - totals["deck_value"]) < 0.005 and unpriced == 0, (ours, totals["deck_value"]))

print("FAILURES:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
