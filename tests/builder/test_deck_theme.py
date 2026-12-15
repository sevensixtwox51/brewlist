"""Legalizer swaps follow the way the deck is built: the deck's theme is read from its cards, and swaps are asked for against that theme."""
from brewlist import deck_builder as db
from brewlist import legalizer as lg
from brewlist.brewlist_core import CardEntry

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


def page(rates, total=100):
    return {"num_decks": total, "cards": {n: {"name": n, "synergy": 0.1, "num_decks": int(r * total)} for n, r in rates.items()}}


# Three ways to build the commander; "staple" is played everywhere, the rest belong to one way each.
PAGES = {
    "wheels": page({"staple": 0.9, "wheel a": 0.8, "wheel b": 0.7, "wheel c": 0.7, "life a": 0.05, "life b": 0.05}),
    "lifegain": page({"staple": 0.9, "wheel a": 0.05, "wheel b": 0.05, "life a": 0.8, "life b": 0.7, "life c": 0.7}),
    "combo": page({"staple": 0.9, "wheel a": 0.1, "life a": 0.1, "combo a": 0.8, "combo b": 0.8}),
}
PROFILE = {"themes": [{"slug": s, "value": s.title(), "count": 100 - i} for i, s in enumerate(PAGES)]}
calls = []
db.commander_profile = lambda name: PROFILE
db.commander_theme_page = lambda name, slug: PAGES[slug]

check("a deck of wheel cards is a Wheels deck", (db.detect_deck_theme("Cmdr", {"staple", "wheel a", "wheel b", "wheel c"}) or {}).get("slug") == "wheels")
check("a deck of lifegain cards is a Lifegain deck", (db.detect_deck_theme("Cmdr", {"staple", "life a", "life b", "life c"}) or {}).get("slug") == "lifegain")
check("a deck of cards every build plays has no clear theme", db.detect_deck_theme("Cmdr", {"staple"}) is None)
check("a deck split evenly between two builds has no clear theme", db.detect_deck_theme("Cmdr", {"wheel a", "wheel b", "life a", "life b"}) is None)
check("a double-faced card is matched by its front face", (db.detect_deck_theme("Cmdr", {"staple", "life a // back", "life b", "life c"}) or {}).get("slug") == "lifegain")
PROFILE = {"themes": [PROFILE["themes"][0]]}
check("a commander with one listed build has nothing to tell apart", db.detect_deck_theme("Cmdr", {"wheel a", "wheel b", "wheel c"}) is None)
PROFILE = {"themes": []}
check("no listed builds: no theme", db.detect_deck_theme("Cmdr", {"wheel a"}) is None)

# suggest_replacements asks for the detected theme only when asked to match the deck, and never overrides a chosen one
PROFILE = {"themes": [{"slug": s, "value": s.title(), "count": 100 - i} for i, s in enumerate(PAGES)]}


def entry(name, section="mainboard"):
    return CardEntry(name=name, quantity=1, type_line="Creature", is_foil=False, section=section)


deck = [entry("Cmdr", "commander")] + [entry(n) for n in ("Life A", "Life B", "Life C", "Staple", "Target")]
asked = []


def fake_view(name, theme=None):
    asked.append(theme)
    return {"synergy_data": {}, "profile": {}, "deck_type": None}


db.edhrec_commander_view = fake_view
db._filter_candidates = lambda *a, **k: [{"name": "Swap", "scryfall_id": "s", "category": "Creatures", "type_line": "Creature", "color_identity": [], "cmc": 2,
                                          "mana_cost": "{1}", "set_code": "t", "collector_number": "1"}]
db._pair_completers = lambda *a, **k: set()


def swaps(**kw):
    asked.clear()
    db.suggest_replacements("Target", "Creatures", deck, [], "commander", None, None, **kw)
    return list(asked)


check("without matching, the commander's usual build is used", swaps() == [None], swaps())
check("with matching, the build the deck follows is asked for", swaps(match_deck_theme=True) == ["lifegain"], swaps(match_deck_theme=True))
check("a build the player chose is kept", swaps(match_deck_theme=True, edhrec_theme="combo") == ["combo"], swaps(match_deck_theme=True, edhrec_theme="combo"))
db.detect_deck_theme = lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))
check("if EDHREC can't be reached the swaps still come, from the usual build", swaps(match_deck_theme=True) == [None], swaps(match_deck_theme=True))


# a swap's "fit" reason names a tag only when several of the deck's own cards carry it
def cand(n):
    return {"name": n, "scryfall_id": n, "category": "Creatures", "type_line": "Creature", "color_identity": [], "cmc": 2, "mana_cost": "{1}",
            "set_code": "t", "collector_number": "1"}


db.detect_deck_theme = lambda *a, **k: None
db.edhrec_commander_view = lambda name, theme=None: {"synergy_data": {}, "profile": {}, "deck_type": None}
db._card_role = lambda *a, **k: "Synergy"
db.game_changers_in_index = lambda: set()
db.gameplay_data_in_index = lambda: {}
tag_members = {"big": ["life a", "life b", "life c", "staple", "swap one", "swap two", "swap three"], "egg": ["life a", "swap egg"]}
db.budget_alt_data_in_index = lambda: {"groups": {t: [(n,) for n in m] for t, m in tag_members.items()},
                                       "tag_labels": {"big": "big mana", "egg": "egg"}, "tag_by_name": {}}
db._filter_candidates = lambda *a, **k: [cand(n) for n in ("Swap One", "Swap Two", "Swap Three", "Swap Egg")]
reasons = {r["name"]: r["reason"] for r in db.suggest_replacements("Target", "Creatures", deck, [], "commander", None, None, match_deck_theme=True)}
check("a tag four of the deck's cards carry is named, with the count", 'matches your deck on "big mana" (4 of your cards)' in reasons.get("Swap One", ""), reasons)
check("a tag only one card carries is not a reason", "egg" not in reasons.get("Swap Egg", ""), reasons)

import inspect
check("the Legalizer asks for theme matching", "match_deck_theme=True" in inspect.getsource(lg.replacement_options))
print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
