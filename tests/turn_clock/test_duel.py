import os, sys
import sys, random
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())
from brewlist import duel

def entries(cards, commander):
    return brew_to_card_entries({"format": "commander", "commander": card(commander), "cards": [card(n, q) for n, q in cards]})
def run(mine, theirs, games=120, cmd='Tyrox, Saurid Tyrant', their_cmd=None):
    return duel.simulate_duel(entries(mine, cmd), entries(theirs, their_cmd or cmd), games=games)

# ---- one board, set up by hand
def seats(a_cards, b_cards, cmd='Tyrox, Saurid Tyrant'):
    a = duel.Seat(*duel._prepared(entries(a_cards, cmd)), random.Random(1))
    b = duel.Seat(*duel._prepared(entries(b_cards, cmd)), random.Random(2))
    a.foe, b.foe = b, a
    return a, b
def put(seat, name, power, tough, kw=(), ds=False, token=True):
    c = {"power": power, "subtypes": set(), "ds": ds, "ready": 0, "bonus": 0, "counters": 0, "token": token, "decayed": False,
         "tough": tough, "kw": frozenset(kw), "label": name}
    seat.side.creatures.append(c); return c
def board(mine, theirs):
    a, b = seats([('Mountain', 99)], [('Mountain', 99)])
    return a, b, [put(a, f'a{i}', *x) for i, x in enumerate(mine)], [put(b, f'b{i}', *x) for i, x in enumerate(theirs)]
def swing(a): return lambda c: a.side.power_of(c)
def alive(seat, c): return any(c is x for x in seat.side.creatures)

a, b, (x,), (y,) = board([(2, 2)], [(3, 3)])
check('a 2/2 does not attack into a 3/3', a.choose_attackers([x]) == [])
x['goaded'] = 'next'
check('unless it is goaded', a.choose_attackers([x]) == [x])
a, b, (x,), (y,) = board([(2, 2, ('flying',))], [(3, 3)])
check('a flyer attacks past a ground creature', a.choose_attackers([x]) == [x])
check('and cannot be blocked by it', b.choose_blocks([x], swing(a))[0][1] == [])
a, b, (x,), (y,) = board([(2, 2, ('flying',))], [(1, 3, ('reach',))])
check('reach blocks a flyer', b.choose_blocks([x], swing(a))[0][1] == [y])
a, b, (x,), (y,) = board([(4, 4)], [(1, 1, ('deathtouch',))])
through, _ = a.combat([x], swing(a))
check('a deathtouch 1/1 trades with a 4/4', not alive(a, x) and not alive(b, y) and through == 0)
a, b, (x,), (y,) = board([(6, 6, ('trample',))], [(2, 2)])
b.side.add_poison  # attribute exists
for_life = [c for c in range(1)]
through, _ = a.combat([x], swing(a))
check('trample goes over a block when the blocker is not worth using', through == 6 or through == 4, through)
a, b, (x,), (y,) = board([(3, 3, ('first strike',))], [(3, 3)])
dead, blockers_dead, through, dealt, taken = b._fight(x, [y], 3)
check('first strike kills before it is hit back', not dead and blockers_dead == [y] and taken == 0)
a, b, (x,), (y,) = board([(2, 2, ('menace',))], [(3, 3)])
check('menace needs two blockers', b.choose_blocks([x], swing(a))[0][1] == [])
a, b, (x,), (y,) = board([(3, 3, ('lifelink',))], [])  if False else (*seats([('Mountain', 99)], [('Mountain', 99)]), [None], [None])
a, b = seats([('Mountain', 99)], [('Mountain', 99)])
x = put(a, 'x', 3, 3, ('lifelink',)); before = a.side.net_life()
through, _ = a.combat([x], swing(a))
check('lifelink gains life', through == 3 and a.side.net_life() == before + 3, (through, a.side.net_life() - before))
check('a non-vigilant attacker stays tapped', x.get('away') and a.untapped() == [])
a, b = seats([('Mountain', 99)], [('Mountain', 99)])
x = put(a, 'x', 2, 2, ('infect',)); through, _ = a.combat([x], swing(a))
check('infect gives poison instead of damage', through == 0 and a.side.poison() == 2, (through, a.side.poison()))
a, b = seats([('Mountain', 99)], [('Mountain', 99)])
big = put(a, 'big', 40, 40); chump = put(b, 'chump', 1, 1)
check('chump blocks only to survive', b.choose_blocks([big], swing(a))[0][1] == [chump])
a, b = seats([('Mountain', 99)], [('Mountain', 99)])
big = put(a, 'big', 8, 8); chump = put(b, 'chump', 1, 1)
check('no chump when it would not be lethal', b.choose_blocks([big], swing(a))[0][1] == [])

