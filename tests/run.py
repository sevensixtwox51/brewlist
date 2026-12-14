"""Run the tests:  python3 tests/run.py [part of a file name ...]

Name fragments pick the files ("legalizer sitenav" runs just those two), so a change is checked by its own tests in seconds; the
whole suite (about 10 minutes) is for changes to the shared simulation and bracket code. Each file's time is printed, and the
slowest are listed at the end.

The Turn Clock tests build made-up decks and read real card text from the local card index, so build it first (open the
app once, or load a collection). Card powers it hasn't seen are fetched from Scryfall into data/card_stats.json.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "tests")


def run(name: str) -> tuple[str, bool, str, float]:
    started = time.time()
    done = subprocess.run([sys.executable, os.path.join(TESTS, name)], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, "PYTHONPATH": ROOT})
    lines = (done.stdout + done.stderr).strip().split("\n")
    passed = done.returncode == 0 and lines[-1] == "FAILURES: none"
    failed = [x for x in lines if x.startswith("FAIL")]
    return name, passed, "" if passed else "\n".join(failed or lines[-8:])[:2000], time.time() - started


def main() -> int:
    wanted = sys.argv[1:]
    names = sorted(f"{folder}/{n}" for folder in os.listdir(TESTS) if os.path.isdir(os.path.join(TESTS, folder))
                   for n in os.listdir(os.path.join(TESTS, folder))
                   if n.startswith("test_") and n.endswith(".py") and (not wanted or any(w in f"{folder}/{n}" for w in wanted)))
    bad = 0
    started = time.time()
    times: list[tuple[float, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, min(6, (os.cpu_count() or 2) - 1))) as pool:
        for name, passed, detail, took in pool.map(run, names):
            times.append((took, name))
            print(f"{'ok  ' if passed else 'FAIL'} {name} ({took:.0f}s)")
            if not passed:
                bad += 1
                print(detail)
    print(f"{len(names) - bad} of {len(names)} passed in {time.time() - started:.0f}s")
    if len(names) > 8:
        print("slowest: " + ", ".join(f"{n.split('/')[-1]} {t:.0f}s" for t, n in sorted(times, reverse=True)[:6]))
    return 1 if bad or not names else 0


if __name__ == "__main__":
    sys.exit(main())
