import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms

# a creature land: "{1}: This land becomes a 2/2 ... creature until end of turn" is read off the card
def land_of(name):
    return ms.manland_of(gp[c.normalize_name(name)]['oracle_text'], name)
fac = land_of("Mishra's Factory")
check("Mishra's Factory: {1} for a 2/2", fac and fac['mana'] == 1 and fac['power'] == 2 and fac['tough'] == 2, fac)
spires = land_of('Needle Spires')
check('Needle Spires: {2}{R}{W} for a 2/1 with double strike', spires and spires['mana'] == 4 and spires['pips'] == {'W': 1, 'R': 1} and 'double strike' in spires['kw'], spires)
anchor = land_of('Restless Anchorage')
check('Restless Anchorage: a 2/3 flyer', anchor and anchor['power'] == 2 and 'flying' in anchor['kw'], anchor)
check('a plain land has none', land_of('Mountain') is None, '')

# it attacks with mana the spells leave over, and never the turn it came in
def damage(land, turns=8, games=30):
    deck, cmd, colors, combos, _ = prep([(land, 24), ('Juggernaut', 4)])
    t.TRACE, t.MAX_TURN = True, turns
    try:
        return sum(t._play(deck, cmd, colors, combos, random.Random(s), None)['board']['history'][-1][0] for s in range(games)) / games
    finally:
        t.TRACE, t.MAX_TURN = False, 12
with_factory, with_wastes = damage("Mishra's Factory"), damage('Wastes')
check('a deck of Mishra\'s Factories deals damage with no spells', with_factory > with_wastes + 2, (with_factory, with_wastes))
prairie = land_of('Restless Prairie')
check('Restless Prairie: a 3/3 that gives the others +1/+1 when it attacks', prairie and prairie['power'] == 3 and prairie['team'] == 1, prairie)
print('FAILURES:', fails or 'none')
