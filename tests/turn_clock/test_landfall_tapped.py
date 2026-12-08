import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
check('Glacier Godmaw gives the team +1/+1 on landfall', any(t.get('team_temp') == 1 for t in profile_of('Glacier Godmaw')['landfall']), profile_of('Glacier Godmaw')['landfall'])
check('Gladiolus pumps another creature by 2', any(t['target_pump'] == 2 for t in profile_of('Gladiolus Amicitia')['landfall']), profile_of('Gladiolus Amicitia')['landfall'])
check('Mossborn Hydra doubles its counters on landfall', any(t['double_counters'] for t in profile_of('Mossborn Hydra')['landfall']), profile_of('Mossborn Hydra')['landfall'])
check('Basking Broodscale makes a Spawn when it grows', profile_of('Basking Broodscale')['on_self_counters'] and profile_of('Basking Broodscale')['on_self_counters'][0]['spawn'] == 1, profile_of('Basking Broodscale')['on_self_counters'])
check('Mechan Navigator loots when it becomes tapped (attacks)', any(t['draw'] == 1 and t['discard'] == 1 for t in profile_of('Mechan Navigator')['on_attack']), profile_of('Mechan Navigator')['on_attack'])
def counters(name, seeds=40):
    return sum(max([x[2] for x in peek([(name, 4), ('Forest', 24), ('Grizzly Bears', 4)], None, 9, s)['perms'] if x[0] == name] or [0]) for s in range(seeds)) / seeds
check('the Hydra grows far past a plain counter creature', counters('Mossborn Hydra') > counters('Sagu Archer'), (counters('Mossborn Hydra'), counters('Sagu Archer')))
off = instrumented(swap=('for c in creatures if a.get("team_temp") else ():', 'for c in ():'))
def damage(ns_, seeds=60):
    return sum(peek([('Glacier Godmaw', 6), ('Forest', 26), ('Grizzly Bears', 6)], None, 9, s, None, ns_)['damage'] for s in range(seeds)) / seeds
check('landfall pumps hit harder under Glacier Godmaw than with the pump switched off', damage(ns) > damage(off), (damage(ns), damage(off)))
print('FAILURES:', fails or 'none')
