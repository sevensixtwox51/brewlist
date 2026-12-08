import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def rules(name):
    return profile_of(name)['end_if']
check('Cautious Survivor gains life at the second main phase when it is tapped', any(r['cond'] == ('self_tapped', 0) and r['gain'] == 2 for r in rules('Cautious Survivor')), rules('Cautious Survivor'))
check('Midnight Snack (Raid) makes a Food when you attacked', any(r['cond'] == ('attacked', 1) and r['junk'] == 1 for r in rules('Midnight Snack')), rules('Midnight Snack'))
check('Needletooth Pack (Morbid) grows a creature when one died', any(r['cond'] == ('died', 1) and r['counters'] for r in rules('Needletooth Pack')), rules('Needletooth Pack'))
def snack_foods(seeds=30):
    got = 0
    for s in range(seeds):
        r = peek([('Midnight Snack', 4), ('Grizzly Bears', 8), ('Swamp', 16)], None, 8, s)
        got += 1 if r else 0
    return got
check('the games with the new end-step payoffs still run', snack_foods() == 30, snack_foods())
print('FAILURES:', fails or 'none')
