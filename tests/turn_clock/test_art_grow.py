import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Machinesmith Automaton', 1), ('Tidus, Blitzball Star', 1), ('Mountain', 3)], 'Tyrox, Saurid Tyrant')
for name in ('Machinesmith Automaton', 'Tidus, Blitzball Star'):
    prof = next(c for c in cards_ if c['name'] == name)['profile']
    check(name + ' reads the counter for each artifact', prof['art_grow'] == 1, prof['art_grow'])
base = [('Mountain', 24), ('Sol Ring', 1), ('Thran Dynamo', 1), ('Mind Stone', 1), ('Arcane Signet', 1), ('Fellwar Stone', 1), ('Commander\'s Sphere', 1)]
W = instrumented()
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 8, s, None, W)['damage'] for s in range(seeds)) / seeds
gain = dmg([('Machinesmith Automaton', 1), ('Goblin Piker', 6)]) - dmg([('Goblin Piker', 7)])
check('Machinesmith Automaton beats a plain body when artifacts arrive after it', gain > 0.3, gain)
print('FAILURES:', fails or 'none')
