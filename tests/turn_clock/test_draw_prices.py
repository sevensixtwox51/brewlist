import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())
from brewlist import mana_sim

names = ["God-Eternal Bontu", "Knollspine Dragon", "Strongbox Raider", "Gollum, Riddle Master", "Plunder the Trollshaws",
         "Twinned Vision", "Nasty End", "Deadly Dispute", "Village Rites", "Finale of Revelation", "Pull from Tomorrow",
         "Occult Epiphany", "Think Twice", "Divination", "Wishclaw Talisman", "Demonic Tutor"]
deck, *_ = prep([(n, 1) for n in names], 'Sheoldred, the Apocalypse')
by = {x['name']: x for x in deck}
draw = lambda n: by[n]['draw'] or {}
for n in ("God-Eternal Bontu", "Knollspine Dragon", "Strongbox Raider", "Gollum, Riddle Master", "Occult Epiphany"):
    check(n + ': no card for nothing', not draw(n).get('net'), draw(n))
for n in ("Plunder the Trollshaws", "Twinned Vision"):
    check(n + ': the bigger "instead" draw is not given from hand', draw(n).get('net') == 1, draw(n))
check('Nasty End: two cards for a creature, one ahead', draw('Nasty End') == {'net': 1, 'engine': False, 'sacrifice': 'creature'}, draw('Nasty End'))
check('Deadly Dispute can give up an artifact', draw('Deadly Dispute').get('sacrifice') == 'creature or artifact', draw('Deadly Dispute'))
check('Finale of Revelation draws X', draw('Finale of Revelation').get('x') == 1, draw('Finale of Revelation'))
check('Pull from Tomorrow puts one back', draw('Pull from Tomorrow').get('less') == 1, draw('Pull from Tomorrow'))
check('a plain flashback is still cast again', bool(by['Think Twice'].get('again')))
check('a flashback that also costs a card is not', not by['Twinned Vision'].get('again'), by['Twinned Vision'].get('again'))
check('Wishclaw Talisman pays {1} to search', by['Wishclaw Talisman']['tutor']['activate'] == 1, by['Wishclaw Talisman']['tutor'])
check('a tutor spell has nothing more to pay', by['Demonic Tutor']['tutor']['activate'] == 0, by['Demonic Tutor']['tutor'])


def table_with(*hand):
    table = mana_sim.Table([{"kind": "land", "mv": 0, "makes": set(), "tapped": False}] * 40, set(), random.Random(1))
    table.hand = [dict(by[n]) for n in hand]
    return table


table = table_with("Village Rites")
check('nothing to sacrifice: not cast', table.cast_draw_spells(5) == 0 and len(table.hand) == 1)
given = []
table.fodder = lambda kind: (lambda: given.append(kind))
check('something to sacrifice: cast, and it is given up', table.cast_draw_spells(5) == 1 and given == ['creature'] and len(table.hand) == 1,
      (given, len(table.hand)))
table = table_with("Finale of Revelation")
check('X below 2: held', table.cast_draw_spells(3) == 0)
check('X takes the mana left over', table.cast_draw_spells(7) == 7 and len(table.hand) == 5, len(table.hand))
table = table_with("Finale of Revelation", "Divination")
check('fixed draws are cast first, X gets the rest', table.cast_draw_spells(8) == 8 and len(table.hand) == 2 + 3, len(table.hand))

print('FAILURES:', fails or 'none')
