import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def rule(name):
    return profile_of(name)['yard_leave']
check('Spirit Mascot grows when cards leave the graveyard', rule('Spirit Mascot') and rule('Spirit Mascot')[0]['counters']['self'] == 1 and not rule('Spirit Mascot')[0]['mine'], rule('Spirit Mascot'))
check('Attuned Hunter only on your turn', rule('Attuned Hunter')[0]['mine'], rule('Attuned Hunter'))
check('Fang draws and loses a life, once each turn', rule("Fang, Fearless l'Cie")[0]['draw'] == 1 and rule("Fang, Fearless l'Cie")[0]['lose'] == 1 and rule("Fang, Fearless l'Cie")[0]['once'], rule("Fang, Fearless l'Cie"))
check('Soul Enervation counts creature cards only', rule('Soul Enervation')[0]['creatures'] and rule('Soul Enervation')[0]['each'] == 1, rule('Soul Enervation'))
check('Teval makes a Zombie Druid', rule('Teval, the Balanced Scale')[0]['tokens'], rule('Teval, the Balanced Scale'))
off = instrumented(swap=('                used_this_turn.add(key) if t["once"] else None\n                apply_effects(t, turn_now, perm["creature"])', '                pass'))
deck = [('Spirit Mascot', 3), ('Eternal Witness', 6), ('Lightning Bolt', 6), ('Grizzly Bears', 6), ('Forest', 9), ('Mountain', 9), ('Plains', 3)]
def grown(n_, seeds=60):
    total = 0
    for s in range(seeds):
        total += sum(p[2] for p in peek(deck, None, 9, s, None, n_)['perms'] if p[0] == 'Spirit Mascot')
    return total / seeds
check('a card regrown from the graveyard grows the Mascot', grown(ns) > grown(off) == 0, (grown(ns), grown(off)))
print('FAILURES:', fails or 'none')
