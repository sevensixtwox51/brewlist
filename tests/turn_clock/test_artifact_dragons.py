import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Draconic Visitor', 1), ('Mountain', 1)])
visitor = next(x for x in deck if x['name'] == 'Draconic Visitor')
check('Draconic Visitor reads its replacement', visitor['profile']['artifact_dragons'], None)
W = instrumented()
base = [('Mountain', 14), ('Plains', 8), ('Prosperous Innkeeper', 10), ('Sol Ring', 1)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 10, s, None, W)['damage'] for s in range(seeds)) / seeds
more, less = dmg([('Draconic Visitor', 4)]), dmg([('Mountain', 4)])
check('and Treasures from a deck of Innkeepers become Dragons that hit', more > less + 2, (more, less))
print('FAILURES:', fails or 'none')
