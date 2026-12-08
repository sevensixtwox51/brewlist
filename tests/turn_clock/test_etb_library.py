import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
import brewlist.turn_clock as clock
e = clock._effects_in('when ~ enters, you gain 2 life. you may search your library for a basic land card, reveal it, then shuffle and put that card on top.')
check('Old Thrush puts a basic land on top of the library', e['land_top'] == 1, e['land_top'])
e = clock._effects_in('when ~ enters, you may search your library for a creature card, put that card into your graveyard, then shuffle.')
check('Corpse Connoisseur puts a creature in the graveyard', e['entomb_one'] == 1, e['entomb_one'])
e = clock._effects_in('when ~ enters, creatures you control gain trample and get +x/+0 until end of turn, where x is the number of artifacts you control.')
check('Craterclaw Colossus pumps the team by its artifacts', e['team_temp'] == 'artifacts', e['team_temp'])
# Adaptive Automaton: the deck's most common creature type gets +1/+1
cards_, *_ = prep([('Adaptive Automaton', 1), ('Swamp', 3)], 'Tyrox, Saurid Tyrant')
prof = next(c for c in cards_ if c['name'] == 'Adaptive Automaton')['profile']
check('Adaptive Automaton reads as a chosen-type lord that is also of the type', prof['chosen_anthem'] == 1 and prof['is_chosen_type'], (prof['chosen_anthem'], prof['is_chosen_type']))
W = instrumented(', big=sum(1 for c in creatures if "Zombie" in c["subtypes"] and power_of(c) > 2)')
deck_ = [('Swamp', 20), ('Walking Corpse', 24), ('Adaptive Automaton', 6)]
big = sum(peek(deck_, 'Tyrox, Saurid Tyrant', 9, s, None, W)['big'] for s in range(30)) / 30
check('and makes the deck\'s Zombies bigger', big > 1, big)
print('FAILURES:', fails or 'none')
