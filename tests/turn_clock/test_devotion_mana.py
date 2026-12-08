import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Nykthos, Shrine to Nyx', 1), ('Mountain', 3)], 'Tyrox, Saurid Tyrant')
land = next(c for c in cards_ if c['name'] == 'Nykthos, Shrine to Nyx')
check('Nykthos is read as a devotion mana land', bool(land.get('devotion_mana')), land.get('devotion_mana'))
W = instrumented()
base = [('Mountain', 20), ('Keldon Marauders', 8), ('Thundermaw Hellkite', 5), ('Inferno Titan', 3), ('Hellkite Tyrant', 2)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 8, s, None, W)['damage'] for s in range(seeds)) / seeds
gain = dmg([('Nykthos, Shrine to Nyx', 1)]) - dmg([('Mountain', 1)])
print('gain', gain)
check('Nykthos adds damage in a deck that is heavy in its color', gain > 0.5, gain)
print('FAILURES:', fails or 'none')
