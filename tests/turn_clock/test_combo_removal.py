import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# two cheap creatures that win the game together: a removal spell on either while they wait to act breaks the combo up
cards = [('Mountain', 20), ('Raging Goblin', 1), ('Goblin Piker', 1), ('Shock', 18)]
deck, cmd, colors, _, _ = prep(cards)
combo = t._combos_for([{"uses": ["Raging Goblin", "Goblin Piker"], "produces": ["Win the game"]}])
def kills(scenario, games=300):
    rng = random.Random(5)
    return sum(1 for _ in range(games) if t._play(deck, cmd, colors, combo, rng, scenario)['table_turn']) / games
free, hunted, some = kills(None), kills({'spot': 1.0}), kills({'spot': 0.4})
check('the combo wins when nobody has removal', free > 0.2, free)
check('removal on a waiting piece stops it', hunted < free / 2, (free, hunted))
check('some removal costs some wins', hunted <= some <= free, (hunted, some, free))
print('FAILURES:', fails or 'none')