a, b = seats([('Mountain', 99)], [('Mountain', 99)])
swarm_team = [put(a, f's{i}', 3, 3) for i in range(6)]; wall = put(b, 'wall', 5, 5)
check('a wide board attacks past one big blocker', len(a.choose_attackers(swarm_team)) == 6)

# ---- whole games
creatures = [('Mountain', 40), ('Grizzly Bears', 30), ('Hill Giant', 29)]
nothing = [('Mountain', 99)]
r = run(creatures, nothing)
check('creatures beat a deck of lands', r['win'] > 90, (r['win'], r['loss']))
r = run(creatures, creatures, 400)
check('a mirror is close to even', abs(r['win'] - r['loss']) < 12, (r['win'], r['loss'], r['neither']))
check('going first helps', r['win_first'] >= r['win_second'], (r['win_first'], r['win_second']))
white = 'Isamaru, Hound of Konda'
guys = [('Plains', 40), ('Savannah Lions', 30), ('Silvercoat Lion', 29)]
soft = [('Plains', 40), ('Silvercoat Lion', 29), ('Cancel', 30)]
control = [('Plains', 40), ('Silvercoat Lion', 29), ('Swords to Plowshares', 20), ('Wrath of God', 10)]
r = run(guys, soft, cmd=white); r2 = run(guys, control, cmd=white)
check('removal and wipes hurt', r2['win'] < r['win'] and r2['removed'] > 0.5 and r2['wiped'] > 0.2, (r['win'], r2['win'], r2['removed'], r2['wiped']))
check('their answers are counted', r2['them']['removal'] == 20 and r2['them']['wipes'] == 10, r2['them'])
shielded = [('Plains', 40), ('Savannah Lions', 25), ('Silvercoat Lion', 19), ('Brave the Elements', 15)]
r3 = run(shielded, control, cmd=white)
check('protection is used', r3['protected'] > 0.2, r3['protected'])
elf = [('Forest', 40), ('Mountain', 20), ('Grizzly Bears', 39)]
r = run(elf, [('Mountain', 40), ('Lightning Strike', 30), ('Hill Giant', 29)])
check('burn is used as removal', r['removed'] > 0.8, r['removed'])
r = run(creatures, [('Mountain', 40), ('Shiny Impetus', 20), ('Hill Giant', 39)])
check('goad runs', r['games'] == 120)
a1 = run(creatures, creatures); a2 = run(creatures, creatures)
check('the same inputs give the same numbers', a1 == a2)
check('a tiny list is refused', duel.simulate_duel(entries([('Mountain', 5)], 'Tyrox, Saurid Tyrant'), entries(creatures, 'Tyrox, Saurid Tyrant')) is None)
# the other half of an Adventure card (Swift End, from Murderous Rider) is an answer too, and the creature is still cast afterwards
dragons = [('Mountain', 38), ('Shivan Dragon', 30), ('Inferno Titan', 31)]
with_half = run([('Swamp', 38), ('Murderous Rider // Swift End', 30), ('Grizzly Bears', 31)], dragons, games=60, cmd='Isamaru, Hound of Konda', their_cmd='Kenrith, the Returned King')
without = run([('Swamp', 38), ('Grizzly Bears', 61)], dragons, games=60, cmd='Isamaru, Hound of Konda', their_cmd='Kenrith, the Returned King')
check('the removal half of an Adventure card is cast', with_half['their_removed'] > without['their_removed'] + 0.5, (with_half['their_removed'], without['their_removed']))
# a card another card put into the hand has no name: choosing answers must not trip over it (it broke a Harkonnen deck's duels)
a, b = seats([('Mountain', 99)], [('Mountain', 99)])
a.side.table.hand.append({"kind": "spell", "mv": 1, "pips": {}, "devo": {}, "type_line": "Token", "permanent": True})
put(b, 'b0', 3, 3)
try:
    a.answers(1, a.side.held())
    check('a nameless card in hand does not break choosing answers', True)
