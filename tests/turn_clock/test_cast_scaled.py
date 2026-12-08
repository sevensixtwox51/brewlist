import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def trig(name, spell=None):
    return [t for t in profile_of(name)['on_cast'] if spell is None or t['spell'] == spell]
check('Shark Typhoon makes a Shark as big as the spell', trig('Shark Typhoon')[0]['mv_scaled']['token'], trig('Shark Typhoon'))
check('Saruman amasses the spell\'s mana value', trig('Saruman, the White Hand')[0]['mv_scaled']['amass'] == 'Orc', trig('Saruman, the White Hand'))
check('Shantotto draws at four', trig('Shantotto, Tactician Magician')[0]['mv_scaled']['draw_at'] == 4, trig('Shantotto, Tactician Magician'))
check('Y\'shtola needs a spell of 3 or more', trig("Y'shtola, Night's Blessed", 'a noncreature spell')[0]['min_mv'] == 3, trig("Y'shtola, Night's Blessed"))
check('Thermo-Alchemist untaps for another ping', trig('Thermo-Alchemist')[0].get('untap_ping'), trig('Thermo-Alchemist'))
check('Tackle Artist grows by two on a big spell', trig('Tackle Artist')[0]['big']['counters'], trig('Tackle Artist'))
check('Muse Seeker stops discarding at five mana', trig('Muse Seeker')[0].get('free_at') == 5, trig('Muse Seeker'))
def dmg(name, spells, seeds=60):
    return average([(name, 3), (spells, 14), ('Mountain', 22)], None, 8, lambda r: r['damage'], games=seeds)
check('Thermo-Alchemist pings more with burn in the deck', dmg('Thermo-Alchemist', 'Shock') > dmg('Thermo-Alchemist', 'Grizzly Bears'), (dmg('Thermo-Alchemist', 'Shock'), dmg('Thermo-Alchemist', 'Grizzly Bears')))
def counters(name, spells, seed):
    return max([x[2] for x in peek([(name, 3), (spells, 14), ('Mountain', 22)], None, 8, seed)['perms'] if x[0] == name] or [0])
a = sum(counters('Tackle Artist', 'Shock', s) for s in range(30)); b = sum(counters('Tackle Artist', 'Grizzly Bears', s) for s in range(30))
check('Tackle Artist grows with instants', a > b, (a, b))
print('FAILURES:', fails or 'none')
