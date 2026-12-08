import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
import brewlist.turn_clock as clock
tok = clock._tokens_in('at the beginning of your end step, create a 0/0 colorless construct artifact creature token with "this token gets +1/+1 for each artifact you control."')
check('a 0/0 Construct that grows with your artifacts is read as a token', tok and 'cda:artifacts' in tok[5], tok)
W = instrumented(', constructs=[power_of(c) for c in creatures if "Construct" in c["subtypes"]]')
rs = [peek([('Island', 8), ('Plains', 7), ('Swamp', 7), ('Sol Ring', 1), ('Mind Stone', 1), ('Arcane Signet', 1), ('Thran Dynamo', 1), ('Goblin Piker', 5)], 'Urza, Chief Artificer', 12, s, None, W) for s in range(30)]
many = sum(len(r['constructs']) for r in rs) / 30
check('Urza makes a Construct at each end step', many >= 3, many)
big = sum(max(r['constructs'], default=0) for r in rs) / 30
check('and they are as big as the artifacts you control', big >= 3, big)
print('FAILURES:', fails or 'none')
