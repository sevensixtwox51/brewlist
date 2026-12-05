"""Suggest adds basic lands in WUBRG order. A deck is listed, and shuffled by the simulators, in the order it was added
to, so an order that changed with each start of the app made the same collection give different answers."""
from brewlist.deck_builder import suggest_builder_cards

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


def row(name, type_line, cost="", cmc=0, colors=(), quantity=1):
    return {"name": name, "type_line": type_line, "mana_cost": cost, "cmc": cmc, "color_identity": list(colors), "oracle_text": "",
            "quantity": quantity, "scryfall_id": name, "category": "Basic Lands" if "Basic" in type_line else "Creatures",
            "legalities": {"commander": "Legal"}, "keywords": [], "set_code": "x", "collector_number": "1"}


basics = {"Plains": "W", "Island": "U", "Swamp": "B", "Mountain": "R", "Forest": "G"}
view = [row(name, f"Basic Land — {name}", colors=[c], quantity=60) for name, c in reversed(list(basics.items()))]
view += [row(f"Bear {c}{i}", "Creature — Bear", f"{{1}}{{{c}}}", 2, [c]) for c in basics.values() for i in range(4)]

for colors in (["G", "R", "W"], ["B", "G", "R", "U", "W"], ["R", "W"]):
    picks = suggest_builder_cards([], view, "commander", None, target_size=100, commander_color_identity=colors, max_suggestions=100)
    got = [p["name"] for p in picks if p["name"] in basics]
    want = [name for name, c in basics.items() if c in colors]
    check(f"{''.join(colors)}: basics come in WUBRG order", got == want, (got, [p["name"] for p in picks][:5]))

print("FAILURES:", failures or "none")
