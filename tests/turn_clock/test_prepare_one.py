import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Hexhaven Dueling Arena', 1), ('Swamp', 1)])
arena = next(x for x in deck if x['name'] == 'Hexhaven Dueling Arena')
acts = arena['land_profile']['activated']
check('Hexhaven Dueling Arena reads both prepare abilities', len(acts) == 2 and all(a.get('prepare_one') for a in acts), [a.get('prepare_one') for a in acts])
W = instrumented(swap=('                best["prepared"] = True', '                best["prepared"] = True\n                X.append(turn)'))
W['X'] = []
for s_ in range(40):
    peek([('Swamp', 12), ('Hexhaven Dueling Arena', 4), ('Emeritus of Woe // Demonic Tutor', 10), ('Hill Giant', 8)], 'Kothophed, Soul Hoarder', 12, s_, None, W)
check('an Arena makes a creature prepared in some games', len(W['X']) > 0, len(W['X']))
print('FAILURES:', fails or 'none')
