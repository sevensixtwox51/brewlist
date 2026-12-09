import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('God-Eternal Bontu', 1), ('Swamp', 1)])
bontu = next(x for x in deck if x['name'] == 'God-Eternal Bontu')
check('God-Eternal Bontu goes third from the top when it dies', bontu['profile']['dies_to'] == 'library3', bontu['profile']['dies_to'])
ns = instrumented(swap=('            table.library.insert(min(2, len(table.library)), perm["card"])', '            THIRD.append(perm["card"]["name"])\n            table.library.insert(min(2, len(table.library)), perm["card"])'))
ns['THIRD'] = []
for s in range(40):
    peek([('Swamp', 22), ('God-Eternal Bontu', 10), ('Gray Ogre', 8)], 'Tyrox, Saurid Tyrant', 11, s, {'wipe': 7}, ns)
check('a wiped Bontu is put back into the library', len(ns['THIRD']) > 3, len(ns['THIRD']))
print('FAILURES:', fails or 'none')
