import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Psychosis Crawler', 1), ('Island', 3)], 'Tyrox, Saurid Tyrant')
crawler = next(x for x in cards_ if x['name'] == 'Psychosis Crawler')
check('Psychosis Crawler is sized by the cards in hand', crawler['profile']['cda'] == 'hand', crawler['profile']['cda'])
def attack(card, turns=9, games=40):
    deck, cmd, colors, combos, _ = prep([('Island', 26), (card, 8)])
    t.TRACE, t.MAX_TURN = True, turns
    try:
        return sum(t._play(deck, cmd, colors, combos, random.Random(s), None)['board']['history'][-1][0] for s in range(games)) / games
    finally:
        t.TRACE, t.MAX_TURN = False, 12
with_crawler, with_nothing = attack('Psychosis Crawler'), attack('Island')
check('and a deck of them deals damage (the drawn-card drain alone is smaller)', with_crawler > with_nothing + 3, (with_crawler, with_nothing))
print('FAILURES:', fails or 'none')
