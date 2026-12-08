import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def mana_row(name):
    deck, cmd, *_ = prep([(name, 1)], None)
    return deck[0]
row = mana_row('Abstract Paintmage')
check('Abstract Paintmage is a restricted mana source that pays from next turn', row['kind'] == 'rock' and row['amount'] == 2 and row['tapped'] and row.get('only') == frozenset({'instant', 'sorcery'}), {k: row.get(k) for k in ('kind', 'amount', 'tapped', 'only')})
lantern = mana_row('Chromatic Lantern')
check('Chromatic Lantern makes every land fix', lantern.get('lands_any') and lantern['kind'] == 'rock', {k: lantern.get(k) for k in ('kind', 'lands_any')})
check('a plain rock does not', not mana_row('Sol Ring').get('lands_any'), '')
import random
from brewlist.mana_sim import Table
deck, cmd, *_ = prep([('Forest', 30), ('Grizzly Bears', 30)], None)
table = Table(deck, {'G', 'R'}, random.Random(1))
table.battlefield = [{'makes': {'G'}, 'amount': 1, 'ready_turn': 0, 'land': True} for _ in range(3)]
table.produced = table.pool = 3
before = table.mana_sources(1)
table.lands_any = True
after = table.mana_sources(1)
check('Forests make only green before the Lantern', all(x == {'G'} for x in before), before)
check('and every color after it', all(x == set('WUBRG') for x in after), after)
village = mana_row('Crossroads Village')
check('Crossroads Village makes the color the deck needs', village['makes'] == set('WUBRG'), village['makes'])
pool = mana_row('Reflecting Pool')
check('Reflecting Pool is a land that reflects', pool['reflect'], pool.get('reflect'))
table2 = Table(deck, {'G', 'R'}, random.Random(1))
table2.battlefield = [{'makes': {'G'}, 'amount': 1, 'ready_turn': 0, 'land': True}, {'makes': {'R'}, 'amount': 1, 'ready_turn': 0, 'land': True},
                      {'makes': set(), 'amount': 1, 'ready_turn': 0, 'land': True, 'reflect': True}]
table2.produced = table2.pool = 3
got = sorted(sorted(x) for x in table2.mana_sources(1))
check('Reflecting Pool makes what the other lands make', got == [['G'], ['G', 'R'], ['R']], got)
print('FAILURES:', fails or 'none')
