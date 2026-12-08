import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import duel, brewlist_core as core
def answer(name):
    index = core.gameplay_data_in_index()[core.normalize_name(name)]
    return duel.read_answer(name, index['type_line'], index['oracle_text'], index.get('mana_cost') or '')
check('Toxic Deluge: pay X life', (answer('Toxic Deluge') or {}).get('extra_cost', {}).get('life') == 'x', answer('Toxic Deluge'))
check('Lash of the Balrog: a creature, or {4} instead', (answer('Lash of the Balrog') or {}).get('extra_cost', {}).get('or_pay') == 4, answer('Lash of the Balrog'))
check('Caustic Exhale: a Dragon, or {1} more', (answer('Caustic Exhale') or {}).get('extra_cost', {}).get('or_pay') == 1, answer('Caustic Exhale'))
check('Angelic Purge: sacrifice a permanent', (answer('Angelic Purge') or {}).get('extra_cost', {}).get('sacrifice') == 'permanent', answer('Angelic Purge'))
check('a plain removal spell has no extra price', 'extra_cost' not in (answer('Murder') or {'x': 1}) and answer('Murder') is not None, answer('Murder'))
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_duel.py').read().split('# ---- one board')[0].split('from brewlist import duel')[1].split('\n', 1)[1])
theirs = [('Craw Wurm', 10), ('Hill Giant', 10), ('Mountain', 24)]
deluge = run([('Toxic Deluge', 4), ('Grizzly Bears', 8), ('Swamp', 28)], theirs, games=40)
check('a duel deck pays life for Toxic Deluge and wipes their creatures', deluge and deluge['their_wiped'] > 0, deluge and deluge['their_wiped'])
lash = run([('Lash of the Balrog', 4), ('Grizzly Bears', 8), ('Swamp', 28)], theirs, games=40)
check('and Lash of the Balrog removes one, paying a creature or the {4}', lash and lash['their_removed'] > 0, lash and lash['their_removed'])
print('FAILURES:', fails or 'none')
