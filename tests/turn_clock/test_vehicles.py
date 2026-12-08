import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# a Vehicle is read with its own size, and crewed by creatures that tap for it
copter = prep([("Smuggler's Copter", 1), ('Island', 1)])[0][0]['profile']
check("Smuggler's Copter: crew 1, 3/3 flying", (copter['crew'], copter['power'], copter['toughness']) == (1, 3, 3) and 'flying' in copter['keywords'], copter['crew'])
check('and it is not a creature until crewed', not copter['creature'], copter['creature'])

ns2 = instrumented(', crewed=[(v["card"]["name"], v.get("crews", 0)) for v in vehicles], yard_n=len(creatures)')
LANDS = [('Mountain', 22)]
CREWS = [('Llanowar Elves', 1), ('Grizzly Bears', 1), ('Runeclaw Bear', 1), ('Savannah Lions', 1), ('Goblin Piker', 1), ('Hill Giant', 1)]
def crewed_in(extra, seeds=40, turns=8):
    """(games where the Copter was cast, games where it was crewed)"""
    cast = hits = 0
    for seed in range(seeds):
        got = [w for name, w in peek(CREWS + LANDS + extra, None, turns, seed, n=ns2)['crewed'] if name == "Smuggler's Copter"]
        cast += bool(got)
        hits += any(w for w in got)
    return cast, hits
cast, hits = crewed_in([("Smuggler's Copter", 1)])
check('once cast, with creatures to tap, the Copter is crewed in nearly every game', cast >= 8 and hits >= 0.8 * cast, (cast, hits))
alone = 0
for seed in range(20):
    got = peek([("Smuggler's Copter", 1)] + LANDS, None, 8, seed, n=ns2)
    alone += any(when for _, when in got['crewed'])
check('with no creature at all it never is', alone == 0, alone)

# it is out of the creature count when nobody crews it
got = peek([("Smuggler's Copter", 1)] + LANDS, None, 8, 1, n=ns2)
check('an uncrewed Vehicle is not in the creature list', got['yard_n'] == 0, got['yard_n'])

# a Vehicle that is bigger than its crew adds damage: the same deck deals more with it than without
def damage(extra, seeds=60, turns=7):
    return sum(peek(CREWS + LANDS + extra, None, turns, seed, n=ns2)['damage'] for seed in range(seeds)) / seeds
more = damage([("Smuggler's Copter", 1)])
base = damage([('Mountain', 1)])
check('crewing adds damage over a land in that slot', more > base, (round(more, 1), round(base, 1)))

# a Spacecraft is charged by tapping creatures (new arrivals first) and is a creature once it holds enough counters
ship = profile_of('Exploration Broodship')
check('Exploration Broodship: station 8, a 4/4 once charged', (ship['station'], ship['power'], ship['toughness']) == (8, 4, 4), (ship['station'], ship['power']))
ns4 = instrumented(', ships=[c["card"]["name"] for c in creatures if c.get("card") and "Spacecraft" in c["card"].get("type_line", "")], charging=[(v["card"]["name"], v["charge"]) for v in vehicles]')
BIG = [('Grizzly Bears', 1), ('Runeclaw Bear', 1), ('Craw Wurm', 1), ('Trained Armodon', 1), ('Kalonian Tusker', 1), ('Elvish Mystic', 1), ('Fyndhorn Elves', 1), ('Llanowar Elves', 1)]
FOREST = [('Forest', 22)]
made = 0
for seed in range(40):
    got = peek(BIG + FOREST + [('Exploration Broodship', 1)], None, 9, seed, n=ns4)
    made += bool(got['ships'])
check('with creatures to charge it, the Broodship becomes a creature in some games', made >= 5, made)
none = sum(bool(peek([('Exploration Broodship', 1)] + FOREST, None, 9, seed, n=ns4)['ships']) for seed in range(15))
check('with no creature it never does', none == 0, none)
print('FAILURES:', fails or 'none')
