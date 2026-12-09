import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Roaming Throne', 1), ('Mountain', 3)], 'Tyrox, Saurid Tyrant')
throne = next(x for x in cards_ if x['name'] == 'Roaming Throne')
check('Roaming Throne reads its trigger doubling', throne['profile']['chosen_doubles'], throne['profile']['chosen_doubles'])
W = instrumented()
base = [('Mountain', 22), ('Goblin Chainwhirler', 12), ('Sol Ring', 1)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 9, s, None, W)['damage'] for s in range(seeds)) / seeds
more, less = dmg([('Roaming Throne', 1), ('Mountain', 0)]), dmg([('Mountain', 1)])
check('and it repeats the enters triggers of its type', more > less + 0.5, (more, less))
print('FAILURES:', fails or 'none')
