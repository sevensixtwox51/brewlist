import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def clock(cards, boss, games=200):
    brew = {"format": "commander", "commander": card(boss), "cards": [card(n, q) for n, q in cards]}
    return t.simulate_turn_clock(brew_to_card_entries(brew), games=games)

# every finished table is put down to one cause
plain = clock([('Plains', 19), ('Swamp', 19), ('Bronze Sable', 30), ('Vampire Interloper', 11)], 'Teysa Karlov')
how = plain['how_won']
check('how_won names every way a table can end', set(how) == {'combo', 'combo_one', 'combat', 'drain', 'commander', 'poison'}, how)
check('the causes add up to the games where the table died', abs(sum(how.values()) - plain['table_kill_rate']) <= 0.6, (how, plain['table_kill_rate']))
check('a deck of plain creatures wins by attacking', how['combat'] >= 0.8 * max(plain['table_kill_rate'], 0.1) or plain['table_kill_rate'] == 0, how)
check('and by no combo', how['combo'] == 0, how)
check('no combos named when none wins', plain['combo_wins'] == [], plain['combo_wins'])
print('FAILURES:', fails or 'none')
