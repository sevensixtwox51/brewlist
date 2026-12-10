import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def entry(name):
    deck, *_ = prep([(name, 1)], 'Sheoldred, the Apocalypse')
    return deck[0]['profile']

# the reading: tapped on arrival, and how many untap steps it then loses
for name, stun in (('Tonberry', 1), ('Baloth Prime', 6), ('Gutterbones', 0), ('Crooked Custodian', 0), ('Leviathan', 99), ('Deep-Slumber Titan', 99)):
    p = entry(name)
    check(f'{name} comes in tapped, {stun} stun', p and p['enters_tapped'] and p['stun'] == stun, p and (p['enters_tapped'], p['stun']))
for name in ('Horned Loch-Whale', 'Ragavan, Nimble Pilferer'):
    p = entry(name)
    check(f'{name} does not', p and not p['enters_tapped'], p and p['enters_tapped'])

# what it does to the clock: turns after arriving before it can attack
W = instrumented(', ready=[(c["ready"], c["born"], c["card"]["name"]) for c in creatures if c.get("card")], turn=turn_now')
def waits(card, extra=(), games=80, boss='Sheoldred, the Apocalypse', land='Swamp'):
    out = []
    for seed in range(games):
        r = peek([(land, 40), (card, 20), *extra, ('Hill Giant', 39 - sum(n for _, n in extra))], boss, 8, seed, n=W)
        out += [ready - born for ready, born, name in r['ready'] if name == card]
    return sorted(set(out))
check('an ordinary creature attacks the turn after', waits('Ragavan, Nimble Pilferer', boss='Krenko, Mob Boss', land='Mountain') == [1], waits('Ragavan, Nimble Pilferer', boss='Krenko, Mob Boss', land='Mountain'))
check('one that comes in tapped, the turn after', waits('Gutterbones') == [1], waits('Gutterbones'))
check('a stun counter costs another turn', waits('Tonberry') == [2], waits('Tonberry'))
check('and team haste does not wake it', waits('Tonberry', (('Fervor', 10),)) == [2], waits('Tonberry', (('Fervor', 10),)))
_prime = waits('Baloth Prime', boss='Ghalta, Primal Hunger', land='Forest')  # feeding it a land takes a stun counter off
check('six stun counters, fewer for each land it is fed', max(_prime) == 7 and 1 <= min(_prime) < 7, _prime)

# paying to untap it: Grimgrin gives up a creature (and grows), Leviathan its Islands
p = entry('Grimgrin, Corpse-Born')
check('Grimgrin untaps for a creature and grows when it attacks', p['untap_by'] == {'creature': True, 'land': None, 'count': 0, 'counter': 1} and p['attack_counter'] == 1, (p['untap_by'], p['attack_counter']))
p = entry('Leviathan')
check('Leviathan: two Islands to untap, two more to attack', p['untap_by']['land'] == 'island' and p['untap_by']['count'] == 2 and p['attack_lands'] == 2, (p['untap_by'], p['attack_lands']))
W2 = instrumented(', mine=[c["counters"] for c in creatures if c.get("card") and c["card"]["name"].startswith("Grimgrin")]')
def grown(extra, games=60):
    return sum(sum(peek([('Island', 20), ('Swamp', 20), ('Grimgrin, Corpse-Born', 10), *extra], 'Sheoldred, the Apocalypse', 10, seed, n=W2)['mine']) for seed in range(games))
check('Grimgrin with nothing to give up never untaps', grown([('Hill Giant', 10)]) == 0, grown([('Hill Giant', 10)]))
check('Grimgrin with tokens to give up untaps and grows', grown([('Bitterblossom', 10)]) > 0, grown([('Bitterblossom', 10)]))
print('FAILURES:', fails or 'none')
