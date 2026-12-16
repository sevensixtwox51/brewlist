"""Removal and wipes against the solo game's blockers: what is destroyed stays gone, and the cards are cast when there is something to hit."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def blocked():
    ns['BLOCKS'] = True
    return ns


def getc(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


def summed(cards, commander, turns, key, games=40):
    return sum(key(peek(cards, commander, turns, seed, None, n=blocked())) for seed in range(games))


# -- reading
check('Murder is one removal', getc('Murder')['solo_answer']['single']['mode'] == 'destroy', getc('Murder').get('solo_answer'))
check('Wrath of God is a wipe of both sides', getc('Wrath of God')['solo_answer']['wipe']['one_sided'] is False, getc('Wrath of God').get('solo_answer'))
check("a creature's own enters trigger is not doubled", 'solo_answer' not in getc('Ravenous Chupacabra'), getc('Ravenous Chupacabra').get('solo_answer'))

# -- removal gets attackers through
base = [('Plains', 20), ('Swamp', 20)]
hit = summed(base + [('Murder', 20)], 'Isamaru, Hound of Konda', 10, lambda r: r['damage'])
bare = summed(base + [('Plains', 20)], 'Isamaru, Hound of Konda', 10, lambda r: r['damage'])
check('Murder clears a blocker out of the way', hit > bare, (hit, bare))
chup = summed(base + [('Ravenous Chupacabra', 20)], 'Isamaru, Hound of Konda', 10, lambda r: r['damage'])
bear = summed(base + [('Hill Giant', 20)], 'Isamaru, Hound of Konda', 10, lambda r: r['damage'])
check("Ravenous Chupacabra's arrival does too", chup > bear, (chup, bear))
early = summed([('Mountain', 20), ('Plains', 20), ('Flame Slash', 20)], 'Isamaru, Hound of Konda', 8, lambda r: r['yard'].count('Flame Slash'), games=20)
ns['_blockers_at'] = lambda turn: (2, 0, 5)  # creatures too big for it
large = summed([('Mountain', 20), ('Plains', 20), ('Flame Slash', 20)], 'Isamaru, Hound of Konda', 8, lambda r: r['yard'].count('Flame Slash'), games=20)
ns['_blockers_at'] = t._blockers_at
check('a burn spell is cast while it kills their creatures, and kept when it cannot', early > 40 and large < early / 10, (early, large))  # (the few left are hand-size discards)

# -- with no blockers there is nothing to remove
ns['BLOCKS'] = 0
r = peek(base + [('Murder', 20)], 'Isamaru, Hound of Konda', 10, 3)
check('no blockers, no removal cast', 'Murder' not in r['yard'], r['yard'])

print('FAILURES:', fails if fails else 'none')
