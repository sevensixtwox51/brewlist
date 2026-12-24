"""Sieges' chosen sides, "with a commander, both" spells, other prices, kin wipes and werewolves turning back."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import coverage as cov

reader = cov.Reader(t.ensure_card_stats([]))


def marks(name):
    return {x['text'][:40]: x['mark'] for x in cov.audit_card(reader, name, gp[c.normalize_name(name)])['lines']}


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next((x for x in deck if x['name'] == name), None)


for name in ('Hollowmurk Siege', 'Windcrag Siege', 'Will of the Sultai', 'Will of the Temur', 'Collective Override', 'Vanquish the Horde',
             'Snuff Out', "Olivia's Wrath", 'Battle of Wolf 359', 'Crippling Fear', 'Village Messenger // Moonrise Intruder'):
    got = marks(name)
    check(f'{name}: every line is read', all(m == 'read' for m in got.values()), got)

murk = one('Hollowmurk Siege')
check('Abzan is an attack trigger, not a one-time counter', murk['profile']['you_attack'] and murk['profile']['hive']['murk'] == ('sultai', 'abzan'), murk['profile']['you_attack'])
check('Vanquish the Horde counts every creature', one('Vanquish the Horde')['cost_rules'] == [{'less': 1, 'count': 'all_creatures'}], one('Vanquish the Horde')['cost_rules'])
check('Blasphemous Edict has its cheap price', one('Blasphemous Edict')['alt_cost'] == {'pips': {'B': 1}, 'mv': 1, 'life': 0, 'cond': 'crowd'}, '')
check("Olivia's Wrath spares Vampires and grows with them", one("Olivia's Wrath")['solo_answer']['wipe']['spare'] == 'Vampire', one("Olivia's Wrath").get('solo_answer'))
chasm = one('Glacial Chasm')
check('Glacial Chasm is not one of your mana lands', chasm['kind'] == 'haven' and chasm['mv'] == 99, (chasm['kind'], chasm['mv']))


def run(cards, commander, turns, s):
    ns['BLOCKS'] = True
    return peek(cards, commander, turns, s, None)


# Abzan keeps adding counters turn after turn
total = sum(run([('Plains', 14), ('Swamp', 13), ('Forest', 13), ('Hollowmurk Siege', 10), ('Savannah Lions', 10)], 'Isamaru, Hound of Konda', 8, s)['damage'] for s in range(60))
bare = sum(run([('Plains', 14), ('Swamp', 13), ('Forest', 13), ('Wastes', 10), ('Savannah Lions', 10)], 'Isamaru, Hound of Konda', 8, s)['damage'] for s in range(60))
check('Hollowmurk Siege adds damage over the same deck without it', total > bare * 1.15, (total, bare))

# Snuff Out with a Swamp needs no mana: it is cast while the lands are used elsewhere
free = sum('Snuff Out' in run([('Swamp', 20), ('Plains', 20), ('Snuff Out', 15), ('Savannah Lions', 5)], 'Isamaru, Hound of Konda', 9, s)['yard'] for s in range(20))
check('Snuff Out gets cast against the blockers', free > 10, free)
print('FAILURES:', fails if fails else 'none')
