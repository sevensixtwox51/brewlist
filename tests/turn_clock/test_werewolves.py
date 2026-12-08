import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
name = 'Huntmaster of the Fells'
p = profile_of(name)
check('a werewolf that turns over when no spells were cast', p and p['transform'] == {'quiet': True}, p and p['transform'])
turned = 0
for seed in range(40):
    cs = peek([(name, 6), ('Forest', 8), ('Mountain', 8), ('Plains', 8), ('Juggernaut', 10)], None, 8, seed=seed)['creatures']
    turned += any(power == 4 and 'Werewolf' in kinds for power, kinds, *_ in cs)
check('by turn 8 the Huntmaster has turned into the 4/4 Ravager in most games it was cast', turned > 15, turned)
print('FAILURES:', fails or 'none')
