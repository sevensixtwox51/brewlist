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
check('Halana and Alena: the creature it picks gains haste', profile_of('Halana and Alena, Partners')['combat_counters'] == 'haste', profile_of('Halana and Alena, Partners')['combat_counters'])
no_haste = instrumented(swap=('                    if chosen["ready"] > turn and not any(chosen is a for a in attackers):', '                    if False:'))
hdeck = [('Halana and Alena, Partners', 3), ('Grizzly Bears', 14), ('Mountain', 10), ('Forest', 10)]
def hdmg(n_):
    return sum(peek(hdeck, None, 6, s, None, n_)['damage'] for s in range(200)) / 200
check('haste from Halana and Alena lets a new creature swing at once', hdmg(ns) > hdmg(no_haste), (hdmg(ns), hdmg(no_haste)))
print('FAILURES:', fails or 'none')
