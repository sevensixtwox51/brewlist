"""The Fastest search's Bracket 4: up to 6 Game Changers, 3 of them Permanent Fast Mana, no mass land denial."""
from brewlist import fastest

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else got)
    if not ok:
        fails.append(name)


FAST = ["ancient tomb", "mana vault", "chrome mox", "mox diamond", "grim monolith"]
OTHER = [f"changer {i}" for i in range(7)]
fastest._STATE["game_changers"] = frozenset(FAST + OTHER)


def deck(names):
    return [{"name": n, "quantity": 1, "type_line": "Artifact"} for n in names] + [{"name": "Island", "quantity": 90, "type_line": "Basic Land"}]


def kept(bracket, names):
    return [c["name"] for c in fastest._within_game_changers("cmd", deck(names), bracket) if c["name"] != "Island"]


check("there is a Bracket 4 search, between 3 and 5", fastest.BRACKETS == ("1-2", "3", "4", "4+"))
check("two-card combos are allowed in 4", fastest.pairs_allowed("4"))
check("it has its own results file", fastest.results_path("d", "4").endswith("fastest_4.json"))
got = kept("4", FAST + OTHER)
check("4 keeps six Game Changers, three of them fast mana", len(got) == 6 and sum(n in FAST for n in got) == 3, got)
got = kept("3", FAST + OTHER)
check("3 still keeps three and no fast mana", len(got) == 3 and not any(n in FAST for n in got), got)
check("1-2 still keeps none", kept("1-2", FAST + OTHER) == [])
check("5 keeps all", len(kept("4+", FAST + OTHER)) == len(FAST + OTHER))


class Entry:
    def __init__(self, name):
        self.name = name


flags = {"armageddon": {"massLandDenial": True}, "time warp": {"extraTurn": True}, "temporal mastery": {"extraTurn": True}}
real = fastest.estimate_deck_bracket
fastest.estimate_deck_bracket = lambda entries: {"cards": flags}
try:
    names = FAST + OTHER + list(flags)
    estimate, bad = fastest._bracket_problems({"name": "cmd"}, [Entry(n) for n in names], [], "4")
    check("over 4: mass land denial has to go, extra turns may stay", "armageddon" in bad and "time warp" not in bad and "temporal mastery" not in bad, bad)
    check("over 4: fast mana beyond three has to go", len([n for n in bad if n in FAST]) >= 2, bad)
    estimate, bad = fastest._bracket_problems({"name": "cmd"}, [Entry("time warp"), Entry("temporal mastery")], [], "4")
    check("two extra-turn cards are fine in 4", not bad and estimate == "4", (estimate, bad))
    estimate, bad = fastest._bracket_problems({"name": "cmd"}, [Entry("time warp"), Entry("temporal mastery")], [], "3")
    check("but not in 3", len(bad) == 1, (estimate, bad))
finally:
    fastest.estimate_deck_bracket = real

from brewlist.fastest_page import FASTEST_BODY
check("the page has the button", 'data-b="4">Bracket 4' in FASTEST_BODY)

from brewlist.fastest_page import FASTEST_STYLE
check("the two-card combo box is really hidden in brackets 1 to 3", ".fk-blocks[hidden] { display:none; }" in FASTEST_STYLE)

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
