import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Plan for All Outcomes', 1), ('Island', 1)])
plan = next(x for x in deck if x['name'] == 'Plan for All Outcomes')
check('Plan for All Outcomes reads its first-noncreature-spell trigger', [(t_['spell'], t_.get('empower_jace')) for t_ in plan['profile']['on_cast']] == [('your first noncreature spell each turn', 1)], plan['profile']['on_cast'])
W = instrumented(swap=('    def empower_jace(amount: int) -> None:\n', '    def empower_jace(amount: int) -> None:\n        X.append(amount)\n'))
W['X'] = []
for s_ in range(30):
    peek([('Island', 14), ('Plan for All Outcomes', 4), ('Opt', 6), ('Counterspell', 6), ('Hill Giant', 4)], 'Talrand, Sky Summoner', 10, s_, None, W)
check('and the first noncreature spell of a turn empowers Jace, once', len(W['X']) > 0 and set(W['X']) == {1}, (len(W['X']), set(W['X'])))
deck, *_ = prep([('Jace, Reality Sculptor', 1), ('Island', 1)])
jace = next(x for x in deck if x['name'] == 'Jace, Reality Sculptor')
check("Jace, Reality Sculptor's +1 empowers by the Islands", any(a.get('empower_jace') == 'islands' for a in jace['profile']['loyalty']['abilities']), jace['profile']['loyalty'])
print('FAILURES:', fails or 'none')
