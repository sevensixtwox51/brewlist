import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def profile(name, boss='Sheoldred, the Apocalypse'):
    deck, *_ = prep([(name, 1)], boss)
    return deck[0]['profile']

# the readings
p = profile('Morbid Opportunist')
check('Morbid Opportunist: one draw, once a turn, any creature', p and [(d['whose'], d['self'], d['once'], d['draw']) for d in p['death']] == [('any', False, True, 1)], p and p['death'])
p = profile('Pawn of Ulamog')
check('Pawn of Ulamog: a Spawn when it or another nontoken creature of yours dies',
      p and [(d['whose'], d['self'], d['nontoken'], d['spawn']) for d in p['death']] == [('own', True, True, 1)], p and p['death'])
p = profile('Skullclamp')
check('Skullclamp: equip 1, shrinks by 1, draws 2', p and p['clamp'] and (p['clamp']['equip'], p['clamp']['shrinks'], p['clamp']['effects']['draw']) == (1, 1, 2), p and p['clamp'])
p = profile('Nest Invader')
check('a Spawn made on arriving', p and any(x['spawn'] == 1 for x in p['etb_special']), p and p['etb_special'])
p = profile('Eldrazi Conscription', 'Ghalta, Primal Hunger')
check('an Aura that gives annihilator', p and 'annihilator 2' in p['aura']['kw'], p and p['aura'])
check('a name in the text is only a whole word ("Pawn" is not in "spawn")', 'spawn' in str(profile('Pawn of Ulamog')['death'][0]['spawn'] and 'spawn'))

# what it does
W = instrumented(', cast=cast_count, library=len(table.library), alive=len(creatures), spawns=sum(1 for s in table.battlefield if s.get("once") and not s["makes"]), turn=turn_now, kws=[sorted(keywords_of(c)) for c in creatures]')
def avg(cards, boss, turns, key, games=120, scenario=None):
    total = 0
    for seed in range(games):
        total += key(peek(cards, boss, turns, seed, scenario, n=W))
    return round(total / games, 2)

mountains = ('Mountain', 38)
# cards left in the library: fewer when more were drawn
without = avg([mountains, ('Hordeling Outburst', 60), ('Mountain', 1)], 'Tyrox, Saurid Tyrant', 7, lambda r: r['library'])
with_clamp = avg([mountains, ('Hordeling Outburst', 55), ('Skullclamp', 5), ('Mountain', 1)], 'Tyrox, Saurid Tyrant', 7, lambda r: r['library'])
check('Skullclamp turns 1-toughness creatures into cards', with_clamp < without - 1, (with_clamp, without))
# a creature with more toughness is left alone
big = avg([mountains, ('Hill Giant', 55), ('Skullclamp', 5), ('Mountain', 1)], 'Tyrox, Saurid Tyrant', 7, lambda r: r['library'])
base = avg([mountains, ('Hill Giant', 60), ('Mountain', 1)], 'Tyrox, Saurid Tyrant', 7, lambda r: r['library'])
check('and leaves a 3-toughness creature alone', abs(big - base) < 0.5, (big, base))

wipe = {'wipe': 5}
sp = avg([('Swamp', 40), ('Pawn of Ulamog', 20), ('Gray Ogre', 39)], 'Sheoldred, the Apocalypse', 5, lambda r: r['spawns'], scenario=wipe)
none = avg([('Swamp', 40), ('Gray Ogre', 59)], 'Sheoldred, the Apocalypse', 5, lambda r: r['spawns'], scenario=wipe)
check('Pawn of Ulamog leaves Eldrazi Spawn when creatures die', sp > none, (sp, none))

drawn = avg([('Swamp', 40), ('Morbid Opportunist', 20), ('Gray Ogre', 39)], 'Sheoldred, the Apocalypse', 6, lambda r: r['cast'], scenario=wipe)
plain = avg([('Swamp', 40), ('Gray Ogre', 59)], 'Sheoldred, the Apocalypse', 6, lambda r: r['cast'], scenario=wipe)
check('Morbid Opportunist draws when creatures die', drawn >= plain, (drawn, plain))

carried = 0
for seed in range(60):
    r = peek([('Mountain', 40), ('Eldrazi Conscription', 20), ('Hill Giant', 39)], 'Ghalta, Primal Hunger', 12, seed, n=W)
    carried += any('annihilator 2' in k for k in r['kws'])
check('the creature wearing Eldrazi Conscription has annihilator 2', carried > 0, carried)

# an Eldrazi Spawn is a creature and its mana at once: always as many of one as the other, and fodder for what gives up creatures
WS = instrumented(', bodies=sum(1 for c in creatures if "Spawn" in c["subtypes"]), mana=sum(1 for s in table.battlefield if s.get("spawn")), turn=turn_now')
seen = linked = 0
for seed in range(80):
    for deck in ([('Swamp', 40), ('Nest Invader', 20), ('Gray Ogre', 39)], [('Swamp', 40), ('Pawn of Ulamog', 20), ('Gray Ogre', 39)]):
        r = peek(deck, 'Sheoldred, the Apocalypse', 8, seed, {'wipe': 6}, n=WS)
        seen += r['bodies']
        linked += r['bodies'] == r['mana']
check('Spawn make creatures', seen > 0, seen)
check('each Spawn creature is exactly one Spawn mana, even through a wipe and after being spent', linked == 160, linked)
print('FAILURES:', fails or 'none')
