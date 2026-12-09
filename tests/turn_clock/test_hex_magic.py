import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Hex Magic', 1), ('Mountain', 1)])
hexer = next(x for x in deck if x['name'] == 'Hex Magic')
reads = [a['group_draw'] for a in (hexer['profile'] or {'etb_special': []})['etb_special'] if a.get('group_draw')]
check('Hex Magic is read as drawing as many cards as the hand set aside, for you alone', reads == [{'cards': -1, 'lose': False}], reads)
from brewlist import mana_sim as ms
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
            d, c_, col, combos, _ = prep([('Mountain', 22), ('Shock', 10), *extra])
            t.MAX_TURN = 8
            t._play(d, c_, col, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
        t.MAX_TURN = 12
    return drawn[0] / seeds
more, less = cards_drawn([('Hex Magic', 4)]), cards_drawn([('Mountain', 4)])
check('and it draws a hand\'s worth', more > less + 1, (more, less))
print('FAILURES:', fails or 'none')
