import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Shark Typhoon', 1), ('Island', 1)])
shark = next(x for x in deck if x['name'] == 'Shark Typhoon')
check('Shark Typhoon cycles for an X it chooses and makes a Shark', shark['cycling']['x'] and shark['cycling']['cost'] == 2, shark['cycling'])
ns = instrumented(swap=('            make_tokens([(1, size, frozenset({"Shark"}), False, size, frozenset({"flying"}))], turn_now)', '            SHARKS.append(size)\n            make_tokens([(1, size, frozenset({"Shark"}), False, size, frozenset({"flying"}))], turn_now)'))
ns['SHARKS'] = []
for s in range(60):
    peek([('Island', 36), ('Shark Typhoon', 4)], 'Tyrox, Saurid Tyrant', 11, s, None, ns)
check('a Shark of the leftover mana is made from a hand with nothing else to do', len(ns['SHARKS']) > 5 and min(ns['SHARKS']) >= 2, (len(ns['SHARKS']), ns['SHARKS'][:6]))
print('FAILURES:', fails or 'none')
