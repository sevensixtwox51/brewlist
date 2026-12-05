"""In a duel, a creature dying is heard on both sides of the table."""
import os, sys
import random
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())
from brewlist import duel

SEPH = 'Sephiroth, Fabled SOLDIER // Sephiroth, One-Winged Angel'


def read(name):
    deck = prep([(name, 1), ('Swamp', 99)])[0]
    return next(x for x in deck if x['name'] == name)['profile'] or {}


def whose(name):
    return sorted(d['whose'] for d in read(name).get('death', []) if 'whose' in d)


check('"another creature dies" watches anyone', whose('Blood Artist') == ['any'], whose('Blood Artist'))
check('"you control" watches your own', whose('Zulaport Cutthroat') == ['own'], whose('Zulaport Cutthroat'))
check("an opponent's creature is read", whose('Yahenni, Undying Partisan') == ['theirs'], whose('Yahenni, Undying Partisan'))
check('Meathook reads both its halves', whose('The Meathook Massacre') == ['own', 'theirs'], whose('The Meathook Massacre'))
check('Massacre Wurm takes 2 from the owner', [d['one'] for d in read('Massacre Wurm')['death']] == [2])
check('Dictate of Erebos makes them sacrifice', read('Dictate of Erebos')['pact']['whose'] == 'own')


def table(mine=()):
    """Two empty boards, with the named cards (and creatures) put on the first one."""
    entries = brew_to_card_entries({"format": "commander", "commander": card(SEPH), "cards": [card('Swamp', 99)]})
    seats = [duel.Seat(*duel._prepared(entries), random.Random(n)) for n in (1, 2)]
    seats[0].foe, seats[1].foe = seats[1], seats[0]
    for name in mine:
        found = next(x for x in prep([(name, 1), ('Swamp', 99)])[0] if x['name'] == name)
        seats[0].side.permanents.append({"card": found, "profile": found['profile'], "creature": None, "commander": False, "prepared": False})
    return seats


def body(seat, label):
    c = {"power": 1, "subtypes": set(), "ds": False, "ready": 0, "bonus": 0, "counters": 0, "token": True, "decayed": False,
         "tough": 1, "kw": frozenset(), "label": label}
    seat.side.creatures.append(c)
    return c


def kill(seat, creature):
    seat.side.remove_creature(creature, 1)


def taken(a, b):
    return a.side.damage()


a, b = table(['Blood Artist'])
kill(b, body(b, 'theirs'))
check('Blood Artist drains when their creature dies', taken(a, b) == 1, taken(a, b))
a, b = table(['Zulaport Cutthroat'])
kill(b, body(b, 'theirs'))
check('Zulaport does not', taken(a, b) == 0, taken(a, b))
kill(a, body(a, 'mine'))
check('but does for your own', taken(a, b) == 1, taken(a, b))
a, b = table(['Blood Artist'])
with a.at_once():
    kill(b, body(b, 'one')), kill(b, body(b, 'two'))
check('creatures dying together are each heard', taken(a, b) == 2, taken(a, b))
a, b = table(['Dictate of Erebos'])
body(b, 'theirs'), body(b, 'theirs too')
kill(a, body(a, 'mine'))
check('your creature dies, they sacrifice one', len(b.side.creatures) == 1, len(b.side.creatures))
kill(b, b.side.creatures[0])
check('their deaths force nothing', len(a.side.creatures) == 0 and b.owed == 0)
a, b = table(['Dictate of Erebos'])
mine, theirs = body(a, 'mine'), body(b, 'theirs')
with a.at_once():
    kill(a, mine)
    check('a sacrifice waits until the deaths are over', len(b.side.creatures) == 1)
check('and then happens', len(b.side.creatures) == 0, len(b.side.creatures))
a, b = table([SEPH])
seph = a.side.permanents[0]
for n in range(4):
    kill(b, body(b, f'theirs {n}'))
check('their deaths count to Sephiroth turning over', seph['profile']['emblem_death'] is not None and a.side.damage() == 4, a.side.damage())
a.side.permanents.remove(seph)
kill(b, body(b, 'after he is gone'))
check('and the emblem stays, hearing their deaths', a.side.damage() == 5, a.side.damage())
print('FAILURES:', fails or 'none')
