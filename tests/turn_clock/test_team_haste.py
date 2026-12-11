import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import duel

def entry(name):
    deck, *_ = prep([(name, 1)], 'Krenko, Mob Boss')
    return deck[0]

# a card whose only ability is haste for the team is still cast
for name in ('Fervor', 'Mass Hysteria', 'Hammer of Purphoros', 'Concordant Crossroads', "Akroma's Memorial"):
    p = entry(name)['profile']
    check(f'{name} is read', p and p['global_haste'], p)
check('"all creatures" includes theirs', entry('Mass Hysteria')['profile']['all_haste'] and not entry('Fervor')['profile']['all_haste'])
_class = entry('Barbarian Class')['profile']  # level 1 (roll an extra die) is read now; level 2's haste still has to be paid for
check("a Class's upper-level haste is not free", not (_class and _class['global_haste']), _class)
check('an Aura of haste is still an Aura', entry('Emblem of the Warmind')['profile']['aura'])

# the order within a turn: haste lands after the creature, which can then attack
W = instrumented(', ready=[(c["power"], c["ready"], c["born"]) for c in creatures], names=[p["card"]["name"] for p in permanents], turn=turn_now')
def board(cards, cmd, turns, seed):
    return peek(cards, cmd, turns, seed, n=W)

def hasted(card, games=60):
    """(creatures that arrived this turn and may attack, creatures that arrived this turn), with `card` down."""
    able = new = down = 0
    for seed in range(games):
        r = board([('Mountain', 40), (card, 30), ('Hill Giant', 29)], 'Ghalta, Primal Hunger', 7, seed)
        if card in r['names']:
            down += 1
            fresh = [x for x in r['ready'] if x[2] == r['turn']]
            new += len(fresh)
            able += sum(x[1] <= r['turn'] for x in fresh)
    return able, new, down

for name in ('Fervor', 'Mass Hysteria', 'Hammer of Purphoros'):
    able, new, down = hasted(name)
    check(f'{name} is cast and new creatures can attack', down and new and able == new, (able, new, down))

# a creature already waiting is woken. Cheapest value first here, so Goblin Piker is cast before Fervor
creature_first = instrumented(', ready=[(c["ready"], c["born"]) for c in creatures], names=[p["card"]["name"] for p in permanents], turn=turn_now',
                              swap=('-castable_value(c)))', 'castable_value(c)))'))
cards = [('Mountain', 50), ('Fervor', 20), ('Goblin Piker', 29)]
woken = []
for seed in range(100):
    for turn in range(2, 9):
        r = peek(cards, 'Ghalta, Primal Hunger', turn, seed, n=creature_first)
        if 'Fervor' in r['names']:
            woken += [ready <= turn for ready, born in r['ready'] if born == turn]
            break
check('a creature cast before the haste permanent is woken', woken and all(woken), (sum(woken), len(woken)))
def damage_by(extra, turns=6, games=200):
    return average([('Mountain', 45), ('Raging Goblin', 1), ('Hill Giant', 40), (extra, 14)], 'Ghalta, Primal Hunger', turns,
                   lambda r: r['damage'], games)
fast, slow = damage_by('Fervor'), damage_by('Mountain')
check('Fervor adds damage', fast > slow, (fast, slow))

# priority: ahead of the creatures it would speed up
cast_first = 0
for seed in range(200):
    r = board([('Mountain', 50), ('Fervor', 25), ('Hill Giant', 24)], 'Ghalta, Primal Hunger', 4, seed)
    if 'Fervor' in r['names']:
        cast_first += 1
check('Fervor is cast over a creature of the same cost', cast_first > 150, cast_first)

# in the Duel, "all creatures have haste" is the other side's too
class Side:
    def __init__(self, *profiles): self.permanents = [{'profile': p} for p in profiles]
seat = duel.Seat.__new__(duel.Seat)
seat.foe = duel.Seat.__new__(duel.Seat)
seat.foe.side = Side(entry('Mass Hysteria')['profile'])
check('their Mass Hysteria hastes this side', seat.hasted())
seat.foe.side = Side(entry('Fervor')['profile'])
check('their Fervor does not', not seat.hasted())
print('FAILURES:', fails or 'none')
