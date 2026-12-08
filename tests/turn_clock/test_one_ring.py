import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
W = instrumented(', library=len(table.library), lost=lost')
def avg(cards, turns, key, seeds=40):
    return sum(key(peek(cards, 'Tyrox, Saurid Tyrant', turns, s, None, W)) for s in range(seeds)) / seeds
deck = [('The One Ring', 1), ('Mountain', 40), ('Grizzly Bears', 10)]
p = profile_of('The One Ring')
check('The One Ring is read: a burden draw and an upkeep life loss', [a.get('burden') for a in p['activated']] == [True] and p['burden_lose'], (p['activated'][:1] and p['activated'][0].get('burden'), p['burden_lose']))
no_ring = [('Mountain', 41), ('Grizzly Bears', 10)]
# the Ring pulls one card the first turn it taps, two the next, then three: well over one a turn
more = avg(no_ring, 9, lambda r: r['library']) - avg(deck, 9, lambda r: r['library'])
check('the Ring draws more each turn it is tapped', more > 4, more)
lost = avg([('The One Ring', 12), ('Mountain', 39)], 9, lambda r: r['lost'])
check('and it costs a life for every counter at each upkeep', lost > 5, lost)
print('FAILURES:', fails or 'none')
