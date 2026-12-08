"""The deck style label on Analyze: Aggro, Midrange, Control, Combo or Ramp, from the counts the pitch already has."""
from brewlist.deck_builder import deck_archetype

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


base = {"avg_mv": 3.2, "cheap_share": 0.3, "creature_share": 0.34, "interaction": 12, "ramp": 10, "wipes": 2, "counterspells": 0, "tutors": 1, "fast_mana": 1}
check("an ordinary deck is Midrange", deck_archetype(base)[0] == "Midrange", deck_archetype(base))
check("15 removal alone is still Midrange (it is the builder's own default mix)", deck_archetype({**base, "interaction": 15})[0] == "Midrange", '')
check("few creatures and many counters and wipes is Control", deck_archetype({**base, "creature_share": 0.15, "counterspells": 5, "wipes": 4})[0] == "Control", '')
check("a cheap creature deck is Aggro", deck_archetype({**base, "creature_share": 0.47, "avg_mv": 2.5})[0] == "Aggro", '')
check("a combo with tutors is Combo, ahead of the rest", deck_archetype({**base, "creature_share": 0.5, "avg_mv": 2.4, "tutors": 5}, combos=1)[0] == "Combo", '')
check("a combo with nothing to find it is not Combo", deck_archetype(base, combos=1)[0] == "Midrange", '')
check("19 ramp spells and a heavy curve is Ramp", deck_archetype({**base, "ramp": 19, "avg_mv": 4.2})[0] == "Ramp", '')
print("FAILURES:", fails or "none")
