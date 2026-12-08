import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([("Garruk's Uprising", 1), ('Forest', 3)], 'Tyrox, Saurid Tyrant')
card_ = next(c for c in cards_ if c['name'] == "Garruk's Uprising")
check("Garruk's Uprising draws when a power-4 creature is out", card_['draw_if'] == {'cond': ('big', 4), 'net': 1}, card_['draw_if'])
on = instrumented(', left=len(table.library)')
off = instrumented(', left=len(table.library)', swap=('if card.get("draw_if") and times and', 'if False and times and'))
deck_ = [('Forest', 24), ('Craw Wurm', 14), ("Garruk's Uprising", 8)]
def avg(ns):
    return sum(peek(deck_, 'Tyrox, Saurid Tyrant', 9, s, None, ns)['left'] for s in range(60)) / 60
extra = avg(off) - avg(on)
check('so the deck draws more cards than without that line', extra > 0.15, extra)
print('FAILURES:', fails or 'none')
