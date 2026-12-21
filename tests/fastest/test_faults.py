"""Fastest table kill: a fault in the simulator costs the game it happens in, not the deck's whole search."""
import contextlib
import io

from brewlist import fastest

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


def play(deck, commander, colors, combos, rng, scenario=None):
    if any(c["name"] == "Endless Loop" for c in deck):
        raise RecursionError("maximum recursion depth exceeded")
    return {"table_turn": 6, "kill_turn": 5}


fastest.clock._play = play
horizon = fastest.clock.MAX_TURN + 1
sound = fastest._played(([{"name": "Sol Ring"}], {}, set(), [], 1, 0, 4))
check("a sound deck is scored as before", sound == 8 * (horizon - 6 + 0.25 * (horizon - 5)), sound)
said = io.StringIO()
with contextlib.redirect_stderr(said):
    broken = fastest._played(([{"name": "Endless Loop"}], {}, set(), [], 1, 0, 4))
check("a deck the simulator trips over scores nothing and raises nothing", broken == 0.0, broken)
check("the fault is noted once, not once a game", said.getvalue().count("simulator fault: RecursionError") == 1, said.getvalue())

print("FAILURES:", failures or "none")
