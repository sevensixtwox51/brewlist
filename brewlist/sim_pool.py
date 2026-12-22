"""Turn Clock games on several processor cores at once.

Analyze plays thousands of games on one deck (resilience alone is five scenarios of 1,200), which on one core took minutes.
Each scenario is seeded on its own, so playing them side by side in separate processes gives the same games as one after
another, only sooner. A process is started per scenario and ends with it; `python -m brewlist.sim_pool` is that process.

The processes start from turn_clock's own settings: one changed at run time (as coverage, the Fastest search and tests
do) doesn't reach them, so only the server's Analyze routes use this.

`play` returns None when the processes can't do the job, and the caller then plays the games itself: speed must never cost
a panel.
"""
from __future__ import annotations

import logging
import os
import pickle
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMAND = [sys.executable, "-m", "brewlist.sim_pool"]
# One core is left for the server itself; shared by every request, so two analyses don't start a dozen processes.
_SLOTS = threading.BoundedSemaphore(max(1, min(7, (os.cpu_count() or 2) - 1)))


def _one(job: bytes) -> list:
    with _SLOTS:
        done = subprocess.run(COMMAND, input=job, capture_output=True, cwd=ROOT, check=True)
    return pickle.loads(done.stdout)


def play(prep: tuple, scenarios: list, games: int, seed: int) -> list[list] | None:
    """For each scenario, the `games` results of turn_clock._play on the prepared deck `prep`, or None."""
    try:
        jobs = [pickle.dumps((prep, scenario, games, seed), pickle.HIGHEST_PROTOCOL) for scenario in scenarios]
        with ThreadPoolExecutor(max_workers=len(jobs)) as threads:
            return list(threads.map(_one, jobs))
    except Exception as e:  # noqa: BLE001 -- anything at all: play them in this process instead
        detail = (getattr(e, "stderr", b"") or b"")[-600:].decode("utf-8", "replace")
        logging.getLogger("brewlist").warning("side-by-side games failed, playing them here: %s %s", e, detail)
        return None


def main() -> None:
    reply = sys.stdout.buffer
    sys.stdout = sys.stderr   # anything printed while playing must not land in the reply
    prep, scenario, games, seed = pickle.loads(sys.stdin.buffer.read())   # written by play() above, never by anyone else
    import random

    from brewlist import turn_clock
    rng = random.Random(seed)
    reply.write(pickle.dumps([turn_clock._play(*prep, rng, scenario) for _ in range(games)], pickle.HIGHEST_PROTOCOL))
    reply.flush()


if __name__ == "__main__":
    main()
