"""Fastest table kill: swapping goes on until a whole pass changes nothing. The goldfish is stood in for."""
from collections import Counter

from brewlist import fastest

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


def deck(*names):
    return [{"name": n, "quantity": 1} for n in names]


asked = []  # (the deck, the combos) each pass was given
memos = []  # ...and what it was given to remember games in
fastest._entries = lambda commander, cards: cards
fastest._combos_in = lambda entries, bracket: [{"uses": [c["name"] for c in entries]}]


def run(passes, found=None):
    """`passes`: the deck each pass in turn comes back with."""
    asked.clear()
    memos.clear()
    given = iter(passes)

    def tune(commander, cards, bracket, banned, combos, deadline, beat, memo, budget=None):
        asked.append((cards, combos))
        memos.append(memo)
        out = next(given)
        beat(sum((fastest._made_of(out) - fastest._made_of(cards)).values()))
        return out

    fastest._tune_cards = tune
    told = []
    out = fastest._swap_until_stuck({"name": "Boss"}, deck("a", "b", "c"), "3", set(), [], lambda number, swaps, tried=0: told.append((number, swaps)))
    return out, told


out, told = run([deck("a", "b", "d"), deck("a", "e", "f"), deck("f", "e", "a")])
check("it goes again until nothing changes (order aside)", len(asked) == 3 and Counter(c["name"] for c in out) == Counter("aef"), (len(asked), out))
check("each pass starts from the last one's deck", [c["name"] for c in asked[1][0]] == ["a", "b", "d"], asked[1][0])
check("and with the combos that deck holds", asked[1][1] == [{"uses": ["a", "b", "d"]}], asked[1][1])
check("the passes share what has been played", len(memos) == 3 and all(m is memos[0] for m in memos), memos)
check("progress counts the swaps of every pass", told == [(1, 1), (2, 3), (3, 3)], told)

out, told = run([deck("a", "b", "c")])
check("a deck nothing improves gets one pass", len(asked) == 1, len(asked))

fastest._combos_in = lambda entries, bracket: None
out, _ = run([deck("a", "b", "d"), deck("a", "b", "d")])
check("combos that can't be looked up are kept as they were", asked[1][1] == [], asked[1][1])

endless = (deck("a", "b", str(n)) for n in range(1000))
out, _ = run(endless)
check("a runaway is stopped", len(asked) == fastest.TUNE_PASSES, len(asked))

print("FAILURES:", failures or "none")
