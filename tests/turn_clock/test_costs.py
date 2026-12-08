import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# the readings
R = t._cost_rules_of
check('a flat condition', R("~ costs {3} less to cast if you control a Giant.", 'Squash') == [{'less': 3, 'cond': 'type', 'word': 'giant'}], R("~ costs {3} less to cast if you control a Giant.", 'Squash'))
check('where X is the greatest power', R('~ costs {X} less to cast, where X is the greatest power among creatures you control.', 'Ghalta') == [{'less': None, 'count': 'top_power'}])
check('for each card type in your graveyard', R('Emrakul costs {1} less to cast for each card type among cards in your graveyard.', 'Emrakul') == [{'less': 1, 'count': 'yard_types'}])
check('a condition on the opponents never holds', R('~ costs {2} less to cast if it targets an attacking creature.', 'Depower')[0]['cond'] == 'never')
check('affinity, delve, convoke', R('Affinity for Gates', 'x') == [{'affinity': 'gates'}] and R('Delve', 'x') == [{'delve': True}] and R('Convoke', 'x') == [{'convoke': True}])
check('the first creature spell each turn', t._global_cuts_of(['the first creature spell you cast each turn costs {2} less to cast.']) == [{'less': 2, 'first': 'creature'}])
check('a chosen type', t._global_cuts_of(['spells you cast of the chosen type cost {1} less to cast.']) == [{'less': 1, 'chosen': 'type'}])
deck_, *_ = prep([('Cloud Key', 1)], 'Sheoldred, the Apocalypse')
check('Cloud Key is a permanent the clock casts, with its discount', deck_[0]['profile'] and deck_[0]['profile']['discounts'] == [{'less': 1, 'chosen': 'type'}], deck_[0]['profile'] and deck_[0]['profile']['discounts'])

# a deck full of them plays without trouble, and the cards do their part
cards = [('Island', 28), ('Forest', 10), ('Cloud Key', 4), ("Urza's Incubator", 4), ('Treasure Cruise', 4), ('Dig Through Time', 4), ('Gate Colossus', 4),
         ('Salt Road Packbeast', 4), ('Ghalta the Unstoppable', 4), ('Gigastorm Titan', 4), ('Emrakul, the Promised End', 4), ('Phyrexian Metamorph', 2),
         ('Dismember', 3), ('Gitaxian Probe', 3), ('Hill Giant', 19)]
seen = set()
for seed in range(40):
    r = peek(cards, 'Ghalta, Primal Hunger', 9, seed)
    seen |= {n for n, *_ in r['perms']} | set(r['yard'])
check('the deck plays through nine turns, forty games', True)
check('Cloud Key and Treasure Cruise get cast', {'Cloud Key', 'Treasure Cruise'} <= seen, sorted(seen))

# delve: cards in the graveyard pay for a delve spell, and are exiled
r = peek([('Island', 30), ('Treasure Cruise', 30), ('Counterspell', 39)], 'Ghalta, Primal Hunger', 10, 3)
check('Treasure Cruise is cast once the graveyard is full', 'Treasure Cruise' in r['yard'], r['yard'])
print('FAILURES:', fails or 'none')
