"""A duel runs as a job that says how many games it has played, and its wording says what "alone" means."""
import json
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import app as A  # noqa: E402
from brewlist import duel  # noqa: E402

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


DECK = {"commander": {"name": "Tyrox, Saurid Tyrant", "type_line": "Legendary Creature — Dinosaur Warrior"},
        "cards": [{"name": "Mountain", "quantity": 40, "type_line": "Basic Land — Mountain"},
                  {"name": "Hill Giant", "quantity": 30, "type_line": "Creature — Giant"}]}
tmp = tempfile.mkdtemp()
try:
    A.PROJECTS_DIR = os.path.join(tmp, "projects")
    os.makedirs(A.PROJECTS_DIR)
    with open(os.path.join(A.PROJECTS_DIR, "brew-foe.json"), "w") as f:
        json.dump(dict(DECK, deck_id="brew-foe", type="brew", deck_name="Foe", format="commander"), f)
    client = A.app.test_client()

    r = client.post("/builder/duel", json=dict(DECK, opponent_id="brew-nope")).get_json()
    check("a missing opponent is said at once", r.get("error") == "Pick a deck to play against.", r)

    started = client.post("/builder/duel", json=dict(DECK, opponent_id="brew-foe")).get_json()
    check("starting a duel gives a job to watch", bool(started.get("job_id")), started)
    seen, last = [], {}
    for _ in range(2000):
        last = client.get("/builder/duel/progress/" + str(started.get("job_id"))).get_json()
        seen.append((last.get("done"), last.get("total")))
        if last.get("status") != "running":
            break
        time.sleep(0.02)
    check("it finishes with the result", last.get("status") == "done" and last["result"]["opponent"] == "Foe", last)
    check("counting games out of the whole run", all(t == duel.GAMES for _, t in seen), seen[:3])
    check("and ends on all of them", bool(seen) and seen[-1] == (duel.GAMES, duel.GAMES), seen[-3:])
    check("the count was seen part way", any(0 < (d or 0) < duel.GAMES for d, _ in seen), seen[:5])
    check("a collected result is gone", client.get("/builder/duel/progress/" + str(started.get("job_id"))).status_code == 404)
finally:
    shutil.rmtree(tmp)

page = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
check("the page draws a bar with the time left", "jobLeft(" in page and "duel-progress" in page)
check("no more 'nobody there'", "nobody there" not in page and "against an opponent who does nothing" in page)

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
