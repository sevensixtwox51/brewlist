import os, sys, random
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def getc(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)
def hive_of(name):
    c = getc(name)
    return (c.get('profile') or c.get('body_profile') or {}).get('hive', {})

for name, key in (('Urza, Lord High Artificer', 'k_urza'), ('Tomik, Izzet Sparkmage', 'k_tomik'), ('Twinflame Tyrant', 'k_twin'), ('Thrakkus the Butcher', 'k_thrakkus'),
                  ('The Ur-Dragon', 'k_urdragon'), ('War Effort', 'k_wareffort'), ('Tinybones, Pocket Nuisance', 'k_tinybones'), ('Titanbones, Towering Heart', 'k_titan'),
                  ('Way of the Mentor', 'k_mentorway'), ('Torgal, A Fine Hound', 'k_torgal'), ('Squall, SeeD Mercenary', 'k_squall'), ('The Lord of Pain', 'k_lordpain')):
    check(f'{name} is read', bool(hive_of(name).get(key)), hive_of(name))

# in games
def hurt(extra, lead='Kenrith, the Returned King', lands=(('Mountain', 30),)):
    deck, cmd, colors, combos, _ = prep([*lands, *extra], lead)
    rng = random.Random(1)
    return sum(t._play(deck, cmd, colors, combos, rng)['damage'] for _ in range(100)) / 100
bolts = [('Lightning Bolt', 30), ('Grizzly Bears', 10)]
plain = hurt(bolts)
twin = hurt([*bolts, ('Twinflame Tyrant', 10)])
check('Twinflame Tyrant: much more damage gets through', twin > plain * 1.3, (twin, plain))
dragons = [('Shivan Dragon', 20)]
gr = (('Mountain', 18), ('Forest', 14))
with_him, without = hurt([*dragons, ('Thrakkus the Butcher', 10)], lands=gr), hurt([*dragons, ('Grizzly Bears', 10)], lands=gr)
check('Thrakkus: his Dragons hit for double', with_him > without, (with_him, without))
with_effort, without = hurt([('Grizzly Bears', 20), ('War Effort', 10)], lands=gr), hurt([('Grizzly Bears', 20), ('Divination', 10)], lands=gr)
check('War Effort: an extra attacker', with_effort > without, (with_effort, without))
print('FAILURES:', fails or 'none')
