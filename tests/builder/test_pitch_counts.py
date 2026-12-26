"""The Rule 0 draft says only what the deck does: a counterspell counts once however many tags it has, and commander damage is
named only when the Turn Clock actually wins that way."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from brewlist import brewlist_core as core  # noqa: E402
from brewlist.deck_builder import deck_pitch_draft  # noqa: E402

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


gameplay = core.gameplay_data_in_index()


def entry(name, section="mainboard"):
    info = gameplay[core.normalize_name(name)]
    return core.CardEntry(name=name, quantity=1, type_line=info["type_line"], is_foil=False, section=section,
                          cmc=info.get("cmc"), mana_cost=info.get("mana_cost") or "")


COUNTERS = ["Swan Song", "Arcane Denial", "Pact of Negation"]  # each carries two or three counterspell tags
CREATURES = ["Orcish Bowmasters", "Twilight Prophet", "Marauding Blight-Priest", "Gray Merchant of Asphodel"]
entries = [entry("Princess Irulan Corrino", "commander")] + [entry(n) for n in COUNTERS + CREATURES]


def text(clock):
    return deck_pitch_draft(entries, "Princess Irulan Corrino", "Legendary Creature — Human Noble Advisor", None,
                            {"clock": clock})["text"]


def clock(commander, table=50.0, **more):
    return {"table_kill_rate": table, "kill_rate": 80.0, "median_turn": 10, "fast_turn": 8, "table_median_turn": 12, "max_turn": 15,
            "how_won": {"commander": commander, "combat": table - commander}, **more}


never = text(clock(0.0))
check("three counterspell cards are three counterspells", "3 counterspells" in never, never)
check("no commander damage when the simulation never wins that way", "commander damage" not in never, never)
check("the way it did win is named", "wins by combat damage." in never, never)
check("nor when it is a rare fluke", "commander damage" not in text(clock(2.0)), text(clock(2.0)))
check("named when a good share of wins come that way", "commander damage" in text(clock(20.0)), text(clock(20.0)))
check("not guessed when there was no simulation", "commander damage" not in text(None), text(None))

drains = text(clock(0.0, how_won={"drain": 35.0, "combat": 15.0}))
check("the bigger share comes first", "mostly wins by incremental life drain, sometimes by combat damage." in drains, drains)
even = text(clock(0.0, how_won={"drain": 26.0, "combat": 24.0}))
check("neither is 'mostly' when they are close", "wins by incremental life drain or combat damage." in even, even)
check("the turns are the simulation's", "first opponent around turn 10 (turn 8 on a fast draw) and the whole table around turn 12." in never, never)
fought = deck_pitch_draft(entries, "Princess Irulan Corrino", "Legendary Creature", None,
                          {"clock": clock(0.0), "fight": {"table_median_turn": 14, "table_kill_rate": 60.0, "max_turn": 15}})["text"]
check("and what happens when they fight back", "Against opponents who fight back, the table usually falls around turn 14." in fought, fought)
rarely = deck_pitch_draft(entries, "Princess Irulan Corrino", "Legendary Creature", None,
                          {"clock": clock(0.0), "fight": {"table_median_turn": None, "table_kill_rate": 22.0, "max_turn": 15}})["text"]
check("or how seldom it gets there", "finishes the whole table in only 22.0% of games by turn 15." in rarely, rarely)
slow = text(clock(0.0, table=3.0, kill_rate=20.0, median_turn=None, table_median_turn=None))
check("a deck that rarely kills says so", "takes out an opponent in only 20.0% of games by turn 15." in slow, slow)

# the page asks for the draft once the simulations are in
import app as brew_app  # noqa: E402

client = brew_app.app.test_client()
body = {"commander": {"name": "Princess Irulan Corrino", "type_line": "Legendary Creature — Human Noble Advisor"},
        "cards": [{"name": n, "quantity": 1, "type_line": gameplay[core.normalize_name(n)]["type_line"]} for n in COUNTERS + CREATURES],
        "facts": {"combos_included": 0, "wotc_bracket": [3, "Clash"], "game_changers": 0},
        "clock": clock(0.0), "fight": None}
got = client.post("/builder/pitch", json=body).get_json()
check("the draft comes back from the simulations", "wins by combat damage." in got.get("text", ""), got)
check("with the real mana values", "average mana value of 0.0" not in got.get("text", "0.0"), got)
check("an empty deck has no draft", client.post("/builder/pitch", json={"cards": []}).get_json() == {"text": ""})
wide = text(clock(0.0, table_median_turn=None, table=44.8))
check("with no usual turn for the whole table, how often it gets there is said",
      "around turn 10 (turn 8 on a fast draw), and the whole table in 44.8% of games by turn 15." in wide, wide)
slower = deck_pitch_draft(entries, "Princess Irulan Corrino", "Legendary Creature", None,
                          {"clock": clock(0.0), "fight": {"median_turn": 12, "table_median_turn": None, "table_kill_rate": 9.1, "max_turn": 12}})["text"]
check("fighting back: the first opponent still usually falls",
      "Against opponents who fight back, its first opponent usually falls around turn 12 and the whole table in only 9.1% of games by turn 12." in slower, slower)
print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
