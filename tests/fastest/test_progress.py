"""Fastest table kill: what a deck's progress line says while it is being worked on."""
from brewlist import fastest

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


told = []
fastest._tell = lambda slot, step, share: told.append((step, share))
fastest._entries = lambda commander, cards: cards
fastest._combos_in = lambda entries, bracket: []
fastest._bracket_problems = lambda commander, entries, combos, bracket: (bracket, set())


def swapping(commander, cards, bracket, banned, combos, beat, passes, budget=None):
    beat(1, 0, 0)         # nothing found yet, nothing tried
    beat(1, 0, 1234)      # a second later: 1,234 swaps tried
    beat(2, 3, 5678)      # a later pass, three swaps found
    return cards


fastest._swap_until_stuck = swapping
start = {"commander": {"name": "Boss"}, "cards": [], "combos": [], "banned": set()}
fastest._climb(start, "3", 0, "Swapping cards", 0, 1)
steps = [step for step, _ in told]
check("nothing tried yet says only what it is doing", steps[0] == "Swapping cards", steps)
check("the count of swaps tried shows, and changes", steps[1] == "Swapping cards (1,234 tried)" and steps[1] != steps[2], steps)
check("a later pass and the swaps found show too", steps[2] == "Swapping cards, pass 2: 3 faster swaps so far (5,678 tried)", steps)
print("FAILURES:", failures or "none")
