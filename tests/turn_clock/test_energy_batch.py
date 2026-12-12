import os, sys, random
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def getc(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)

# energy: got on arrival, paid where an ability says
skyclaw = getc('Thriving Skyclaw')['profile']
check('Thriving Skyclaw: three energy on arrival, three to grow when it attacks', (skyclaw['etb_special'][0]['energy'], skyclaw['on_attack'][0]['energy_price']) == (3, 3), skyclaw['on_attack'])
def counters_on(name, extra=(), lands=(('Mountain', 30),), commander='Kenrith, the Returned King'):
    """The most counters any copy of the card carries, averaged over games of a deck full of it."""
    return average([*lands, (name, 20), *extra], commander, 10, lambda r: max([x[2] for x in r['perms'] if x[0] == name] + [0]), games=40)
grown = counters_on('Thriving Skyclaw')
check('and it does grow', grown > 0.3, grown)

# Hamletback Goliath and Cursed Wombat: counters from arrivals and one more on each
big = counters_on('Hamletback Goliath', [('Grizzly Bears', 20)], (('Mountain', 20), ('Forest', 15)))
check('Hamletback Goliath grows as creatures arrive', big > 1, big)
both = (('Mountain', 20), ('Forest', 8), ('Swamp', 8))
plain = counters_on('Thriving Skyclaw', [('Grizzly Bears', 20)], both)
more = counters_on('Thriving Skyclaw', [('Cursed Wombat', 20)], both)
check('Cursed Wombat adds a counter', more > plain, (more, plain))

# every card of the batch is read into something the games use
for name, key in (('Conduit Goblin', 'etb_special'), ('Cyclops Superconductor', 'death'), ('Electrozoa', 'etb_special'), ('Recruiter of the Guard', 'etb_special'),
                  ('Luminollusk', 'etb_special'), ('Chaos Spewer', 'etb_special'), ('Shrieking Drake', 'etb_special'), ('Gallant Fowlknight', 'etb_special')):
    check(f'{name} is read', bool(getc(name)['profile'][key]), getc(name)['profile'][key])
for name, flag in (('Izzet Generatorium', 'generatorium'), ('Paul Atreides, Ducal Heir', 'paul'), ('Reckless Pyrosurfer', 'pyrosurfer'), ('Territory Culler', 'culler'),
                   ('Kudo, King Among Bears', 'kudo'), ('Boggart Prankster', 'prankster'), ('Pah-Wraith', 'pahwraith'), ('Writhing Chrysalis', 'chrysalis'),
                   ('Gristle Glutton', 'glutton'), ('Safewright Cavalry', 'cavalry'), ('Padishah Emperor Shaddam IV', 'padishah'), ('Baron Vladimir Harkonnen', 'baron'),
                   ('Dawn-Blessed Pennant', 'pennant_back'), ('Nyxborn Unicorn', 'mentor')):
    check(f'{name} is read', bool((getc(name).get('profile') or getc(name).get('body_profile') or {}).get('hive', {}).get(flag)), getc(name))
check('Sneaky Snacker can come back', getc('Sneaky Snacker')['snacker'] is True, getc('Sneaky Snacker'))

# Kudo: the other attackers hit as 2/2s
def hits(lead):
    deck, cmd, colors, combos, _ = prep([('Forest', 20), ('Plains', 20), ('Llanowar Elves', 55)], lead)
    rng = random.Random(1)
    return sum(t._play(deck, cmd, colors, combos, rng)['damage'] for _ in range(100)) / 100
with_kudo, without = hits('Kudo, King Among Bears'), hits("Trostani, Selesnya's Voice")
check('Kudo makes small creatures hit harder', with_kudo > without, (with_kudo, without))
print('FAILURES:', fails or 'none')
