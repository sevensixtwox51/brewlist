"""Keywords handed to your creatures for a turn."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def boons(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return [(b['when'], b['who'], sorted(b['kw'])) for b in next(x for x in deck if x['name'] == name).get('boons') or ()]


for name in ('Afterthought Sentry', 'Stratosoarer', 'Starry-Eyed Skyrider', 'Crash Through', "Warlord's Fury", 'Artifist Acumen', 'Circle of Power',
             'Truefire Paladin', 'Vito, Thorn of the Dusk Rose', "Serpent's Gift", 'Flesh Burrower', 'Nezumi Prowler', 'Pegasus Courser', 'Bloombrute'):
    check(name, boons(name), boons(name))

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Arcanis the Omnipotent'
BASE = [('Island', 25), ('Coral Merfolk', 20), ('Forest', 5)]


def total(extra, n=400):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep(BASE + [(extra, 25)], CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] for s in range(n))


idle = total('Mind Stone')
got = total('Stratosoarer')
check('a turn of flying gets damage through', got > idle, (idle, got))
print('FAILURES:', fails if fails else 'none')
