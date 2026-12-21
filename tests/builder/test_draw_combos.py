"""Picks never finish a combo that draws the game, in any bracket (Ganax with Draconic Visitor)."""
from brewlist import deck_builder as builder
from brewlist import fastest

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


draw = {"uses": ["Ganax, Astral Hunter", "Draconic Visitor"], "produces": ["Draw the game", "Infinite creature ETB"], "missing": ["Draconic Visitor"]}
win = {"uses": ["Kiki", "Conscripts"], "produces": ["Infinite combat damage", "Infinite creature tokens"], "missing": ["Conscripts"]}
builder.find_deck_combos = lambda entries, max_almost=8: {"almost_included": [draw, win]}
for bracket in ("1-2", "3", "4", "4+", "5", None):
    out = builder._pair_completers([object()], bracket)
    check(f"bracket {bracket}: the card that would make it a draw is left out", "draconic visitor" in out, out)
    check(f"bracket {bracket}: a winning pair is barred only in brackets 1-2 and 3", ("conscripts" in out) == (bracket in ("1-2", "3")), out)

asked = []


def partners(name, entries, counts=None):
    asked.append(name)
    combo = draw if name == "Draconic Visitor" else win
    return {"ganax, astral hunter" if combo is draw else "kiki"} if counts(combo) else set()


builder.pair_partners = partners
for name, other, barred in (("Draconic Visitor", "Ganax, Astral Hunter", True), ("Conscripts", "Kiki", False)):
    guard = builder._PairGuard([], "5")
    guard.took({"name": other})
    check(f"bracket 5: two new picks, {name} after {other}", guard.blocked({"name": name}) == barred)

fastest.estimate_deck_bracket = lambda entries: {"cards": {}}
fastest.estimate_wotc_bracket = lambda *a: ("5", "cEDH")
fastest._STATE["game_changers"] = set()
for bracket in ("3", "4", "5"):
    estimate, bad = fastest._bracket_problems({"name": "Ganax, Astral Hunter"}, [], [draw], bracket)
    check(f"Fastest, bracket {bracket}: the other half of a draw is taken out, not the commander", bad == {"draconic visitor"}, bad)

print("FAILURES:", failures or "none")
