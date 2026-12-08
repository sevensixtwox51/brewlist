import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def rules(name):
    return [r for r in profile_of(name)['end_if'] if r['when'] == 'combat']
check('Nasty Little Rabbit: a counter at combat while a power-4 creature is out', any(r['cond'] == ('big', 4) and r['counters'] for r in rules('Nasty Little Rabbit')), rules('Nasty Little Rabbit'))
check('Eshki: a creature and a noncreature spell cast', any(r['cond'] == ('both_kinds', 0) for r in rules('Eshki Dragonclaw')), rules('Eshki Dragonclaw'))
check('Lake-town Toymaker pumps another creature after two draws', any(r['cond'] == ('drew', 2) and r['boost'] == 3 for r in rules('Lake-town Toymaker')), rules('Lake-town Toymaker'))
def counters(with_big, seed):
    cards = [('Nasty Little Rabbit', 4), ('Grizzly Bears', 6), ('Forest', 20)] + ([('Craw Wurm', 6)] if with_big else [('Hill Giant', 6)])
    return max([x[2] for x in peek(cards, None, 8, seed)['perms'] if x[0] == 'Nasty Little Rabbit'] or [0])
big = sum(counters(True, s) for s in range(30)); small = sum(counters(False, s) for s in range(30))
check('the Rabbit grows only with a big creature beside it', big > small, (big, small))
print('FAILURES:', fails or 'none')
