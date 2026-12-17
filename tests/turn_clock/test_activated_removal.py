"""Abilities that remove one of their creatures: paid for on the battlefield, by sacrificing, or from hand."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def kills(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return [(h['when'], h['mode'], h['amount']) for h in next(x for x in deck if x['name'] == name).get('holds') or () if h['do'] == 'kill']


for name, want in (('Super-Skrull', ('activated', 'damage', 4)), ('Kalitas, Bloodchief of Ghet', ('activated', 'destroy', 0)), ('Heartfire Immolator', ('activated', 'damage', 'power')),
                   ('Stadium Headliner', ('activated', 'damage', 'creatures')), ('Goblin Cratermaker', ('activated', 'damage', 2)), ('Kazarov, Sengir Pureblood', ('activated', 'damage', 2))):
    check(name, want in kills(name), kills(name))
check('Royal Assassin waits for their attack', not kills('Royal Assassin'), kills('Royal Assassin'))

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Arcanis the Omnipotent'
BASE = [('Mountain', 25), ('Island', 5), ('Plains', 8), ('Raging Goblin', 25)]


def total(extra, n=400):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep(BASE + [(extra, 25)], CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] for s in range(n))


idle, got = total('Mind Stone'), total('Super-Skrull')
check('shooting their blockers gets damage through', got > idle, (idle, got))


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


for name in ('Ground Assault', 'Thraben Charm', 'Focus Fire', 'Smite', 'Run Behind', 'Step Through'):
    check(name + ' is removal', one(name).get('solo_answer'), one(name).get('solo_answer'))
for name in ('Aetherize', 'Settle the Wreckage'):
    check(name + ' stops an attack', one(name).get('fog'), one(name).get('fog'))
idle, got = total('Mind Stone'), total("Wanderer's Intervention")
check('the spell gets damage through', got > idle, (idle, got))
print('FAILURES:', fails if fails else 'none')
