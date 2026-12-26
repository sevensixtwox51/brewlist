"""A land that enters tapped unless the deck has something it has none of (a planeswalker...) always enters tapped. The builder
and Analyze's swap tips counted it as untapped, and offered Innovative Commons to a deck with no planeswalker."""
from brewlist import deck_builder as db
from brewlist.brewlist_core import CardEntry

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


COMMONS = "This land enters tapped unless you control a planeswalker.\n{T}: Add {U} or {R}."
GEYSER = "({T}: Add {U} or {R}.)\nThis land enters tapped unless you control two or more basic lands."
SNARL = "As this land enters, you may reveal an Island or Mountain card from your hand. If you don't, this land enters tapped.\n{T}: Add {U} or {R}."
ROADS = "This land enters tapped unless you control a Mount or Vehicle.\n{T}: Add {R} or {W}."
PEAK = "This land enters tapped unless you control an Equipment.\n{T}: Add {R}.\n{4}{R}, {T}: Create a 2/2 red Dwarf creature token."

words = getattr(db, "_deck_words", None)
bare = words([("Creature — Bear", 1), ("Instant", 1)]) if words else None
full = words([("Legendary Planeswalker — Jace", 1), ("Basic Land — Island", 3), ("Artifact — Vehicle", 1), ("Artifact — Equipment", 1)]) if words else None
for name, text in (("a planeswalker land", COMMONS), ("a two-basics land", GEYSER), ("a reveal land", SNARL), ("a Mount or Vehicle land", ROADS), ("an Equipment land", PEAK)):
    got = (db._never_untaps(text, bare), db._never_untaps(text, full)) if words else None
    check(f"{name} is stuck tapped only without what it needs", got == (True, False), got)
if words:
    for name, text in (("a legendary creature (the commander)", "This land enters tapped unless you control a legendary creature.\n{T}: Add {R}."),
                       ("other lands", "This land enters tapped unless you control two or more other lands.\n{T}: Add {R}."),
                       ("opponents", "This land enters tapped unless you have two or more opponents.\n{T}: Add {R}."),
                       ("an always tapped land", "This land enters tapped.\n{T}: Add {R}.")):
        check(f"a condition about {name} is not judged by the card list", db._never_untaps(text, bare) is False)
    check("the dependable-land reading says tapped", db._reliable_land({"type_line": "Land", "oracle_text": COMMONS}, bare)[1] is True)

info = {"commons": {"oracle_text": COMMONS, "type_line": "Land"}}
real = db.gameplay_data_in_index
db.gameplay_data_in_index = lambda: info


def entry(name, type_line, quantity=1):
    return CardEntry(name=name, quantity=quantity, type_line=type_line, mana_cost="", cmc=0, section="mainboard", is_foil=False)


try:
    dual = {"name": "Commons", "type_line": "Land", "oracle_text": COMMONS, "color_identity": ["R", "U"]}
    deck = [entry("Island", "Basic Land — Island", 5), entry("Mountain", "Basic Land — Mountain", 5)]
    need = [{"color": "U", "have": 5, "need": 12}, {"color": "R", "have": 5, "need": 12}]
    check("a swap tip never offers it to a deck with no planeswalker", db.mana_fixes(deck, [dual], need, {"R", "U"}) == [])
    check("and does to a deck with one", [s["add"]["name"] for s in db.mana_fixes(deck + [entry("Jace", "Legendary Planeswalker — Jace")], [dual], need, {"R", "U"})] == ["Commons"])
finally:
    db.gameplay_data_in_index = real


def row(name, type_line, cost="", cmc=0, colors=(), quantity=1, text=""):
    return {"name": name, "type_line": type_line, "mana_cost": cost, "cmc": cmc, "color_identity": list(colors), "oracle_text": text,
            "quantity": quantity, "scryfall_id": name, "category": "Basic Lands" if "Basic" in type_line else "Lands" if "Land" in type_line else "Creatures",
            "legalities": {"commander": "Legal"}, "keywords": [], "set_code": "x", "collector_number": "1"}


view = [row(n, f"Basic Land — {n}", colors=[c], quantity=60) for n, c in (("Island", "U"), ("Mountain", "R"))]
view += [row("Commons", "Land", colors=["R", "U"], text=COMMONS)]
view += [row(f"Bear {c}{i}", "Creature — Bear", f"{{1}}{{{c}}}", 2, [c]) for c in "UR" for i in range(30)]
picks = [p["name"] for p in db.suggest_builder_cards([], view, "commander", None, target_size=100, commander_color_identity=["R", "U"], max_suggestions=100)]
check("Suggest leaves it out of a deck with no planeswalker", "Commons" not in picks, picks.count("Commons"))
walker = [entry("Jace", "Legendary Planeswalker — Jace")]
picks = [p["name"] for p in db.suggest_builder_cards(walker, view, "commander", None, target_size=100, commander_color_identity=["R", "U"], max_suggestions=100)]
check("and takes it with one", "Commons" in picks, picks[-6:])

print("FAILURES:", failures or "none")
raise SystemExit(1 if failures else 0)
