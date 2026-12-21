"""Fastest table kill: every finalist gets one pass, the fastest few get more. Swapping and the goldfish are stood in for."""
import contextlib
import io

from brewlist import fastest

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


# -- who goes on
def found(key, score):
    return {"key": key, "score": score}, {"begun": key, "on": None}


field = [found("a", 10), found("b", 90), found("c", 50), found("d", 40), found("e", 80), found("f", 70), found("g", 60)]
got = [r["key"] for r, _ in fastest._leaders(field)]
check("the fastest four", got == ["b", "e", "f", "g"], got)
check("fewer than four is fine", [r["key"] for r, _ in fastest._leaders([found("c", 5), found("a", 1)])] == ["c", "a"])


# -- stand-ins: a deck is its list of card names, and is as fast as the number of "fast" cards in it
def deck(*names):
    return {"commander": {"name": "Boss"}, "cards": [{"name": n, "quantity": 1} for n in names], "entries": names,
            "combos": [], "estimate": "3", "banned": set()}


def names(d):
    return [c["name"] for c in d["cards"]]


def speed(d):
    return {"table_by_turn": {1: sum(n.startswith("fast") for n in names(d))}}


fastest._measure = speed
fastest._result = lambda key, begun, best, base, final: {"key": key, "score": fastest._score(final), "cards": best["cards"],
                                                         "from": names(begun), "commander": best["commander"], "bracket": "3"}
fastest._entries = lambda commander, cards: [c["name"] for c in cards]
fastest._combos_in = lambda entries, bracket: []
fastest._tell = lambda *a: None
climbs = []     # (what it was given, bracket, what it was told to do, passes)
answers = {}    # (cards given, in name order, bracket, what it was told) -> deck reached


def climb(start, bracket, slot, doing, part, parts, passes=1, typical=0, budget=None):
    climbs.append((names(start), bracket, doing, passes))
    return answers.get((tuple(sorted(names(start))), bracket, doing), start)


fastest._climb = climb
fastest._inside = lambda key, commander, cards, bracket: deck(*cards)


def tune(bracket, within=None):
    climbs.clear()
    candidate = {"key": "boss", "commander": {}, "cards": ["a", "b"]}
    if within:
        candidate["within"] = ({}, within)
    return fastest._tune_deck(candidate, bracket, 0)


FIRST, THREE, CARRY = "Swapping cards", "Swapping its bracket 3 deck", "Carrying on with bracket 5 cards"
answers = {(("a", "b"), "3", FIRST): deck("a", "fast1")}
result, further = tune("3")
check("first stage is one pass", climbs == [(["a", "b"], "3", FIRST, 1)], climbs)
check("and says where further passes carry on from",
      names(further["on"]["reached"]) == ["a", "fast1"] and names(further["on"]["begun"]) == ["a", "b"], further)

answers = {}
result, further = tune("3")
check("a pass that changes nothing leaves no passes to carry on, but still says where the deck began",
      further["on"] is None and names(further["begun"]) == ["a", "b"], further)

answers = {(("a", "b"), "3", FIRST): deck("a", "c")}      # moved, but no faster than the start on fresh games
fastest._measure = lambda d: {"table_by_turn": {1: {("a", "b"): 5, ("a", "c"): 4}.get(tuple(names(d)), 0)}}
result, further = tune("3")
check("the start is shown when swapping measured no better", [c["name"] for c in result["cards"]] == ["a", "b"], result)
check("and further passes still carry on from the swapped deck", further["on"] and names(further["on"]["reached"]) == ["a", "c"], further)
fastest._measure = speed

# 4+: its own pass, the bracket 3 pass, and 4+ cards on top of that
answers = {(("a", "b"), "4+", FIRST): deck("a", "fast1"), (("x", "y"), "3", THREE): deck("x", "fast1"),
           (("fast1", "x"), "4+", CARRY): deck("fast2", "fast1")}
result, further = tune("4+", within=["x", "y"])
check("4+ takes one pass of each route", [(c[1], c[3]) for c in climbs] == [("4+", 1), ("3", 1), ("4+", 1)], climbs)
check("and goes on from the faster 4+ one, counted from where it began",
      names(further["on"]["reached"]) == ["fast2", "fast1"] and names(further["on"]["begun"]) == ["x", "y"], further)

answers = {(("x", "y"), "3", THREE): deck("fast1", "fast2")}      # only the bracket 3 pass moved anything
result, further = tune("4+", within=["x", "y"])
check("a bracket 3 deck 4+ cards add nothing to has no passes left to carry on",
      further["on"] is None and names(further["begun"]) == ["x", "y"] and [c["name"] for c in result["cards"]] == ["fast1", "fast2"],
      (result, further))


# -- the second stage
AGAIN, ORDER = "Going over it again", "Trying another card order"


def first_result(*cards):
    return {"key": "boss", "score": sum(c.startswith("fast") for c in cards), "cards": deck(*cards)["cards"], "from": ["a", "b"],
            "commander": {"name": "Boss"}, "bracket": "3"}


def deepen(on=True, **reach):
    """`reach`: what the repeat (`again`) and the other order (`order`) come back with."""
    climbs.clear()
    answers.clear()
    start = ["a", "c", "d", "e", "fast1"]
    if "again" in reach:
        answers[(tuple(start), "3", AGAIN)] = deck(*reach["again"])
    after = sorted(reach["again"]) if sum(c.startswith("fast") for c in reach.get("again", [])) > 1 else start
    if "order" in reach:
        answers[(tuple(after), "3", ORDER)] = deck(*reach["order"])
    first = first_result(*start)
    further = {"begun": deck("a", "b"), "on": {"begun": deck("a", "b"), "reached": deck(*start)} if on else None}
    return first, fastest._deepen((first, further, "3", 0))


first, out = deepen()
check("passes until nothing changes, then again in another order",
      [(c[2], c[3]) for c in climbs] == [(AGAIN, fastest.TUNE_PASSES), (ORDER, fastest.TUNE_PASSES)], climbs)
check("the other order is the same cards, listed differently",
      sorted(climbs[1][0]) == ["a", "c", "d", "e", "fast1"] and climbs[1][0] != sorted(climbs[1][0]), climbs[1][0])
check("nothing faster: the first stage's deck stands", out is first, out)

first, out = deepen(again=["fast1", "fast2", "c", "d", "e"])
check("a faster deck from the repeat replaces it", out["score"] == 2 and out["from"] == ["a", "b"], out)
check("and the other order starts from that deck", sorted(climbs[1][0]) == ["c", "d", "e", "fast1", "fast2"], climbs[1][0])

first, out = deepen(again=["fast1", "fast2", "c", "d", "e"], order=["fast1", "fast2", "fast3", "d", "e"])
check("the other order's deck replaces that when faster still", out["score"] == 3 and out["from"] == ["a", "b"], out)

first, out = deepen(on=False, order=["fast1", "fast2", "c", "d", "e"])
check("a deck with no passes left still gets the other order", [c[2] for c in climbs] == [ORDER] and out["score"] == 2, (climbs, out))


def broken(*a, **k):
    raise RuntimeError("boom")


fastest._climb = broken
said = io.StringIO()
with contextlib.redirect_stderr(said):
    first, out = deepen()
check("a second stage that fails leaves the first stage's deck", out is first and "boom" in said.getvalue(), out)

print("FAILURES:", failures or "none")
