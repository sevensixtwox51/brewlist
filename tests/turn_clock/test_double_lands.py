import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def entry(name):
    deck, *_ = prep([(name, 1), ('Island', 1)], None)
    return next(c for c in deck if c.get('name') == name) if 'name' in deck[0] else deck[0]
deck, *_ = prep([('Ancient Tomb', 1), ('Island', 1)], None)
tomb = [c for c in deck if c.get('kind') == 'land' and c.get('amount', 1) == 2]
check('Ancient Tomb taps for two', len(tomb) == 1, [c.get('amount') for c in deck if c.get('kind') == 'land'])
def mana_on_four(cards, seeds=60):
    return sum(peek(cards, None, 3, s)['lands'] and sum(p['amount'] for p in peek(cards, None, 3, s)['lands']) for s in range(seeds)) / seeds
rich = mana_on_four([('Ancient Tomb', 10), ('Swamp', 10)])
plain = mana_on_four([('Wastes', 10), ('Swamp', 10)])
check('a deck of Tombs has more mana on the table', rich > plain + 0.1, (rich, plain))
print('FAILURES:', fails or 'none')
