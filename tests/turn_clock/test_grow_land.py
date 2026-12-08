import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Crawling Barrens', 1), ('Mountain', 3)], 'Tyrox, Saurid Tyrant')
barrens = next(x for x in cards_ if x['name'] == 'Crawling Barrens')
check('Crawling Barrens reads its counters for {4}', barrens.get('grow_land') == {'mana': 4, 'counters': 2}, barrens.get('grow_land'))
def damage(land, turns=10, games=30):
    deck, cmd, colors, combos, _ = prep([(land, 24), ('Sol Ring', 1), ('Goblin Piker', 4)])
    t.TRACE, t.MAX_TURN = True, turns
    try:
        return sum(t._play(deck, cmd, colors, combos, random.Random(s), None)['board']['history'][-1][0] for s in range(games)) / games
    finally:
        t.TRACE, t.MAX_TURN = False, 12
with_barrens, with_wastes = damage('Crawling Barrens'), damage('Wastes')
check('a deck of Crawling Barrens deals damage with no spells', with_barrens > with_wastes + 2, (with_barrens, with_wastes))
print('FAILURES:', fails or 'none')
