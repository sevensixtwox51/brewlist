import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
check('Baseball Bat attaches itself on entering', (profile_of('Baseball Bat') or {}).get('equipment', {}).get('attach_free') is True, (profile_of('Baseball Bat') or {}).get('equipment'))
check('Bonesplitter does not', (profile_of('Bonesplitter') or {}).get('equipment', {}).get('attach_free') is False, '')
import copy
ns2 = instrumented(extra=', gear=[(i["on"] is not None) for i in equipment]')
def worn(attach_free, games=60):
    count = 0
    for seed in range(games):
        deck, cmd, colors, combos, _ = prep([('Baseball Bat', 4), ('Plains', 9), ('Forest', 8), ('Juggernaut', 19)])
        if not attach_free:
            deck = copy.deepcopy(deck)
            for x in deck:
                if x['name'] == 'Baseball Bat':
                    x['profile']['equipment']['attach_free'] = False
        ns2['MAX_TURN'] = 6
        ns2['PEEK'].clear()
        ns2['_play'](deck, cmd, colors, combos, random.Random(seed), None)
        count += sum(ns2['PEEK'].get('gear', []))
    return count
free, paid = worn(True), worn(False)
check('an Equipment that attaches itself on entering is worn more often than one waiting for its equip cost', free > paid, (free, paid))
print('FAILURES:', fails or 'none')
