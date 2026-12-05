import os, sys
import random, sys, inspect, re
sys.path.insert(0, '.')
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_doublers.py').read().split('for name, event, types in')[0])
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_doublers.py').read().split('# the same deck and seeds with and without the doubling')[1].split('def versus')[0])

deck, *_ = prep([(n, 1) for n in ("Infestation Sage", "Solemn Simulacrum", "Viscera Seer", "Vampiric Rites", "Goblin Bombardment", "Warren Soultrader",
                                  "Carrion Feeder", "Ashnod's Altar", "Teysa, Orzhov Scion", "Sakura-Tribe Elder")])
by = {c['name']: c['profile'] or {} for c in deck}
def own(n): return [d for d in by[n].get('death', []) if d.get('only')]
check('Infestation Sage own death token', own('Infestation Sage') and own('Infestation Sage')[0]['tokens'], own('Infestation Sage'))
from brewlist.brewlist_core import gameplay_data_in_index, normalize_name
def raw(name):  # ramp cards get no profile in a game, so read these straight
    info = gameplay_data_in_index()[normalize_name(name)]
    face = t.SimpleNamespace(name=name, type_line=info['type_line'], cmc=info.get('cmc'), mana_cost=info.get('mana_cost'))
    return t._profile(face, info, {}) or {}
check('Solemn own death draw', [d['draw'] for d in raw('Solemn Simulacrum').get('death', [])] == [1])
for n in ("Viscera Seer", "Vampiric Rites", "Goblin Bombardment", "Warren Soultrader", "Carrion Feeder", "Ashnod's Altar"):
    check(n + ' is an outlet', bool(raw(n).get('outlet')))
check('Rites costs mana and draws', (by['Vampiric Rites']['outlet'] or {}).get('mana') == 2 and by['Vampiric Rites']['outlet']['draw'] == 1)
check('Bombardment damages', by['Goblin Bombardment']['outlet']['one'] == 1)
check('three-creature cost is not an outlet', not by['Teysa, Orzhov Scion'].get('outlet'))
check('sacrificing itself is not an outlet', not by.get('Sakura-Tribe Elder', {}).get('outlet'))

def switched(label, cards, commander, name='_OUTLET_COST_RE'):
    on = total(cards, commander); saved = getattr(t, name); setattr(t, name, re.compile('never matches')); off = total(cards, commander); setattr(t, name, saved)
    check(label, on < off, ('kill turn', round(off, 2), '->', round(on, 2)))
base = [('Plains', 25), ('Swamp', 30), ('Zulaport Cutthroat', 12), ('Infestation Sage', 20)]
switched('an outlet turns death triggers on', base + [('Viscera Seer', 12)], 'Kutzil, Malamet Exemplar')
switched('Teysa doubles what the outlet sets off', base + [('Viscera Seer', 12)], 'Teysa Karlov', '_DOUBLE_RE')
switched('Bombardment finishes with tokens', [('Mountain', 30), ('Plains', 25), ('Raise the Alarm', 30), ('Goblin Bombardment', 14)], 'Kutzil, Malamet Exemplar')
# no payoff: big creatures are never fed to an outlet
r = peek([('Plains', 25), ('Swamp', 30), ('Craw Wurm', 30), ('Viscera Seer', 14)], 'Kutzil, Malamet Exemplar', 9)
check('nothing sacrificed without a payoff', 'Craw Wurm' not in r['yard'] and 'Viscera Seer' not in r['yard'], r['yard'])
print('FAILURES:', fails or 'none')
