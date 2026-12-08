import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms

def card_of(name):
    deck, cmd, *_ = prep([(name, 1), ('Island', 1)])
    return next(x for x in deck if x['name'] == name)
halfling = card_of('Delighted Halfling')
check('Delighted Halfling: {C} for anything, any color for a legendary spell', halfling['kind'] == 'dork' and halfling.get('upgrade') and halfling['upgrade']['only'] == frozenset({'legendary'}) and 'W' in halfling['upgrade']['makes'], (halfling['kind'], halfling.get('upgrade')))
check('Hydro-Channeler: instants and sorceries', card_of('Hydro-Channeler').get('only') == frozenset({'instant', 'sorcery'}), card_of('Hydro-Channeler').get('only'))
check('Automated Artificer: artifacts and abilities', card_of('Automated Artificer').get('only') == frozenset({'artifact', 'ability'}), card_of('Automated Artificer').get('only'))
check('a Sol Ring has no restriction', not card_of('Sol Ring').get('only'), '')

# restricted mana pays only for what it allows
src = ms.RestrictedMana({'G'}); src.only = frozenset({'legendary'})
plain = {'G'}
legend = {'type_line': 'Legendary Creature — Elf'}
other = {'type_line': 'Creature — Bear'}
check('a legendary spell can be paid with it', t._pay([src], {'G': 1}, 1, types=t._types_of(legend)) == [], '')
check('another spell cannot', t._pay([src], {'G': 1}, 1, types=t._types_of(other)) is None, '')
check('and an ability cannot', t._pay([src], {}, 1) is None, '')
check('the free mana is kept when the restricted mana is used first', t._pay([plain, src], {}, 1, types=t._types_of(legend)) == [plain], '')
from brewlist.mana_sim import source_of
bird = card_of('Delighted Halfling')
entry = {'makes': bird['makes'], 'amount': 1, 'upgrade': bird['upgrade']}
mana = source_of(entry)
check('a legendary spell can use it for a color it does not otherwise make', t._pay([mana], {'U': 1}, 1, types=t._types_of(legend)) == [], '')
check('another spell can not', t._pay([mana], {'U': 1}, 1, types=t._types_of(other)) is None, '')
check('but it still pays generic costs for any spell', t._pay([mana], {}, 1, types=t._types_of(other)) == [], '')

# in a game, a deck of Pelargir Survivors and spells: the mana only pays for instants and sorceries
def casts(cards, turns=6, games=40):
    deck, cmd, colors, combos, _ = prep(cards)
    t.TRACE, t.MAX_TURN = True, turns
    try:
        return sum(t._play(deck, cmd, colors, combos, random.Random(s), None)['board']['history'][-1][1] for s in range(games)) / games
    finally:
        t.TRACE, t.MAX_TURN = False, 12
creatures = casts([('Hydro-Channeler', 4), ('Island', 16), ('Juggernaut', 20)])
check('mana for instants and sorceries does not pay for creatures', creatures <= casts([('Hill Giant', 4), ('Island', 16), ('Juggernaut', 20)]) + 0.5, creatures)
print('FAILURES:', fails or 'none')
