import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def own(name):
    return profile_of(name)['cast_self']
check('Desolation Twin makes a 10/10 when cast', own('Desolation Twin') and own('Desolation Twin')[0]['tokens'], own('Desolation Twin'))
check('Abundant Maw drains 3 when cast', own('Abundant Maw') and own('Abundant Maw')[0]['one'] == 3 and own('Abundant Maw')[0]['gain'] == 3, own('Abundant Maw'))
check('Kozilek draws up to seven', own('Kozilek, the Great Distortion') and own('Kozilek, the Great Distortion')[0]['fill_hand'] == 7, own('Kozilek, the Great Distortion'))
off = instrumented(swap=('for t in (card.get("profile") or {}).get("cast_self", []):  # "When you cast ~, ..."\n            apply_effects(t, turn, None)', 'pass'))
def damage(ns_, seeds=60):
    return sum(peek([('Abundant Maw', 4), ('Swamp', 24), ('Grizzly Bears', 8)], None, 9, s, None, ns_)['damage'] for s in range(seeds)) / seeds
check('the drain on casting Abundant Maw reaches the opponent', damage(ns) > damage(off), (damage(ns), damage(off)))
print('FAILURES:', fails or 'none')
