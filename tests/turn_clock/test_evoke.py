import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def variants_of(name):
    deck, cmd, *_ = prep([(name, 1), ('Island', 1)])
    return [v['variant'] for v in next(x for x in deck if x['name'] == name).get('variants') or ()]
check('Mulldrifter has an evoke version', 'evoke' in variants_of('Mulldrifter'), variants_of('Mulldrifter'))
check('a card with no evoke has none', 'evoke' not in variants_of('Juggernaut'), '')

# before it can be cast in full (5 mana) a Mulldrifter is evoked for 3: it draws two and goes to the graveyard
def in_yard(name, turn, cards, games=60):
    deck, cmd, colors, combos, _ = prep(cards)
    t.TRACE, t.MAX_TURN = True, turn
    try:
        return sum(t._play(deck, cmd, colors, combos, random.Random(s), None)['board']['yard'].count(name) for s in range(games)) / games
    finally:
        t.TRACE, t.MAX_TURN = False, 12
early = in_yard('Mulldrifter', 4, [('Mulldrifter', 10), ('Island', 17), ('Juggernaut', 13)])
check('an early Mulldrifter is evoked', early > 0.4, early)
plain = in_yard('Hill Giant', 4, [('Hill Giant', 10), ('Island', 17), ('Juggernaut', 13)])
check('a card with no evoke is not sent to the graveyard', plain < early / 4, (plain, early))
print('FAILURES:', fails or 'none')
