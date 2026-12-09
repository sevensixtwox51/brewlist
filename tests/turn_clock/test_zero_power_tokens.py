import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
check('a 0/1 token is read as a creature token', t._tokens_in('{1}{r}, {t}: create a 0/1 red kobold creature token named kobolds of ~.') == (1, 0, frozenset({'Kobold'}), False, 1, frozenset()), t._tokens_in('{1}{r}, {t}: create a 0/1 red kobold creature token named kobolds of ~.'))
check('and a 0/0 one still is not', t._tokens_in('create a 0/0 green fractal creature token.') is None, None)
W = instrumented()
r = peek([('Mountain', 14), ('Kher Keep', 24)], 'Tyrox, Saurid Tyrant', 10, 5, None, W)
bodies = [c for c in r['creatures'] if c[0] == 0] if r.get('creatures') else None
check('Kher Keep fills the board with Kobolds', bodies is not None and len(bodies) >= 2, r.get('creatures'))
print('FAILURES:', fails or 'none')
