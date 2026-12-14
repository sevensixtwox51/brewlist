"""Optimize and Suggest: in Brackets 1-2 and 3 they must not offer a card that finishes a two-card combo that loops, locks or wins."""
from brewlist import deck_builder as db
from brewlist.brewlist_core import CardEntry

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


def entry(name, section="mainboard", type_line="Creature"):
    return CardEntry(name=name, quantity=1, type_line=type_line, is_foil=False, section=section)


def cand(name):
    return {"name": name, "scryfall_id": "x-" + name, "category": "Creatures", "type_line": "Creature", "color_identity": [], "cmc": 2, "mana_cost": "{1}{R}",
            "set_code": "tst", "collector_number": "1"}


PAIR = {"uses": ["Piece A", "Piece B"], "missing": ["Piece B"], "requires": [], "produces": ["Infinite mana"], "url": "u1"}
TRIO = {"uses": ["Piece C", "Piece D", "Piece E"], "missing": ["Piece E"], "requires": [], "produces": ["Infinite mana"], "url": "u2"}
LOCK = {"uses": ["Piece F", "Piece G"], "missing": ["Piece G"], "requires": [], "produces": ["Lock", "Prevent all damage that would be dealt to you"], "url": "u3"}

wip = [entry("Cmdr", "commander"), entry("Piece A"), entry("Piece C"), entry("Piece D"), entry("Piece F")] + [entry(f"Filler {i}") for i in range(6)]

db.find_deck_combos = lambda entries: {"included": [], "almost_included": [PAIR, TRIO, LOCK]}
db._filter_candidates = lambda *a, **k: [cand("Piece B"), cand("Piece E"), cand("Piece G")]
db.edhrec_commander_view = lambda *a, **k: {"synergy_data": {}}
db._card_role = lambda name, category, members: "filler"
db.game_changers_in_index = lambda: set()


def offered(bracket):
    out = db.optimize_builder_combos(wip, [], "commander", None, None, intended_bracket=bracket)
    return {p["add"]["name"] for p in out}


b3 = offered("3")
check("Bracket 3: the two-card combo is not offered", "Piece B" not in b3, b3)
check("Bracket 3: a three-card combo still is", "Piece E" in b3, b3)
check("Bracket 3: a lock-only pair still is (only a softer warning)", "Piece G" in b3, b3)
check("Bracket 1-2: the two-card combo is not offered", "Piece B" not in offered("1-2"))
check("Bracket 4: the two-card combo is offered", "Piece B" in offered("4"))
check("no bracket picked: the two-card combo is offered", "Piece B" in offered(None))
print("FAILURES:", fails or "none")
