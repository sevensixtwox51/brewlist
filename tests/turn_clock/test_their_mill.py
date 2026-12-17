"""Cards that mill the opponents, down to nothing left to draw."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def mills(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return [(m['when'], m['n']) for m in next(x for x in deck if x['name'] == name).get('mills') or ()]


for name, want in (('Altar of the Brood', ('permanent', 1)), ('Homarid Explorer', ('enters', 4)), ('Mind Sculpt', ('spell', 7)), ('Diligent Excavator', ('historic', 2)),
                   ('Psychic Corrosion', ('draw', 2)), ("Master's Councillors", ('second_draw', 3)), ('Hope Estheim', ('life', 1)), ('Specimen Freighter', ('attack', 4)),
                   ('Crosstown Courier', ('hit', 1)), ('Vedalken Entrancer', ('activated', 2)), ('The Water Crystal', ('more', 4)), ('Chronic Flooding', ('upkeep', 3))):
    check(name, want in mills(name), mills(name))

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Arcanis the Omnipotent'
ns['MAX_TURN'] = 20
deck, cmd, colors, combos, _ = prep([('Island', 40), ('Psychic Corrosion', 30), ('Divination', 29)], CMD)
wins = sum(bool(ns['_play'](deck, cmd, colors, combos, random.Random(s))['kill_turn']) for s in range(100))
check('enough milling wins by itself', wins > 0, wins)
print('FAILURES:', fails if fails else 'none')
