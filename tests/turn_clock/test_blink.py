import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
W = instrumented()
base = [('Swamp', 11), ('Plains', 11), ('Skinrender', 6), ('Gray Merchant of Asphodel', 3), ('Sol Ring', 1)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 10, s, None, W)['damage'] for s in range(seeds)) / seeds
for name in ("Conjurer's Closet", 'Restoration Angel'):
    more, less = dmg([(name, 2)]), dmg([('Swamp', 2)])
    check(name + ' repeats an enters trigger', more > less + 0.5, (more, less))
print('FAILURES:', fails or 'none')
