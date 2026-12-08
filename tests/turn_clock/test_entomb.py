import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Entomb', 1), ('Buried Alive', 1), ('Swamp', 3)], 'Tyrox, Saurid Tyrant')
e1, e3 = (next(c for c in cards_ if c['name'] == n)['entomb'] for n in ('Entomb', 'Buried Alive'))
check('Entomb puts one card in the graveyard, Buried Alive three creatures', (e1, e3) == (1, 3), (e1, e3))
W = instrumented(', angler=sum(1 for c in creatures if (c.get("card") or {}).get("name") == "Gurmag Angler")')
base = [('Swamp', 24), ('Gurmag Angler', 8), ('Reanimate', 6)]
def avg(extra):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 5, s, None, W)['angler'] for s in range(60)) / 60
more = avg([('Entomb', 6)]) - avg([('Swamp', 6)])
check('with Reanimate in hand, Entomb gets a big creature to the table sooner', more > 0.1, more)
print('FAILURES:', fails or 'none')
