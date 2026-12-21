import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
for name in ('Reassembling Skeleton', "Teacher's Pest", 'Blessed Ghoul'):
    check(name + ' comes back from the graveyard', bool(profile_of(name)['yard_return']), '')
check('Blessed Ghoul returns to the hand', profile_of('Blessed Ghoul')['yard_return']['to'] == 'hand', '')
for name in ('Ro Laren, Double Agent', 'Hallway Heckler // Vicious Verse'):
    check(name + ' rummages', any(a['rummage'] for a in profile_of(name)['activated']), '')
KILL = 'for c in yard.still([c for c in yard if (c.get("profile") or {}).get("yard_return")]):'
KILLER = '        for perm in [p for p in permanents if p["card"]["name"] == "Reassembling Skeleton"][:1]:\n            kill_permanent(perm, turn)\n'
on = instrumented(swap=('        ' + KILL, KILLER + '        ' + KILL))
def skeletons(ns):
    return sum(sum(1 for n, *_ in peek([('Reassembling Skeleton', 10), ('Swamp', 20)], None, 9, s, None, ns)['perms'] if n == 'Reassembling Skeleton') for s in range(30)) / 30
never = instrumented(swap=('        ' + KILL, KILLER + '        for c in []:'))
check('a Skeleton killed every turn keeps coming back; without the rule it is gone', skeletons(on) > skeletons(never) + 1, (skeletons(on), skeletons(never)))
print('FAILURES:', fails or 'none')
