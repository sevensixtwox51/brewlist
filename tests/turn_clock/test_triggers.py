import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# a creature that draws when it deals combat damage to a player
p = profile_of('Illvoi Infiltrator')
check('Illvoi Infiltrator draws a card when it connects', p['hit_draw'] == (1, 0), p['hit_draw'])
nlib = instrumented(', lib=len(table.library)')
ISLANDS = [('Island', 22)]
def library_after(creature, seeds=40, turns=6):
    return sum(peek([(creature, 8)] + ISLANDS, None, turns, seed, n=nlib)['lib'] for seed in range(seeds)) / seeds
check('a deck of them draws deeper by turn 6 than the same size of vanilla fliers', library_after('Illvoi Infiltrator') < library_after('Wind Drake') - 0.5,
      (library_after('Illvoi Infiltrator'), library_after('Wind Drake')))
print('FAILURES:', fails or 'none')
