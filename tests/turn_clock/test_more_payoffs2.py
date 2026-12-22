import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# Fervent Charge, Myr Battlesphere, Giant Adephage, Tifa Lockhart, Mightform Harmonizer, Commissar Severina Raine, Court of Ire,
# Persistent Constrictor, Wound Reflection, Edric, Marcus, Rakish Heir

def run(names, look, turn=3, setup=None, extra=(), at=None):
    """`look(game)` at the start of turn `at` (default the next one), after `names` went out on `turn` and `setup(game)` ran."""
    at = at or turn + 1
    seen = {}
    def stage(g, now):
        if now == turn:
            for n in names:
                enter(g, n)
            if setup:
                setup(g)
            if at == turn:
                seen['v'] = look(g)
        if now == at and at != turn and 'v' not in seen:
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(x, 1) for x in list(names) + list(extra)] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['v']

hurt = lambda g: g['damage']
library = lambda g: len(g['table'].library)

charge = run(['Fervent Charge', 'Craw Wurm', 'Grizzly Bears'], hurt)
plain = run(['Rest in Peace', 'Craw Wurm', 'Grizzly Bears'], hurt)
check('Fervent Charge gives every attacker +2/+2', charge - plain == 4, (charge, plain))

def myr(g):
    return sum(1 for c in g['creatures'] if 'Myr' in c['subtypes'])
sphere = run(['Myr Battlesphere'], hurt, setup=lambda g: [c.update(ready=4) for c in g['creatures'] if c['token']])  # the four Myr just arrived and stay home
check('Myr Battlesphere taps its idle Myr for power and damage', sphere == 4 + 4 + 4, sphere)  # its 4 power, +4, and 4 damage

def adephage(g):
    return sum(1 for c in g['creatures'] if 'Insect' in c['subtypes'])
copies = run(['Giant Adephage'], adephage)
check('Giant Adephage makes a copy of itself when it hits', copies == 2, copies)

def land_power(name):
    def look(g):
        c = next(c for c in g['creatures'] if (c.get('card') or {}).get('name') == name)
        before = g['power_of'](c)
        g['land_entered'](3)
        return before, g['power_of'](c)
    return look
tifa = run(['Tifa Lockhart'], land_power('Tifa Lockhart'), at=3)
check('Tifa Lockhart doubles its power when a land enters', tifa[1] == 2 * tifa[0], tifa)
harm = run(['Mightform Harmonizer', 'Craw Wurm'], land_power('Craw Wurm'), at=3)
check('Mightform Harmonizer doubles the biggest creature when a land enters', harm[1] == 2 * harm[0], harm)

commissar = run(['Commissar Severina Raine', 'Craw Wurm', 'Grizzly Bears'], hurt)
no_commissar = run(['Rest in Peace', 'Craw Wurm', 'Grizzly Bears'], hurt)
check('Commissar Severina Raine costs each opponent a life for each other attacker', commissar - no_commissar == 2 + 2, (commissar, no_commissar))  # its own 2, and a life for each of the two others

court = prep([('Court of Ire', 1)], 'Krenko, Mob Boss')[0][0]['profile']['end_if']
check('Court of Ire reads as upkeep burn that grows with the monarchy and nothing else', court and court[0]['monarch_burn'] == (2, 7) and not court[0]['one'], court and court[0]['monarch_burn'])
const = prep([('Persistent Constrictor', 1)], 'Krenko, Mob Boss')[0][0]['profile']
check('Persistent Constrictor costs each opponent a life every upkeep', const['opp_upkeep'] == 1, const['opp_upkeep'])
wound = prep([('Wound Reflection', 1)], 'Krenko, Mob Boss')[0][0]['profile']
check('Wound Reflection doubles their losses each end step', wound['end_double'], wound['end_double'])

edric = run(['Edric, Spymaster of Trest'], library)
bare = run(['Rest in Peace'], library)
check('Edric draws when a creature connects', edric < bare, (edric, bare))

def marked(g):
    for c in g['creatures']:
        c['counters'] = 1 if c['power'] == 6 else 0
def marcus_look(g):
    return library(g), sorted(c['counters'] for c in g['creatures'])
marcus = run(['Marcus, Mutant Mayor', 'Craw Wurm'], marcus_look, setup=marked)
check('Marcus draws for a creature with a counter and gives one to a creature without', marcus[1].count(1) >= 1 and sum(marcus[1]) >= 2, marcus)

heir = run(['Rakish Heir', 'Goblin Piker'], lambda g: sorted((c['counters'], 'Vampire' in c['subtypes']) for c in g['creatures']))
check('Rakish Heir grows a Vampire that connects, not other creatures', (1, True) in heir and (1, False) not in heir, heir)
print('FAILURES:', fails or 'none')
