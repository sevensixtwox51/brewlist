"""WotC's Commander Brackets as of the December 14, 2026 update: the estimate, the Permanent Fast Mana list, what counts as a
two-card combo, the builder's caps for the intended bracket, and the temporary file of announced changes."""
import os

from brewlist import brewlist_core as core, deck_builder as builder, fastest

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


def bracket(*args):
    return core.estimate_wotc_bracket(*args)[0]


# (Game Changers, two-card combo, mass land denial, extra turns, Permanent Fast Mana Game Changers)
check("a plain deck is Bracket 1-2", bracket(0, False, False, 0) == "1-2")
check("one extra-turn card is still 1-2", bracket(0, False, False, 1) == "1-2")
check("two extra-turn cards leave Brackets 1 to 3", bracket(0, False, False, 2) == "4")
check("a two-card combo leaves 1-2 (and 3)", bracket(0, True, False, 0) == "4" and bracket(2, True, False, 0) == "4")
check("1 to 3 Game Changers is Bracket 3", bracket(1, False, False, 0) == "3" and bracket(3, False, False, 1) == "3")
check("a Permanent Fast Mana Game Changer is at least Bracket 4", bracket(1, False, False, 0, 1) == "4")
check("4 to 6 Game Changers is Bracket 4", bracket(4, False, False, 0) == "4" and bracket(6, True, False, 3, 2) == "4")
check("up to three Permanent Fast Mana is Bracket 4, four is Bracket 5", bracket(6, False, False, 0, 3) == "4" and bracket(6, False, False, 0, 4) == "5")
check("7 Game Changers is Bracket 5", bracket(7, False, False, 0) == "5")
check("mass land denial is only for Bracket 5", bracket(0, False, True, 0) == "5" and bracket(5, True, True, 3, 3) == "5")
check("the new names", [core.estimate_wotc_bracket(*a)[1] for a in ((0, False, False, 0), (2, False, False, 0), (5, False, False, 0), (8, False, False, 0))]
      == ["Exhibition / Battlecruiser", "Clash", "High-Power", "Unlimited"])
check("the limits are the published ones", core.WOTC_BRACKET_GAME_CHANGER_MAX == {1: 0, 2: 0, 3: 3, 4: 6}
      and core.WOTC_BRACKET_FAST_MANA_MAX == {1: 0, 2: 0, 3: 0, 4: 3} and core.EXTRA_TURN_LOW_QUANTITY_MAX == 1)

check("the Permanent Fast Mana category has the 12 cards on WotC's page, and not Sol Ring",
      len(core.PERMANENT_FAST_MANA) == 12 and "sol ring" not in core.PERMANENT_FAST_MANA
      and {"mox opal", "gaea's cradle", "serra's sanctum", "gemstone caverns"} <= core.PERMANENT_FAST_MANA)

check("a combo that makes an infinite loop counts", core.creates_loop_lock_or_win({"produces": ["Infinite colorless mana"]}))
check("so do near-infinite results, a lock and a win",
      all(core.creates_loop_lock_or_win({"produces": [p]}) for p in ("Near-infinite damage", "Lock", "Win the game", "Target opponent loses the game")))
# a pair whose only result is a lock (no infinite loop, no win) is a softer case: not a two-card combo for the estimate
check("a lock-only pair does not count as a two-card combo",
      not core._has_two_card_combo({"included": [{"uses": ["a", "b"], "produces": ["Prevent all damage that would be dealt to you", "Lock"]}]})
      and core.is_lock_only({"produces": ["Lock"]}))
check("a pair that locks and also loops still counts",
      core._has_two_card_combo({"included": [{"uses": ["a", "b"], "produces": ["Infinite landfall triggers", "Lock"]}]})
      and core._has_two_card_combo({"included": [{"uses": ["a", "b"], "produces": ["Lock", "Target opponent loses the game"]}]}))
check("a pair that only draws or exiles a library does not", not core.creates_loop_lock_or_win({"produces": ["Draw the game", "Exile your library"]}))
check("the deck's combo check ignores that kind of pair",
      not core._has_two_card_combo({"included": [{"uses": ["a", "b"], "produces": ["Draw the game"]}]})
      and core._has_two_card_combo({"included": [{"uses": ["a", "b"], "produces": ["Infinite mana"]}]})
      and not core._has_two_card_combo({"included": [{"uses": ["a", "b", "c"], "produces": ["Infinite mana"]}]}))

# the builder's caps for the intended bracket
check("the builder's Game Changer caps", builder._INTENDED_BRACKET_GC_CAP == {"1-2": 0, "3": 3, "4": 6}
      and builder._INTENDED_BRACKET_FAST_MANA_CAP == {"1-2": 0, "3": 0, "4": 3}
      and "5" not in builder._INTENDED_BRACKET_GC_CAP and "4+" not in builder._INTENDED_BRACKET_GC_CAP)
check("a Permanent Fast Mana Game Changer is told apart from other Game Changers",
      builder._fast_mana_game_changer("Mox Opal", {"mox opal"}) and not builder._fast_mana_game_changer("Mox Opal", set())
      and not builder._fast_mana_game_changer("Entomb", {"entomb"}))

# the search for the fastest deck
check("two-card combos are barred in Brackets 1 to 3 in the search, allowed with no limits",
      not fastest.pairs_allowed("1-2") and not fastest.pairs_allowed("3") and fastest.pairs_allowed("4+"))
check("a search with no limits ranks above every estimate", all(fastest._RANK["4+"] >= fastest._RANK[k] for k in ("1-2", "3", "4", "5")))

# the temporary file of announced changes: it exists only while WotC is ahead of the card database, so the test writes its own
import json
import tempfile
real_hot, real_path = core._hot_index_section, core.PENDING_CHANGES_PATH
fd, tmp_pending = tempfile.mkstemp(suffix=".json")
with os.fdopen(fd, "w", encoding="utf-8") as f:
    json.dump({"game_changers_add": ["Griselbrand", "Entomb", "Mana Drain", "Mox Opal"],
               "game_changers_remove": ["Biorhythm", "Consecrated Sphinx"], "unbanned": ["Griselbrand"]}, f)
try:
    core.PENDING_CHANGES_PATH = tmp_pending
    old_list = {"biorhythm", "consecrated sphinx", "sol ring-not-here"}
    core._hot_index_section = lambda name, path: sorted(old_list) if name == "game_changers" else {"griselbrand": "Banned", "entomb": "Legal"}
    changed = core.game_changers_in_index()
    check("announced additions and removals are applied while the database lacks them",
          {"entomb", "mana drain", "mox opal", "griselbrand"} <= changed and "biorhythm" not in changed and "consecrated sphinx" not in changed, sorted(changed)[:8])
    check("an announced unban is applied", core.commander_legality_in_index().get("griselbrand") == "Legal")
    every_addition = {core.normalize_name(n) for n in core.pending_commander_changes()["game_changers_add"]}
    core._hot_index_section = lambda name, path: sorted(every_addition | {"biorhythm"}) if name == "game_changers" else {"griselbrand": "Banned"}
    check("once the database has every addition, the file is ignored", core.pending_commander_changes() == {})
    check("so a later change by WotC is not fought", "biorhythm" in core.game_changers_in_index())
    check("and the database's legality stands", core.commander_legality_in_index().get("griselbrand") == "Banned")
    core.PENDING_CHANGES_PATH = tmp_pending + ".missing"
    check("with no file, nothing is pending", core.pending_commander_changes() == {})
finally:
    core._hot_index_section, core.PENDING_CHANGES_PATH = real_hot, real_path
    os.remove(tmp_pending)

print("FAILURES:", fails or "none")