except Exception as e:  # noqa: BLE001
    check('a nameless card in hand does not break choosing answers', False, repr(e))
# what the opponents sacrifice: Tergrid takes a nontoken creature, Harkonnen draws, Baron really makes them give one up
a, b, (x,), (y,) = board([(2, 2)], [(3, 3)])
a.stun(1, a.side.turn())   # a's spell: their best creature can't block
check('a stunned creature cannot block this turn', y not in b.untapped())
y['cant_block'] = {a.side.turn() + 1}
check('and can block when the turn is another', y in b.untapped())
a.side.they_sacrificed(True)   # a token: nothing for Harkonnen, and it must not fail
tergrid = [('Swamp', 38), ("Tergrid, God of Fright // Tergrid's Lantern", 12), ("Sheoldred's Edict", 24), ('Merciless Executioner', 25)]
grizzlies = [('Forest', 38), ('Grizzly Bears', 30), ('Hill Giant', 31)]
stolen = 0
for i in range(40):
    r = duel.play_duel(duel._prepared(entries(tergrid, 'Baron Vladimir Harkonnen')), duel._prepared(entries(grizzlies, 'Kenrith, the Returned King')), random.Random(i), i % 2 == 0)
    stolen += r['you']['stolen']
check('Tergrid takes the creatures the opponent is made to sacrifice', stolen > 10, stolen)
# what a card does to the other side's creatures is done to the real ones
a, b, (x,), (y1, y2, y3) = board([(2, 2)], [(3, 3), (1, 1), (2, 2, ('indestructible',))])
a.kill(1, 'damage', 2)
check('2 damage kills a creature it can (not the 3/3, not the indestructible)', alive(b, y1) and (not alive(b, y2) or not alive(b, y3)) and alive(b, y3), [alive(b, c) for c in (y1, y2, y3)])
a, b, (x,), (y1, y2) = board([(2, 2)], [(3, 3), (1, 1)])
a.kill(1, 'destroy')
check('destroy takes their best creature', not alive(b, y1) and alive(b, y2))
a, b, (x,), (y1, y2) = board([(2, 2)], [(3, 3), (1, 1)])
a.kill(1, 'sacrifice')
check('a sacrifice is their choice: the one they miss least', alive(b, y1) and not alive(b, y2))
a, b, (x,), (y1, y2) = board([(2, 2)], [(3, 3), (1, 1)])
a.kill(99, 'shrink', 3)
check('-3/-3 on everything kills both a 3/3 and a 1/1', not alive(b, y1) and not alive(b, y2))
# a creature with an enters trigger that taps and stuns one of theirs does it when it is cast
tapper = duel._prepared(entries([('Island', 38), ('Constrictor Sage', 30), ('Grizzly Bears', 31)], 'Isamaru, Hound of Konda'))
foes = duel._prepared(entries(grizzlies, 'Kenrith, the Returned King'))
stunned = []
original_stun = duel.Seat.stun
duel.Seat.stun = lambda self, n, turn, span=1: (stunned.append((n, span)), original_stun(self, n, turn, span))[1]
for i in range(30):
    duel.play_duel(tapper, foes, random.Random(i), i % 2 == 0)
