import os, sys
import sys, random, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import brewlist_core as core
def gear(name):
    deck, *_ = prep([(name, 1)], 'Krenko, Mob Boss'); return (deck[0]['profile'] or {}).get('equipment')
g = gear('Lightning Greaves'); check('Greaves equip 0', g['equip'] == 0, g['equip'])
g = gear('Swiftfoot Boots'); check('Boots equip 1', g['equip'] == 1, g['equip'])
g = gear('Buster Sword'); check('Buster Sword equip 2, +3', g['equip'] == 2 and g['bonus'] == 3, (g['equip'], g['bonus']))
g = gear('Wrecking Ball Arm'); check('Wrecking Ball Arm 7/7, 3 on a legend else 7', g['base'] == (7, 7) and g['legend'] == 3 and g['equip'] == 7, g)
g = gear('Genji Glove'); check('Genji Glove double strike and its own extra combat', g['double'] and g['combat'] == 'equipped' and g['equip'] == 3, g)
g = gear('Hexplate Wallbreaker'); check('Hexplate gives everyone the extra combat', g and g['combat'] == 'all', g)

ns = instrumented(', table=table_turn, pod=[dict(f) for f in pod], cmdd=cmd_damage, power=[power_of(c) for c in creatures], worn=[(i["on"] is not None and bool(i["on"].get("cmd")), i["on"] is not None) for i in equipment]')
def games(cards, cmd, turns, n=60):
    return [peek(cards, cmd, turns, s, n=ns) for s in range(n)]

# the table, one opponent at a time: a lone big commander needs 21 on each, not 40
big = 'Ghalta, Primal Hunger'     # 12/12 trample, castable off Forests with creatures in play
cards = [('Forest', 60), ('Grizzly Bears', 39)]
runs = games(cards, big, 12)
check('each opponent tracked', all(len(r['pod']) == 3 for r in runs))
def kill_table(cards, cmd, games_=400):
    deck, c, colors, combos, _ = prep(cards, cmd); rng = random.Random(1)
    out = [t._play(deck, c, colors, combos, rng) for _ in range(games_)]
    return (sum(1 for o in out if o['table_turn']) / games_, sum(o['kill_turn'] or 13 for o in out) / games_,
            sum(1 for o in out if o['table_turn'] and o['kill_turn'] and o['table_turn'] < o['kill_turn']))
cards = [('Mountain', 25), ('Plains', 15), ('Swamp', 15), ('Lightning Greaves', 22), ('Buster Sword', 22)]
with21 = kill_table(cards, 'Isshin, Two Heavens as One')
t.COMMANDER_DAMAGE = 10**6; without21 = kill_table(cards, 'Isshin, Two Heavens as One'); t.COMMANDER_DAMAGE = 21
check('21 commander damage speeds the whole table', with21[0] > without21[0] + 0.05, (with21[0], without21[0]))
check('the table never dies before the first opponent', with21[2] == 0 and without21[2] == 0)

# equipment ends up on the commander in a voltron deck, and moves there
cards = [('Mountain', 15), ('Plains', 20), ('Swamp', 15), ('Savannah Lions', 20), ('Buster Sword', 15), ('Short Sword', 14)]
runs = games(cards, 'Isshin, Two Heavens as One', 9)
on_cmd = [x for r in runs for x in r['worn'] if x[1]]
check('voltron gear sits on the commander once it can attack', sum(x[0] for x in on_cmd) / len(on_cmd) > 0.6, round(sum(x[0] for x in on_cmd) / len(on_cmd), 2))
check('moving gear never leaves a power bonus behind', all(max(r['power'] or [0]) <= 3 + 3 * 15 + 14 and min(r['power'] or [0]) >= 0 for r in runs))
# moved, not copied: every Lion without gear is still a 2/1
cards = [('Mountain', 15), ('Plains', 20), ('Swamp', 15), ('Savannah Lions', 35), ('Short Sword', 14)]
runs = games(cards, 'Isshin, Two Heavens as One', 10)
bad = [r for r in runs if sum(r['power']) != sum(2 for _ in r['power']) + sum(1 for x in r['worn'] if x[1]) + (1 if any(p > 2 and p % 1 == 0 for p in []) else 0) and not any(p >= 3 for p in r['power'][:0])]
extra = [sum(r['power']) - 2 * len(r['power']) - sum(1 for x in r['worn'] if x[1]) for r in runs]
check('power totals match what is worn (Isshin is a 3/4: +1 when out)', set(extra) <= {0, 1}, sorted(set(extra)))

# Genji Glove: more commander damage than double strike alone
def mean_kill(cards, cmd='Isshin, Two Heavens as One'):
    return kill_table(cards, cmd)[1]
cards = [('Mountain', 20), ('Plains', 20), ('Swamp', 19), ('Genji Glove', 40)]
a = mean_kill(cards)
saved = t._profile
def no_combat(*args):
    p = saved(*args)
    if p and p.get('equipment'): p['equipment']['combat'] = None
    return p
t._profile = no_combat; b = mean_kill(cards); t._profile = saved
check('Genji Glove extra combat speeds the kill', a < b - 0.2, (a, b))

# Liliana is not counted as mass land denial; Armageddon still is
real, saved_flags = core._commander_spellbook_post, core.bracket_flags_in_index
core.bracket_flags_in_index = lambda *a: None   # as with a database that has no flags: their server is asked
core._commander_spellbook_post = lambda *a: {'bracketTag': 'C', 'cards': [{'card': {'name': n}, 'massLandDenial': True} for n in ('Liliana, Dreadhorde General', 'Armageddon')]}
r = core.estimate_deck_bracket([])['cards']; core._commander_spellbook_post, core.bracket_flags_in_index = real, saved_flags
check('Liliana not mass land denial, Armageddon is', [v['massLandDenial'] for v in r.values()] == [False, True], r)
print('FAILURES:', fails or 'none')
