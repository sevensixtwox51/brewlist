"""Fastest table kill: swaps keep a deck's shape, so a card's role has to be told the way Suggest and Analyze tell it."""
from brewlist import fastest

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


for name, type_line, role in (("Island", "Basic Land — Island", "Lands"), ("Sol Ring", "Artifact", "Ramp"),
                              ("Swords to Plowshares", "Instant", "Interaction"), ("Grizzly Bears", "Creature — Bear", "Synergy")):
    got = fastest._role(name, type_line)
    check(f"{name} is {role}", got == role, got)
print("FAILURES:", failures or "none")
