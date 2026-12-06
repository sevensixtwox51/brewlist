# loaded by the tests: made-up decks from the local card index, and check()
import random, sys
sys.path.insert(0, '.')
from brewlist import turn_clock as t, brewlist_core as c
t.BLOCKS = False  # the older tests were written for opponents that never block; test_blocks.py turns it on
from brewlist.deck_builder import brew_to_card_entries
gp = c.gameplay_data_in_index()
def card(name, q=1):
    i = gp[c.normalize_name(name)]
    return {"name": name, "quantity": q, "type_line": i["type_line"], "color_identity": i.get("color_identity") or [], "mana_cost": i.get("mana_cost"), "cmc": i.get("cmc")}
def prep(cards, commander=None):
    brew = {"format": "commander", "commander": card(commander) if commander else None, "cards": [card(n, q) for n, q in cards]}
    return t._prepare(brew_to_card_entries(brew), None)
fails = []
def check(label, ok, got=''):
    print(('PASS ' if ok else 'FAIL ') + label, got); ok or fails.append(label)

