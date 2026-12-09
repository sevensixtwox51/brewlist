import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('The Ozolith', 1), ('Mountain', 1)])
oz = next(x for x in deck if x['name'] == 'The Ozolith')
check('The Ozolith reads both lines', oz['profile']['ozolith'] and oz['profile']['ozolith_move'], oz['profile']['ozolith'])
W = instrumented(swap=('            max(attackers, key=power_of)["counters"] += ozolith_bank', '            X.append(ozolith_bank)\n            max(attackers, key=power_of)["counters"] += ozolith_bank'))
W['X'] = []
for s_ in range(40):
    peek([('Forest', 16), ('The Ozolith', 4), ('Kalonian Hydra', 8), ('Hill Giant', 4)], 'Yisan, the Wanderer Bard', 12, s_, {'wipe': 6}, W)
check('counters of creatures that died move to a creature at the beginning of combat', W['X'] and max(W['X']) >= 4, W['X'][:5])
print('FAILURES:', fails or 'none')
