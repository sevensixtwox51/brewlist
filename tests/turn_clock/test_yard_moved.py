"""Cards chosen from the graveyard (or library) that something else moves first."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# cards that leave together are all gone before anything that watches them leave acts
yard = t._Yard()
first, second, third = {'name': 'a'}, {'name': 'b'}, {'name': 'c'}
yard.extend([first, second, third])
there = []
yard.leave = lambda card: there.append([x['name'] for x in yard])
yard.take([first, second])
check('two cards leaving together are both out before either is noticed', there == [['c'], ['c']], there)
yard.leave = None
yard[:] = [first, second, third]
got = []
for one in yard.still([first, second, third]):
    got.append(one['name'])
    if one is first:
        yard.remove(second)
check('a card moved before its turn is passed over', got == ['a', 'c'], got)

seen = {}

def dredge(g):
    # Dredge 2 mills Lumra; Colossal Grave-Reaver puts Lumra onto the battlefield, and Lumra takes every land card back
    enter(g, 'Colossal Grave-Reaver')
    salvage, lumra, spare = take(g, 'Dakmor Salvage'), take(g, 'Lumra, Bellow of the Woods'), take(g, 'Lightning Bolt')
    g['yard'].append(salvage)
    g['table'].hand[:] = [spare]
    g['table'].library.insert(0, lumra)
    g['start_of_turn'](g['turn'])
    seen.update(hand=[x['name'] for x in g['table'].hand], lumra=any(p['card']['name'] == lumra['name'] for p in g['permanents']),
                lands=[e.get('name') for e in g['table'].battlefield])

scene([('Colossal Grave-Reaver', 1), ('Dakmor Salvage', 1), ('Lumra, Bellow of the Woods', 1), ('Lightning Bolt', 1), ('Forest', 40)], dredge)
check('the mill brought Lumra out', seen['lumra'], seen)
check('the dredged card is in hand, not taken back by what the mill set off', 'Dakmor Salvage' in seen['hand'] and 'Dakmor Salvage' not in seen['lands'], seen)

def kotis(g):
    enter(g, 'Kotis, Sibsig Champion')
    beast = take(g, 'Colossal Dreadmaw')
    g['yard'].extend([beast, take(g, 'Forest'), take(g, 'Forest'), take(g, 'Forest')])
    g['yard_moves'](g['turn'], [{'G'}] * 8)
    seen.update(yard=len(g['yard']), out=any(p['card']['name'] == beast['name'] for p in g['permanents']))

scene([('Kotis, Sibsig Champion', 1), ('Colossal Dreadmaw', 1), ('Forest', 40)], kotis)
check('Kotis casts a creature from the graveyard, exiling three others', seen['out'] and seen['yard'] == 0, seen)

def evolve(g):
    # sacrificing to Eldritch Evolution makes Korvold draw, here the very card it could have searched for
    enter(g, 'Korvold, Fae-Cursed King')
    enter(g, 'Grizzly Bears')
    spell, target = take(g, 'Eldritch Evolution'), take(g, 'Hill Giant')
    g['table'].hand[:] = [spell]
    g['table'].library[:] = [target] + [take(g, 'Forest') for _ in range(5)]
    g['third_moves'](g['turn'], [{'G'}] * 8)
    seen.update(hand=[x['name'] for x in g['table'].hand], out=any(p['card']['name'] == 'Hill Giant' for p in g['permanents']),
                yard=[x['name'] for x in g['yard']])

scene([('Korvold, Fae-Cursed King', 1), ('Grizzly Bears', 1), ('Hill Giant', 1), ('Eldritch Evolution', 1), ('Forest', 40)], evolve)
check('Eldritch Evolution searches after the sacrifice: a card Korvold drew is in hand, not found twice',
      'Hill Giant' in seen['hand'] and not seen['out'] and 'Eldritch Evolution' in seen['yard'], seen)

# Coram plays a land from among the milled cards: it is not then "cast" as the spell too
deck = [('Evolving Wilds', 8), ('Terramorphic Expanse', 6), ('Swamp', 8), ('Mountain', 8), ('Forest', 8), ('Grizzly Bears', 12), ('Millikin', 6), ("Stitcher's Supplier", 8)]
deck_, cmd, colors, combos, _ = prep(deck, 'Coram, the Undertaker')
played = []
for s in range(150):
    played.append(t._play(deck_, cmd, colors, combos, random.Random(s))['cast'])
check('150 Coram games with milled lands play through', len(played) == 150, len(played))
print('FAILURES:', fails or 'none')
