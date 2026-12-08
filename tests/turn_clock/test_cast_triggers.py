import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def spells(name):
    return [t['spell'] for t in profile_of(name)['on_cast']]
check('Lurking Lizards counts spells with mana value 4 or greater', spells('Lurking Lizards') == ['a spell with mana value 4 or greater'], spells('Lurking Lizards'))
check('Illvoi Operative reads the second spell', spells('Illvoi Operative') == ['your second spell each turn'], spells('Illvoi Operative'))
check('Sahagin reads a big noncreature spell', [t.get('min_mv') for t in profile_of('Sahagin')['on_cast']] == [4], profile_of('Sahagin')['on_cast'])
check('Winter, Team Player pumps the team', [t.get('team_temp') for t in profile_of('Winter, Team Player')['on_cast']] == [1], '')
check('Balmor pumps the team on instants and sorceries', [t.get('team_temp') for t in profile_of('Balmor, Battlemage Captain')['on_cast']] == [1], '')
base = [('Winter, Team Player', 4), ('Juggernaut', 6), ('Shock', 10), ('Mountain', 12), ('Swamp', 8)]
stuff = sum(peek(base, None, 7, s)['damage'] for s in range(150)) / 150
off = instrumented(swap=('c["temp"] = c.get("temp", 0) + a["team_temp"]', 'pass'))
without = sum(peek(base, None, 7, s, None, off)['damage'] for s in range(150)) / 150
check('the team pump adds damage', stuff > without + 0.3, (stuff, without))
print('FAILURES:', fails or 'none')
