import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, _cmd, *_rest = prep([('Diabolic Intent', 1), ('Swamp', 5)], 'Tyrox, Saurid Tyrant')
intent = next(c for c in cards_ if c['name'] == 'Diabolic Intent')
check('Diabolic Intent is a tutor that costs a creature', bool(intent['tutor']) and intent['tutor']['sacrifice'], intent['tutor'])
W = instrumented(', casts=cast_count, bodies=len(creatures)')
def avg(cards, key, seeds=60):
    return sum(key(peek(cards, 'Tyrox, Saurid Tyrant', 9, s, None, W)) for s in range(seeds)) / seeds
base = [('Swamp', 20), ('Typhoid Rats', 14), ('Walking Corpse', 6)]
with_it = avg([*base, ('Diabolic Intent', 6)], lambda r: r['casts']) - avg([*base, ('Swamp', 6)], lambda r: r['casts'])
check('it gets cast, and gives up a creature to do it', with_it > 1.5, with_it)
print('FAILURES:', fails or 'none')
