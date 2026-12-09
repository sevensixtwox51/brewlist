import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([("Wizard's Staff", 1), ('Hanweir Garrison', 1), ('Mountain', 1)])
staff = next(x for x in deck if x['name'] == "Wizard's Staff")
check("Wizard's Staff reads its doubling", staff['profile']['equipment']['trigger_double'], staff['profile']['equipment'])
garrison = next(x for x in deck if x['name'] == 'Hanweir Garrison')
check('Hanweir Garrison has an attack trigger', garrison['profile']['on_attack'], garrison['profile'])
W = instrumented(swap=('(1 + extra_triggers("attack") + staffed(perm["creature"]))', '(1 + extra_triggers("attack") + staffed(perm["creature"]) + (X.append(staffed(perm["creature"])) or 0))'))
W['X'] = []
for s_ in range(30):
    peek([('Mountain', 12), ('Island', 8), ('Hanweir Garrison', 6), ('Hill Giant', 6), ("Wizard's Staff", 4)], 'Tyrox, Saurid Tyrant', 10, s_, None, W)
check("a Wizard's Staff worn by an attacker with a trigger doubles that trigger", any(x == 1 for x in W['X']), sorted(set(W['X'])))
check('and nothing is doubled for one that is not wearing it', 0 in W['X'], sorted(set(W['X'])))
print('FAILURES:', fails or 'none')
