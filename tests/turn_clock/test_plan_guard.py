# Suggest builds an engine commander's deck two ways and plays both to choose. Those games took a minute on one core, so
# they are split into fixed shares and played side by side (sim_pool.killed_by).
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
from brewlist import sim_pool
from brewlist.deck_builder import brew_to_card_entries
t.BLOCKS = True   # the app's own setting; a separate process starts from that

def brew(forests):
    return brew_to_card_entries({
        'commander': {'name': 'Ghalta, Primal Hunger', 'type_line': 'Legendary Creature — Elder Dinosaur', 'color_identity': ['G']},
        'cards': [{'name': n, 'quantity': q, 'type_line': kind, 'color_identity': ['G']} for n, q, kind in (
            ('Forest', forests, 'Basic Land — Forest'), ('Grizzly Bears', 12, 'Creature — Bear'), ('Craw Wurm', 10, 'Creature — Wurm'),
            ('Llanowar Elves', 10, 'Creature — Elf Druid'), ('Rampant Growth', 8, 'Sorcery'), ('Harmonize', 6, 'Sorcery'),
            ('Heroic Intervention', 6, 'Instant'), ('Regrowth', 47 - forests, 'Sorcery'))]})

deck = brew(38)
if not hasattr(sim_pool, 'killed_by'):
    check('sim_pool can play two decks side by side', False)
    print('FAILURES:', fails); sys.exit()

real_play = t._play
def not_here(*a, **k):
    raise AssertionError('a game was played in this process')
t._play = not_here
try:
    both = sim_pool.killed_by([deck, deck, brew(20)], 10, games=60)
    again = sim_pool.killed_by([deck], 10, games=60)
except AssertionError as e:
    both = again = str(e)
finally:
    t._play = real_play

ok = isinstance(both, list) and len(both) == 3 and all(0 <= x <= 100 for x in both)
check('each deck gets the share of its games that had killed by the turn, none played here', ok, both)
check('the same deck twice gets the same number: every deck faces the same shuffles', ok and both[0] == both[1], both)
check('and asking again gives it again', ok and again == [both[0]], (again, both))
check('a different deck gets its own games', ok and both[2] != both[0], both)
check('too few cards to shuffle gives nothing', sim_pool.killed_by([brew_to_card_entries({'cards': [{'name': 'Forest', 'quantity': 10, 'type_line': 'Basic Land — Forest'}]})], 8, games=60) is None)

# the games stop at the turn being asked about (the rest would only cost time). Each game has a seed of its own, so
# cutting one short changes neither it nor any other game
prep = t._prepare(deck, None)[:4]
runs = sim_pool._all([(prep, None, 30, t.SEED, 10)])
full = [t._play(*prep, random.Random(f'{t.SEED}.{n}'), None) for n in range(30)]
by10 = lambda games: [g['kill_turn'] if g['kill_turn'] is not None and g['kill_turn'] <= 10 else None for g in games]
check('a game asked about turn 10 stops there', bool(runs) and all(r['kill_turn'] is None or r['kill_turn'] <= 10 for r in runs[0]),
      runs and [r['kill_turn'] for r in runs[0]])
check('...and each game comes out as it would played to the end', bool(runs) and by10(runs[0]) == by10(full), (runs and by10(runs[0]), by10(full)))
check('(some are won by turn 10 and some later, so both sides of the cut are covered)', any(by10(full)) and any((g['kill_turn'] or 99) > 10 for g in full))

import logging
log = logging.getLogger('brewlist')
warned = []
catch = logging.Handler()
catch.emit = lambda record: warned.append(record.getMessage())
log.addHandler(catch)
real_command = sim_pool.COMMAND
sim_pool.COMMAND = [sys.executable, '-c', 'raise SystemExit(3)']
try:
    check('if the other processes fail, it says so instead of raising', sim_pool.killed_by([deck], 8, games=60) is None and bool(warned), warned)
finally:
    sim_pool.COMMAND = real_command
    log.removeHandler(catch)

# Suggest's check asks for both builds at once
import app as A
A.auto_deck_mix = lambda *a, **k: {'mix': {'Interaction': 14, 'Draw': 12}}   # the standard shape differs from the plan's
mix = {'Lands': 37, 'Ramp': 10, 'Draw': 10, 'Interaction': 10}

def guard(shares, clock=None):
    asked, solo = [], []
    real = A.sim_pool.killed_by, A.simulate_turn_clock
    A.sim_pool.killed_by = lambda decks, turn, games: asked.append((len(decks), turn, games)) or shares
    A.simulate_turn_clock = lambda entries, **kw: solo.append(kw) or {'by_turn': {8: (clock or [0, 0])[len(solo) - 1]}}
    try:
        build = lambda m, pools=None, meta=None: [{'name': 'Forest', 'type_line': 'Basic Land — Forest', 'quantity': m['Interaction']}]
        out = A._plan_guard({}, {'name': 'Ghalta, Primal Hunger'}, [], {}, mix, build(mix), build, None, {})
    finally:
        A.sim_pool.killed_by, A.simulate_turn_clock = real
    return out, asked, solo

(cards, used, note), asked, solo = guard([30.0, 30.0])
check('both builds are played in one go, 600 games each, to turn 8', asked == [(2, 8, 600)] and not solo, (asked, solo))
check('a plan that does as well is kept', used == mix and note is None, (used, note))
(cards, used, note), asked, solo = guard([20.0, 40.0])
check('a plan that kills less often is dropped for the standard shape', used['Interaction'] == 14 and note and '20%' in note, (used, note))
# 600 games swing a couple of points by luck, so only a clear gap drops the plan
(cards, used, note), asked, solo = guard([20.0, 24.0])
check('4 points behind is still a close call: the plan is kept', used == mix and note is None, (used, note))
(cards, used, note), asked, solo = guard([20.0, 24.5])
check('more than 4 points behind drops it', used['Interaction'] == 14 and bool(note), (used, note))
(cards, used, note), asked, solo = guard(None, clock=[20.0, 40.0])
check('without the other processes the games are played here, as before', len(solo) == 2 and used['Interaction'] == 14, (solo, used))

print('FAILURES:', fails or 'none')
