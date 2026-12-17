"""Cards that take control of their creatures: borrowed ones attack and go back, stolen ones stay."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def held(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return [(h['when'], h['do'], h['n']) for h in next(x for x in deck if x['name'] == name).get('holds') or ()]


for name, want in (('Molten Primordial', ('enters', 'borrow', 3)), ('Sauron, the Lidless Eye', ('enters', 'borrow', 1)),
                   ('Zidane, Tantalus Thief', ('enters', 'borrow', 1)), ('Worf, Intelligence Contractor', ('enters', 'borrow', 3)),
                   ('Systems Override', ('spell', 'borrow', 1)), ("Evil's Thrall", ('spell', 'borrow', 1)),
                   ('Confiscate', ('aura', 'take', 1)), ('Tractor Beam', ('aura', 'take', 1)), ('Keiga, the Tide Star', ('dies', 'take', 1)),
                   ('Subjugate the Hobbits', ('spell', 'take', 99)), ('The Super Hero Civil War', ('chapter', 'borrow', 2)),
                   ('Opportunistic Dragon', ('enters', 'lock', 1)), ("Bilbo's Burglaring", ('spell', 'rocks', 3))):
    check(name, want in held(name), held(name))

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Isamaru, Hound of Konda'
BASE = [('Plains', 14), ('Island', 10), ('Mountain', 11), ('Grizzly Bears', 14), ('Serra Angel', 8)]


def total(extra, n=500):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep(BASE + [(extra, 20)], CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] for s in range(n))


idle = total('Mind Stone')
for name in ('Confiscate', 'Systems Override'):
    got = total(name)
    check(name + ' gets more damage through than a mana rock', got > idle, (idle, got))
deck, cmd, colors, combos, _ = prep(BASE + [('Molten Primordial', 20), ('Mountain', 20)], CMD)
ns['MAX_TURN'] = 14
check('borrowing three creatures runs', all(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] >= 0 for s in range(100)), '')
print('FAILURES:', fails if fails else 'none')
