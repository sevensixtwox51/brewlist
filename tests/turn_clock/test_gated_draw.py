import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Baxter Building', 1), ('Forest', 1)])
baxter = next(x for x in deck if x['name'] == 'Baxter Building')
gated = [a for a in (baxter.get('land_profile') or {}).get('activated', []) if a.get('min_toughness')]
check('Baxter Building draws only with a creature of toughness 4 or more', len(gated) == 1 and gated[0]['min_toughness'] == 4 and gated[0]['draw'] == 1, gated and gated[0]['min_toughness'])
from brewlist import mana_sim as ms
drawn = [0]
real_draw = ms.Table.draw
def counting(self, n, *a, **k):
    drawn[0] += n
    return real_draw(self, n, *a, **k)
def cards_drawn(extra, creature, seeds=40):
    drawn[0] = 0
    ms.Table.draw = counting
    try:
        for s in range(seeds):
            d, c_, col, combos, _ = prep([('Forest', 14), ('Sol Ring', 1), (creature, 12), *extra])
            t.MAX_TURN = 12
            t._play(d, c_, col, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
        t.MAX_TURN = 12
    return drawn[0] / seeds
big = cards_drawn([('Baxter Building', 6)], 'Craw Wurm')
small = cards_drawn([('Baxter Building', 6)], 'Grizzly Bears')
check('and draws with a Craw Wurm but not with Grizzly Bears', big > small + 0.2, (big, small))
print('FAILURES:', fails or 'none')
