import os, sys
import random, sys, inspect, re
sys.path.insert(0, '.')
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_doublers.py').read().split('for name, event, types in')[0])
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_doublers.py').read().split('# the same deck and seeds with and without the doubling')[1].split('def versus')[0])

p = profile_of('Nekusar, the Mindrazer')
check('Nekusar punishes 1 per draw', [d['amount'] for d in p['draw_punish']] == [1] and p['extra_draws'] == 1, (p['draw_punish'], p['extra_draws']))
names = ['Nekusar, the Mindrazer', 'Wheel of Fortune', 'Windfall', 'Echo of Eons', 'Winds of Change', 'Howling Mine', 'Font of Mythos', 'Underworld Dreams',
         'Sheoldred, the Apocalypse', 'Kederekt Parasite', 'Temple Bell', 'Orcish Bowmasters']
deck, *_ = prep([(n, 1) for n in names])
by = {c['name']: c['profile'] or {} for c in deck}
def wheel(n): return [a['group_draw'] for a in by[n].get('etb_special', []) if a['group_draw']]
check('Wheel of Fortune', wheel('Wheel of Fortune') == [{'cards': 7, 'lose': True}], wheel('Wheel of Fortune'))
check('Windfall assumed 5', wheel('Windfall') == [{'cards': 5, 'lose': True}], wheel('Windfall'))
check('Echo of Eons', wheel('Echo of Eons') == [{'cards': 7, 'lose': True}], wheel('Echo of Eons'))
check('Winds of Change', wheel('Winds of Change') == [{'cards': 5, 'lose': True}], wheel('Winds of Change'))
check('Howling Mine', by['Howling Mine'].get('extra_draws') == 1)
check('Font of Mythos', by['Font of Mythos'].get('extra_draws') == 2)
check('Temple Bell', any(a['group_draw'] == {'cards': 1, 'lose': False} for a in by['Temple Bell'].get('activated', [])), by['Temple Bell'].get('activated'))
for n, amt, extra in (('Underworld Dreams', 1, False), ('Sheoldred, the Apocalypse', 2, False), ('Kederekt Parasite', 1, False), ('Orcish Bowmasters', 1, True)):
    got = [(d['amount'], d['extra_only']) for d in by[n].get('draw_punish', [])]
    check(n, got == [(amt, extra)], got)
deck, *_ = prep([('Wheel of Fortune', 1), ('Howling Mine', 1)])
check('no punisher: wheel stays card draw', not deck[0]['profile'] and not deck[1]['profile'] and deck[0].get('draw'), [(c['name'], c['profile'], c.get('draw')) for c in deck])
# exact: Nekusar alone with a blank deck -- each of the opponents' turns deals 2
probe = ('    PEEK["table"] = table_damage - cmd_damage\n    PEEK["cast"] = commander_cast\n    PEEK.update(')
exec(src.replace('    PEEK.update(', probe, 1), ns)
blank = [('Island', 33), ('Swamp', 33), ('Mountain', 33)]
r = dict(peek(blank, 'Nekusar, the Mindrazer', 9))
saved = t._DRAW_PUNISH_RE; t._DRAW_PUNISH_RE = re.compile('never matches'); r0 = dict(peek(blank, 'Nekusar, the Mindrazer', 9)); t._DRAW_PUNISH_RE = saved
turns = 9 - r['cast']
check('the draw damage is exactly 2 per opponent turn cycle', r['damage'] - r0['damage'] == 2 * turns, (r['cast'], r['damage'], r0['damage']))
def switched(label, cards, commander):
    on = total(cards, commander); saved = t._DRAW_PUNISH_RE; t._DRAW_PUNISH_RE = re.compile('never matches'); off = total(cards, commander); t._DRAW_PUNISH_RE = saved
    check(label, on < off, ('kill turn', round(off, 2), '->', round(on, 2)))
lands = [('Island', 20), ('Swamp', 20), ('Mountain', 20)]
switched('Nekusar with wheels', lands + [('Wheel of Fortune', 20), ('Howling Mine', 19)], 'Nekusar, the Mindrazer')
switched('Underworld Dreams under another commander', lands + [('Underworld Dreams', 20), ('Windfall', 19)], 'Kefka, Court Mage // Kefka, Ruler of Ruin')
print('FAILURES:', fails or 'none')
