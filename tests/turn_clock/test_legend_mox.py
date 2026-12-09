import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Mox Amber', 1), ('Mountain', 1)])
mox = next(x for x in deck if x['name'] == 'Mox Amber')
check('Mox Amber is a rock that waits for a legend', mox['kind'] == 'rock' and mox.get('legend_mox'), (mox['kind'], mox.get('legend_mox')))
from brewlist import mana_sim as ms
seen = {'with': [], 'without': []}
real = ms.Table.begin_turn
def spy(self, turn, *a, **k):
    out = real(self, turn, *a, **k)
    for p in self.battlefield:
        if (p.get('card') or {}).get('legend_mox'):
            seen['with' if p['amount'] else 'without'].append(sorted(p['makes']))
    return out
ms.Table.begin_turn = spy
try:
    for s in range(40):
        d, c_, col, combos, _ = prep([('Mountain', 24), ('Mox Amber', 6), ('Hill Giant', 10)], 'Tyrox, Saurid Tyrant')
        t.MAX_TURN = 8
        t._play(d, c_, col, combos, random.Random(s), None)
finally:
    ms.Table.begin_turn = real
    t.MAX_TURN = 12
check('it makes no mana without a legend and one mana of the legend\'s color with one', len(seen['without']) > 5 and len(seen['with']) > 5 and all(m == ['R'] for m in seen['with']), (len(seen['without']), len(seen['with']), seen['with'][:2]))
print('FAILURES:', fails or 'none')
