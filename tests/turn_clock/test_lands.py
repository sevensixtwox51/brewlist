import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as m

BOSS = 'Sheoldred, the Apocalypse'

# when a land enters tapped, judged by what is on the battlefield
names = ['Blackcleave Cliffs', 'Deserted Beach', 'Smoldering Marsh', 'Dragonskull Summit', 'Blood Crypt', 'Temple of Malice', 'Evolving Wilds',
         'Fabled Passage', 'Starting Town', 'Luxury Suite', 'Canyon Slough', 'Island', 'Swamp', 'Mountain']
deck, _, colors, _, _ = prep([(n, 1) for n in names], BOSS)
by = {c['name']: c for c in deck}
table = t.Table(deck, colors, random.Random(1))
def out(*lands):
    table.battlefield = [{'land': True, 'types': set(ty), 'basic': basic, 'makes': set(), 'amount': 1, 'ready_turn': 0} for ty, basic in lands]
def tapped(name, turn=5):
    return table.enters_tapped(by[name], turn)
two_basics, three_basics = [({'island'}, True)] * 2, [({'island'}, True)] * 3
out(*two_basics);   check('a fast land is untapped with two other lands', not tapped('Blackcleave Cliffs'))
out(*three_basics); check('and tapped with three', tapped('Blackcleave Cliffs'))
out(({'island'}, True)); check('a slow land is tapped with one other land', tapped('Deserted Beach'))
out(*two_basics);   check('and untapped with two', not tapped('Deserted Beach'))
out(({'island'}, True), ({'swamp', 'island'}, False)); check('a battle land needs two basics', tapped('Smoldering Marsh'))
out(*two_basics);   check('and has them', not tapped('Smoldering Marsh'))
out(*two_basics);   check('a check land is tapped without the type', tapped('Dragonskull Summit'))
out(({'island'}, True), ({'swamp'}, True)); check('and untapped with it', not tapped('Dragonskull Summit'))
out();  check('Starting Town: untapped on turn 3', not tapped('Starting Town', 3))
check('and tapped on turn 4', tapped('Starting Town', 4))
table.opponents = 3; check('a bond land is untapped against three opponents', not tapped('Luxury Suite'))
table.opponents = 1; check('and tapped against one', tapped('Luxury Suite'))
table.opponents = 3
check('a Temple and Evolving Wilds are tapped', tapped('Temple of Malice') and tapped('Evolving Wilds') and tapped('Canyon Slough'))
check('a shock land is untapped and costs 2 life', not tapped('Blood Crypt') and by['Blood Crypt']['lose_life'] == 2, by['Blood Crypt'].get('lose_life'))
out(*two_basics);  check('Fabled Passage is tapped with two lands', tapped('Fabled Passage'))
out(*three_basics); check('and untapped with three others', not tapped('Fabled Passage'))
check('a Temple scries', by['Temple of Malice']['scry'] == 1)

# the hand limit: seven, unless something says otherwise
uncastable = [('Island', 36), ('Counterspell', 63)]
r = peek(uncastable, BOSS, 14, 1)
check('the hand is thrown down to seven at the end of the turn', r['hand'] <= 7, r['hand'])
check('what went is in the graveyard', len(r['yard']) >= 5, len(r['yard']))
r = peek([('Island', 20), ('Reliquary Tower', 30), ('Counterspell', 49)], BOSS, 14, 1)
check('Reliquary Tower: no maximum hand size', r['hand'] > 7, r['hand'])
r = peek([('Island', 15), ('Thought Vessel', 20), ('Counterspell', 64)], BOSS, 14, 1)
check('Thought Vessel: no maximum hand size', r['hand'] > 7, r['hand'])
check('Doctor Octopus reads as eight', t._hand_rule('Your maximum hand size is eight.') == {'is': 8})
check('and "increased by one"', t._hand_rule('Your maximum hand size is increased by one.') == {'plus': 1})

# extra land drops
def lands_on(cards, turns=7, games=150):
    return average(cards, 'Ghalta, Primal Hunger', turns, lambda r: len(r['lands']), games)
base = lands_on([('Forest', 60), ('Hill Giant', 39)])
ex = lands_on([('Forest', 60), ('Exploration', 20), ('Hill Giant', 19)])
check('Exploration puts more lands out', ex > base + 0.3, (ex, base))
ice = lands_on([('Forest', 60), ('Icetill Explorer', 20), ('Hill Giant', 19)])
check('Icetill Explorer puts more lands out', ice > base + 0.3, (ice, base))
check('"play an additional land this turn" is a one-shot', t._extra_drops_of('You may play an additional land this turn.\nDraw a card.') == (0, 1))
check('Azusa: two a turn', t._extra_drops_of('You may play two additional lands on each of your turns.') == (2, 0))

# a land's own abilities begin when it is played
r = peek([('Mountain', 30), ('Eye of Ugin', 40), ('Hill Giant', 29)], 'Ghalta, Primal Hunger', 6, 1)
check('Eye of Ugin is on the battlefield as a permanent', any(n == 'Eye of Ugin' for n, *_ in r['perms']), r['perms'])

# cycling
check('cycling is read', t._cycling_of('Cycling {2}') == {'cost': 2, 'land': None, 'x': False, 'pips': {}} and t._cycling_of('Basic landcycling {1}')['land'] == 'basic')
r = peek([('Mountain', 30), ('Airship Crash', 30), ('Counterspell', 39)], 'Krenko, Mob Boss', 10, 4)
check('a card with cycling is cycled for the mana left over', 'Airship Crash' in r['yard'], r['yard'])
print('FAILURES:', fails or 'none')
