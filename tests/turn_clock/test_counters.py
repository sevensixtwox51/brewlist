import os, sys
import random, sys, inspect, re
sys.path.insert(0, '.')
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_doublers.py').read().split('for name, event, types in')[0])
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_doublers.py').read().split('# the same deck and seeds with and without the doubling')[1].split('def versus')[0])
from brewlist.brewlist_core import gameplay_data_in_index, normalize_name
def raw(name):
    info = gameplay_data_in_index()[normalize_name(name)]
    face = t.SimpleNamespace(name=name, type_line=info['type_line'], cmc=info.get('cmc'), mana_cost=info.get('mana_cost'))
    return t._profile(face, info, {}) or {}

p = raw('Atraxa, Praetors\' Voice')
check('Atraxa proliferates at end step', [(c['when'], c['proliferate']) for c in p['each_turn_counters']] == [('end', 1)], p['each_turn_counters'])
p = raw('Edgar Markov')
check('Edgar attack counters on Vampires', p['on_attack'] and p['on_attack'][0]['counters']['each'] == (1, 'Vampire', False, None), p['on_attack'])
from brewlist.turn_clock import _counters_in as _ci
check('Sonic counters only for flash or haste', _ci('put a +1/+1 counter on each creature you control with flash or haste.')['each'][3] == ('kw', frozenset({'flash', 'haste'})), None)
check('counters distributed among up to three targets', _ci('distribute three +1/+1 counters among one, two, or three target creatures you control.')['target'] == 3, None)
check('counters on a target subtype you control', _ci('put a +1/+1 counter on target wolf you control.')['target'] == 1, None)
check('counters on up to one other target creature', _ci('put a +1/+1 counter on up to one other target creature you control.')['target'] == 1, None)
check('counters on a target land are not creature counters', not (_ci('put a +1/+1 counter on target land you control.') or {}).get('target'), None)
p = raw("K'rrik, Son of Yawgmoth")
check('Krrik black-spell counter', [(x['spell'], x['counters']['self']) for x in p['on_cast']] == [('a black spell', 1)], p['on_cast'])
p = raw('The Great Goblin')
check('Great Goblin counter payoff', p['on_counters'] and p['on_counters'][0]['types'] == {'Goblin', 'Orc', 'Army'} and p['on_counters'][0]['one'] == 2, p['on_counters'])
for n, want in (('Hardened Scales', {'plus': 1, 'times': 1, 'any': False}), ('Doubling Season', {'plus': 0, 'times': 2, 'any': True}),
                ('Branching Evolution', {'plus': 0, 'times': 2, 'any': False})):
    check(n, raw(n).get('counter_boost') == want, raw(n).get('counter_boost'))
check('Doubling Season / Parallel Lives tokens', raw('Doubling Season').get('token_boost') and raw('Parallel Lives').get('token_boost'))
check("Cathars' Crusade", raw("Cathars' Crusade").get('creature_enters') and raw("Cathars' Crusade")['creature_enters'][0]['each'][1] == 'creature', raw("Cathars' Crusade").get('creature_enters'))
check('Dreadhorde Invasion amasses each upkeep', [c['amass'] for c in raw('Dreadhorde Invasion').get('each_turn_counters', [])] == [(1, 'Zombie')], raw('Dreadhorde Invasion').get('each_turn_counters'))

# exact board checks
probe = ('    PEEK["army"] = [(power_of(c), c["counters"], sorted(c["subtypes"])) for c in creatures if "Army" in c["subtypes"]]\n'
         '    PEEK["krrik"] = [c["counters"] for c in creatures if c.get("cmd")]\n'
         '    PEEK.update(')
exec(src.replace('    PEEK.update(', probe, 1), ns)
r = peek([('Swamp', 60), ('Dreadhorde Invasion', 39)], 'Kutzil, Malamet Exemplar', 8, seed=2)
check('amass grows one army, not many', len(r['army']) <= 1, r['army'])

def switched(label, cards, commander, name):
    on = total(cards, commander); saved = getattr(t, name); setattr(t, name, re.compile('never matches')); off = total(cards, commander); setattr(t, name, saved)
    check(label, on < off, ('kill turn', round(off, 2), '->', round(on, 2)))
switched('Atraxa proliferating Servant of the Scale style creatures', [('Forest', 20), ('Swamp', 13), ('Island', 13), ('Plains', 13), ('Iron Apprentice', 40)], "Atraxa, Praetors' Voice", '_PROLIFERATE_RE')
switched('Edgar counters on his vampires', [('Plains', 20), ('Swamp', 20), ('Mountain', 19), ('Vampire Nighthawk', 40)], 'Edgar Markov', '_COUNTER_EACH_RE')
switched('Krrik grows with black spells', [('Swamp', 60), ('Walking Corpse', 39)], "K'rrik, Son of Yawgmoth", '_COUNTER_SELF_RE')
switched('Hardened Scales on counters', [('Forest', 45), ('Iron Apprentice', 30), ('Hardened Scales', 24)], 'Kutzil, Malamet Exemplar', '_COUNTER_BOOST_RE')
switched('Doubling Season walkers and tokens', [('Forest', 35), ('Plains', 30), ('Doubling Season', 17), ('Raise the Alarm', 17)], 'Kutzil, Malamet Exemplar', '_TOKEN_BOOST_RE')
switched("Cathars' Crusade", [('Plains', 55), ('Raise the Alarm', 30), ("Cathars' Crusade", 14)], 'Kutzil, Malamet Exemplar', '_ENTERS_PUT_RE')
switched('Great Goblin pings on amass', [('Swamp', 30), ('Mountain', 30), ('Dreadhorde Invasion', 39)], 'The Great Goblin', '_ON_COUNTERS_RE')
print('FAILURES:', fails or 'none')
