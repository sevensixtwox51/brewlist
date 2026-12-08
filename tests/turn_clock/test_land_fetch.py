import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def lands(deck, turns=6, seeds=60):
    return sum(sum(1 for p in peek(deck, None, turns, s)['lands'] if p['land']) for s in range(seeds)) / seeds
big = lands([('Spider-Man, Brooklyn Visionary', 6), ('Forest', 20)])
plain = lands([('Grizzly Bears', 6), ('Forest', 20)])
check('a creature that fetches a land onto the battlefield puts more lands in play', big > plain + 1, (big, plain))
ramp = lands([("Kodama's Reach", 8), ('Wood Elves', 4), ('Forest', 20)])
check('the ramp spells the mana table casts are not counted twice', 10.5 <= ramp <= 11.5, ramp)
print('FAILURES:', fails or 'none')
