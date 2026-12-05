import os, sys
import sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def deals(cards, cmd='Krenko, Mob Boss', turns=8, games=200):
    """Average damage dealt to one opponent by `turns`."""
    return average(cards, cmd, turns, lambda r: r['damage'], games)
def prof(name):
    deck, *_ = prep([(name, 1)], 'Krenko, Mob Boss'); return deck[0]

check('Raid Bombardment read', prof('Raid Bombardment')['profile']['attack_hits'][0]['max_power'] == 2)
check('Pyretic Ritual makes RRR', prof('Pyretic Ritual')['ritual']['makes'] == [{'R'}] * 3)
check("Jeska's Will assumes a hand of 4", len(prof("Jeska's Will")['ritual']['makes']) == 4 and prof("Jeska's Will")['draw'])

# attack triggers: small attackers set Raid Bombardment off, big ones don't
small = [('Mountain', 45), ('Raging Goblin', 54)]
a, b = total(small, 'Krenko, Mob Boss'), total(small[:1] + [('Raging Goblin', 34), ('Raid Bombardment', 20)], 'Krenko, Mob Boss')
d0 = deals([('Mountain', 45), ('Raging Goblin', 34), ('Mind Stone', 20)], 'Ghalta, Primal Hunger')
d1 = deals([('Mountain', 45), ('Raging Goblin', 34), ('Raid Bombardment', 20)], 'Ghalta, Primal Hunger')
check('Raid Bombardment adds damage with 1/1 attackers', d1 > d0 * 1.4, (d0, d1))
big0 = deals([('Mountain', 45), ('Hill Giant', 54)], 'Ghalta, Primal Hunger')
big1 = deals([('Mountain', 45), ('Hill Giant', 34), ('Raid Bombardment', 20)], 'Ghalta, Primal Hunger')
check('Raid Bombardment ignores 3-power attackers', big1 <= big0, (big0, big1))
# ...and under Ojer each of its hits is 4
o = deals([('Mountain', 45), ('Raging Goblin', 34), ('Raid Bombardment', 20)], 'Ojer Axonil, Deepest Might')
o0 = deals([('Mountain', 45), ('Raging Goblin', 34), ('Mind Stone', 20)], 'Ojer Axonil, Deepest Might')
check('Ojer raises Raid Bombardment to 4', o > o0 + (d1 - d0), (o0, o))

# becoming tapped: the Bow pings every opponent when its wearer attacks, not when it has vigilance
bow = deals([('Mountain', 45), ('Raging Goblin', 34), ("Hawkeye's Bow", 20)], 'Ghalta, Primal Hunger')
sword = deals([('Mountain', 45), ('Raging Goblin', 34), ('Short Sword', 20)], 'Ghalta, Primal Hunger')
check("Hawkeye's Bow adds tap damage", bow > sword, (sword, bow))
vig = deals([('Plains', 45), ('Alaborn Grenadier', 34), ("Hawkeye's Bow", 20)], 'Isamaru, Hound of Konda')
vig0 = deals([('Plains', 45), ('Alaborn Grenadier', 34), ('Short Sword', 20)], 'Isamaru, Hound of Konda')
check('vigilance attackers do not become tapped', vig <= vig0 * 1.1, (vig0, vig))

# bites: Pain for All once as it lands, Terror of the Peaks for each other creature
# Pain for All: the bite as it lands, then your own damage coming back at every opponent
pp = prof('Pain for All')['profile']
check('Pain for All bites and reflects', pp['aura_bite'] and pp['reflect'] == 'each', (pp['aura_bite'], pp['reflect']))
POD = instrumented(', pod=[dict(f) for f in pod]')
def table_hurt(cards, cmd='Ghalta, Primal Hunger', turns=8, n=200):
    return round(sum(sum(40 - max(0, f['life']) for f in peek(cards, cmd, turns, seed, n=POD)['pod']) for seed in range(n)) / n, 2)
