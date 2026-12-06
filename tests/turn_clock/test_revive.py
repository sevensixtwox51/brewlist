import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def profile(name, boss='Sheoldred, the Apocalypse'):
    deck, *_ = prep([(name, 1)], boss)
    return deck[0]['profile']

# what each way of coming back reads as
p = profile('Kitchen Finks')
check('Kitchen Finks: persist comes back once with a -1/-1 counter', p and p['revive'] == {'counter': -1, 'clean': 'minus', 'stun': 0, 'tapped': False, 'times': 1, 'delay': False}, p and p['revive'])
p = profile('Young Wolf')
check('Young Wolf: undying comes back with a +1/+1 counter', p and p['revive'] and p['revive']['counter'] == 1 and p['revive']['clean'] == 'plus', p and p['revive'])
p = profile('Hellcat, Undying Vigilante', 'Krenko, Mob Boss')
check('Hellcat: returns with a +1/+1 counter', p and p['revive'] and p['revive']['counter'] == 1, p and p['revive'])
p = profile('Unstoppable Slasher')
check('Unstoppable Slasher: returns tapped with two stun counters, only without counters', p and p['revive'] and p['revive']['stun'] == 2 and p['revive']['tapped'] and p['revive']['clean'] == 'any', p and p['revive'])
p = profile('Nine-Lives Familiar')
check('Nine-Lives Familiar: comes back at the next end step, up to eight times', p and p['revive'] and p['revive']['delay'] and p['revive']['times'] == 8, p and p['revive'])
p = profile('Ministrant of Obligation')
check('Ministrant of Obligation: afterlife 2 makes two Spirits when it dies', p and len(p['death']) == 1 and p['death'][0]['only'] and p['death'][0]['tokens'][0][0] == 2, p and p['death'])
p = profile('Grizzly Bears')
check('a plain creature does not come back', not p or not p['revive'])

# what happens on a wipe
wipe = {'wipe': 7}
def after(cards, boss, seeds=40):
    return [peek(cards, boss, 7, seed, wipe)['creatures'] for seed in range(seeds)]
lands = [('Plains', 19), ('Swamp', 19)]
gargoyles = after(lands + [('Obstinate Gargoyle', 30)], 'Teysa Karlov')
sables = after(lands + [('Bronze Sable', 30)], 'Teysa Karlov')
check('persist creatures are still there after a wipe, a plain creature is not', sum(len(c) for c in gargoyles) > 2 * sum(len(c) for c in sables), (sum(len(c) for c in gargoyles), sum(len(c) for c in sables)))
powers = {pw for run in gargoyles for pw, *_ in run}
check('a persisted creature carries the -1/-1 counter (a 2/2 comes back a 1/1)', 1 in powers and max(powers) <= 2, sorted(powers))
spirits = after([('Plains', 38), ('Ministrant of Obligation', 30)], 'Adeline, Resplendent Cathar')
made = sum(1 for run in spirits for c in run if 'Spirit' in c[1])
check('a wipe leaves the Spirits afterlife made', made > 0, made)
print('FAILURES:', fails or 'none')
