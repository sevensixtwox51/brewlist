import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def rule(name):
    return profile_of(name)['team_hit_draw']
check('Bident of Thassa draws for each creature that connects', rule('Bident of Thassa') == {'each': True, 'counters': False, 'tokens': False}, rule('Bident of Thassa'))
check('Phlox needs a counter on the creature', rule('Phlox, Unorthodox Doctor') == {'each': True, 'counters': True, 'tokens': False}, rule('Phlox, Unorthodox Doctor'))
check('Haliya draws once however many connect', rule('Haliya, Ascendant Cadet') == {'each': False, 'counters': True, 'tokens': False}, rule('Haliya, Ascendant Cadet'))
off = instrumented(swap=('table.draw(len(hitters) if rule["each"] else min(1, len(hitters)))', 'pass'))
deck = [('Bident of Thassa', 1), ('Grizzly Bears', 14), ('Island', 8), ('Forest', 8)]
def drawn(n_, seeds=100):
    return sum(peek(deck, None, 7, s, None, n_)['hand'] for s in range(seeds)) / seeds
check('the draws from connecting creatures add cards to the hand', drawn(ns) > drawn(off), (drawn(ns), drawn(off)))
print('FAILURES:', fails or 'none')
