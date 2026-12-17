"""Cards that answer what opponents do: casting, drawing, discarding, their creatures arriving."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import quell


def watched(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return [(w['of'], w['do']) for w in next(x for x in deck if x['name'] == name).get('watches') or ()]


for name in ('Taurean Mauler', 'Mold Adder', 'Solarium Sentry', 'Mindsparker', 'The Frightful Four', 'The Queen of Dale', 'Painful Quandary', 'Kai Winn, Faithless Leader',
             "Mind's Eye", 'Authority of the Consuls', 'Gideon the Oathless', 'Avalanche of Sector 7', 'Treasure Nabber', 'The Rack', 'Archfiend of Depravity',
             'Megrim', 'Waste Not', 'Black Widow, Agile Avenger', 'Gleaming Splendor', 'Notion Thief'):
    check(name, watched(name), watched(name))
check('Waste Not reads all three', len(watched('Waste Not')) == 3, watched('Waste Not'))

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Isamaru, Hound of Konda'
BASE = [('Plains', 12), ('Swamp', 23), ('Walking Corpse', 22)]


def total(extra, stripped=False, n=400, base=BASE):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep(base + [(extra, 20)], CMD)
    if stripped:
        for x in deck:
            if x['name'] == extra:
                x.pop('watches', None)
                if x.get('profile'):
                    x['profile'] = {**x['profile'], 'hive': {k: v for k, v in x['profile'].get('hive', {}).items() if k != 'watches'}}
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] for s in range(n))


for name in ('Taurean Mauler', 'The Frightful Four', 'Authority of the Consuls', 'The Rack', 'Archfiend of Depravity', 'The Queen of Dale'):
    base = BASE + [('Mountain', 12)] if name in ('Taurean Mauler',) else BASE
    bare, got = total(name, True, base=base), total(name, base=base)
    if name == 'Authority of the Consuls':
        check(name + ' runs', got >= bare, (bare, got))
    else:
        check(name + ' does more with its trigger', got > bare, (bare, got))
both = BASE + [('Liliana\'s Caress', 1)] if False else [('Swamp', 35), ('Megrim', 20)]
bare, got = total('Duress', base=[('Swamp', 35), ('Mind Stone', 20)]), total('Duress', base=both)
check('Megrim hurts when they discard', got > bare, (bare, got))
print('FAILURES:', fails if fails else 'none')
