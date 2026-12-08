import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Niv-Mizzet, Ghost Counsel', 1), ('Island', 3)], 'Tyrox, Saurid Tyrant')
niv = next(x for x in cards_ if x['name'].startswith('Niv-Mizzet, Ghost'))
check('Niv-Mizzet reads cards for life gained', niv['profile']['gain_draw'], niv['profile']['gain_draw'])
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
            deck, cmd, colors, combos, _ = prep([('Swamp', 11), ('Plains', 11), ('Lone Missionary', 6), ('Sol Ring', 1), ('Arcane Signet', 1), ('Mind Stone', 1), ('Talisman of Progress', 1), *extra])
            t.MAX_TURN = 12
            t._play(deck, cmd, colors, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
        t.MAX_TURN = 12
    return drawn[0] / seeds
more, less = cards_drawn([('Niv-Mizzet, Ghost Counsel', 1)]), cards_drawn([('Plains', 1)])
check('and he turns the life into extra cards', more > less + 0.3, (more, less))
print('FAILURES:', fails or 'none')
