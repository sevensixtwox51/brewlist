import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def getc(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)

# Ashling's Command: the Treasures and the two cards
check("Ashling's Command: two cards and two Treasures", (getc("Ashling's Command")['treasure'], getc("Ashling's Command")['draw']['net']) == (2, 2), getc("Ashling's Command"))

# Blighted Blackthorn: it blights and draws on arriving and on attacking
thorn = getc('Blighted Blackthorn')['profile']
check('Blighted Blackthorn: enters and attack both blight 2 for a card', (thorn['etb_special'][0]['blight_price'], thorn['etb_special'][0]['draw'], thorn['on_attack'][0]['draw']) == (2, 1, 1), thorn['on_attack'])
def seen(cards, commander, turns, key, seeds=40):
    return average(cards, commander, turns, key, games=seeds)
power_after = seen([('Swamp', 30), ('Blighted Blackthorn', 8)], 'Tergrid, God of Fright // Tergrid\'s Lantern', 9,
                   lambda r: min((c[0] for c in r['creatures'] if 'Treefolk' in c[1]), default=3))
check('and the -1/-1 counters shrink it', power_after < 3, power_after)

# Copycrook: a copy of your creature that connives when it attacks
check('Copycrook reads as a copy that connives', getc('Copycrook')['profile']['etb_special'][0].get('copy_connives') is True, getc('Copycrook')['profile']['etb_special'])
bears = seen([('Island', 20), ('Forest', 10), ('Grizzly Bears', 12), ('Copycrook', 8)], 'Edric, Spymaster of Trest', 8,
             lambda r: sum(1 for c in r['creatures'] if c[1] == ['Bear']))
plain = seen([('Island', 20), ('Forest', 10), ('Grizzly Bears', 12), ('Negate', 8)], 'Edric, Spymaster of Trest', 8,
             lambda r: sum(1 for c in r['creatures'] if c[1] == ['Bear']))
check('Copycrook becomes another Bear', bears > plain, (bears, plain))

# Unfathomable Truths: the Spawn comes with the cards
check('Unfathomable Truths: an Eldrazi Spawn', getc('Unfathomable Truths')['spawn_rider'] == 1, getc('Unfathomable Truths'))
spawned = seen([('Island', 30), ('Unfathomable Truths', 30)], 'Talrand, Sky Summoner', 8, lambda r: int(any('Spawn' in c[1] for c in r['creatures'])))
check('and it is on the battlefield', spawned > 0, spawned)

# Shinestriker: a card for each color among your permanents
mono = getc('Shinestriker')
check('Shinestriker counts colors in the game', mono['draw_colors'] is True, mono)

# Princess Irulan: her {T} makes an opponent draw a second card
check('Princess Irulan drains through her own draw ability', getc('Princess Irulan Corrino')['profile']['hive'].get('irulan') is True, getc('Princess Irulan Corrino')['profile']['hive'])

# "~ or another Kithkin": its own arrival counts
lt = getc('Thoughtweft Lieutenant')['profile']['creature_arrivals'][0]
check('Thoughtweft Lieutenant counts itself', lt['other'] is False and lt['kind'] == 'Kithkin', lt)

# Sage of the Unknowable: {C} pays for colorless spells and abilities
sage = getc('Sage of the Unknowable')
check('Sage pays for colorless spells and abilities', sage['only'] == frozenset({'ability', 'colorless'}), sage['only'])
check('a colorless spell is known as one', 'colorless' in t._types_of(getc('Sol Ring')) and 'colorless' not in t._types_of(getc('Copycrook')), t._types_of(getc('Sol Ring')))
# and in a game: nothing else in this deck hurts anyone
def hurt(commander):
    deck, cmd, colors, combos, _ = prep([('Island', 14), ('Plains', 14), ('Swamp', 14), ('Negate', 57)], commander)
    rng = random.Random(1)
    return sum(t._play(deck, cmd, colors, combos, rng)['damage'] for _ in range(100)) / 100
drains, idle = hurt('Princess Irulan Corrino'), hurt('Alela, Artful Provocateur')
check('Irulan takes life from the opponents', drains > idle + 2, (drains, idle))
print('FAILURES:', fails or 'none')
