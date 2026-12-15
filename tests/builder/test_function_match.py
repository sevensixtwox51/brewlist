"""Legalizer swaps are ranked by what the card does: the same job first, whatever the broad role buckets say."""
from brewlist import deck_builder as db
from brewlist.brewlist_core import CardEntry

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


members = {
    "tutor": ["demonic tutor", "grim tutor", "scheming scribe"],
    "wipe": ["toxic deluge", "damnation", "languish"],
    "cost": ["toxic deluge", "grim tutor", "withering boon", "damnation"],
    "boon": ["withering boon", "scheming scribe"],
    "odd": ["fun card", "grim tutor"],
}
labels = {"tutor": "tutor-to-hand", "wipe": "sweeper", "cost": "additional cost", "boon": "counterspell-creature", "odd": "fun ruling"}
groups = {t: [(n,) for n in m] for t, m in members.items()}
names = ["grim tutor", "damnation", "languish", "withering boon", "scheming scribe", "fun card"]

tier, why = db._function_match("demonic tutor", names, groups, labels)
check("a card with the same job tag is ranked as doing the same job", tier.get("grim tutor", 0) >= 2 and "tutor to hand" in why.get("grim tutor", ""), (tier, why))
check("a card that shares no job tag is not", "damnation" not in tier or tier["damnation"] < 2, tier)
tier, why = db._function_match("toxic deluge", names, groups, labels)
check("a board wipe is matched by board wipes", tier.get("damnation", 0) >= 2 and tier.get("languish", 0) >= 2, tier)
check("sharing only an incidental tag (an extra cost) is not the same job", tier.get("withering boon", 0) < 2 and tier.get("grim tutor", 0) < 2, tier)
check("a tag that says nothing is never the reason", "fun" not in " ".join(why.values()))
check("a card with no tags has nothing to match", db._function_match("nothing here", names, groups, labels) == ({}, {}))


# in suggest_replacements: the tutor leads even though EDHREC likes the others more, and it is offered although another role bucket holds it
def entry(n, section="mainboard"):
    return CardEntry(name=n, quantity=1, type_line="Sorcery", is_foil=False, section=section)


def cand(n, role_hint):
    return {"name": n, "scryfall_id": n, "category": role_hint, "type_line": "Sorcery", "color_identity": [], "cmc": 2, "mana_cost": "{1}",
            "set_code": "t", "collector_number": "1"}


deck = [entry("Cmdr", "commander"), entry("Demonic Tutor")]
db._filter_candidates = lambda *a, **k: [cand("Popular Pick", "Sorceries"), cand("Grim Tutor", "Instants"), cand("Another Pick", "Sorceries")]
db._pair_completers = lambda *a, **k: set()
db._card_role = lambda name, category, members: "Synergy" if category == "Sorceries" else "Interaction"   # the tutor sits in another bucket
db.game_changers_in_index = lambda: set()
db.gameplay_data_in_index = lambda: {}
db.budget_alt_data_in_index = lambda: {"groups": groups, "tag_labels": labels, "tag_by_name": {}}
db.edhrec_commander_view = lambda name, theme=None: {
    "synergy_data": {"popular pick": {"synergy": 0.6, "num_decks": 900}, "another pick": {"synergy": 0.3, "num_decks": 500}, "grim tutor": {"synergy": 0.2, "num_decks": 10}},
    "profile": {}, "deck_type": None}


def swaps(**kw):
    return [r["name"] for r in db.suggest_replacements("Demonic Tutor", "Sorceries", deck, [], "commander", None, None, **kw)]


check("without function matching the better-liked cards lead and the tutor isn't offered", swaps()[:1] == ["Popular Pick"] and "Grim Tutor" not in swaps(), swaps())
got = db.suggest_replacements("Demonic Tutor", "Sorceries", deck, [], "commander", None, None, match_function=True)
check("with it, the tutor leads", [r["name"] for r in got][:1] == ["Grim Tutor"], [r["name"] for r in got])
check("and says why", got and "same job as Demonic Tutor" in got[0]["reason"] and "tutor to hand" in got[0]["reason"], got[0]["reason"] if got else None)

check("the EDHREC figure stays in the reason next to the shared job", got and "synerg" in got[0]["reason"].lower(), got[0]["reason"] if got else None)

# cards that are merely alike (no shared job) do not outrank cards EDHREC backs
tag_alike = {"x": ["demonic tutor", "alike card"], "y": ["demonic tutor", "alike card"], "z": ["demonic tutor", "alike card"]}
db.budget_alt_data_in_index = lambda: {"groups": {**{t: [(n,) for n in m] for t, m in tag_alike.items()}}, "tag_labels": {"x": "plain a", "y": "plain b", "z": "plain c"}, "tag_by_name": {}}
db._filter_candidates = lambda *a, **k: [cand("Popular Pick", "Sorceries"), cand("Alike Card", "Sorceries")]
db._card_role = lambda *a, **k: "Synergy"
got = [r["name"] for r in db.suggest_replacements("Demonic Tutor", "Sorceries", deck, [], "commander", None, None, match_function=True)]
check("a card that only shares plain tags does not jump ahead of an EDHREC-backed one", got[:1] == ["Popular Pick"], got)

import inspect
from brewlist import legalizer as lg
check("the Legalizer asks for function matching", "match_function=True" in inspect.getsource(lg.replacement_options))
print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
