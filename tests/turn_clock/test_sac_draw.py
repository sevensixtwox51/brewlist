import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('God-Eternal Bontu', 1), ('Swamp', 1)])
bontu = next(x for x in deck if x['name'] == 'God-Eternal Bontu')
check('Bontu reads the sacrifice-and-draw', any(s.get('sac_draw') for s in bontu['profile']['etb_special']), None)
deck, *_ = prep([('The Theorist, Jace Beleren', 1), ('Island', 1)])
theorist = next(x for x in deck if x['name'].startswith('The Theorist'))
ups = [a['counters']['each'] for a in theorist['profile']['loyalty']['abilities'] if a.get('counters') and a['counters'].get('each')]
check('The Theorist puts counters equal to the hand on each creature', ups == [(-1, 'creature', False, None)], ups)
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
            d, c_, col, combos, _ = prep([('Swamp', 12), ('Plains', 8), ('Raise the Alarm', 6), ('Lingering Souls', 4), *extra])
            t.MAX_TURN = 12
            t._play(d, c_, col, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
        t.MAX_TURN = 12
    return drawn[0] / seeds
more, less = cards_drawn([('God-Eternal Bontu', 6)]), cards_drawn([('Swamp', 6)])
check('Bontu turns tokens into cards', more > less + 0.5, (more, less))
print('FAILURES:', fails or 'none')
