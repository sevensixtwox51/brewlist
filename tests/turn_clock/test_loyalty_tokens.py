import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Ajani Unrelenting', 1), ('Plains', 1)])
ajani = next(x for x in deck if x['name'] == 'Ajani Unrelenting')
check('Ajani Unrelenting reads its Cadet', ajani['profile']['loyalty_tokens'] == (1, 2, frozenset({'Wizard', 'Soldier'}), False, 2, frozenset()), ajani['profile']['loyalty_tokens'])
ns = instrumented(swap=('                for watcher in [w for w in permanents if w["profile"]["loyalty_tokens"]]:', '                for watcher in [w for w in permanents if w["profile"]["loyalty_tokens"] and CADETS.append(1) is None]:'))
ns['CADETS'] = []
for s in range(40):
    peek([('Mountain', 24), ('Hill Giant', 6), ('Ajani Unrelenting', 4)], 'Tyrox, Saurid Tyrant', 9, s, None, ns)
check('a Cadet comes with every loyalty ability used', len(ns['CADETS']) > 10, len(ns['CADETS']))
print('FAILURES:', fails or 'none')
