import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Heraldic Banner', 1), ('Mountain', 1)])
banner = next(x for x in deck if x['name'] == 'Heraldic Banner')
check('Heraldic Banner reads its anthem', banner['body_profile']['color_anthem'] == 1 if banner.get('body_profile') else (banner['profile'] or {}).get('color_anthem') == 1, banner.get('body_profile') and banner['body_profile']['color_anthem'])
W = instrumented()
base = [('Mountain', 20), ('Hill Giant', 14)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 9, s, None, W)['damage'] for s in range(seeds)) / seeds
more, less = dmg([('Heraldic Banner', 4)]), dmg([('Mountain', 4)])
check('and a red deck hits harder with it out', more > less, (more, less))
print('FAILURES:', fails or 'none')
