import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
for name, kind in (('Lyra, Tolarian Archangel', 'drew'), ("Ob Nixilis, the Ascended", 'gained'), ("Y'shtola, Night's Blessed", 'lost'), ('Edgar, Moonlit Sovereign', 'quiet')):
    rules = profile_of(name)['end_if']
    check(name + ' has an end-step payoff', bool(rules) and rules[0]["cond"][0] == kind, rules and rules[0]['cond'])
check('a plain creature has none', not profile_of('Grizzly Bears')['end_if'], '')
def counters(cards, seeds=40):
    return sum(sum(n for name, _, n in peek(cards, None, 8, s)['perms'] if name == 'Edgar, Moonlit Sovereign') for s in range(seeds)) / seeds
check('Edgar grows on the turns nothing is cast', counters([('Edgar, Moonlit Sovereign', 4), ('Forest', 20)]) > 2, counters([('Edgar, Moonlit Sovereign', 4), ('Forest', 20)]))
check('Dragonmaster Outcast waits for six lands', profile_of('Dragonmaster Outcast')['end_if'][0]['cond'] == ('lands', 6) and profile_of('Dragonmaster Outcast')['end_if'][0]['when'] == 'upkeep', '')
def dragons(seeds=40):
    return sum(sum(1 for c in peek([('Dragonmaster Outcast', 4), ('Mountain', 20)], None, 11, s)['creatures'] if c[2]) for s in range(seeds)) / seeds
check('and then makes a 5/5 Dragon every upkeep', dragons() > 2, dragons())
print('FAILURES:', fails or 'none')
