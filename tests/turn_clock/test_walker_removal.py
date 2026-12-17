"""Planeswalker abilities that remove their creatures."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def sweeps(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    loyalty = (next(x for x in deck if x['name'] == name).get('profile') or {}).get('loyalty') or {}
    return [(a['cost'], a['foe_sweep'].get('theirs') or a['foe_sweep']['each']) for a in loyalty.get('abilities', ()) if a.get('foe_sweep')]


for name, want in (('Ajani Unrelenting', (-3, 'damage')), ('Elspeth, Sun\'s Champion', (-3, 'destroy')), ('Liliana, Dreadhorde General', (-4, 'sacrifice')),
                   ('Ugin, the Ineffable', (-3, 'destroy')), ('Sorin, Lord of Innistrad', (-6, 'destroy')), ('The Theorist, Jace Beleren', (-2, 'bounce'))):
    check(name, want in sweeps(name), sweeps(name))

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Isamaru, Hound of Konda'


def total(extra, n=300):
    ns['MAX_TURN'] = 14
    deck, cmd, colors, combos, _ = prep([('Plains', 20), ('Swamp', 20), ('Savannah Lions', 25), (extra, 15)], CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] for s in range(n))


idle, got = total('Mind Stone'), total('Liliana, Dreadhorde General')
check('Liliana runs', got >= 0, (idle, got))
idle, got = total('Mind Stone'), total("Elspeth, Sun's Champion")
check('Elspeth helps', got > idle, (idle, got))
print('FAILURES:', fails if fails else 'none')
