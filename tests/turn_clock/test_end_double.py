import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Archfiend of Despair', 1), ('Swamp', 3)], 'Tyrox, Saurid Tyrant')
fiend = next(x for x in cards_ if x['name'] == 'Archfiend of Despair')
check('Archfiend of Despair reads its end-step doubling', fiend['profile']['end_double'], fiend['profile']['end_double'])
W = instrumented()
base = [('Swamp', 24), ('Vampire Nighthawk', 10), ('Gray Merchant of Asphodel', 2)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 9, s, None, W)['damage'] for s in range(seeds)) / seeds
more = dmg([('Archfiend of Despair', 3)])
less = dmg([('Swamp', 3)])
check('and it adds a lot of damage to a deck that hits the turn it lands', more > less * 1.2, (more, less))
print('FAILURES:', fails or 'none')
