import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def dig_of(name):
    deck, *_ = prep([(name, 1), ('Island', 1)])
    x = next(c for c in deck if c['name'] == name)
    return [s.get('dig') for s in (x['profile'] or {}).get('etb_special', []) if s.get('dig')]
check('Rosecot Knight looks at six for an artifact or enchantment, or grows', dig_of('Rosecot Knight') == [(6, 'artifact or enchantment', False, True)], dig_of('Rosecot Knight'))
check('Ainok Wayfarer mills three for a land', dig_of('Ainok Wayfarer') == [(3, 'land', True, True)], dig_of('Ainok Wayfarer'))
W = instrumented()
base = [('Plains', 12), ('Island', 10), ('Sol Ring', 4), ('Mind Stone', 4), ('Arcane Signet', 4)]
def hand_plus(extra, seeds=60):
    total = 0
    for s in range(seeds):
        r = peek([*base, *extra], 'Tyrox, Saurid Tyrant', 8, s, None, W)
        total += r['hand'] + len(r['perms'])
    return total / seeds
more, less = hand_plus([('Rosecot Knight', 6)]), hand_plus([('Goblin Piker', 6)])
check('and a Knight finds more artifacts than a plain body does', more > less + 0.3, (more, less))
print('FAILURES:', fails or 'none')
