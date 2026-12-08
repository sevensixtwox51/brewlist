import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
for name in ('Haradrim Spearmaster', 'Riling Dawnbreaker // Signaling Roar', 'Molecular Modifier', 'Markov Waltzer', 'War Machine, Legacy of Iron', 'Halana and Alena, Partners'):
    p = profile_of(name)
    check(name + ' pumps at the beginning of combat', bool(p['combat_pump'] or p['combat_counters']), (p['combat_pump'], p['combat_counters']))
check('a plain creature does not', not profile_of('Grizzly Bears')['combat_pump'], '')
off = instrumented(swap=('for rule in perm["profile"]["combat_pump"]:', 'for rule in []:'))
deck = [('Markov Waltzer', 4), ('Haradrim Spearmaster', 4), ('Juggernaut', 8), ('Mountain', 12), ('Plains', 8)]
def dmg(ns):
    return average(deck, None, 7, lambda r: r['damage']) if ns is None else sum(peek(deck, None, 7, s, None, ns)['damage'] for s in range(200)) / 200
on_ = sum(peek(deck, None, 7, s)['damage'] for s in range(200)) / 200
off_ = dmg(off)
check('the pump at the beginning of combat adds damage', on_ > off_ + 0.5, (on_, off_))
print('FAILURES:', fails or 'none')
