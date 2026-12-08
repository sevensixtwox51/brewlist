import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist.mana_sim import _draw_info
def info(text, type_line='Creature - Test'):
    from types import SimpleNamespace
    entry = SimpleNamespace(name='Test', type_line=type_line, mana_cost='{2}{R}')
    return _draw_info(entry, text, '{2}{R}')
got = info('When ~ enters, discard a card, then draw a card.')
check('a rummage discards first, then draws', got and got.get('loot') == 1 and got.get('rummage'), got)
got = info('When ~ enters, discard up to two cards, then draw that many cards.')
check('up to two cards counts as two', got and got.get('loot') == 2 and got.get('rummage'), got)
got = info('When ~ enters, you may discard a card. If you do, draw a card.')
check('"if you do, draw" is the same trade', got and got.get('rummage'), got)
got = info('When ~ enters, draw a card, then discard a card.')
check('a loot keeps its own order', got and got.get('loot') == 1 and not got.get('rummage'), got)
def etb(name):
    return profile_of(name)['etb_special']
check('Coiling Oracle reveals the top card', any(x['reveal_top'] for x in etb('Coiling Oracle')), etb('Coiling Oracle'))
def lands_out(name, seeds=80):
    return average([(name, 6), ('Grizzly Bears', 20), ('Forest', 10), ('Island', 6)], None, 8, lambda r: len(r['lands']), games=seeds)
check('Coiling Oracle puts a land onto the battlefield now and then', lands_out('Coiling Oracle') > lands_out('Grizzly Bears'), (lands_out('Coiling Oracle'), lands_out('Grizzly Bears')))
print('FAILURES:', fails or 'none')
