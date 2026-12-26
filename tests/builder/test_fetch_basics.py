"""A land that searches for a basic can only find a color the deck has a basic of. Sonic (white, blue, red) got five such lands,
4 Island, 4 Mountain and no Plains, because other lands already made white and the fetchers counted as white sources too."""
from brewlist import deck_builder as db
from brewlist.brewlist_core import CardEntry

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


def row(name, type_line, cost="", cmc=0, colors=(), quantity=1, text=""):
    return {"name": name, "type_line": type_line, "mana_cost": cost, "cmc": cmc, "color_identity": list(colors), "oracle_text": text,
            "quantity": quantity, "scryfall_id": name, "category": "Basic Lands" if "Basic" in type_line else "Lands" if "Land" in type_line else "Creatures",
            "legalities": {"commander": "Legal"}, "keywords": [], "set_code": "x", "collector_number": "1"}


basics = {"Plains": "W", "Island": "U", "Mountain": "R"}
FETCH = "{T}, Sacrifice this land: Search your library for a basic land card, put it onto the battlefield tapped, then shuffle."
view = [row(name, f"Basic Land — {name}", colors=[c], quantity=60) for name, c in basics.items()]
view += [row(f"Fetch {i}", "Land", text=FETCH) for i in range(5)]
view += [row(f"White dual {i}", "Land", colors=["W"], text="{T}: Add {W} or {U}.") for i in range(14)]   # white is well covered already
view += [row(f"Bear {c}{i}", "Creature — Bear", f"{{1}}{{{c}}}", 2, [c]) for c, n in (("W", 3), ("U", 14), ("R", 14)) for i in range(n)]

picks = db.suggest_builder_cards([], view, "commander", None, target_size=100, commander_color_identity=["R", "U", "W"], max_suggestions=100)
got = {p["name"]: p.get("quantity", 1) for p in picks if p["name"] in basics}
fetchers = [p["name"] for p in picks if p["name"].startswith("Fetch")]
check("the deck has lands that search for a basic", len(fetchers) >= 3, fetchers)
check("so every color they can find has at least two basics", all(got.get(n, 0) >= 2 for n in basics), got)

# only Plains or Island: red is not something it can find
named = "{T}, Sacrifice this land: Search your library for a basic Plains or Island card, put it onto the battlefield, then shuffle."
check("a land that names its types looks only for those", db._basic_colors_sought(named) == {"W", "U"}, db._basic_colors_sought(named))
check("a ramp spell for two basics looks for any", db._basic_colors_sought("Search your library for up to two basic land cards, reveal them.") == set("WUBRG"))
check("a land that searches for nothing basic", db._basic_colors_sought("Search your library for a Mountain or Plains card.") == set())

# Analyze counts a fetching land as a source of a color only when the deck has that basic
info = {"wilds": {"oracle_text": FETCH}, "tower": {"oracle_text": "{T}: Add one mana of any color in your commander's color identity."}}
real = db.gameplay_data_in_index
db.gameplay_data_in_index = lambda: info


def entry(name, type_line, cost="", cmc=0, quantity=1):
    return CardEntry(name=name, quantity=quantity, type_line=type_line, mana_cost=cost, cmc=cmc, section="mainboard", is_foil=False)


try:
    deck = [entry("Wilds", "Land", quantity=4), entry("Mountain", "Basic Land — Mountain", quantity=4),
            entry("White thing", "Creature", "{W}{W}", 2), entry("Red thing", "Creature", "{R}", 1)]
    have = {r["color"]: r["have"] for r in db.deck_color_sources(deck)}
    check("no Plains: the fetchers are not white sources", have.get("W") == 0, have)
    check("and still red ones", have.get("R") == 8, have)
    have = {r["color"]: r["have"] for r in db.deck_color_sources(deck + [entry("Plains", "Basic Land — Plains")])}
    check("with one Plains they are", have.get("W") == 5, have)
    have = {r["color"]: r["have"] for r in db.deck_color_sources([entry("Tower", "Land")] + deck)}
    check("a land that taps for any color still counts", have.get("W") == 1, have)

    # the land-swap tips never take the last basic the fetchers can find
    dual = {"name": "Dual", "type_line": "Land", "oracle_text": "{T}: Add {R} or {U}.", "color_identity": ["R", "U"]}
    deck = [entry("Wilds", "Land", quantity=4), entry("Plains", "Basic Land — Plains"), entry("Mountain", "Basic Land — Mountain", quantity=4)]
    need = [{"color": "W", "have": 5, "need": 5}, {"color": "U", "have": 4, "need": 12}, {"color": "R", "have": 8, "need": 8}]
    swaps = db.mana_fixes(deck, [dual], need, {"R", "U", "W"})
    check("the last Plains stays", all(s["remove"] != "Plains" for s in swaps), swaps)
finally:
    db.gameplay_data_in_index = real

print("FAILURES:", failures or "none")
raise SystemExit(1 if failures else 0)