duel.Seat.stun = original_stun
check('Constrictor Sage taps and stuns one of theirs as it enters', len(stunned) > 10 and all(sp == (1, 2) for sp in stunned), len(stunned))
# a Saga's first chapter is removal as it arrives
saga_deck = entries([('Swamp', 20), ('Forest', 18), ('Binding the Old Gods', 24), ('Grizzly Bears', 37)], 'Isamaru, Hound of Konda')
plain_deck = entries([('Swamp', 20), ('Forest', 18), ('Grizzly Bears', 61)], 'Isamaru, Hound of Konda')
big_foes = entries([('Mountain', 38), ('Shivan Dragon', 30), ('Inferno Titan', 31)], 'Kenrith, the Returned King')
with_saga = duel.simulate_duel(saga_deck, big_foes, games=60)
without_saga = duel.simulate_duel(plain_deck, big_foes, games=60)
check('Binding the Old Gods destroys one of theirs as its first chapter', with_saga['their_removed'] > without_saga['their_removed'] + 0.3, (with_saga['their_removed'], without_saga['their_removed']))
# gaining control: their creature leaves their board without dying, and one of the same size joins this one
a, b, (x,), (y1, y2) = board([(2, 2)], [(3, 3, ('flying',)), (1, 1)])
a.kill(1, 'steal')
mine_now = [c for c in a.side.creatures if c is not x]
check('control of their best creature moves to this side', not alive(b, y1) and alive(b, y2) and len(mine_now) == 1, (len(mine_now),))
check('with its size and keywords', mine_now and mine_now[0]['power'] == 3 and mine_now[0]['tough'] == 3 and 'flying' in mine_now[0]['kw'])
check('too new to attack this turn', mine_now and mine_now[0]['ready'] > 0)
check('it is not a death, and counts as theirs removed and ours stolen', b.stats['removed'] == 1 and a.stats['stolen'] == 1 and b.stats['blocked_deaths'] == 0)
a, b, (x,), (y,) = board([(2, 2)], [(3, 3, ('hexproof',))])
a.kill(1, 'steal')
check('hexproof stops it', alive(b, y) and len(a.side.creatures) == 1)
# the cards that do it: a creature that does it as it enters, and a spell
thief = duel._prepared(entries([('Island', 38), ('Agent of Treachery', 30), ('Dominate', 31)], 'Isamaru, Hound of Konda'))
foes = duel._prepared(entries([('Mountain', 38), ('Shivan Dragon', 30), ('Inferno Titan', 31)], 'Kenrith, the Returned King'))
took_over = []
original_steal = duel.Seat._steal
duel.Seat._steal = lambda self, c: (took_over.append(c['power']), original_steal(self, c))[1]
for i in range(30):
    duel.play_duel(thief, foes, random.Random(i), i % 2 == 0)
duel.Seat._steal = original_steal
check('Agent of Treachery and Dominate take their creatures', len(took_over) > 5, len(took_over))
# an opponent-discard card takes real cards out of their hand
rotters = duel._prepared(entries([('Swamp', 38), ('Mind Rot', 31), ('Ravenous Rats', 30)], 'Gix, Yawgmoth Praetor'))
hoarders = duel._prepared(entries([('Mountain', 38), ('Terminate', 30), ('Shivan Dragon', 31)], 'Kenrith, the Returned King'))
took = []
original_discards = duel.Seat.foe_discards
duel.Seat.foe_discards = lambda self, n, how="choice": (took.append((n, how, len(self.foe.side.table.hand))), original_discards(self, n, how))[1]
for i in range(30):
    duel.play_duel(rotters, hoarders, random.Random(i), i % 2 == 0)
duel.Seat.foe_discards = original_discards
check('Mind Rot and Ravenous Rats make them discard', len(took) > 10 and {n for n, _, _ in took} == {2, 1}, took[:5])
check('and it comes out of a hand that has something in it', any(h > 0 for _, _, h in took))
print('FAILURES:', fails or 'none')
