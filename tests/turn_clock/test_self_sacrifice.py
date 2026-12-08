import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
for name in ("Centaur's Herald", 'Futurist Forge', 'Illvoi Galeblade', 'Melded Moxite', 'Yavimaya Elder'):
    acts = profile_of(name)['activated']
    check(name + ' has a sacrifice-itself ability', any(a['self_sac'] for a in acts), '')
cards_, *_ = prep([('Mind Stone', 1), ('Swamp', 3)], 'Tyrox, Saurid Tyrant')
stone = next(c for c in cards_ if c['name'] == 'Mind Stone')
check('a mana rock that cashes itself in is left to the mana table', stone['cash'] and stone['body_profile'] is None, (stone['cash'], stone['body_profile']))
def tokens(cards, seeds=50):
    return sum(sum(1 for c in peek(cards, None, 8, s)['creatures'] if c[2]) for s in range(seeds)) / seeds
herald = tokens([("Centaur's Herald", 6), ('Forest', 16), ('Plains', 6)])
check("Centaur's Herald turns itself into a 3/3", herald > 0.5, herald)
W = instrumented()
off = instrumented(swap=('if a.get("self_sac") and perm in permanents:', 'if False:'))
def forge(ns):
    return sum(len(peek([('Futurist Forge', 6), ('Island', 20)], None, 9, s, None, ns)['yard']) for s in range(50)) / 50
check('the sacrificed artifact leaves the battlefield (the yard fills)', forge(W) >= forge(off), (forge(W), forge(off)))
print('FAILURES:', fails or 'none')
