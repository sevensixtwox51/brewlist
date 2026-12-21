import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
two = {"uses": ["Raging Goblin", "Goblin Piker"], "produces": ["Win the game"]}
three = {"uses": ["Raging Goblin", "Goblin Piker", "Gray Ogre"], "produces": ["Win the game"]}
held = t.hold_early_combos([two, three], '3')
check('bracket 3: the two-card combo waits for turn 6, a three-card one does not',
      held[0].get('not_before') == 6 and 'not_before' not in held[1], held)
check('bracket 4 and up: nothing waits', t.hold_early_combos([two], '4+') == [two] and t.hold_early_combos([two], None) == [two])
check('no combos stays no combos', t.hold_early_combos(None, '3') is None and t.hold_early_combos([], '3') == [])

entries_deck = [('Mountain', 40), ('Raging Goblin', 30), ('Goblin Piker', 30)]
deck, cmd, colors, _, _ = prep(entries_deck, 'Krenko, Mob Boss')
def won_on(combos):
    rng = random.Random(5)
    games = [t._play(deck, cmd, colors, t._combos_for(combos), rng) for _ in range(300)]
    return [g['table_turn'] for g in games if g['how'] == 'combo']
free, slow = won_on([two]), won_on(t.hold_early_combos([two], '3'))
check('without the rule the combo goes off early', free and min(free) < 6, sorted(set(free)))
check('with it, never before turn 6, and it still wins', slow and min(slow) >= 6, sorted(set(slow)))
from brewlist import fastest as f
f._STATE.update(game_changers=set())
f.estimate_deck_bracket = lambda entries: {"cards": {}}
pair = [{"uses": ["Vito", "Exquisite Blood"], "produces": ["Infinite lifegain", "Each opponent loses the game"]}]
small_pair = [{"uses": ["Vito", "Exquisite Blood"], "produces": ["Create a Treasure"]}]
cmd_card = {"name": "Vito"}
check('bracket 3 leaves out a piece of a two-card combo that loops, locks or wins, whatever the switch says',
      all(f._bracket_problems(cmd_card, [], pair, '3')[1] == {'exquisite blood'} for f.PAIRS in (True, False)),
      f._bracket_problems(cmd_card, [], pair, '3'))
f.PAIRS = True
check('a pair that only does something small is not a problem at bracket 3', f._bracket_problems(cmd_card, [], small_pair, '3')[1] == set())
check('with two-card combos allowed, the search with no limits keeps the pair', f._bracket_problems(cmd_card, [], pair, '4+')[1] == set())
f.PAIRS = False
check('switched off, a piece is left out of the search with no limits', f._bracket_problems(cmd_card, [], pair, '4+')[1] == {'exquisite blood'})
check('and those results are filed apart', f.results_path('d', '4+', True, False) != f.results_path('d', '4+', True, True)
      and f.results_path('d', '1-2', True, False) == f.results_path('d', '1-2')
      and f.results_path('d', '3', True, False) == f.results_path('d', '3', True, True))
print('FAILURES:', fails or 'none')
