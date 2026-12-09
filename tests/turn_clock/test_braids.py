import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Braids, Arisen Nightmare', 1), ('Swamp', 1)])
braids = next(x for x in deck if x['name'].startswith('Braids'))
check('Braids reads its end-step sacrifice', braids['profile']['braids'] == 2, braids['profile']['braids'])
ns = instrumented(swap=('            deal_each(perm["profile"]["braids"])\n            table.draw(1)', '            BRAIDS.append(1)\n            deal_each(perm["profile"]["braids"])\n            table.draw(1)'))
ns['BRAIDS'] = []
for s in range(40):
    peek([('Swamp', 22), ('Raise the Alarm', 8), ('Lingering Souls', 6), ('Prosperous Innkeeper', 4)], 'Braids, Arisen Nightmare', 10, s, None, ns)
check('a token goes for a card and two life every turn there is one', len(ns['BRAIDS']) > 40, len(ns['BRAIDS']))
print('FAILURES:', fails or 'none')
