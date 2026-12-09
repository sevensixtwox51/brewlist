import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms
deck, *_ = prep([('Aggressive Mining', 1), ('Hammer of Purphoros', 1), ('Mountain', 1)])
mining = next(x for x in deck if x['name'] == 'Aggressive Mining')
check('Aggressive Mining reads "you can\'t play lands" and the sacrifice', mining['profile']['no_lands'] and [a['land_sac'] for a in mining['profile']['activated']] == [True], mining['profile']['activated'])
hammer = next(x for x in deck if x['name'] == 'Hammer of Purphoros')
check('Hammer of Purphoros sacrifices a land for a Golem', [(a['land_sac'], a['mana'], a['tap']) for a in hammer['profile']['activated']] == [(True, 3, True)], hammer['profile']['activated'])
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
            d, c_, col, combos, _ = prep([('Mountain', 22), ('Hill Giant', 10), *extra])
            t._play(d, c_, col, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
    return drawn[0] / seeds
more, less = cards_drawn([('Aggressive Mining', 4)]), cards_drawn([('Mountain', 4)])
check('Aggressive Mining turns spare lands into cards', more > less + 1, (more, less))
W = instrumented(swap=('                if a.get("land_sac"):\n                    table.battlefield.remove(land_to_give_up())', '                if a.get("land_sac"):\n                    X.append(sum(1 for e in table.battlefield if e["land"]))\n                    table.battlefield.remove(land_to_give_up())'))
W['X'] = []
for s_ in range(30):
    peek([('Mountain', 22), ('Hill Giant', 8), ('Hammer of Purphoros', 4)], 'Tyrox, Saurid Tyrant', 12, s_, None, W)
check('and the sacrifice never takes the table below five lands', W['X'] and min(W['X']) > 5, (len(W['X']), min(W['X'] or [0])))
print('FAILURES:', fails or 'none')
