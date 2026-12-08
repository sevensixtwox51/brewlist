import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Gemstone Caverns', 1), ('Swamp', 5)], 'Tyrox, Saurid Tyrant')
gem = next(c for c in cards_ if c['name'] == 'Gemstone Caverns')
check('Gemstone Caverns starts the game for a player going second', gem['opening_start'], gem['opening_start'])
W = instrumented(', onfield=len(table.battlefield)')
def avg(cards, seeds=80):
    return sum(peek(cards, 'Tyrox, Saurid Tyrant', 1, s, None, W)['onfield'] for s in range(seeds)) / seeds
with_it, without = avg([('Gemstone Caverns', 40), ('Swamp', 59)]), avg([('Swamp', 99)])
check('and is on the battlefield before the first land drop most games', with_it - without > 0.4, (with_it, without))
print('FAILURES:', fails or 'none')
