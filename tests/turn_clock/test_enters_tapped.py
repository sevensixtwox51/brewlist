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
check('six stun counters', waits('Baloth Prime', boss='Ghalta, Primal Hunger', land='Forest') == [7], waits('Baloth Prime', boss='Ghalta, Primal Hunger', land='Forest'))
print('FAILURES:', fails or 'none')
