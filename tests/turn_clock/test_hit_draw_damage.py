import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
on = instrumented(', left=len(table.library)')
off = instrumented(', left=len(table.library)', swap=('if rule.get("draw_damage"):', 'if False:'))
deck_ = [('Island', 22), ('Starwinder', 3), ('Merfolk of the Pearl Trident', 10), ('Looter il-Kor', 6)]
def avg(ns):
    return sum(peek(deck_, 'Tyrox, Saurid Tyrant', 10, s, None, ns)['left'] for s in range(40)) / 40
more = avg(off) - avg(on)
check('Starwinder draws a card for each point of combat damage its team deals', more > 1, more)
print('FAILURES:', fails or 'none')
