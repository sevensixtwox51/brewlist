import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Victimize', 1), ('Animate Dead', 1), ('Swamp', 5)], 'Tyrox, Saurid Tyrant')
vic, ani = (next(c for c in cards_ if c['name'] == n) for n in ('Victimize', 'Animate Dead'))
check('Victimize brings two back', vic['reanimate'] == 'two', vic['reanimate'])
check('Animate Dead brings one back, a point weaker', ani['reanimate'] == 'single' and ani['reanimate_weaker'], (ani['reanimate'], ani['reanimate_weaker']))
W = instrumented(', casts=cast_count, bodies=len(creatures)')
base = [('Swamp', 22), ("Stitcher's Supplier", 10), ('Walking Corpse', 10), ('Typhoid Rats', 10)]
def avg(extra, key, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 10, s, None, W)[key] for s in range(seeds)) / seeds
for name in ('Victimize', 'Animate Dead'):
    more = avg([(name, 6)], 'casts') - avg([('Swamp', 6)], 'casts')
    check(name + ' gets cast', more > 0.5, more)
more = avg([('Victimize', 6)], 'bodies') - avg([('Swamp', 6)], 'bodies')
check('Victimize leaves more bodies than it costs (two for one)', more > 0.1, more)
print('FAILURES:', fails or 'none')
