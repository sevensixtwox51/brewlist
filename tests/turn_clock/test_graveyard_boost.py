import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def rules(name):
    return profile_of(name)['self_boost']
k = rules('Killmonger, Scourge of Wakanda')
check('Killmonger grows with two creature cards in the graveyard', k and k[0]['cond']['kind'] == 'count' and k[0]['cond']['n'] == 2 and k[0]['cond']['term']['yard'] and k[0]['a'] == 2 and k[0]['b'] == 1, k)
g = rules('Ghitu Lavarunner')
check('Lavarunner counts instants and sorceries', g and set(g[0]['cond']['term']['words']) == {'instant', 'sorcery'}, g)
print('FAILURES:', fails or 'none')
