"""Fastest table kill: how the swapping search spends its games. The goldfish is stood in for by a sum of card powers, so every
count below is exactly what the search asked for."""
from brewlist import fastest

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


POWER = {f"keep{n}": 5.0 for n in range(8)}                      # the deck's own cards
POWER.update({f"weak{n}": 1.0 + n * 0.01 for n in range(4)})     # cards that any better one should replace
POWER.update({f"better{n}": 3.0 + n for n in range(3)})          # better than a weak one
POWER.update({"meh": 1.0, "worse": 0.2})                         # no better than a weak card, or worse
TRAP = "late"       # looks good on 80 shuffles, bad on the first 100, and wins on the rest: the first look drops it
SPELLS = [f"keep{n}" for n in range(8)] + [f"weak{n}" for n in range(4)]
POOL = [f"better{n}" for n in range(3)] + ["meh", "worse", TRAP]
calls = []          # (the deck's cards, first shuffle, end) of every stretch of games played
asked = []          # ...and the same with the set of shuffles


def card(name, kind="spell"):
    return {"name": name, "kind": kind, "type_line": "Land" if kind == "land" else "Artifact", "quantity": 1, "profile": {}, "draw": None,
            "tutor": None, "ritual": None}


def turns(deck, commander, colors, combos, seed, first, end):
    names = tuple(c["name"] for c in deck)
    calls.append((names, first, end))
    asked.append((names, seed, first, end))
    per_game = sum(POWER.get(n, 0.0) for n in names)
    total = (end - first) * per_game
    if TRAP in names:       # +4 a game on the first 80 shuffles, -40 on the next 20, +9 after that
        over = lambda lo, hi: max(0, min(end, hi) - max(first, lo))
        total += 4.0 * over(0, 80) - 40.0 * over(80, fastest.EARLY) + 9.0 * over(fastest.EARLY, 10 ** 6)
    return 2 * total


fastest._turns = turns
fastest._STATE.update(rows={n: {"name": n, "quantity": 1} for n in [*POWER, TRAP]}, gameplay={}, game_changers=frozenset(),
                      view=[], role_members={})
fastest._entries = lambda commander, cards: cards
fastest._filter_candidates = lambda *a, **k: [{"name": n, "type_line": "Artifact"} for n in POOL]
fastest.brew_to_card_entries = lambda brew: []
fastest._role = lambda name, type_line: "spell"
fastest._card_dict = lambda row: card(row["name"])
fastest.clock._prepare = lambda entries, combos: (
    [card(c["name"], "land" if c["name"].startswith("land") else "rock" if c["name"] in POOL else "spell") for c in entries],
    {"name": "Boss"}, set(), [], None)
fastest.core.categorize = lambda type_line: "Artifact"
fastest.card_copy_limit = lambda type_line, text: None


def tune(budget=None):
    calls.clear()
    asked.clear()
    cards = [{"name": n, "quantity": 1, "type_line": "Artifact"} for n in SPELLS] + [{"name": f"land{n}", "quantity": 1, "type_line": "Land"} for n in range(3)]
    out = fastest._tune_cards({"name": "Boss", "color_identity": []}, cards, "3", set(), [], 10 ** 12, budget=budget)
    return sorted(c["name"] for c in out if not c["name"].startswith("land"))


def eighties() -> int:
    """How many decks were looked at on SCAN_GAMES shuffles (the stretch from LOOK to SCAN_GAMES is what that look adds)."""
    return len([1 for names, first, end in calls if end == fastest.SCAN_GAMES])


result = tune()
full_looks = eighties()
check("the better cards take the place of the weak ones", {f"better{n}" for n in range(3)} <= set(result), result)
check("a card no better than the weak ones stays out", "meh" not in result and "worse" not in result, result)
check("one that loses on the first 100 shuffles is dropped there, though it would win later", TRAP not in result, result)
check("...and its later shuffles were never played", not any(TRAP in names and first >= fastest.EARLY for names, first, end in calls),
      [c for c in calls if TRAP in c[0]][:3])
check("a card that does not beat the deck on 80 games gets no long ones",
      not any("worse" in names and end > fastest.SCAN_GAMES for names, first, end in calls), [c for c in calls if "worse" in c[0] and c[2] > 80][:3])
check("a card that wins on the first shuffles is played on the rest",
      any("better2" in names and first == fastest.EARLY and end == 500 for names, first, end in calls))

# a short look at every card, and only the best of them get a longer one
kept_list = fastest.SHORTLIST
fastest.SHORTLIST = 3
tune()
fastest.SHORTLIST = kept_list
check("every card is tried on a short look", all(any(n in names and end == fastest.LOOK for names, first, end in calls) for n in ("worse", "meh", "better0")))
check("only the best of them are played on the longer one",
      not any(("worse" in names or "meh" in names) and end == fastest.SCAN_GAMES for names, first, end in calls), [c for c in calls if "meh" in c[0] and c[2] == 80][:2])
check("and the long one carries on from the short one: no shuffle is played twice",
      len(set(asked)) == len(asked), len(asked) - len(set(asked)))

# after a swap only the cards that led are looked at again, and a last look at every card ends it
kept = fastest.RESCAN
fastest.RESCAN = 1
narrow = tune()
check("looking again at fewer cards plays fewer games", eighties() < full_looks, (eighties(), full_looks))
check("and still ends on a look at every card, so it finds the same deck", narrow == result, (narrow, result))
fastest.RESCAN = kept

# a budget of shuffles ends the search where it stands, keeping the swaps found so far
unlimited = tune()
whole = sum(end - first for names, first, end in calls)
few = tune(budget=whole // 2)
played = sum(end - first for names, first, end in calls)
check("a budget stops the search near it", played < whole // 2 + 2 * fastest.LONG, (played, whole // 2))   # the swap being tried when it runs out is finished
check("what was found before it ran out is kept, and the rest is left", 1 <= len(set(few) - set(SPELLS)) < len(set(unlimited) - set(SPELLS)), (few, unlimited))
check("and a search with no budget plays on to the end", len(set(unlimited) - set(SPELLS)) >= 3, unlimited)

# on a budget, a swap that would take the deck over it is never made
COST = {n: 1.0 for n in [*POWER, TRAP]}
COST["better2"] = 50.0      # the best card there is, and far too dear


class PriceList:
    def value(self, name, quantity=1, scryfall_id=None):
        return COST.get(name, 0.0) * quantity, 0


fastest.BUDGET = 20.0
fastest._STATE["prices"] = PriceList()
tight = tune()
check("on a budget the dear card stays out, though it is the best", "better2" not in tight, tight)
check("and the cards that fit still go in", {"better0", "better1"} <= set(tight), tight)
fastest.BUDGET = 5.0        # the deck it starts with already costs more than that
over = tune()
check("a deck already over takes a swap that costs no more, and no dearer one", "better2" not in over and "better1" in over, over)
fastest.BUDGET = None

print("FAILURES:", failures or "none")
