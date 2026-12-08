import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Mister Fantastic, Reed Richards', 1), ('Island', 3)], 'Tyrox, Saurid Tyrant')
mister = next(x for x in cards_ if x['name'].startswith('Mister Fantastic'))
check('Mister Fantastic reads the card for tokens', mister['profile']['token_draw'] == 1, mister['profile']['token_draw'])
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
            deck, cmd, colors, combos, _ = prep([('Plains', 11), ('Island', 11), ('Raise the Alarm', 8), ('Lingering Souls', 2), *extra])
            t.MAX_TURN = 9
            t._play(deck, cmd, colors, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
        t.MAX_TURN = 12
    return drawn[0] / seeds
more, less = cards_drawn([('Mister Fantastic, Reed Richards', 4)]), cards_drawn([('Plains', 4)])
check('and he draws extra cards in a deck that makes tokens', more > less + 1, (more, less))
print('FAILURES:', fails or 'none')
