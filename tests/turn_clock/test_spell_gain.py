import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([('Emerge from the Cocoon', 1), ('Pull from the Grave', 1), ('Swamp', 3)], 'Tyrox, Saurid Tyrant')
gains = {c['name']: c['spell_gain'] for c in cards_ if c['name'] != 'Swamp'}
check('the life a spell gains besides its main effect is read', gains == {'Emerge from the Cocoon': 3, 'Pull from the Grave': 2}, gains)
on = instrumented(', life=life_banked + gained - lost')
off = instrumented(', life=life_banked + gained - lost', swap=('gain_life(card.get("spell_gain", 0))', 'pass'))
deck_ = [('Plains', 12), ('Swamp', 12), ("Stitcher's Supplier", 10), ('Gurmag Angler', 12), ('Emerge from the Cocoon', 8)]
def avg(ns):
    return sum(peek(deck_, 'Tyrox, Saurid Tyrant', 9, s, None, ns)['life'] for s in range(40)) / 40
more = avg(on) - avg(off)
check('and the life comes when it is cast', more > 0.5, more)
print('FAILURES:', fails or 'none')
