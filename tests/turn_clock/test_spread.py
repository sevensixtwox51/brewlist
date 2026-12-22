# Analyze plays the fight-back and resilience games in separate processes, side by side (sim_pool): same numbers, sooner.
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
from brewlist.deck_builder import brew_to_card_entries
t.BLOCKS = True   # the app's own setting; a separate process starts from that, not from what the other tests switch off

deck = brew_to_card_entries({
    'commander': {'name': 'Ghalta, Primal Hunger', 'type_line': 'Legendary Creature — Elder Dinosaur', 'color_identity': ['G']},
    'cards': [{'name': n, 'quantity': q, 'type_line': kind, 'color_identity': ['G']} for n, q, kind in (
        ('Forest', 38, 'Basic Land — Forest'), ('Grizzly Bears', 12, 'Creature — Bear'), ('Craw Wurm', 10, 'Creature — Wurm'),
        ('Llanowar Elves', 10, 'Creature — Elf Druid'), ('Rampant Growth', 8, 'Sorcery'), ('Harmonize', 6, 'Sorcery'),
        ('Heroic Intervention', 6, 'Instant'), ('Regrowth', 9, 'Sorcery'))]})

plain_resilience = t.simulate_resilience(deck, games=60)
plain_fight = t.simulate_fight_clock(deck, games=60)

# with the games played elsewhere, this process must not play any itself
real_play = t._play
def not_here(*a, **k):
    raise AssertionError('a game was played in this process')
t._play = not_here
try:
    spread_resilience = t.simulate_resilience(deck, games=60, spread=True)
    spread_fight = t.simulate_fight_clock(deck, games=60, spread=True)
except AssertionError as e:
    spread_resilience = spread_fight = str(e)
finally:
    t._play = real_play

check('resilience played side by side gives the same numbers', spread_resilience == plain_resilience, (spread_resilience, plain_resilience))
check('the fight-back clock does too', spread_fight == plain_fight, (spread_fight, plain_fight))
check('...and its assumed rates still come through', bool(plain_fight and plain_fight['rates']), plain_fight)

# a process that can't be started must not cost the panel: the games are played here instead
import logging
from brewlist import sim_pool
warned = []
catch = logging.Handler()
catch.emit = lambda record: warned.append(record.getMessage())
log = logging.getLogger('brewlist')
log.addHandler(catch)   # caught here: printed, it would follow this file's result line
real_command = sim_pool.COMMAND
sim_pool.COMMAND = [sys.executable, '-c', 'raise SystemExit(3)']
try:
    check('if the other processes fail, the games are played here', t.simulate_resilience(deck, games=60, spread=True) == plain_resilience)
finally:
    sim_pool.COMMAND = real_command
    log.removeHandler(catch)
check('...and the log says so', any('side-by-side games failed' in x for x in warned), warned)

# the Analyze routes ask for it
import app as A
asked = {}
real = A.simulate_resilience, A.simulate_fight_clock
A.simulate_resilience = lambda entries, **kw: asked.setdefault('resilience', kw) and None
A.simulate_fight_clock = lambda entries, **kw: asked.setdefault('fight', kw) and None
try:
    client = A.app.test_client()
    body = {'commander': {'name': 'Ghalta, Primal Hunger'}, 'cards': [{'name': 'Forest', 'quantity': 40}]}
    client.post('/builder/resilience', json=body)
    client.post('/builder/fight-clock', json=body)
finally:
    A.simulate_resilience, A.simulate_fight_clock = real
check('Analyze runs resilience side by side', asked.get('resilience', {}).get('spread') is True, asked)
check('and the fight-back clock', asked.get('fight', {}).get('spread') is True, asked)

print('FAILURES:', fails or 'none')
