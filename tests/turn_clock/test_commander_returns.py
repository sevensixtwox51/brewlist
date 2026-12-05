import os, sys
import sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# Ovika: a four-mana noncreature spell leaves four goblins
cards = [('Island', 33), ('Mountain', 33), ('Lava Axe', 33)]
r = peek(cards, 'Ovika, Enigma Goliath', 12)
check('Ovika makes goblins per mana value', sum(1 for p, s, *_ in r['creatures'] if 'Goblin' in s) >= 5, len(r['creatures']))

# Ojer: dies to removal, becomes a red land, is not recast
cards = [('Mountain', 70), ('Hill Giant', 29)]
r = peek(cards, 'Ojer Axonil, Deepest Might // Temple of Power', 9, scenario={'cmd': 2})
check('Ojer stays gone as a land', r['cmd'] and r['tax'] == 0 and not any('Ojer' in p[0] for p in r['perms']), (r['cmd'], r['tax'], len(r['lands'])))

# Scarab God: returns to hand, recast with no tax
cards = [('Island', 35), ('Swamp', 35), ('Walking Corpse', 29)]
r = peek(cards, 'The Scarab God', 12, scenario={'cmd': 1})
check('Scarab God comes back from hand', r['tax'] == 0 and any('Scarab' in p[0] for p in r['perms']), (r['tax'], r['perms'][:3]))
r = peek(cards, 'The Scarab God', 12, scenario={'wipe': 8})
check('raised creature is a 4/4 zombie token', any(p == 4 and 'Zombie' in s and tok for p, s, tok, _ in r['creatures']), r['creatures'])

# Avacyn: a wipe changes nothing for nontoken creatures
cards = [('Swamp', 60), ('Walking Corpse', 39)]
r = peek(cards, 'Avacyn, Angel of Horror', 12, scenario={'wipe': 11})
check('Avacyn brings everything back after a wipe', len(r['creatures']) >= 3 and not r['yard'] and any('Avacyn' in p[0] for p in r['perms']), (r['creatures'], r['yard'], r['tax']))

# Miirym: each dragon arrives twice, the copy does not copy again
cards = [('Command Tower', 60), ('Island', 15), ('Shivan Dragon', 24)]
r = peek(cards, 'Miirym, Sentinel Wyrm', 11)
real = sum(1 for p, s, tok, _ in r['creatures'] if 'Dragon' in s and not tok and 'Spirit' not in s)
copied = sum(1 for p, s, tok, _ in r['creatures'] if 'Dragon' in s and tok)
check('Miirym copies dragons once', 0 < copied <= real, (real, copied))

# Cloud: the equipment jumps to him, draws on attack
cards = [('Mountain', 25), ('Forest', 25), ('Plains', 25), ('Short Sword', 24)]
r = peek(cards, 'Cloud, Ex-SOLDIER', 7)
check('Cloud picks up an equipment', any(p >= 5 and 'Soldier' in s for p, s, *_ in r['creatures']), r['creatures'])
a = average(cards, 'Cloud, Ex-SOLDIER', 8, lambda r: r['hand'])
import re
saved = t._EQUIPPED_DRAW_RE; t._EQUIPPED_DRAW_RE = re.compile('never matches')
b = average(cards, 'Cloud, Ex-SOLDIER', 8, lambda r: r['hand'])
t._EQUIPPED_DRAW_RE = saved
check("Cloud draws nothing extra without more equipped attackers", abs(a - b) < 0.2, (a, b))
ns = instrumented()

# Tam: WUBRG proliferate needs colors and walkers
p = profile_of('Tam, the Possibility')
check('Tam ability costs all five colors', p['activated'][0]['pips'] == {c: 1 for c in 'WUBRG'})
cards = [('Command Tower', 60), ("Elspeth, Sun's Champion", 20), ('Jace Beleren', 19)]
r = peek(cards, 'Tam, the Possibility', 11)
check('Tam proliferates loyalty', r['loyalty'] and max(r['loyalty']) > 8, r['loyalty'])

# Great Goblin: a goblin dying draws
d = profile_of('The Great Goblin')['death'][0]
check('Great Goblin multi-type death', d['type'] == 'goblin|orc|army' and d['draw'] == 1)

print('FAILURES:', fails or 'none')
