"""The card database is swapped in whole, and no page works out numbers without one."""
import json
import os
import tempfile

from brewlist import brewlist_core as core
from brewlist import collection_insights as insights

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "price_index.json")
    core._save_whole(path, {"prices": {}, "gameplay": {"a": {}}})
    check("a database is written and readable", json.load(open(path))["gameplay"] == {"a": {}})
    try:
        core._save_whole(path, {"prices": {}, "gameplay": {"b": object()}})     # fails partway through writing
    except TypeError:
        pass
    check("a save that fails partway leaves the old database as it was", json.load(open(path))["gameplay"] == {"a": {}})
    check("and leaves no half-written file behind", os.listdir(d) == ["price_index.json"])

real = insights.gameplay_data_in_index
insights.gameplay_data_in_index = lambda: {}
loaded = []
try:
    insights.get_insights("x", 0, lambda p: loaded.append(p), lambda owned, gp: [])
    said = ""
except ValueError as e:
    said = str(e)
finally:
    insights.gameplay_data_in_index = real
check("with no database the Collection says it isn't ready, instead of showing zeros", "isn't ready" in said)
check("and works nothing out (so nothing empty is kept)", not loaded)

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
