import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Expressive Iteration', 1), ('Island', 1)])
spell_card = next(x for x in deck if x['name'] == 'Expressive Iteration')
check('Expressive Iteration looks at three and keeps two', ((spell_card.get('draw') or {}).get('dig') or {}).get('n') == 3 and spell_card['draw']['dig']['take'] == 2, spell_card.get('draw'))
print('FAILURES:', fails or 'none')
