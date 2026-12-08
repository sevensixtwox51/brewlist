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
mono, *_ = prep([('Basalt Monolith', 1), ('Swamp', 1)], None)
rock = next(c for c in mono[0:2] if c.get('kind') == 'rock')
check('Basalt Monolith is {C}{C}{C} once (the {3} untap nets nothing)', rock['amount'] == 3 and rock['once'], rock)
def big_turn(cards, seeds=60):
    return sum(max(len(peek(cards, None, 5, s)['creatures']), 0) for s in range(seeds)) / seeds
coffers = [('Cabal Coffers', 6)] + [('Swamp', 16)]
def coffers_mana(seeds=60):
    out = 0
    for sd in range(seeds):
        lands = peek(coffers, None, 8, sd)['lands']
        out += sum(p['amount'] for p in lands if p.get('name') == 'Cabal Coffers')
    return out / seeds
check('Cabal Coffers makes a Swamp for each Swamp, less the {2}', coffers_mana() > 3, coffers_mana())
print('FAILURES:', fails or 'none')
