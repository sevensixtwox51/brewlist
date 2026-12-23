"""The Value over time chart also shows how many cards you had added by each day (a second line with its own axis), and a
day can be clicked to see the cards added then."""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


import app as A
from brewlist import collection_insights, price_history
from brewlist.cardbox import CARDBOX_CHART_JS

# ---- counting by the day each copy was added ----
prints = [{"name": "Sol Ring", "id": "a", "f": 0, "q": 3, "l": [[2, None, "2026-12-01"], [1, None, "2026-12-03"]]},
          {"name": "Forest", "id": "b", "f": 0, "q": 4, "l": [[4, None, None]]},            # no date on file
          {"name": "Opt", "id": "c", "f": 1, "q": 2, "l": [[2, None, "2026-12-09"]]}]       # after the last priced day
dates = ["2026-12-01", "2026-12-02", "2026-12-04"]
got = price_history.added_counts(prints, dates)
check("each day holds what had been added by then, undated copies from the start", got["counts"][:2] == [6, 6], got)
check("the last day holds everything, however recently it was added", got["counts"][-1] == 9, got)
check("and each day knows how many it brought", got["added"] == [2, 0, 3], got)
check("with no days there is nothing to count", price_history.added_counts(prints, []) == {"counts": [], "added": []})

# ---- the cards behind a day ----
cards = [{"name": "Sol Ring", "layout": "normal", "type_line": "Artifact", "rank": 1, "pr": [
              {"id": "a", "f": 0, "q": 2, "l": [[2, None, "2026-12-01"]]}, {"id": "a2", "f": 1, "q": 1, "l": [[1, None, "2026-12-03"]]}]},
         {"name": "Opt", "layout": "normal", "type_line": "Instant", "rank": 500, "pr": [{"id": "c", "f": 0, "q": 2, "l": [[2, None, "2026-12-03"]]}]},
         {"name": "Forest", "layout": "normal", "type_line": "Basic Land", "rank": None, "pr": [{"id": "b", "f": 0, "q": 4, "l": [[4, None, None]]}]}]
collection_insights._cache.update(browse={"cards": cards}, lists={})
day = collection_insights.cards_for("added:2026-12-02..2026-12-03")
check("the cards added in those days, with how many copies, as the printing that was added",
      [(c["name"], c["quantity"], c["scryfall_id"], c["foil"]) for c in day] == [("Sol Ring", 1, "a2", 1), ("Opt", 2, "c", 0)], day)
both = collection_insights.cards_for("added:2026-12-01..9999-12-31")
check("copies from two printings make one tile", [(c["name"], c["quantity"]) for c in both] == [("Sol Ring", 3), ("Opt", 2)], both)
check("a day with nothing added is an empty list", collection_insights.cards_for("added:2026-11-01..2026-11-02") == [])
check("a key that isn't a pair of dates is unknown", collection_insights.cards_for("added:yesterday") is None)

# ---- the route sends the counts with the values ----
real = A._owned_printings_for_history, A.price_history.load, A.browse_cards
A._owned_printings_for_history = lambda: [dict(prints[0], rel=None)]
A.price_history.load = lambda d: {"a": {"n": {"2026-12-01": 1.0, "2026-12-02": 1.5}}}
A.browse_cards = lambda: {"cards": []}
try:
    real_series = A.price_history.collection_series
    A.price_history.collection_series = lambda p, h: {"dates": ["2026-12-01", "2026-12-02"], "values": [3.0, 4.5], "covered": 3, "total_copies": 3}
    reply = A.app.test_client().get("/collection/history/total").get_json()
    A.price_history.collection_series = real_series
finally:
    A._owned_printings_for_history, A.price_history.load, A.browse_cards = real
check("the chart is told the counts", reply.get("counts") == [2, 3] and reply.get("added") == [2, 1], reply)

# ---- the chart itself (run in node) ----
script = "const money = (v) => '$' + v;\n" + CARDBOX_CHART_JS + """
const dates = ['2026-12-01', '2026-12-02', '2026-12-03'];
const plain = phChart(dates, [1, 2, 3]);
const both = phChart(dates, [1, 2, 3], 640, 180, { counts: [1200, 1200, 2400], added: [0, 0, 1200] });
console.log(JSON.stringify({ plain, both }));
"""
import json
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "chart.js")
    with open(path, "w", encoding="utf-8") as f:
        f.write(script)
    done = subprocess.run(["node", path], capture_output=True, text=True)
out = json.loads(done.stdout) if done.returncode == 0 else {"plain": "", "both": ""}
check("the chart script runs", done.returncode == 0, done.stderr[-400:])
check("a chart without counts has no second line (the single-card price charts)", "ph-line" in out["plain"] and "ph-count" not in out["plain"])
check("with counts there is a second line", 'class="ph-count"' in out["both"], out["both"][:300])
check("its own axis on the right", out["both"].count('class="ph-ax ph-axr"') == 3 and ">1,080<" in out["both"] and ">2,520<" in out["both"], out["both"])
check("and a dot on each day that brought cards", out["both"].count('class="ph-countpt"') == 1)

print("FAILURES:", failures or "none")
