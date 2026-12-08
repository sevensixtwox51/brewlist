import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import duel
import random

for name, who in (('Elesh Norn, Mother of Machines', {'types': None, 'mine': False}), ('Torpor Orb', {'types': frozenset({'creature'}), 'mine': True})):
    try:
        cards_, *_ = prep([(name, 1), ('Swamp', 5)], 'Tyrox, Saurid Tyrant')
    except Exception as e:
        print('skip', name, e); continue
    got = next(c for c in cards_ if c['name'] == name)['profile']['stifle']
    check(name + ' reads as a trigger stopper', got == who, got)

# a trigger-stopper on the other side stops this side's arrivals (the referee's check), and only that side's
def seat(cards):
    return duel.Seat(*duel._prepared(brew_to_card_entries({"format": "commander", "commander": card('Tyrox, Saurid Tyrant'),
                                                          "cards": [card(n, q) for n, q in cards]})), random.Random(1))
a, b = seat([('Mountain', 99)]), seat([('Elesh Norn, Mother of Machines', 1), ('Mountain', 98)])
a.foe, b.foe = b, a
b.side.permanents.append({'profile': {'stifle': {'types': None, 'mine': False}}, 'creature': None})
check('their Elesh Norn stops my creature arriving from setting anything off', a.stifled({'creature'}))
check('and my land', a.stifled({'land'}))
check('but not their own side', not b.stifled({'creature'}))
b.side.permanents[-1]['profile']['stifle'] = {'types': frozenset({'creature'}), 'mine': True}
check('Torpor Orb stops creatures only', a.stifled({'creature'}) and not a.stifled({'land'}))
check('and stops its own side too', b._enters_off({'type_line': 'Creature — Human'}) and not b._enters_off({'type_line': 'Land'}))
# in a game: Siege-Gang Commander's three Goblins do not come with Torpor Orb out
W = instrumented(', bodies=len(creatures)')
def bodies(extra):
    base = [('Mountain', 22), ('Siege-Gang Commander', 8), ('Goblin Piker', 8), *extra]
    return sum(peek(base, 'Tyrox, Saurid Tyrant', 8, s, None, W)['bodies'] for s in range(40)) / 40
free, held = bodies([('Mountain', 6)]), bodies([('Torpor Orb', 6)])
check('Torpor Orb keeps the Goblin tokens from coming', free - held > 0.8, (free, held))
print('FAILURES:', fails or 'none')
