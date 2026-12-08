import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
for name in ('Lionheart Glimmer', 'Marshal of the Lost', 'Most Valuable Slayer', 'Misty Mountains Raider', 'Araña, Heart of the Spider', 'Great Gilded Boat'):
    check(name + ' has an attack-wide trigger', bool(profile_of(name)['you_attack']), '')
check('a plain creature has none', not profile_of('Grizzly Bears')['you_attack'], '')
deck = [('Lionheart Glimmer', 4), ('Juggernaut', 8), ('Mountain', 12), ('Plains', 10)]
def dmg(ns):
    return sum(peek(deck, None, 8, s, None, ns)['damage'] for s in range(100)) / 100
off = instrumented(swap=('pump += trigger["team"]', 'pass'))
check('the team pump on attacking adds damage', dmg(ns) > dmg(off) + 0.5, (dmg(ns), dmg(off)))
print('FAILURES:', fails or 'none')
