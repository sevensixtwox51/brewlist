import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
for name in ('Trestle Troll', 'Grim Roustabout', 'Selesnya Sentry', 'Rakdos Ringleader'):
    check(name + ' can regenerate', bool(profile_of(name)['regenerate']), profile_of(name)['regenerate'])
check('a plain creature cannot', profile_of('Grizzly Bears')['regenerate'] is None, '')
W = instrumented(', dmg=damage')
off = instrumented(', dmg=damage', swap=('if regen and (paid := _pay(sources, regen["pips"], regen["mana"])) is not None:', 'if False:'))
def board(ns, games=80):
    ns['BLOCKS'] = True
    return sum(len(peek([('Grim Roustabout', 8), ('Swamp', 14), ('Plains', 6)], 'Teysa Karlov', 9, s, None, n=ns)['creatures']) for s in range(games)) / games
check('regenerating keeps more creatures alive through blocks', board(W) > board(off), (board(W), board(off)))
print('FAILURES:', fails or 'none')
