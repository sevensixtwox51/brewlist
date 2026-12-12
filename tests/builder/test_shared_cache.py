"""The EDHREC cache file has several writers (the app's threads and the fastest search's processes): none loses another's entries.
Also: a running scoring job shows its ratings as they are saved."""
import json
import os
import subprocess
import sys
import tempfile

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


DRIVER = """
import sys
from brewlist import edhrec_data as e
e.CACHE_PATH = sys.argv[1]
who = sys.argv[2]
for i in range(40):
    e._store_cache_entry("synergy", f"{who}-{i}", {"fetched_at": 1, "cards": []})
    if i == 20 and who == "0":
        e._update_cache(lambda c: c.setdefault("top", {}).__setitem__("week", {"fetched_at": 99, "cards": []}))
"""

with tempfile.TemporaryDirectory() as folder:
    path = os.path.join(folder, "edhrec_cache.json")
    with open(path, "w") as f:
        json.dump({"top": {"2years": {"fetched_at": 1, "cards": []}}, "synergy": {}}, f)
    env = {**os.environ, "PYTHONPATH": os.getcwd()}
    procs = [subprocess.Popen([sys.executable, "-c", DRIVER, path, str(n)], env=env) for n in range(5)]
    for p in procs:
        p.wait()
    saved = json.load(open(path))
    got = len(saved["synergy"])
    check("five processes storing 40 entries each lose none", got == 200, got)
    check("a refreshed ranking written among them is still there", saved["top"].get("week", {}).get("fetched_at") == 99, saved["top"])
    check("and the older one it was written beside", "2years" in saved["top"])

import app
snapshot_before = app._SCORES_SNAPSHOT
saved_now = {"alpha": {"pct": 80}}
app._load_cache = lambda: (saved_now, {"alpha"})
app._SCORES_JOB.update(running=True)
app._SCORES_SNAPSHOT = {}
shown, _ = app._display_scores()
check("a first run shows the scores saved so far", shown == {"alpha": {"pct": 80}}, shown)
app._SCORES_SNAPSHOT = {"alpha": {"pct": 10}, "beta": {"pct": 50}}
shown, _ = app._display_scores()
check("a re-run keeps the old ratings and shows the new ones over them", shown == {"alpha": {"pct": 80}, "beta": {"pct": 50}}, shown)
app._SCORES_JOB.update(running=False)
shown, _ = app._display_scores()
check("with no job running it is just what is saved", shown == {"alpha": {"pct": 80}}, shown)
app._SCORES_SNAPSHOT = snapshot_before
print("FAILURES:", fails or "none")
