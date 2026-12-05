import os, sys
import random, sys, inspect, re
sys.path.insert(0, '.')
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_doublers.py').read().split('for name, event, types in')[0])
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_doublers.py').read().split('# the same deck and seeds with and without the doubling')[1].split('def versus')[0])
from brewlist import mana_sim as m
from brewlist.brewlist_core import gameplay_data_in_index, normalize_name, CardEntry
def raw(name):
    info = gameplay_data_in_index()[normalize_name(name)]
    face = t.SimpleNamespace(name=name, type_line=info['type_line'], cmc=info.get('cmc'), mana_cost=info.get('mana_cost'))
    return t._profile(face, info, {}) or {}

d = raw('The Ur-Sphinx')['discount']
check('Ur-Sphinx eminence discount', d == {'less': 1, 'other': True, 'eminence': True, 'colors': [], 'noncreature': False, 'types': ['Sphinx']}, d)
d = raw('Tam, the Possibility')['discount']
check('Tam planeswalker discount', d and d['types'] == ['Planeswalker'] and not d['eminence'], d)
d = raw('Goblin Warchief')['discount']
check('Goblin Warchief', d and d['types'] == ['Goblin'], d)
check('Vivi mana by power', raw('Vivi Ornitier')['mana'] == {'colors': {'U', 'R'}, 'amount': 'power', 'tap': False, 'noncreature_only': False}, raw('Vivi Ornitier')['mana'])
e = raw('The Emperor of Palamecia')['mana'] if 'emperor' not in () else None
check('Emperor restricted mana', e == {'colors': {'U', 'R'}, 'amount': 1, 'tap': True, 'noncreature_only': True}, e)
check("K'rrik life for black", raw("K'rrik, Son of Yawgmoth")['life_pips'] == 'B')
ed = raw('Edgar Markov')['on_cast']
check('Edgar eminence token', [(x['spell'], x['eminence'], x['tokens'][0][1]) for x in ed] == [('kind:Vampire', True, 1)], ed)
check('K\'rrik cost: 7 mana becomes 4 and 6 life', m.castable_cost('{4}{B/P}{B/P}{B/P}', 7) == ('{4}', 4, 6))

# restricted mana pays noncreature spells only
R = t._NoncreatureMana
pool = [R({'U'}), {'R'}]
check('restricted mana: noncreature can use it', t._pay(pool, {}, 2, noncreature=True) == [])
check('restricted mana: creature cannot', t._pay(pool, {}, 2) is None)
rest = t._pay(pool, {}, 1, noncreature=True)
check('restricted mana is spent first', rest == [{'R'}] and not isinstance(rest[0], R), rest)
rest = t._pay(pool, {}, 1)
check('restricted mana is kept for later when unusable', len(rest) == 1 and isinstance(rest[0], R), rest)

def switched(label, cards, commander, name):
    on = total(cards, commander); saved = getattr(t, name); setattr(t, name, re.compile('never matches')); off = total(cards, commander); setattr(t, name, saved)
    check(label, on < off, ('kill turn', round(off, 2), '->', round(on, 2)))
switched('Ur-Sphinx discount from the command zone', [('Island', 20), ('Plains', 10), ('Swamp', 10), ('Sphinx of the Final Word', 30), ('Cloudreader Sphinx', 29)], 'The Ur-Sphinx', '_DISCOUNT_RE')
switched('Goblin Warchief', [('Mountain', 38), ('Goblin Warchief', 15), ('Goblin Piker', 46)], 'Kutzil, Malamet Exemplar', '_DISCOUNT_RE') if False else None
switched('Goblin Warchief', [('Mountain', 70), ('Goblin Warchief', 15), ('Siege-Gang Commander', 14)], 'Ojer Axonil, Deepest Might // Temple of Power', '_DISCOUNT_RE')
switched('Edgar eminence vampires', [('Plains', 20), ('Swamp', 20), ('Mountain', 19), ('Vampire Nighthawk', 40)], 'Edgar Markov', '_KIND_CAST_RE')
switched('K\'rrik pays life', [('Swamp', 55), ('Vampire Nighthawk', 22), ('Gray Merchant of Asphodel', 22)], "K'rrik, Son of Yawgmoth", '_LIFE_PIPS_RE')
on = total([('Island', 30), ('Mountain', 30), ('Lava Axe', 39)], 'Vivi Ornitier'); saved = m._OWN_MANA_RE; m._OWN_MANA_RE = re.compile('never matches'); off = total([('Island', 30), ('Mountain', 30), ('Lava Axe', 39)], 'Vivi Ornitier'); m._OWN_MANA_RE = saved
check("Vivi's mana", on < off, ('kill turn', round(off, 2), '->', round(on, 2)))

# the mana simulation
def entries(cards, commander):
    brew = {"format": "commander", "commander": card(commander), "cards": [card(n, q) for n, q in cards]}
    return t_brew(brew)
from brewlist.deck_builder import brew_to_card_entries as t_brew
try:
    sim = m.simulate_mana(entries([('Island', 20), ('Mountain', 20), ('Lava Axe', 59)], 'The Emperor of Palamecia // The Lord Master of Hell'), 1000)
    m2 = m._OWN_MANA_RE; m._OWN_MANA_RE = re.compile('never matches'); base = m.simulate_mana(entries([('Island', 20), ('Mountain', 20), ('Lava Axe', 59)], 'The Emperor of Palamecia // The Lord Master of Hell'), 1000); m._OWN_MANA_RE = m2
    check('mana sim counts the Emperor', sim['avg_mana'][5] > base['avg_mana'][5] and 'noncreature' in sim['commander_mana'], (base['avg_mana'][5], sim['avg_mana'][5], sim.get('commander_mana')))
    k = m.simulate_mana(entries([('Swamp', 40), ('Lava Axe', 59)], "K'rrik, Son of Yawgmoth"), 1000)['commander']
    check("mana sim casts K'rrik for 4 and 6 life", k['mv'] == 4 and k['life'] == 6 and k['on_curve'] > 60, k)
    v = m.simulate_mana(entries([('Island', 40), ('Lava Axe', 59)], 'Vivi Ornitier'), 300)
    check('mana sim says it leaves Vivi out', 'power' in v.get('commander_mana', ''), v.get('commander_mana'))
except TypeError as err:
    check('mana sim entries', False, err)
print('FAILURES:', fails or 'none')
