import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())

# 1. what each card is read as
def prof(name):
    deck, cmd, *_ = prep([(name, 1)])
    return deck[0]['profile'] or {}
p = prof('Guttersnipe'); check('Guttersnipe cast trigger', [(x['spell'], x['each'], x['each_red']) for x in p['on_cast']] == [('an instant or sorcery spell', 2, True)])
p = prof('Firebrand Archer'); check('Firebrand Archer noncreature', [(x['spell'], x['each']) for x in p['on_cast']] == [('a noncreature spell', 1)])
p = prof('Spitfire Lagac'); check('Spitfire Lagac landfall', [x['each'] for x in p['landfall']] == [1])
check('Shock burn 2', prof('Shock').get('burn') == 2)
check('Burst Lightning unkicked 2', prof('Burst Lightning').get('burn') == 2)
check('Lightning Strike 3', prof('Lightning Strike').get('burn') == 3)
check('creature-only burn is not face burn', not prof('Thunder Magic').get('burn'))
_, ojer, *_ = prep([('Mountain', 1)], 'Ojer Axonil, Deepest Might // Temple of Power')
check('Ojer floor', ojer['profile']['floor'] is True)

# 2. exact damage in one game: a deck of only these cards, so what happens is known
def game(cards, commander=None, seed=1, turns=None):
    deck, cmd, colors, combos, _ = prep(cards, commander)
    old = t.MAX_TURN
    if turns: t.MAX_TURN = turns
    try:
        return t._play(deck, cmd, colors, combos, random.Random(seed))
    finally:
        t.MAX_TURN = old
# Shocks and Mountains: one land a turn, 2 mana buys 2 Shocks. Turn 1: 1 Shock, turn 2: 2, turn 3: 3 -> 6 Shocks
half = [('Mountain', 50), ('Shock', 49)]
d = [game(half, seed=s, turns=3)['damage'] for s in range(30)]
check('Shock goes face for 2 each (max 12 by turn 3)', max(d) == 12 and all(x % 2 == 0 for x in d), (min(d), max(d)))
# with Ojer out (3 mana, turn 3 at the earliest) every Shock afterwards is 4
base = [game(half, seed=s, turns=6)['damage'] for s in range(40)]
withc = [game(half, 'Ojer Axonil, Deepest Might // Temple of Power', seed=s, turns=6) for s in range(40)]
check('Ojer raises the total', sum(x['damage'] for x in withc) > sum(base), (round(sum(base)/40, 1), round(sum(x['damage'] for x in withc)/40, 1)))

# 3. each rule moves the clock compared with the same deck holding blanks
def median(cards, commander=None):
    brew = {"format": "commander", "commander": card(commander) if commander else None, "cards": [card(n, q) for n, q in cards]}
    r = t.simulate_turn_clock(brew_to_card_entries(brew), games=600)
    return r['by_turn'][8], r['by_turn'][12], r['by_turn'][10]
base = [('Mountain', 40), ('Grizzly Bears', 20), ('Gray Ogre', 15), ('Cancel', 24)]
swap = lambda name, n=6: base[:1] + [('Grizzly Bears', 20), ('Gray Ogre', 15), ('Cancel', 24 - n), (name, n)]
b = median(base)
for name, n in [('Shock', 12), ('Lightning Strike', 12), ('Spitfire Lagac', 8)]:
    m = median(swap(name, n)); check(f'{name} x{n} speeds up the clock', m[1] > b[1], f'by turn 10: {b[2]} -> {m[2]}, by turn 12: {b[1]} -> {m[1]}')
burn = swap('Shock', 12)
a = median(burn); g = median([burn[0], burn[1], burn[2], ('Cancel', 4), ('Shock', 12), ('Guttersnipe', 8)])
check('Guttersnipe adds to the Shock deck', g[0] > a[0], f'{a[0]} -> {g[0]}')
o = median(burn, 'Ojer Axonil, Deepest Might // Temple of Power')
check('Ojer adds to the Shock deck', o[0] > a[0], f'{a[0]} -> {o[0]}')

# 4. the floor raises damage only from red sources, and not life loss
red = {'each': 1, 'one': 0, 'each_damage': True, 'one_damage': False}
check('red damage is boosted', t._boosted(red, True)['each_red'] is True)
check('non-red damage is not', t._boosted(red, False)['each_red'] is False)
check('life loss is not damage', t._effects_in('each opponent loses 2 life')['each_damage'] is False)
print('FAILURES:', fails or 'none')
