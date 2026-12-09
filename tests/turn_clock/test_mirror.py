import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Cursed Mirror', 1), ('Mountain', 1)])
mirror = next(x for x in deck if x['name'] == 'Cursed Mirror')
check('Cursed Mirror reads its copy', any(a.get('mirror') for a in mirror['body_profile']['etb_special']), None)
W = instrumented()
base = [('Mountain', 22), ('Hill Giant', 10), ('Goblin Chainwhirler', 4)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 8, s, None, W)['damage'] for s in range(seeds)) / seeds
more, less = dmg([('Cursed Mirror', 4)]), dmg([('Mountain', 4)])
check('and a hasty copy of a Hill Giant adds damage on the turn it comes', more > less, (more, less))
print('FAILURES:', fails or 'none')
ns = instrumented(swap=('        if a.get("mirror"):  # Cursed Mirror', '        if a.get("mirror") and MIRRORS.append(1) is None:  # Cursed Mirror'))
ns['MIRRORS'] = []
for s in range(60):
    peek([*base, ('Cursed Mirror', 4)], 'Tyrox, Saurid Tyrant', 8, s, None, ns)
check('the copy happens in play', len(ns['MIRRORS']) > 10, len(ns['MIRRORS']))
print('FAILURES:', fails or 'none')
