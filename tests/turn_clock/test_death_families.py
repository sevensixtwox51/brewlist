import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def profile(name, boss='Sheoldred, the Apocalypse'):
    deck, *_ = prep([(name, 1)], boss)
    return deck[0]['profile']

def deaths(name, boss='Sheoldred, the Apocalypse'):
    p = profile(name, boss)
    return p['death'] if p else []

# who and what a death trigger is about
d = deaths('Boggart Mischief')
check('Boggart Mischief: a Goblin of yours dies, each opponent loses 1', len(d) == 1 and d[0]['type'] == 'goblin' and d[0]['whose'] == 'own' and d[0]['each'] == 1 and d[0]['gain'] == 1, d)
d = deaths('Grasping Longneck', 'Ghalta, Primal Hunger')
check('Grasping Longneck: gains 2 when it dies', len(d) == 1 and d[0]['gain'] == 2 and d[0]['only'], d)
p = profile('Apex Witchstalker')
check('Apex Witchstalker: gains 2 on arriving and on dying', p and p['death'] and p['death'][0]['gain'] == 2 and any(x['gain'] == 2 for x in p['etb_special']), p and p['death'])
d = deaths('Deathknell Berserker')
check('Deathknell Berserker: a Zombie only if its power was 3 or more', len(d) == 1 and d[0]['min_power'] == 3 and d[0]['tokens'], d)
d = deaths('Meltstrider Eulogist', 'Ghalta, Primal Hunger')
check('Meltstrider Eulogist: draws for a creature that had a counter', len(d) == 1 and d[0]['cond'] == 'counter' and d[0]['draw'] == 1, d)
d = deaths('Shadow the Hedgehog', 'Krenko, Mob Boss')
check('Shadow the Hedgehog: draws for itself or a flash or haste creature', len(d) == 1 and d[0]['cond'] == 'flash_or_haste' and d[0]['self'] and d[0]['draw'] == 1, d)
d = deaths('Infernal Phantom', 'Krenko, Mob Boss')
check('Infernal Phantom: damage equal to its power when it dies', len(d) == 1 and d[0]['hit_power'] and d[0]['only'], d)

# what they do
W = instrumented(', dmg=damage, library=len(table.library), turn=turn_now')
def avg(cards, boss, turns, key, games=100, scenario=None):
    return round(sum(key(peek(cards, boss, turns, seed, scenario, n=W)) for seed in range(games)) / games, 2)

wipe = {'wipe': 7}
import re
read = avg([('Mountain', 40), ('Infernal Phantom', 30)], 'Krenko, Mob Boss', 7, lambda r: r['dmg'], scenario=wipe)
real = t._HIT_POWER_RE
t._HIT_POWER_RE = re.compile(r'(?!x)x')   # the same card with its death read as nothing
unread = avg([('Mountain', 40), ('Infernal Phantom', 30)], 'Krenko, Mob Boss', 7, lambda r: r['dmg'], scenario=wipe)
t._HIT_POWER_RE = real
check('a wipe sets off Infernal Phantom for its power', read > unread, (read, unread))
print('FAILURES:', fails or 'none')
