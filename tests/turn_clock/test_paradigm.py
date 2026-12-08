import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
W = instrumented(', library=len(table.library), life=life_banked + gained - lost')
def avg(cards, turns, key, seeds=80):
    return sum(key(peek(cards, 'Tyrox, Saurid Tyrant', turns, s, None, W)) for s in range(seeds)) / seeds
base = [('Island', 30), ('Mountain', 30)]
once = [*base, ('Decorum Dissertation', 1)]
nothing = [*base, ('Island', 1)]
drawn = avg(nothing, 12, lambda r: r['library']) - avg(once, 12, lambda r: r['library'])
check('a Paradigm spell keeps drawing: far more than the two cards of one cast', drawn > 3, drawn)
paid = avg(nothing, 12, lambda r: r['life']) - avg(once, 12, lambda r: r['life'])
check('and it keeps costing 2 life each time', paid > 3, paid)
print('FAILURES:', fails or 'none')
