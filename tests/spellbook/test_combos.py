"""The saved combo list and the two bracket flags, on a tiny made-up file. Nothing is fetched."""
import gzip
import json
import tempfile
from collections import Counter
from pathlib import Path

from brewlist import brewlist_core as core, spellbook

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


def variant(number, pieces, colors="C", pop=1, status="OK", requires=(), combo_id=None):
    uses = []
    for piece in pieces:
        name, extra = (piece, {}) if isinstance(piece, str) else piece
        uses.append({"card": {"name": name}, "quantity": 1, "mustBeCommander": False, "usedFace": None, **extra})
    return {"id": combo_id or f"{number}-{number + 1}", "status": status, "identity": colors, "popularity": pop, "uses": uses,
            "requires": [{"template": {"name": t}} for t in requires], "produces": [{"feature": {"name": "Infinite mana"}}],
            "notablePrerequisites": "note"}


COMBOS = [
    variant(1, ["Alpha", "Beta"], pop=5),
    variant(2, ["Alpha", "Gamma"], pop=50),
    variant(3, ["Alpha", "Missing One"], colors="R", pop=9),
    variant(4, ["Alpha", ("Beta", {"mustBeCommander": True})]),
    variant(5, ["Alpha", "Beta"], requires=["A creature"]),
    variant(6, ["Alpha", "Beta"], status="D"),
    variant(7, ["Alpha", "Beta"], status="E", pop=2),
    variant(8, ["Alpha", ("Gamma", {"quantity": 2})], pop=3),
    variant(9, ["Alpha", "Beta"], combo_id="../evil"),
    variant(10, ["Alpha", "Missing One", "Missing Two"]),
    variant(11, [("Front Face // Back Face", {"usedFace": 2}), "Alpha"], pop=1),
]


def save(folder, text):
    path = Path(folder) / "combos.json.gz"
    path.write_bytes(gzip.compress(text.encode()))
    return path.as_uri()


def deck(*names, commander=()):
    return [core.CardEntry(name=n, quantity=1, type_line="", is_foil=False, section="commander" if n in commander else "main",
                           color_identity=["R"] if n == "Red Boss" else []) for n in names]


spellbook.MIN_COMBOS = 1
with tempfile.TemporaryDirectory() as folder:
    db = str(Path(folder) / "combos.sqlite")
    check("no copy yet: nothing to answer from", spellbook.find_combos(db, Counter(), set(), set()) is None)
    whole = json.dumps({"timestamp": "2026-01-01T00:00:00", "version": "x", "variants": COMBOS, "aliases": []})
    kept = spellbook.build(db, core._combo_card_key, url=save(folder, whole))
    check("drafts, 'any card like' combos and bad ids are left out", kept == 8, kept)
    check("status says how many", spellbook.status(db)["combos"] == 8)
    check("and the date on their file", spellbook.status(db)["published"] == "2026-01-01", spellbook.status(db))

    found = core._find_saved_combos(deck("Alpha", "Beta", "Gamma", "Front Face"), 8, db)
    check("combos held, most popular first", [c["popularity"] for c in found["included"]] == [50, 5, 2, 1], found["included"])
    check("two copies needed, one held: one away", [c["missing"] for c in found["almost_included"]] == [["Gamma"]], found["almost_included"])
    check("two-faced card found by its front face, back face noted",
          found["included"][-1]["back_faces"] == ["Front Face // Back Face"], found["included"][-1])
    check("shaped like the server's answers", set(found["included"][0]) == {"uses", "requires", "produces", "notes", "back_faces", "url", "popularity"}
          and found["included"][0]["url"].startswith("https://commanderspellbook.com/combo/"))

    found = core._find_saved_combos(deck("Alpha", "Beta", commander=("Beta",)), 8, db)
    check("a piece that must be the commander counts when it is", len(found["included"]) == 3, found["included"])
    check("three-card combo short of two isn't 'one away'", all(len(c["missing"]) == 1 for c in found["almost_included"]))
    check("outside the commander's colors: left out", all("Missing One" not in c["missing"] for c in found["almost_included"]))
    found = core._find_saved_combos(deck("Red Boss", "Alpha", commander=("Red Boss",)), 8, db)
    check("colorless combos fit a red deck, and a red one is offered too", ["Missing One"] in [c["missing"] for c in found["almost_included"]], found)
    short = core._find_saved_combos(deck("Red Boss", "Alpha", commander=("Red Boss",)), 1, db)
    check("the one-away list is capped, the total isn't",
          len(short["almost_included"]) == 1 and short["almost_included"][0]["popularity"] == 50 and short["almost_total"] == found["almost_total"] > 1, short)

    for label, text in (("cut off", whole[:len(whole) // 2]), ("not the combo file", '{"hello": 1}'), ("empty", '{"variants": []}')):
        try:
            spellbook.build(db, core._combo_card_key, url=save(folder, text))
            check(f"a download that is {label} is refused", False)
        except ValueError:
            check(f"a download that is {label} keeps the old copy", spellbook.status(db)["combos"] == 8)
    broken = Path(folder) / "broken.gz"
    broken.write_bytes(gzip.compress(whole.encode())[:200])
    try:
        spellbook.build(db, core._combo_card_key, url=broken.as_uri())
        check("a truncated archive is refused", False)
    except ValueError:
        check("a truncated archive is refused", spellbook.status(db)["combos"] == 8)
    check("nothing left behind", sorted(p.name for p in Path(folder).glob("combos.sqlite*")) == ["combos.sqlite"])

    # the flags: a tag counts for the cards of every tag beneath it
    tags = Path(folder) / "tags.gz"
    tag = lambda i, label, parents, cards: {"type": "oracle", "id": i, "label": label, "parent_ids": parents,
                                            "taggings": [{"oracle_id": c} for c in cards]}
    tags.write_bytes(gzip.compress("\n".join(json.dumps(t) for t in (
        tag("a", "mass land denial", [], ["o1"]), tag("b", "land wipe", ["a"], ["o2"]), tag("c", "deeper", ["b"], ["o3"]),
        tag("d", "extra turn", [], ["o4"]), tag("e", "ramp", [], ["o5"]))).encode()))
    names = {"one": "o1", "two": "o2", "three": "o3", "four": "o4", "five": "o5"}
    check("tags and everything under them", core._bracket_flag_names(names, str(tags)) ==
          {"massLandDenial": ["one", "three", "two"], "extraTurn": ["four"]}, core._bracket_flag_names(names, str(tags)))
    tags.write_bytes(gzip.compress(json.dumps(tag("e", "ramp", [], ["o5"])).encode()))
    check("a file without the tags gives no answer", core._bracket_flag_names(names, str(tags)) is None)

# with flags saved, their server is only asked for the rating
asked = []
core._commander_spellbook_send = lambda *a, **k: asked.append(a[0]) or {"bracketTag": "S", "cards": []}
core.bracket_flags_in_index = lambda *a: {"massLandDenial": ["armageddon", "liliana, dreadhorde general"], "extraTurn": ["time warp"]}
estimate = core.estimate_deck_bracket(deck("Armageddon", "Time Warp", "Liliana, Dreadhorde General"))
check("flags without asking", not asked and estimate["cards"]["armageddon"]["massLandDenial"] and estimate["cards"]["time warp"]["extraTurn"])
check("Liliana stays exempt", not estimate["cards"]["liliana, dreadhorde general"]["massLandDenial"])
check("the rating is asked for when wanted", core.estimate_deck_bracket(deck("Armageddon"), rating=True)["tag"] == "S" and asked == ["estimate-bracket"])

print("FAILURES:", len(failures) if failures else "none")
