import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Everflowing Chalice', 1), ('Mountain', 3)], 'Tyrox, Saurid Tyrant')
chalice = next(x for x in cards_ if x['name'] == 'Everflowing Chalice')
check('Everflowing Chalice is a two-mana rock making one colorless', (chalice['kind'], chalice['mv'], chalice.get('amount')) == ('rock', 2, 1), (chalice['kind'], chalice['mv'], chalice.get('amount')))
W = instrumented()
base = [('Mountain', 24), ('Goblin Piker', 12), ('Thundermaw Hellkite', 4)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 8, s, None, W)['damage'] for s in range(seeds)) / seeds
gain = dmg([('Everflowing Chalice', 3)]) - dmg([('Arcane Signet', 3)])
check('and it ramps about like another two-mana rock (Arcane Signet)', abs(gain) < 1.5, gain)
print('FAILURES:', fails or 'none')
