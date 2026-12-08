import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# a creature that draws when it deals combat damage to a player
p = profile_of('Illvoi Infiltrator')
check('Illvoi Infiltrator draws a card when it connects', p['hit_draw'] == (1, 0), p['hit_draw'])
nlib = instrumented(', lib=len(table.library)')
ISLANDS = [('Island', 22)]
def library_after(creature, seeds=40, turns=6):
    return sum(peek([(creature, 8)] + ISLANDS, None, turns, seed, n=nlib)['lib'] for seed in range(seeds)) / seeds
check('a deck of them draws deeper by turn 6 than the same size of vanilla fliers', library_after('Illvoi Infiltrator') < library_after('Wind Drake') - 0.5,
      (library_after('Illvoi Infiltrator'), library_after('Wind Drake')))

# a creature whose size is the number of lands you control
check('Harmonious Grovestrider reads its size off the lands', profile_of('Harmonious Grovestrider')['cda'] == 'lands', profile_of('Harmonious Grovestrider')['cda'])
seen = bad = 0
for seed in range(30):
    got = peek([('Harmonious Grovestrider', 6), ('Forest', 22)], None, 7, seed)
    out = [c for c in got['creatures'] if not c[2]]
    if out:
        seen += 1
        bad += out[0][0] != sum(1 for p in got['lands'] if p['land'])
check('it is as big as the lands in play, every time it is out', seen >= 10 and bad == 0, (seen, bad))

# a landfall pump on itself lasts the turn, so it is in the attack
check('Attercop gets +1/+1 on landfall', profile_of('Attercop')['landfall'][0]['pump'] == 1, profile_of('Attercop')['landfall'])
def hit(card):
    return sum(peek([(card, 12), ('Forest', 24)], None, 6, seed)['damage'] for seed in range(30))
check('so a landfall creature hits harder than a vanilla one of the same size', hit('Attercop') > hit('Runeclaw Bear'), (hit('Attercop'), hit('Runeclaw Bear')))

# a mana sink that pumps the whole team: each payment adds to every attacker
check('Dawnwing Marshal: {4}{W} for +1/+1 to the team', profile_of('Dawnwing Marshal')['team_pump'][0]['amount'] == 1 and profile_of('Dawnwing Marshal')['team_pump'][0]['mana'] == 5, profile_of('Dawnwing Marshal')['team_pump'])
without = instrumented(swap=('pump += sink["amount"]', 'pass'))
def team_damage(n, seeds=40):
    return sum(peek([('Dawnwing Marshal', 8), ('Plains', 24)], None, 9, seed, n=n)['damage'] for seed in range(seeds))
check('with the sink, the same deck hits harder', team_damage(ns) > team_damage(without), (team_damage(ns), team_damage(without)))
print('FAILURES:', fails or 'none')
