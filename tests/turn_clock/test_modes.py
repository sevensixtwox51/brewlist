"""Every mode of a "choose one" spell is played when the moment calls for it."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def modes(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return [v.get('mode_of') for v in next(x for x in deck if x['name'] == name).get('variants') or () if v['variant'] == 'mode']


for name in ('Azorius Charm', "Archenemy's Charm", 'Run Ashore', "Sheoldred's Edict"):
    check(name, modes(name), modes(name))
ns['BLOCKS'] = t.BLOCKS = True
ns['MAX_TURN'] = 12


def total(extra, n=300):
    deck, cmd, colors, combos, _ = prep([('Island', 14), ('Swamp', 14), ('Coral Merfolk', 20), (extra, 25)], 'Arcanis the Omnipotent')
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] for s in range(n))


idle = total('Mind Stone')
check("Sheoldred's Edict clears the way", total("Sheoldred's Edict") > idle, (idle, total("Sheoldred's Edict")))
print('FAILURES:', fails if fails else 'none')
