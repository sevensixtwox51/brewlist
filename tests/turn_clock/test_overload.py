"""Overload is paid for, Downsize takes their power, and split second can't be countered."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import fight


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


check('Cyclonic Rift sweeps for 7', one('Cyclonic Rift')['solo_answer']['wipe']['cost'][1] == 7, one('Cyclonic Rift')['solo_answer'])
check('Downsize does not kill', not one('Downsize').get('solo_answer', {}).get('wipe') and one('Downsize').get('holds'), (one('Downsize').get('solo_answer'), one('Downsize').get('holds')))
check('Krosan Grip has split second', one('Krosan Grip').get('uncounterable'), one('Krosan Grip').get('uncounterable'))
check('Samut gives it to instants', fight.uncounterable_of('Instant and sorcery spells you control have split second.')[1] == 'instant', '')

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Arcanis the Omnipotent'


def total(cards, n=400):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep(cards, CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] for s in range(n))


BASE = [('Island', 30), ('Coral Merfolk', 30)]
idle, rift = total(BASE + [('Mind Stone', 20)]), total(BASE + [('Cyclonic Rift', 20)])
check('sweeping their blockers gets more through than a mana rock', rift > idle, (idle, rift))
print('FAILURES:', fails if fails else 'none')
