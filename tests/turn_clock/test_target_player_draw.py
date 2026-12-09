import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms
deck, *_ = prep([('Gleaming Splendor', 1), ('Cost of Brilliance', 1), ('Plains', 1)])
splendor = next(x for x in deck if x['name'] == 'Gleaming Splendor')
check('Gleaming Splendor draws one card for {2}{W}', [a['draw'] for a in splendor['profile']['activated']] == [1], splendor['profile']['activated'])
cost = next(x for x in deck if x['name'] == 'Cost of Brilliance')
check('Cost of Brilliance draws two', (cost.get('draw') or {}).get('net') == 2, cost.get('draw'))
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
            d, c_, col, combos, _ = prep([('Plains', 18), ('Sol Ring', 1), ('Hill Giant', 10), *extra])
            t._play(d, c_, col, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
    return drawn[0] / seeds
more, less = cards_drawn([('Gleaming Splendor', 1)]), cards_drawn([('Plains', 1)])
check('a Gleaming Splendor in the deck draws extra cards', more > less + 0.5, (more, less))
print('FAILURES:', fails or 'none')
