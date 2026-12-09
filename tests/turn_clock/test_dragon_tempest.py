import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Dragon Tempest', 1), ('Saheeli, Jewel of Avishkar', 1), ('Mountain', 1)])
tempest = next(x for x in deck if x['name'] == 'Dragon Tempest')
saheeli = next(x for x in deck if x['name'].startswith('Saheeli'))
check('Dragon Tempest gives flying creatures haste and bites for the Dragons it counts', tempest['profile']['haste_who'] == ('flying',) and tempest['profile']['enter_bite']['count'] == 'Dragon', (tempest['profile']['haste_who'], tempest['profile']['enter_bite']))
check('Saheeli gives Thopters haste', saheeli['profile']['haste_who'] == ('subtype', frozenset({'Thopter'})), saheeli['profile']['haste_who'])
W = instrumented()
base = [('Mountain', 22), ('Shivan Dragon', 10), ('Hill Giant', 6)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 9, s, None, W)['damage'] for s in range(seeds)) / seeds
more, less = dmg([('Dragon Tempest', 4)]), dmg([('Mountain', 4)])
check('and a deck of Dragons hits harder with it out', more > less + 2, (more, less))
print('FAILURES:', fails or 'none')
