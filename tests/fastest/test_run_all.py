"""Run all brackets: one search after another on the server, carrying on past a failure, and stoppable."""
import io
import logging
import os
import tempfile

import app

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else got)
    if not ok:
        fails.append(name)


class FakeProc:
    """A search that ends at once, saying whether it went well."""
    def __init__(self, args):
        self.args, self.pid = args, 0
        bad = args[3] == "3" and FakeProc.fail_three
        self.stdout = io.StringIO('{"error": "boom"}\n' if bad else '{"ok": true}\n')

    def wait(self):
        return 0

    def poll(self):
        return 0

    fail_three = False


launched, watchers = [], []
tmp = tempfile.mkdtemp()
logging.getLogger("brewlist").disabled = True      # the made-up failures stay out of the app log
app._fast_key_path = lambda: os.path.join(tmp, "keys.json")
app._packing_key = lambda: "now"
app._keep_awake = lambda pid: launched.append("awake")
app.subprocess.Popen = lambda args, **kw: (launched.append(args), FakeProc(args))[1]


class Held:
    """Stands in for the watcher thread, so each search's end can be stepped through."""
    def __init__(self, target, args=(), daemon=None):
        self.go = lambda: target(*args)

    def start(self):
        watchers.append(self.go)


app.threading.Thread = Held
app.game_changers_in_index = lambda: {"x"}
app.os.path.isfile = lambda p: True
client = app.app.test_client()


def finish_all():
    while watchers:
        watchers.pop(0)()


def searches():
    return [a for a in launched if a != "awake"]


r = client.post("/fastest/run-all", json={"blocks": True, "swap": True, "pairs": {"4": False, "4+": True}})
check("it starts", r.get_json() == {"started": True}, r.get_json())
check("one search at a time", len(searches()) == 1)
check("a second run is refused while it goes", client.post("/fastest/run-all", json={}).status_code == 409)
check("shut down says more brackets are waiting", "3 more bracket(s)" in " ".join(app._running_work()))
finish_all()
got = [(a[3], "--full" in a, "--no-pairs" in a) for a in searches()]
check("every bracket in turn, swapping, each with its own combo choice",
      got == [("1-2", True, False), ("3", True, False), ("4", True, True), ("4+", True, False)], got)
check("the computer is kept awake for each", launched.count("awake") == 4)
check("and it is over at the end, with no error", app._FAST_JOB["running"] is False and app._FAST_JOB["error"] is None, app._FAST_JOB)

launched.clear()
FakeProc.fail_three = True
client.post("/fastest/run-all", json={})
finish_all()
check("one bracket failing doesn't end the night", [a[3] for a in searches()] == ["1-2", "3", "4", "4+"])
check("without the tick there is no swapping", not any("--full" in a for a in searches()))
check("and the failure is reported at the end", app._FAST_JOB["error"] == "Bracket 3: boom", app._FAST_JOB["error"])

launched.clear()
FakeProc.fail_three = False
client.post("/fastest/run-all", json={})
client.post("/fastest/stop")
finish_all()
check("Stop ends the whole run", len(searches()) == 1 and app._FAST_JOB["running"] is False and not app._FAST_JOB["queue"])

launched.clear()
client.post("/fastest/start", json={"bracket": "4"})
finish_all()
check("a single search afterwards is just that one", [a[3] for a in searches()] == ["4"] and app._FAST_JOB["queue_total"] == 0)

from brewlist.fastest_page import FASTEST_STYLE
import brewlist.fastest_page
with open(brewlist.fastest_page.__file__, encoding="utf-8") as f:
    PAGE_SOURCE = f.read()
check("another search shrinks to a line, so these results stay in view", ".fk-progress.elsewhere #fk-decks" in FASTEST_STYLE)
check("a bracket with nothing saved says so", "Nothing saved yet for bracket " in PAGE_SOURCE)

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
