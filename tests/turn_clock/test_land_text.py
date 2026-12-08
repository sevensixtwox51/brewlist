import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# a land's own words say "this land", not "this creature": its enter triggers must be read like any other card's
deck, cmd, *_ = prep([('Surveillance Room', 30), ('Island', 30)], 'Kutzil, Malamet Exemplar')
room = next(c for c in deck if c['name'] == 'Surveillance Room')
lp = room['land_profile']
check('Surveillance Room keeps its surveil as a land profile', bool(lp) and any(x['surveil'] == 1 for x in lp['etb_special']), lp and lp['etb_special'])
print('FAILURES:', fails or 'none')
