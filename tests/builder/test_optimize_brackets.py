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

db.find_deck_combos = lambda entries, max_almost=8: {"included": [], "almost_included": [PAIR, TRIO, LOCK]}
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
# the same rule for every pick Suggest makes: cards that would finish a two-card combo are kept out of its pool
check("pair completers are found for Bracket 3", db._pair_completers(wip, "3") == {"piece b"}, db._pair_completers(wip, "3"))
check("and for Bracket 1-2", db._pair_completers(wip, "1-2") == {"piece b"})
check("not for Bracket 4, 5 or no bracket", all(db._pair_completers(wip, b) == set() for b in ("4", "5", None)))
pool = [cand("Piece B"), cand("Piece E"), dict(cand("Piece Z // Other"), name="Piece B // Other Face")]
check("they are dropped from a pool, a double-faced card by its front face too", [c["name"] for c in db._without_pair_completers(pool, {"piece b"})] == ["Piece E"])
check("an empty set leaves the pool alone", db._without_pair_completers(pool, set()) == pool)
# one batch must not add both halves of a pair: neither card is in the deck yet, so only the batch itself can see it
real = db._PairGuard([entry("Kenrith, the Returned King", "commander")], "3")
a, b = {"name": "Isochron Scepter"}, {"name": "Dramatic Reversal"}
check("a pair of two new cards: the first is fine", not real.blocked(a))
real.took(a)
check("the second would finish a two-card combo with it, so it is blocked (real combo list)", real.blocked(b))
check("an unrelated card is not", not real.blocked({"name": "Sol Ring"}))
check("a double-faced card is matched by its front face", real.blocked({"name": "Dramatic Reversal // Other Face"}))
check("Bracket 4: nothing is blocked", not (lambda g: (g.took(a), g.blocked(b))[1])(db._PairGuard([entry("Kenrith, the Returned King", "commander")], "4")))
check("use_combos off: nothing is blocked", not (lambda g: (g.took(a), g.blocked(b))[1])(db._PairGuard([entry("Kenrith, the Returned King", "commander")], "3", enabled=False)))

# every one-card-away combo is read, not only the 8 most popular
many = [{"uses": [f"Have {i}", f"Need {i}"], "missing": [f"Need {i}"], "requires": [], "produces": ["Infinite mana"]} for i in range(20)]
db.find_deck_combos = lambda entries, max_almost=8: {"included": [], "almost_included": many[:max_almost]}
check("pair completers include ones beyond the 8 most popular", "need 15" in db._pair_completers(wip, "3"), len(db._pair_completers(wip, "3")))
print("FAILURES:", fails or "none")
