import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
CMD = 'Kothophed, Soul Hoarder'
deck, cmd, *_ = prep([("Bolas's Citadel", 1), ('Swamp', 1)], CMD)
citadel = next(x for x in deck if x['name'] == "Bolas's Citadel")
p = citadel['profile']
check("Bolas's Citadel reads playing off the top", p['top_play'] is True, p['top_play'])
check('and its ten-permanent drain', p['sac_ten'] == 10 and p['sac_ten_cost'] == 10, (p['sac_ten'], p['sac_ten_cost']))
W = instrumented()
def dmg(extra, seeds=60):
    return sum(peek([('Swamp', 18), ('Hill Giant', 10), ('Gray Merchant of Asphodel', 3), *extra], CMD, 10, s, None, W)['damage'] for s in range(seeds)) / seeds
more, less = dmg([("Bolas's Citadel", 1)]), dmg([('Swamp', 1)])
check("a Bolas's Citadel plays cards off the top and hits harder", more > less, (more, less))
W2 = instrumented(swap=('all(f["life"] <= perm["profile"]["sac_ten"] for f in standing()):\n                deal_each(perm["profile"]["sac_ten"])\n                break', 'True:\n                X.append(fodder)\n                break'))
W2['X'] = []
for s_ in range(40):
    peek([('Swamp', 14), ('Hordeling Outburst', 8), ('Hill Giant', 10), ("Bolas's Citadel", 4)], CMD, 12, s_, None, W2)
check("with ten permanents to give up the drain is reachable", len(W2['X']) > 0 and max(W2['X']) >= 10, (len(W2['X']), W2['X'][:5]))
# and it only fires as a finishing blow: with the opponents at full life it never does
W3 = instrumented(swap=('                deal_each(perm["profile"]["sac_ten"])\n                break', '                X.append(1)\n                deal_each(perm["profile"]["sac_ten"])\n                break'))
W3['X'] = []
for s_ in range(40):
    peek([('Swamp', 14), ('Hordeling Outburst', 8), ('Hill Giant', 10), ("Bolas's Citadel", 4)], CMD, 6, s_, None, W3)
check('it is not used while the opponents are healthy', not W3['X'], len(W3['X']))
print('FAILURES:', fails or 'none')
