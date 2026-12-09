import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
check('Halflingcycling names its type, not a land', t._cycling_of('Halflingcycling {4}') == {'cost': 4, 'land': None, 'x': False, 'pips': {}, 'type': 'halfling'}, t._cycling_of('Halflingcycling {4}'))
check('Wizardcycling too', t._cycling_of('Wizardcycling {2}')['type'] == 'wizard', t._cycling_of('Wizardcycling {2}'))
check('and landcycling is unchanged', t._cycling_of('Basic landcycling {1}') == {'cost': 1, 'land': 'basic', 'x': False, 'pips': {}}, t._cycling_of('Basic landcycling {1}'))
check('plain cycling too', t._cycling_of('Cycling {2}') == {'cost': 2, 'land': None, 'x': False, 'pips': {}}, t._cycling_of('Cycling {2}'))
print('FAILURES:', fails or 'none')
