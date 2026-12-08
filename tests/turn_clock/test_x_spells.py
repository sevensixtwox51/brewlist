import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# a spell with {X} in its cost: what it does with X is read
for name, key in (('Ghitu Fire', 'damage'), ('Exsanguinate', 'drain'), ('Secure the Wastes', 'tokens'), ('Hangarback Walker', 'counters'), ('Morlun, Devourer of Spiders', 'damage')):
    use = profile_of(name)['x_use']
    check(f'{name}: X is read as {key}', bool(use) and key in use, use)
check('Hangarback Walker pays for X twice', profile_of('Hangarback Walker')['x_use']['per'] == 2, profile_of('Hangarback Walker')['x_use'])
check('a card with no X in its cost has no X use', profile_of('Lightning Bolt')['x_use'] is None, profile_of('Lightning Bolt')['x_use'])

# the spell takes the mana that is left
peeks = instrumented(', n_tokens=sum(1 for c in creatures if c["token"])')
def mean(cards, key, turns=8, seeds=40):
    return round(sum(peek(cards, None, turns, seed, n=peeks)[key] for seed in range(seeds)) / seeds, 1)
dmg = mean([('Ghitu Fire', 10), ('Mountain', 24)], 'damage')
check('Ghitu Fire with spare mana deals more than 2 a cast', dmg >= 8, dmg)
toks = mean([('Secure the Wastes', 10), ('Plains', 24)], 'n_tokens')
check('Secure the Wastes makes a handful of Warriors', toks >= 4, toks)
vanilla_x = mean([('Secure the Wastes', 10), ('Plains', 24)], 'n_tokens', turns=2)
check('and on turn 2 it waits: no X of 1 for a 2-mana token', vanilla_x == 0, vanilla_x)
print('FAILURES:', fails or 'none')
