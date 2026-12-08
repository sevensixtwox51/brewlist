import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms
rule = ms.tapped_rule(gp[c.normalize_name('Bleeding Woods')]['oracle_text'])
check('Bleeding Woods enters tapped unless a player has 13 or less life', rule == (False, {'kind': 'life_max', 'n': 13}), rule)
land = {'tapped': False, 'tapped_rule': rule[1]}
deck, *_ = prep([('Mountain', 10), ('Juggernaut', 10)])
table = ms.Table(deck, {'R'}, random.Random(1))
check('at full life it enters tapped', table.enters_tapped(land, 5) is True, '')
table.lowest_life = lambda: 12
check('with a player at 12 it enters untapped', table.enters_tapped(land, 5) is False, '')
table.lowest_life = lambda: 13
check('at exactly 13 too', table.enters_tapped(land, 5) is False, '')
rule = ms.tapped_rule(gp[c.normalize_name('Turbulent Crater')]['oracle_text'])
check('Turbulent Crater enters tapped unless your opponents control eight or more lands', rule == (False, {'kind': 'opp_lands_min', 'n': 8}), rule)
land = {'tapped': False, 'tapped_rule': rule[1]}
table.most_opponent_lands = lambda: 5
check('against five lands it enters tapped', table.enters_tapped(land, 5) is True, '')
table.most_opponent_lands = lambda: 8
check('against eight it enters untapped', table.enters_tapped(land, 9) is False, '')
print('FAILURES:', fails or 'none')
