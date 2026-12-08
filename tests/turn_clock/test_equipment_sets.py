import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
check("Paladin's Shield is gear (a toughness bonus counts)", bool(profile_of("Paladin's Shield")['equipment']) and profile_of("Paladin's Shield")['equipment']['attach_free'], '')
check('Coral Sword attaches itself even with the first strike rider', profile_of('Coral Sword')['equipment']['attach_free'], '')
check('Super Suit too, with the untap', profile_of('Super Suit')['equipment']['attach_free'], '')
print('FAILURES:', fails or 'none')
