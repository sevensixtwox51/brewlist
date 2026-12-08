import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def arrivals(name):
    return profile_of(name)['creature_arrivals']
check('Wispdrinker Vampire reacts to a small creature (power 2 or less)', arrivals('Wispdrinker Vampire') and arrivals('Wispdrinker Vampire')[0]['max_power'] == 2 and arrivals('Wispdrinker Vampire')[0]['min_power'] is None, arrivals('Wispdrinker Vampire'))
check('Vicious Clown grows on a small arrival', arrivals('Vicious Clown') and arrivals('Vicious Clown')[0]['pump'] == 2, arrivals('Vicious Clown'))
check('Agents of S.H.I.E.L.D. pumps a lone attacker', any(t.get('alone') and t['alone_pump'] == 1 for t in profile_of('Agents of S.H.I.E.L.D.')['you_attack']), profile_of('Agents of S.H.I.E.L.D.')['you_attack'])
check('Squall gives a lone attacker double strike', any(t.get('alone') and t['double'] for t in profile_of('Squall, SeeD Mercenary')['you_attack']), profile_of('Squall, SeeD Mercenary')['you_attack'])
def drain(name, seeds=60):
    return average([(name, 3), ('Grizzly Bears', 10), ('Plains', 10), ('Swamp', 10)], None, 7, lambda r: r['damage'], games=seeds)
check('small creatures arriving under Wispdrinker Vampire drain', drain('Wispdrinker Vampire') > drain('Grizzly Bears'), (drain('Wispdrinker Vampire'), drain('Grizzly Bears')))
print('FAILURES:', fails or 'none')
