import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Corpse Connoisseur', 1), ('Swamp', 1)])
unearther = next(x for x in deck if x['name'] == 'Corpse Connoisseur')
versions = [v for v in unearther.get('variants') or () if v['variant'] == 'unearth']
check('Corpse Connoisseur has an unearth version that is hasty and leaves at the end step', bool(versions) and versions[0]['profile']['haste'] and versions[0]['profile']['fleeting'] == 'dies', versions and versions[0]['profile']['fleeting'])
check('for {3}{B}', bool(versions) and versions[0]['mv'] == 4, versions and versions[0]['mv'])
# a game: creatures that die or are discarded come back for their unearth cost
W = instrumented()
base = [('Swamp', 18), ('Faithless Looting', 6), ('Corpse Connoisseur', 6), ('Bloodghast', 4)]
outs = [peek(base, 'Tyrox, Saurid Tyrant', 9, s, None, W)['damage'] for s in range(30)]
check('a deck of unearthers plays out', len(outs) == 30, outs[:3])
print('FAILURES:', fails or 'none')
