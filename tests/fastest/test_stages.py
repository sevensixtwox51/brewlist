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
def found(key, score, moving=True):
    return {"key": key, "score": score}, {"begun": key, "reached": key} if moving else None


field = [found("a", 10), found("b", 90), found("c", 50, moving=False), found("d", 40), found("e", 80), found("f", 70), found("g", 60)]
got = [r["key"] for r, _ in fastest._leaders(field)]
check("the fastest four of those still moving", got == ["b", "e", "f", "g"], got)
check("fewer than four is fine", [r["key"] for r, _ in fastest._leaders([found("c", 5, moving=False), found("a", 1)])] == ["a"])


# -- stand-ins: a deck is its list of card names, and is as fast as the number of "fast" cards in it
def deck(*names):
    return {"commander": {"name": "Boss"}, "cards": [{"name": n, "quantity": 1} for n in names], "entries": names,
            "combos": [], "estimate": "3", "banned": set()}


def names(d):
    return [c["name"] for c in d["cards"]]


fastest._measure = lambda d: {"table_by_turn": {1: sum(n.startswith("fast") for n in names(d))}}
fastest._result = lambda key, begun, best, base, final: {"key": key, "score": fastest._score(final), "cards": names(best), "from": names(begun)}
fastest._tell = lambda *a: None
climbs = []     # (what it was given, what it was told to do, passes)
answers = {}    # first card of the deck given + label -> deck reached


def climb(start, bracket, slot, doing, part, parts, passes=1, typical=0):
    climbs.append((names(start), bracket, doing, passes))
    return answers.get((tuple(names(start)), bracket), start)


fastest._climb = climb
fastest._inside = lambda key, commander, cards, bracket: deck(*cards)


def tune(bracket, within=None):
    climbs.clear()
    candidate = {"key": "boss", "commander": {}, "cards": ["a", "b"]}
    if within:
        candidate["within"] = ({}, within)
    return fastest._tune_deck(candidate, bracket, 0)


answers = {(("a", "b"), "3"): deck("a", "fast1")}
result, further = tune("3")
check("first stage is one pass", climbs == [(["a", "b"], "3", "Swapping cards", 1)], climbs)
check("and says where further passes carry on from", names(further["reached"]) == ["a", "fast1"] and names(further["begun"]) == ["a", "b"], further)

answers = {}
result, further = tune("3")
check("a pass that changes nothing leaves nothing further to do", further is None, further)

answers = {(("a", "b"), "3"): deck("a", "c")}      # moved, but no faster than the start on fresh games
fastest._measure = lambda d: {"table_by_turn": {1: {("a", "b"): 5, ("a", "c"): 4}.get(tuple(names(d)), 0)}}
result, further = tune("3")
check("the start is shown when swapping measured no better", result["cards"] == ["a", "b"], result)
check("and further passes still carry on from the swapped deck", further and names(further["reached"]) == ["a", "c"], further)
fastest._measure = lambda d: {"table_by_turn": {1: sum(n.startswith("fast") for n in names(d))}}

# 4+: its own pass, the bracket 3 pass, and 4+ cards on top of that
answers = {(("a", "b"), "4+"): deck("a", "fast1"), (("x", "y"), "3"): deck("x", "fast1"), (("x", "fast1"), "4+"): deck("fast2", "fast1")}
result, further = tune("4+", within=["x", "y"])
check("4+ takes one pass of each route", [(c[1], c[3]) for c in climbs] == [("4+", 1), ("3", 1), ("4+", 1)], climbs)
check("and goes on from the faster 4+ one, counted from where it began",
      names(further["reached"]) == ["fast2", "fast1"] and names(further["begun"]) == ["x", "y"], further)

answers = {(("x", "y"), "3"): deck("fast1", "fast2")}      # only the bracket 3 pass moved anything
result, further = tune("4+", within=["x", "y"])
check("a bracket 3 deck 4+ cards add nothing to isn't gone over again", further is None and result["cards"] == ["fast1", "fast2"], (result, further))


# -- the second stage
def deepen(reached, score):
    climbs.clear()
    answers.clear()
    answers[(("a", "fast1"), "3")] = reached
    first = {"key": "boss", "score": score, "cards": ["a", "fast1"], "from": ["a", "b"]}
    return first, fastest._deepen((first, {"begun": deck("a", "b"), "reached": deck("a", "fast1")}, "3", 0))


first, out = deepen(deck("fast2", "fast1"), 1)
check("it passes until nothing changes", climbs == [(["a", "fast1"], "3", "Going over it again", fastest.TUNE_PASSES)], climbs)
check("a faster deck replaces the first stage's", out["score"] == 2 and out["cards"] == ["fast2", "fast1"], out)
check("still compared with where it began", out["from"] == ["a", "b"], out)

first, out = deepen(deck("c", "fast1"), 1)
check("one no faster on fresh games doesn't", out is first, out)


def broken(*a, **k):
    raise RuntimeError("boom")


fastest._climb = broken
said = io.StringIO()
with contextlib.redirect_stderr(said):
    first, out = deepen(None, 1)
check("a second stage that fails leaves the first stage's deck", out is first and "boom" in said.getvalue(), out)

print("FAILURES:", failures or "none")
