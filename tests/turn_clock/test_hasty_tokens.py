import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
check('"It gains lifelink and haste until end of turn" makes a hasty token', 'haste' in t._tokens_in('at the beginning of your upkeep, create a 1/1 red goblin creature token. it gains lifelink and haste until end of turn.')[5], None)
check('and a plain token is not', 'haste' not in t._tokens_in('create a 1/1 red goblin creature token.')[5], None)
deck, *_ = prep([('Windcrag Siege', 1), ('Mountain', 1)])
siege = next(x for x in deck if x['name'] == 'Windcrag Siege')
check('Windcrag Siege reads its Jeskai Goblin', siege['profile']['each_turn_tokens'] and 'haste' in siege['profile']['each_turn_tokens'][0][5], siege['profile']['each_turn_tokens'])
W = instrumented()
def dmg(extra, seeds=60):
    return sum(peek([('Mountain', 18), ('Plains', 10), *extra], 'Tyrox, Saurid Tyrant', 8, s, None, W)['damage'] for s in range(seeds)) / seeds
more, less = dmg([('Windcrag Siege', 4)]), dmg([('Mountain', 4)])
check('and a Goblin every upkeep adds damage', more > less, (more, less))
print('FAILURES:', fails or 'none')
