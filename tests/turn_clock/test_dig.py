import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def draw_of(name):
    deck, *_ = prep([(name, 1), ('Island', 1)], None)
    return next(c for c in deck if c.get('name') == name).get('draw')
check('Impulse keeps one of the top four', (draw_of('Impulse') or {}).get('dig') == {'take': 1, 'types': [], 'never': [], 'yard': False, 'n': 4}, draw_of('Impulse'))
check('Dig Through Time keeps two of seven', (draw_of('Dig Through Time') or {}).get('dig', {}).get('take') == 2, draw_of('Dig Through Time'))
check('Forbidden Alchemy sends the rest to the graveyard', (draw_of('Forbidden Alchemy') or {}).get('dig', {}).get('yard') is True, draw_of('Forbidden Alchemy'))
check('Commune with Beavers only keeps an artifact, creature or land', set((draw_of('Commune with Beavers') or {}).get('dig', {}).get('types', [])) == {'artifact', 'creature', 'land'}, draw_of('Commune with Beavers'))
check('Spock keeps a noncreature nonland card', (draw_of('Spock, Always Your Friend') or {}).get('dig', {}).get('never') == ['creature', 'land'], draw_of('Spock, Always Your Friend'))
check('a creature digs when it enters (Boughside Wanderers)', (draw_of('Boughside Wanderers') or {}).get('dig', {}).get('n') == 4, draw_of('Boughside Wanderers'))
check('Pictures of Spider-Man keeps up to two creatures', (draw_of('Pictures of Spider-Man') or {}).get('dig', {}).get('take') == 2, draw_of('Pictures of Spider-Man'))
check('a dig on an attack trigger is not an enters dig (Weatherlight)', not (draw_of('Weatherlight') or {}).get('dig'), draw_of('Weatherlight'))
check('Satyr Wayfinder: a land of the top four, the rest to the graveyard', (draw_of('Satyr Wayfinder') or {}).get('dig') == {'take': 1, 'types': ['land'], 'never': [], 'yard': True, 'n': 4}, draw_of('Satyr Wayfinder'))
check('Grisly Salvage: a creature or a land', set((draw_of('Grisly Salvage') or {}).get('dig', {}).get('types', [])) == {'creature', 'land'}, draw_of('Grisly Salvage'))
check('Mulch takes every land', (draw_of('Mulch') or {}).get('dig', {}).get('take', 0) > 3, draw_of('Mulch'))
check('Codecracker Hound: one of two into the hand, the other to the graveyard', (draw_of('Codecracker Hound') or {}).get('dig') == {'take': 1, 'types': [], 'never': [], 'yard': True, 'n': 2}, draw_of('Codecracker Hound'))
def hand_lands(cards, seeds=60):
    out = 0
    for s in range(seeds):
        r = peek(cards, None, 4, s)
        out += sum(1 for p in r['lands'] if p['land'])
    return out / seeds
with_dig = hand_lands([('Impulse', 8), ('Island', 16), ('Grizzly Bears', 16)])
plain = hand_lands([('Counterspell', 8), ('Island', 16), ('Grizzly Bears', 16)])
check('digging for what the deck wants finds more lands by turn four', with_dig > plain, (with_dig, plain))
print('FAILURES:', fails or 'none')
