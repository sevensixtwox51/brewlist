import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def mana_row(name):
    deck, cmd, *_ = prep([(name, 1)], None)
    return deck[0]
row = mana_row('Abstract Paintmage')
check('Abstract Paintmage is a restricted mana source that pays from next turn', row['kind'] == 'rock' and row['amount'] == 2 and row['tapped'] and row.get('only') == frozenset({'instant', 'sorcery'}), {k: row.get(k) for k in ('kind', 'amount', 'tapped', 'only')})
print('FAILURES:', fails or 'none')
