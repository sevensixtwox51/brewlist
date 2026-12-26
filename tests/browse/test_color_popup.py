"""Collection's color grid: clicking a combination shows your commanders there (the number on the tile), then the most played ones."""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


import app as A  # noqa: E402
from brewlist import collection_health as H  # noqa: E402


def card(name, ci, layout="normal"):
    return {"name": name, "color_identity": list(ci), "scryfall_id": "id-" + name, "layout": layout}


def rating(pct, core):
    return {"pct": pct, "core_owned": core, "core_total": 40}


# 12 viable white commanders, 10 that are not, a blue one, and one white one EDHREC has no data for
gameplay = {f"good {i:02}": card(f"Good {i:02}", "W") for i in range(12)}
gameplay.update({f"weak {i:02}": card(f"Weak {i:02}", "W") for i in range(10)})
gameplay.update({"blue": card("Blue", "U"), "unrated": card("Unrated", "W"), "two // faced": card("Two // Faced", "W", "transform")})
scores = {f"good {i:02}": rating(76 + i, 20) for i in range(12)}
scores.update({f"weak {i:02}": rating(40 + i, 5) for i in range(10)})
scores.update({"blue": rating(90, 30), "unrated": {"status": "no-data"}, "two // faced": rating(99, 30)})

mine = H.owned_in_colors(scores, gameplay, "W") if hasattr(H, "owned_in_colors") else []
grid = next(c for c in H.compute_health({}, scores, gameplay)["combos"] if c["ci"] == "W")
check("as many of yours as the tile counts", (sum(c["viable"] for c in mine), len(mine)) == (grid["viable"], grid["owned"]) == (13, 23), (len(mine), grid["viable"], grid["owned"]))
check("viable ones first, best filled first", [c["name"] for c in mine[:3]] == ["Two // Faced", "Good 11", "Good 10"], [c["name"] for c in mine[:3]])
check("then the others, closest to viable first", [c["name"] for c in mine[13:15]] == ["Weak 09", "Weak 08"], [c["name"] for c in mine[13:15]])

popular = [{"name": "Theirs", "id": "t", "owned": False, "rank": 1}]
real = A._display_scores, A.gameplay_data_in_index, A.popular_in_colors, A._owned_print_ids
asked = []
A._display_scores = lambda: (scores, None)
A.gameplay_data_in_index = lambda: gameplay
A._owned_print_ids = lambda: {"two": "my-printing"}
A.popular_in_colors = lambda ci, owned, window="2years", limit=8: asked.append(limit) or [dict(c) for c in popular]
try:
    d = A.app.test_client().get("/collection/commander-ideas?ci=W").get_json()
finally:
    A._display_scores, A.gameplay_data_in_index, A.popular_in_colors, A._owned_print_ids = real
got = d.get("mine") or []
check("the popup is sent every one of yours", len(got) == 23 and sum(c["viable"] for c in got) == 13, len(got))
first = got[0] if got else {}
check("with the printing you own, its layout and its rating", (first.get("id"), first.get("layout"), (first.get("score") or {}).get("pct")) == ("my-printing", "transform", 99), first)
check("and the whole most played list, not only eight", asked and asked[0] >= 500, asked)

page = A.app.test_client().get("/collection").get_data(as_text=True)
check("the popup has your commanders, then the most played", "'Yours: '" in page and "Most played in these colors" in page)
check("both lists can show more, with the button Browse cards uses", re.search(r'class="br-more"><button type="button" class="btn ghost" data-more="', page))
check("the grid says a click shows yours", "Click to see yours and the most played ones." in page)

print("FAILURES:", failures or "none")
sys.exit(1 if failures else 0)
