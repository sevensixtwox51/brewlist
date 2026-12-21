import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms
deck, *_ = prep([('Aggressive Mining', 1), ('Hammer of Purphoros', 1), ('Mountain', 1)])
mining = next(x for x in deck if x['name'] == 'Aggressive Mining')
check('Aggressive Mining reads "you can\'t play lands" and the sacrifice', mining['profile']['no_lands'] and [a['land_sac'] for a in mining['profile']['activated']] == [True], mining['profile']['activated'])
hammer = next(x for x in deck if x['name'] == 'Hammer of Purphoros')
check('Hammer of Purphoros sacrifices a land for a Golem', [(a['land_sac'], a['mana'], a['tap']) for a in hammer['profile']['activated']] == [(True, 3, True)], hammer['profile']['activated'])
drawn = [0]
real_draw = ms.Table.draw
def counting(self, n, *a, **k):
    drawn[0] += n
    return real_draw(self, n, *a, **k)
def cards_drawn(extra, seeds=40):
    drawn[0] = 0
    ms.Table.draw = counting
    try:
        for s in range(seeds):
            d, c_, col, combos, _ = prep([('Mountain', 22), ('Hill Giant', 10), *extra])
            t._play(d, c_, col, combos, random.Random(s), None)
    finally:
        ms.Table.draw = real_draw
    return drawn[0] / seeds
more, less = cards_drawn([('Aggressive Mining', 4)]), cards_drawn([('Mountain', 4)])
check('Aggressive Mining turns spare lands into cards', more > less + 1, (more, less))
W = instrumented(swap=('                if a.get("land_sac"):\n                    give_up_land(land_to_give_up(), turn)', '                if a.get("land_sac"):\n                    X.append(sum(1 for e in table.battlefield if e["land"]))\n                    give_up_land(land_to_give_up(), turn)'))
W['X'] = []
for s_ in range(30):
    peek([('Mountain', 22), ('Hill Giant', 8), ('Hammer of Purphoros', 4)], 'Tyrox, Saurid Tyrant', 12, s_, None, W)
check('and the sacrifice never takes the table below five lands', W['X'] and min(W['X']) > 5, (len(W['X']), min(W['X'] or [0])))

# Cooking Campsite is a land with no land types; its ability gives up an artifact (its own Food), not the land
seen = {}
def campsite(g):
    enter(g, 'Sidequest: Catch a Fish')
    for name in ('Grizzly Bears', 'Grizzly Bears', 'Grizzly Bears'):
        enter(g, name)
    g['table'].library.insert(0, take(g, 'Sol Ring'))
    g['ninth_upkeep'](g['turn'])
    camp = next(e for e in g['table'].battlefield if e.get('campsite'))
    seen['types'] = camp['types']
    g['table'].enters_tapped(take(g, 'Glacial Fortress'), g['turn'])   # a land that looks for a Plains or an Island among yours
    g['ninth_moves'](g['turn'], [{'G'}] * 8)
    seen.update(camp=any(e is camp for e in g['table'].battlefield), counters=sum(c['counters'] for c in g['creatures']))

scene([('Sidequest: Catch a Fish', 1), ('Grizzly Bears', 3), ('Sol Ring', 1), ('Glacial Fortress', 1), ('Forest', 40)], campsite, turn=1)
check('Cooking Campsite has no land types, and a land that looks for types can come in after it', seen['types'] == set(), seen)
check('its counters cost its Food, and the land stays', seen['camp'] and seen['counters'] == 3, seen)
print('FAILURES:', fails or 'none')
