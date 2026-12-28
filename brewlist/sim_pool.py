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
# killed_by cuts each deck's games into this many shares. Fixed, so the same games are played whatever the core count.
CHUNKS = 6
# One core is left for the server itself; shared by every request, so two analyses don't start a dozen processes.
_SLOTS = threading.BoundedSemaphore(max(1, min(7, (os.cpu_count() or 2) - 1)))


def _one(job: bytes) -> list:
    with _SLOTS:
        done = subprocess.run(COMMAND, input=job, capture_output=True, cwd=ROOT, check=True)
    return pickle.loads(done.stdout)


def play(prep: tuple, scenarios: list, games: int, seed: int) -> list[list] | None:
    """For each scenario, the `games` results of turn_clock._play on the prepared deck `prep`, or None."""
    return _all([(prep, scenario, games, seed) for scenario in scenarios])


def _all(jobs: list[tuple]) -> list[list] | None:
    """The games of each (prepared deck, scenario, games, seed[, last turn]) job, side by side, or None."""
    try:
        packed = [pickle.dumps(job, pickle.HIGHEST_PROTOCOL) for job in jobs]
        with ThreadPoolExecutor(max_workers=len(packed)) as threads:
            return list(threads.map(_one, packed))
    except Exception as e:  # noqa: BLE001 -- anything at all: play them in this process instead
        detail = (getattr(e, "stderr", b"") or b"")[-600:].decode("utf-8", "replace")
        logging.getLogger("brewlist").warning("side-by-side games failed, playing them here: %s %s", e, detail)
        return None


def killed_by(decks: list[list], turn: int, games: int) -> list[float] | None:
    """For each deck (its card entries), the percentage of `games` Turn Clock games that had killed by `turn`, for choosing
    between builds of one deck. One deck's games are split into CHUNKS shares and played side by side; game g of share n has
    the same seed for every deck, so the builds are compared on like shuffles. None when a deck is too small or the processes
    can't do it."""
    from brewlist import turn_clock   # imported here: turn_clock imports this module

    preps = []
    for entries in decks:
        deck, commander, colors, combos, _ = turn_clock._prepare(entries, None)
        if len(deck) < 40:
            return None
        preps.append((deck, commander, colors, combos))
    share = -(-games // CHUNKS)
    runs = _all([(prep, None, share, turn_clock.SEED + n, turn) for prep in preps for n in range(CHUNKS)])
    if runs is None:
        return None
    out = []
    for i in range(len(preps)):
        played = [r for chunk in runs[i * CHUNKS:(i + 1) * CHUNKS] for r in chunk]
        out.append(round(100.0 * sum(1 for r in played if r["kill_turn"] is not None and r["kill_turn"] <= turn) / len(played), 1))
    return out


def main() -> None:
    reply = sys.stdout.buffer
    sys.stdout = sys.stderr   # anything printed while playing must not land in the reply
    prep, scenario, games, seed, *until = pickle.loads(sys.stdin.buffer.read())   # written by _all() above, never by anyone else
    import random

    from brewlist import turn_clock
    if until:   # only the turns up to this one are asked about. Safe to change here: this process plays one job and ends
        turn_clock.MAX_TURN = until[0]
        # a seed for every game, so one cut short leaves the next alone, and each build gets the same opening shuffle
        rngs = [random.Random(f"{seed}.{n}") for n in range(games)]
    else:
        rngs = [random.Random(seed)] * games   # one stream through all the games, as they are played in one process
    reply.write(pickle.dumps([turn_clock._play(*prep, rng, scenario) for rng in rngs], pickle.HIGHEST_PROTOCOL))
    reply.flush()


if __name__ == "__main__":
    main()
