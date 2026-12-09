import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def variants_of(name):
    deck, cmd, *_ = prep([(name, 1), ('Island', 1)])
    return {v['variant']: v for v in next(x for x in deck if x['name'] == name).get('variants') or ()}
v = variants_of('Elvish Dreadlord').get('encore')
check('Elvish Dreadlord has an encore version', v is not None, variants_of('Elvish Dreadlord').keys())
check('which is hasty and sacrificed at the end step', v and v['profile']['haste'] and v['profile']['fleeting'] == 'dies', v and (v['profile']['haste'], v['profile']['fleeting']))
check('and costs its encore price', v and v['mv'] == 7, v and v['mv'])
check('a card without encore has none', 'encore' not in variants_of('Juggernaut'), '')
# a deck that loots its big creatures away pays the encore price from the graveyard
ns3 = instrumented(swap=("            yard.remove(c)\n            for _ in range(max(1, opponents) if v[\"variant\"] == \"encore\" else 1):", "            ENCORES.append(1)\n            yard.remove(c)\n            for _ in range(max(1, opponents) if v[\"variant\"] == \"encore\" else 1):"))
ns3['ENCORES'] = []
deck, cmd, colors, combos, _ = prep([('Elvish Dreadlord', 8), ('Faithless Looting', 8), ('Swamp', 20), ('Hill Giant', 4)])
ns3['MAX_TURN'] = 12
for seed in range(60):
    ns3['_play'](deck, cmd, colors, combos, random.Random(seed), None)
check('encores are paid for from the graveyard', len(ns3['ENCORES']) > 5, len(ns3['ENCORES']))
print('FAILURES:', fails or 'none')
