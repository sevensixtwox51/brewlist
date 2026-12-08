import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def scaled(name):
    return profile_of(name)['enters_scaled']
check('Converge counts a color of mana spent', scaled('Springmantle Cleric') and scaled('Springmantle Cleric')[0]['term'] is None and scaled('Springmantle Cleric')[0]['per'] == 1, scaled('Springmantle Cleric'))
check('Glinting Creeper gives two for each', scaled('Glinting Creeper')[0]['per'] == 2, scaled('Glinting Creeper'))
check('Luxknight Breacher counts the others it sees', scaled('Luxknight Breacher') and scaled('Luxknight Breacher')[0]['term']['other'], scaled('Luxknight Breacher'))
def counters(name, deck_extra, seeds=40, turns=8):
    best = 0
    for s in range(seeds):
        r = peek([(name, 1)] + deck_extra, None, turns, s)
        for perm in r['perms']:
            if perm[0] == name:
                best += perm[2]
    return best / seeds
bears = [('Grizzly Bears', 14), ('Forest', 8), ('Island', 4), ('Swamp', 4), ('Plains', 4), ('Mountain', 4)]
check('Luxknight Breacher arrives with counters for the creatures around', counters('Luxknight Breacher', bears) > 0, counters('Luxknight Breacher', bears))
check('Glinting Creeper arrives with counters from the colors on the table', counters('Glinting Creeper', bears) > 0, counters('Glinting Creeper', bears))
def made(name):
    return [t for x in profile_of(name)['etb_special'] for t in x['tokens']] + list(profile_of(name)['tokens'])
check('Additive Evolution makes a 3/3 Fractal', any(t[1] == 3 and t[4] == 3 and 'Fractal' in t[2] for t in made('Additive Evolution')), made('Additive Evolution'))
from brewlist import turn_clock as clock
use = clock._x_use_of('create a 0/0 green and blue fractal creature token. put x +1/+1 counters on it.', '{X}{G}{U}')
check('Wild Hypothesis: a Fractal as big as X', use and 'Fractal' in use['grown_token'], use)
out = clock._with_x({**profile_of('Wild Hypothesis'), 'x_use': use, 'tokens': []}, 4)
check('with X = 4 the token is a 4/4', out['tokens'] and out['tokens'][0][1] == 4 and out['tokens'][0][4] == 4, out['tokens'])
print('FAILURES:', fails or 'none')
