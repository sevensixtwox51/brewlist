import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as m

# scry and surveil on a permanent's enters trigger and on a cantrip are read, and followed
sphinx = prep([('Cloudreader Sphinx', 1), ('Island', 1)])[0][0]
check('Cloudreader Sphinx scries 2 as it enters', sphinx['profile']['etb_special'][0]['scry'] == 2, sphinx['profile']['etb_special'])
deck = prep([('Consider', 1), ('Opt', 1), ('Island', 1)])[0]
look = {c['name']: c['look'] for c in deck if c['kind'] == 'spell'}
check('Consider surveils 1, Opt scries 1', look == {'Consider': {'scry': 0, 'surveil': 1}, 'Opt': {'scry': 1, 'surveil': 0}}, look)

# surveil sends what it doesn't keep to the graveyard, and the cantrip cast does it before drawing
filler = {'kind': 'spell', 'mv': 9, 'pips': {}, 'name': 'Far too dear', 'draw': None, 'profile': None, 'permanent': True, 'type_line': 'Creature'}
cons = next(c for c in deck if c['name'] == 'Consider')
isl = next(c for c in deck if c['name'] == 'Island')
table = t.Table([dict(cons)] + [dict(isl) for _ in range(3)] + [dict(filler) for _ in range(4)], {'U'}, random.Random(1))
went = []
table.yard_sink = went.extend
table.hand[:] = [dict(cons)]
table.library[:] = [dict(filler)] + [dict(isl) for _ in range(5)]
table.battlefield[:] = [{'land': True, 'types': set(), 'basic': True, 'makes': {'U'}, 'amount': 1, 'ready_turn': 0}]
spent = table.cast_draw_spells(2)
check('Consider with no lands in play and a 9-drop on top: the 9-drop goes to the graveyard', [c['name'] for c in went] == ['Far too dear'], went)
check('and the card drawn is the land under it', table.hand and table.hand[0]['kind'] == 'land', table.hand)
print('FAILURES:', fails or 'none')
