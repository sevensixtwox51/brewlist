import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
check('Crocanura has evolve', profile_of('Crocanura')['evolve'] is True, '')
check('a plain creature does not', profile_of('Juggernaut')['evolve'] is False, '')
def counters(cards, turns=7, games=60):
    total = 0
    for seed in range(games):
        r = peek(cards, None, turns, seed)
        total += sum(n for _, _, n in r['perms'] if n)
    return total / games
grown = counters([('Crocanura', 4), ('Juggernaut', 8), ('Forest', 12), ('Island', 8), ('Phyrexian Hulk', 4)])
plain = counters([('Grizzly Bears', 4), ('Juggernaut', 8), ('Forest', 12), ('Island', 8), ('Phyrexian Hulk', 4)])
check('a creature with evolve gets counters from bigger arrivals', grown > plain + 0.3, (grown, plain))
print('FAILURES:', fails or 'none')
