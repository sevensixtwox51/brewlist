"""Fastest table kill: the search's two rounds of swapping, from finalists to saved results. Processes and cards are stood in for."""
import json
import tempfile

from brewlist import fastest, turn_clock as clock

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


class Pending:
    def __init__(self, work, jobs):
        self.left = [(work, job) for job in jobs]
        self.waited = False

    def __iter__(self):
        while self.left:
            yield self.next()

    def next(self, timeout=None):
        if timeout and not self.waited:     # once, nothing is ready yet: the page still hears how things stand
            self.waited = True
            raise fastest.NotYet()
        work, job = self.left.pop(0)
        return work(job)


class Pool:
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def imap_unordered(self, work, jobs):
        return Pending(work, jobs)


class Reports(list):
    def empty(self):
        return not self

    def get(self):
        return self.pop(0)

    put = list.append


reports = Reports()


class Context:
    Pool = Pool

    def Lock(self):
        return None

    def Value(self, *a, **k):
        return None

    def SimpleQueue(self):
        return reports


names = [f"c{n:02}" for n in range(12)]
fastest.get_context = lambda how: Context()
fastest._load = lambda *a: fastest._STATE.update(commanders={n: {} for n in names}, view=[], game_changers=set(), reports=reports)
clock.ensure_card_stats = lambda wanted: None
fastest._screen = lambda job: (job[0], float(job[0][1:]))
fastest._second = lambda job: {"key": job[0], "commander": {"name": job[0]}, "cards": [], "score": float(job[0][1:]), "unchecked": False}
tuned, deepened = [], []


def tune_deck(candidate, bracket, slot):
    key = candidate["key"]
    tuned.append(key)
    fastest._tell(slot, "Swapping cards", 0.5)
    if key == "c05":
        return None     # couldn't be kept inside the bracket
    return {"key": key, "commander": {"name": key}, "score": float(key[1:]) * 10}, None if key == "c10" else {"deck": key}


def deepen(job):
    result, further, bracket, slot = job
    deepened.append((result["key"], further["deck"], bracket, slot))
    fastest._tell(slot, "Done", 1.0)
    return {**result, "score": result["score"] + 100} if result["key"] == "c08" else result


fastest._tune_deck = tune_deck
fastest._deepen = deepen
told = []
with tempfile.TemporaryDirectory() as folder:
    out = fastest.run("3", folder, lambda done, total, stage, decks=None: told.append((done, total, stage, [dict(d) for d in decks or []])))
    with open(fastest.results_path(folder, "3")) as f:
        saved = json.load(f)

check("the best ten get the first round", sorted(tuned) == names[2:], tuned)
check("the fastest four still moving get the second, each with its own place in the list",
      deepened == [("c11", "c11", "3", 0), ("c09", "c09", "3", 1), ("c08", "c08", "3", 2), ("c07", "c07", "3", 3)], deepened)
keys = [r["key"] for r in out["results"]]
check("one result per commander, the left-out one aside", sorted(keys) == sorted(set(names[2:]) - {"c05"}), keys)
check("a deck made faster takes its old place and moves up the ranking", keys[0] == "c08" and out["results"][0]["score"] == 180, out["results"][:2])
check("and that is what is saved", saved["finished"] and saved["results"] == out["results"])
first = [t for t in told if t[2].startswith("Swapping cards")]
second = [t for t in told if t[2].startswith("Going over")]
check("progress for the first round: ten decks", first[0][:2] == (0, 10) and first[-1][:2] == (10, 10) and len(first[0][3]) == 10, (first[:1], first[-1:]))
check("then for the second: four, starting again from nothing",
      second[0][:2] == (0, 4) and second[-1][:2] == (4, 4) and [d["name"] for d in second[0][3]] == ["c11", "c09", "c08", "c07"]
      and all(d["share"] == 0 for d in second[0][3]), (second[:1], second[-1:]))
check("a finished deck says so", all(d["step"] == "Done" and d["share"] == 1.0 for d in second[-1][3]), second[-1][3])

print("FAILURES:", failures or "none")
