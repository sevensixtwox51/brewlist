import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Weftstalker Ardent', 1), ('Mountain', 3)], 'Tyrox, Saurid Tyrant')
prof = next(c for c in cards_ if c['name'] == 'Weftstalker Ardent')['profile']
check('Weftstalker Ardent pings for a creature and for an artifact', prof['etb_ping'] == 1 and prof['art_ping'] == 1, (prof['etb_ping'], prof['art_ping']))
base = [('Mountain', 25), ('Goblin Piker', 12), ('Sol Ring', 1), ('Thran Dynamo', 1), ('Mind Stone', 1), ('Arcane Signet', 1)]
W = instrumented()
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 8, s, None, W)['damage'] for s in range(seeds)) / seeds
gain = dmg([('Weftstalker Ardent', 6)]) - dmg([('Mountain', 6)])
check('and it adds damage over a plain deck', gain > 1, gain)
print('FAILURES:', fails or 'none')
