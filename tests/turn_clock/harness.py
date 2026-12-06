import os, sys
# shared by the batch tests: made-up decks, an instrumented game, average kill turn
import random, sys, inspect
sys.path.insert(0, '.')
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())
from brewlist import turn_clock as t

def instrumented(extra='', swap=None):
    src = inspect.getsource(t._game)
    if swap:  # (old, new): the game with one line changed
        assert swap[0] in src, swap[0]
        src = src.replace(*swap)
    src = src.replace('    return {"kill_turn": kill_turn,', '    PEEK.update(creatures=[(power_of(c), sorted(c["subtypes"]), c["token"], c["decayed"]) for c in creatures], yard=[c["name"] for c in yard], perms=[(p["card"]["name"], p["profile"]["power"], (p["creature"] or {}).get("counters",0)) for p in permanents], damage=damage, loyalty=list(pw_loyalty.values()), hand=len(table.hand), lands=[p for p in table.battlefield], cmd=commander_cast, tax=commander_tax, kill=kill_turn' + extra + ')\n    return {"kill_turn": kill_turn,')
    ns = dict(vars(t)); ns['PEEK'] = {}
    exec(src, ns)
    exec(inspect.getsource(t._play), ns)
    return ns
ns = instrumented()
def peek(cards, commander, turns, seed=3, scenario=None, n=ns):
    deck, cmd, colors, combos, _ = prep(cards, commander)
    n['MAX_TURN'] = turns; n['PEEK'].clear()
    n['_play'](deck, cmd, colors, combos, random.Random(seed), scenario)
    return dict(n['PEEK'])
def profile_of(name):
    deck, cmd, *_ = prep([('Island', 1)], name)
    return cmd['profile']
def total(cards, commander, scenario=None, games=300):
    """Average kill turn (13 when no kill)."""
    deck, cmd, colors, combos, _ = prep(cards, commander)
    rng = random.Random(1)
    return round(sum(t._play(deck, cmd, colors, combos, rng, scenario)['kill_turn'] or 13 for _ in range(games)) / games, 2)
def average(cards, commander, turns, key, games=200, scenario=None):
    out = 0
    for seed in range(games):
        out += key(peek(cards, commander, turns, seed, scenario))
    return round(out / games, 2)
