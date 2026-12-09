import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms
deck, *_ = prep([('Mirkwood Bats', 1), ('Staff of the Storyteller', 1), ('Swamp', 1)])
bats = next(x for x in deck if x['name'] == 'Mirkwood Bats')
check('Mirkwood Bats drains 1 for each token', bats['profile']['token_drain'] == 1, bats['profile']['token_drain'])
staff = next(x for x in deck if x['name'] == 'Staff of the Storyteller')
check('Staff of the Storyteller counts creature tokens and spends a counter for a card', staff['profile']['story'] and [a['story_cost'] for a in staff['profile']['activated']] == [True], staff['profile']['activated'])
def dmg(extra, seeds=40):
    return sum(peek([('Swamp', 14), ('Hordeling Outburst', 8), ('Hill Giant', 8), *extra], 'Kothophed, Soul Hoarder', 9, s, None, instrumented())['damage'] for s in range(seeds)) / seeds
more, less = dmg([('Mirkwood Bats', 4)]), dmg([('Swamp', 4)])
check('Mirkwood Bats adds damage in a deck that makes tokens', more > less + 1, (more, less))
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
            d, c_, col, combos, _ = prep([('Plains', 12), ('Swamp', 6), ('Hordeling Outburst', 8), ('Hill Giant', 6), *extra])
            t._play(d, c_, col, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
    return drawn[0] / seeds
more, less = cards_drawn([('Staff of the Storyteller', 4)]), cards_drawn([('Plains', 4)])
check('Staff of the Storyteller draws cards off its counters', more > less + 0.5, (more, less))
print('FAILURES:', fails or 'none')
