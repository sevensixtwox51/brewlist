import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Infinite Guideline Station', 1), ('Island', 3)], 'Tyrox, Saurid Tyrant')
station = next(x for x in cards_ if x['name'] == 'Infinite Guideline Station')['profile']
check('the Station makes a Robot for each multicolored permanent', any((s.get('token_scale') or {}).get('count') == 'perm:multicolored permanent' for s in station['etb_special']), station['etb_special'] and [s.get('token_scale') for s in station['etb_special']])
check('and draws a card for each multicolored permanent when it attacks', any(a.get('draw_per') == ('perm', 'multicolored permanent') for a in station['on_attack']), [a.get('draw_per') for a in station['on_attack']])
print('FAILURES:', fails or 'none')
