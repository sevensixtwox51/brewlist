import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Necropotence', 1), ('Swamp', 1)])
necro = next(x for x in deck if x['name'] == 'Necropotence')
p = necro['profile']
check('Necropotence reads its three lines', p['skip_draw'] and p['exile_discards'] and p['life_draw'], (p['skip_draw'], p['exile_discards'], p['life_draw']))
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
            d, c_, col, combos, _ = prep([('Swamp', 24), ('Gray Ogre', 6), *extra])
            t.MAX_TURN = 9
            t._play(d, c_, col, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
        t.MAX_TURN = 12
    return drawn[0] / seeds
more, less = cards_drawn([('Necropotence', 4)]), cards_drawn([('Swamp', 4)])
check('and pays life for more cards than the draw steps it skips', more > less + 2, (more, less))
print('FAILURES:', fails or 'none')
