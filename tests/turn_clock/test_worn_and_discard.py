"""Gear and auras that only give a keyword, and discard against opponents who fight back."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import fight


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


gear = lambda name, kind: ((one(name).get('profile') or {}).get(kind) or {}).get('kw', set())
check('Cobbled Wings', 'flying' in gear('Cobbled Wings', 'equipment'), gear('Cobbled Wings', 'equipment'))
check('Basilisk Collar', {'deathtouch', 'lifelink'} <= set(gear('Basilisk Collar', 'equipment')), gear('Basilisk Collar', 'equipment'))
for name in ('Pacifism', 'Deep Freeze', 'Arrest'):
    check(name + ' still goes on theirs', not (one(name).get('profile') or {}).get('aura'), (one(name).get('profile') or {}).get('aura'))
check('Duress takes a card', fight.discards_of("Target opponent reveals their hand. You choose a noncreature, nonland card from it. That player discards that card.") == 1, '')
check('each opponent is three', fight.discards_of('Each opponent discards a card.') == 3, '')
check('your own discard is not theirs', fight.discards_of('Draw two cards, then discard a card.') == 0, '')

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Isamaru, Hound of Konda'
BASE = [('Plains', 20), ('Swamp', 15), ('Grizzly Bears', 14), ('Serra Angel', 8)]


def total(extra, mode, n=600):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep(BASE + [(extra, 20)], CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s), mode)['damage'] for s in range(n))


bare, wings = total('Mind Stone', None), total('Cobbled Wings', None)
check('flying gets past their ground creatures', wings != bare, (bare, wings))
ns['rivals'].DISCARD_HITS = 0.0
idle = total('Duress', 'fight')
ns['rivals'].DISCARD_HITS = 0.3
got = total('Duress', 'fight')
check('discard strips their answers', got > idle, (idle, got))
print('FAILURES:', fails if fails else 'none')
