import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Solemn Simulacrum', 1), ('Swamp', 5)], 'Tyrox, Saurid Tyrant')
check('a land-fetching creature keeps its creature reading', next(c for c in cards_ if c['name'] == 'Solemn Simulacrum')['body_profile']['creature'])
W = instrumented(", bodies=sum(1 for c in creatures if (c.get('card') or {}).get('name') == 'Solemn Simulacrum'), d0=table.drawn, "
                 "slain=[remove_creature(c, 99) for c in list(creatures) if (c.get('card') or {}).get('name') == 'Solemn Simulacrum'], d1=table.drawn")
rs = [peek([('Solemn Simulacrum', 30), ('Swamp', 69)], 'Tyrox, Saurid Tyrant', 6, s, None, W) for s in range(30)]
check('Solemn Simulacrum is a creature on the battlefield', sum(r['bodies'] for r in rs) / 30 > 1, sum(r['bodies'] for r in rs) / 30)
check('and draws a card when it dies', sum(r['d1'] - r['d0'] for r in rs) >= 0.8 * sum(r['bodies'] for r in rs) > 0, (sum(r['d1'] - r['d0'] for r in rs), sum(r['bodies'] for r in rs)))
W2 = instrumented(', gained=life_banked + gained - lost')
base = [('Swamp', 20), ('Gray Merchant of Asphodel', 20), ('Walking Corpse', 10)]
check('Gray Merchant gains what it drains', sum(peek(base, 'Tyrox, Saurid Tyrant', 9, s, None, W2)['gained'] for s in range(20)) > 20 * 3, '')
print('FAILURES:', fails or 'none')
