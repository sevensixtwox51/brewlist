import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms
deck, *_ = prep([('War Room', 1), ('Mountain', 1)])
room = next(x for x in deck if x['name'] == 'War Room')
acts = room['land_profile']['activated']
check('War Room draws a card for {3} and life by colors', [(a['draw'], a['mana'], a['tap'], a['life_colors']) for a in acts] == [(1, 3, True, True)], acts and acts[0].get('life_colors'))
drawn = [0]
real_draw = ms.Table.draw
def counting(self, n, *a, **k):
    drawn[0] += n
    return real_draw(self, n, *a, **k)
def cards_drawn(extra, seeds=40):
    drawn[0] = 0
    ms.Table.draw = counting
    try:
        for s in range(seeds):
            d, c_, col, combos, _ = prep([('Mountain', 16), ('Hill Giant', 12), *extra])
            t._play(d, c_, col, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
    return drawn[0] / seeds
more, less = cards_drawn([('War Room', 4)]), cards_drawn([('Mountain', 4)])
check('a War Room draws extra cards', more > less + 0.5, (more, less))
print('FAILURES:', fails or 'none')
