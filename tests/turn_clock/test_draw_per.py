import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
import brewlist.turn_clock as clock
e = clock._effects_in('draw a card for each artifact you control')
check('a draw that counts your artifacts is read as a count, not one card', e['draw'] == 0 and e['draw_per'] == ('artifacts', 0), (e['draw'], e['draw_per']))
on = instrumented(', left=len(table.library)')
off = instrumented(', left=len(table.library)', swap=('if a.get("draw_per"):', 'if False:'))
deck_ = [('Mountain', 22), ('Sol Ring', 1), ('Mind Stone', 1), ('Arcane Signet', 1), ('Thran Dynamo', 1), ('Memnarch, the Warden', 1), ('Goblin Piker', 8)]
def avg(ns):
    return sum(peek(deck_, 'Memnarch, the Warden', 12, s, None, ns)['left'] for s in range(40)) / 40
more = avg(off) - avg(on)
check('Memnarch draws for its artifacts when it attacks', more > 0.5, more)
print('FAILURES:', fails or 'none')
