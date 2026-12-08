import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def attack(name):
    return profile_of(name)['on_attack']
check('Ultimecia surveils on attacking', any(t['surveil'] == 2 for t in attack('Ultimecia, Time Sorceress // Ultimecia, Omnipotent')), attack('Ultimecia, Time Sorceress // Ultimecia, Omnipotent'))
check('Stadium Tidalmage loots when it attacks', any(t['draw'] == 1 and t['discard'] == 1 for t in attack('Stadium Tidalmage')), attack('Stadium Tidalmage'))
check('Syr Vondam pumps the rest of the team', any(t.get('team_temp') == 1 for t in attack('Syr Vondam, the Lucent')), attack('Syr Vondam, the Lucent'))
def damage(top, seeds=60):
    return average([(top, 2), ('Grizzly Bears', 12), ('Plains', 13), ('Swamp', 13)], None, 8, lambda r: r['damage'], games=seeds)
check('the rest of the team hits harder under Syr Vondam', damage('Syr Vondam, the Lucent') > damage('Serra Angel'), (damage('Syr Vondam, the Lucent'), damage('Serra Angel')))
check('The Theorist draws on the opponents\' draw steps', profile_of('The Theorist, Jace Beleren')['their_draw_step'] == 1, profile_of('The Theorist, Jace Beleren')['their_draw_step'])
def hand(name, seeds=60):
    return average([(name, 4), ('Island', 24)], None, 9, lambda r: r['hand'], games=seeds)
check('so its owner holds more cards', hand('The Theorist, Jace Beleren') > hand('Air Elemental'), (hand('The Theorist, Jace Beleren'), hand('Air Elemental')))
print('FAILURES:', fails or 'none')
