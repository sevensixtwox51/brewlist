import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Command Bridge', 1), ('Swamp', 5)], 'Tyrox, Saurid Tyrant')
check('Command Bridge is a land that must tap something on entering', next(c for c in cards_ if c['name'] == 'Command Bridge')['taxed'])
W = instrumented(', onfield=len(table.battlefield)')
def avg(cards, turns, seeds=40):
    return sum(peek(cards, 'Tyrox, Saurid Tyrant', turns, s, None, W)['onfield'] for s in range(seeds)) / seeds
alone = avg([('Command Bridge', 99)], 3)
check('with nothing else on the battlefield it is sacrificed, every time', alone == 0, alone)
mixed = avg([('Command Bridge', 40), ('Swamp', 59)], 4)
check('with a Swamp to tap it stays', mixed >= 3, mixed)
print('FAILURES:', fails or 'none')
