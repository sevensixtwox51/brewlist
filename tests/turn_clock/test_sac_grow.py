import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Redcap Gutter-Dweller', 1), ('Swamp', 1)])
redcap = next(x for x in deck if x['name'].startswith('Redcap'))
check('Redcap Gutter-Dweller reads its upkeep sacrifice', redcap['profile']['sac_grow'], None)
ns = instrumented(swap=('                remove_creature(fodder[0], turn)\n                add_counters(perm["creature"], 1)\n                table.draw(1)', '                GROWS.append(1)\n                remove_creature(fodder[0], turn)\n                add_counters(perm["creature"], 1)\n                table.draw(1)'))
ns['GROWS'] = []
for s in range(40):
    peek([('Swamp', 20), ('Mountain', 6), ('Redcap Gutter-Dweller', 6), ('Raise the Alarm', 4), ('Lingering Souls', 6)], 'Tyrox, Saurid Tyrant', 10, s, None, ns)
check('a Rat or token is given up at upkeep for a counter and a card', len(ns['GROWS']) > 5, len(ns['GROWS']))
print('FAILURES:', fails or 'none')
