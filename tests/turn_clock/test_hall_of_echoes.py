import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Hall of Echoes', 1), ('Mountain', 1)])
hall = next(x for x in deck if x['name'] == 'Hall of Echoes')
check('Hall of Echoes reads its copy for five', (hall['manland'] or {}).get('copy') and hall['manland']['mana'] == 5, hall['manland'])
ns = instrumented(swap=('                m = {**m, "power": power_of(model)', '                COPIES.append(power_of(model))\n                m = {**m, "power": power_of(model)'))
ns['COPIES'] = []
for s in range(40):
    peek([('Mountain', 14), ('Hall of Echoes', 10), ('Hill Giant', 14)], 'Tyrox, Saurid Tyrant', 12, s, None, ns)
check('with spare mana the Hall becomes a copy of the best creature', len(ns['COPIES']) > 5 and max(ns['COPIES']) >= 3, (len(ns['COPIES']), ns['COPIES'][:5]))
print('FAILURES:', fails or 'none')