wall = [('Mountain', 45), ('Hill Giant', 30), ('Pain for All', 12), ('Shock', 12)]
saved = t._profile
def no_reflect(*args):
    p = saved(*args)
    if p and p['reflect']: p['reflect'] = None
    return p
a = table_hurt(wall)
t._profile = no_reflect; b = table_hurt(wall); t._profile = saved
check('burn aimed at the reflecting creature adds damage', a > b + 1, (b, a))
act = [('Mountain', 45), ('Hill Giant', 30), ('Pain for All', 12), ('Blasphemous Act', 12)]
a = table_hurt(act)
t._profile = no_reflect; b = table_hurt(act); t._profile = saved
check('Blasphemous Act through Pain for All is 13 to each', a > b + 4, (b, a))
alone = deals([('Mountain', 45), ('Grizzly Bears', 42), ('Blasphemous Act', 12)], 'Ghalta, Primal Hunger', 10)
none = deals([('Mountain', 45), ('Grizzly Bears', 42), ('Mind Stone', 12)], 'Ghalta, Primal Hunger', 10)
check('without a reflector a sweeper is never cast on your own board', alone >= none * 0.9, (none, alone))
tm = prof('Thunder Magic')['profile']
check('Thunder Magic: the cheap tier hits a creature for 2', tm['creature_burn'] == 2, tm['creature_burn'])
ba = prof('Blasphemous Act')['profile']
check('Blasphemous Act read', ba['sweep']['amount'] == 13 and ba['per_creature_less'], ba['sweep'])
check('Hellhole Flailer can throw itself', prof('Hellhole Flailer')['profile']['fling'] == 4)
check('Whiplash drains per Equipment', prof('Whiplash, Vengeful Engineer')['profile']['gear_drain'])
check('Archon of Cruelty drains on entering too', any(e['one'] == 3 for e in prof('Archon of Cruelty')['profile']['etb_special']))
check('Archon of Cruelty draws its card', prof('Archon of Cruelty')['profile']['on_attack'][0]['draw'] == 1)
check('Splatter Technique still draws without a reflector', not prof('Splatter Technique')['profile'])
peaks = deals([('Mountain', 45), ('Raging Goblin', 24), ('Terror of the Peaks', 30)], 'Ghalta, Primal Hunger', 9)
dragon = deals([('Mountain', 45), ('Raging Goblin', 24), ('Shivan Dragon', 30)], 'Ghalta, Primal Hunger', 9)
check('Terror of the Peaks bites for newcomers', peaks > dragon, (dragon, peaks))
lone = deals([('Mountain', 60), ('Terror of the Peaks', 1), ('Mind Stone', 38)], 'Ghalta, Primal Hunger', 6)
check('Terror of the Peaks does not bite for itself', lone < 6, lone)

# rituals: the commander comes down sooner, and with a watcher they are cast for the trigger
def cast_turn(cards, cmd):
    return average(cards, cmd, 10, lambda r: r['cmd'] or 11)
with_r = cast_turn([('Mountain', 38), ('Pyretic Ritual', 61)], 'Ojer Axonil, Deepest Might')
without = cast_turn([('Mountain', 38), ('Shock', 61)], 'Ojer Axonil, Deepest Might')
check('rituals bring the commander out sooner', with_r < without - 0.3, (without, with_r))
snipe = deals([('Mountain', 40), ('Guttersnipe', 30), ('Pyretic Ritual', 29)], 'Ghalta, Primal Hunger')
no_snipe = deals([('Mountain', 40), ('Guttersnipe', 30), ('Mind Stone', 29)], 'Ghalta, Primal Hunger')
check('spare rituals are cast for Guttersnipe', snipe > no_snipe + 3, (no_snipe, snipe))
dark = cast_turn([('Swamp', 38), ('Dark Ritual', 61)], 'Sheoldred, the Apocalypse')
dark0 = cast_turn([('Swamp', 38), ('Mind Rot', 61)], 'Sheoldred, the Apocalypse')
check('Dark Ritual too', dark < dark0 - 0.3, (dark0, dark))
print('FAILURES:', fails or 'none')
