import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def rules(name):
    return [r for r in profile_of(name)['self_boost'] if r.get('attack')]
check('Eagle of the Great Shelf counts the others when it attacks', rules('Eagle of the Great Shelf'), rules('Eagle of the Great Shelf'))
check('Bag End Porter counts legendary creatures', rules('Bag End Porter') and rules('Bag End Porter')[0]['each'][0]['legend'], rules('Bag End Porter'))
check('Courageous Goblin needs a creature with power 4', rules('Courageous Goblin') and rules('Courageous Goblin')[0]['cond'] == {'kind': 'big', 'n': 4}, rules('Courageous Goblin'))
off = instrumented(swap=('if rule.get("attack") and c.get("swung") != turn_now:\n                continue', 'if rule.get("attack"):\n                continue'))
def dmg(ns_, seeds=60):
    return sum(peek([('Eagle of the Great Shelf', 4), ('Grizzly Bears', 10), ('Plains', 24)], None, 7, s, None, ns_)['damage'] for s in range(seeds)) / seeds
check('the Eagle hits harder than with its attack boost switched off', dmg(ns) > dmg(off), (dmg(ns), dmg(off)))
check('Ruby needs a creature with power 4', rules('Ruby, Daring Tracker') and rules('Ruby, Daring Tracker')[0]['cond'] == {'kind': 'big', 'n': 4}, rules('Ruby, Daring Tracker'))
print('FAILURES:', fails or 'none')
