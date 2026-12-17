"""Spells that cost less for what the other side does or has."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def reads(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return [r.get('count') or r.get('cond') for r in next(x for x in deck if x['name'] == name).get('cost_rules') or ()]


for who, want in (('Wall Off', 'their_creatures'), ('Avenge', 'attacked_me'), ('Heroic Return', 'attacked_me'), ('Game Over', 'half_life')):
    check(who + ' reads ' + want, want in reads(who), reads(who))
def watches(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return [w['of'] for w in next(x for x in deck if x['name'] == name).get('watches') or ()]


for who, want in (('Old Fat Spider', 'targeted'), ('Altanak, the Thrice-Called', 'targeted'), ('Ruric Thar, Biomagus', 'targeted'), ('Surrak, Elusive Hunter', 'targeted_any'),
                  ('Revenge of Ravens', 'attacked'), ('Teysa, Envoy of Ghosts', 'hit_me')):
    check(who + ' watches ' + want, want in watches(who), watches(who))
ns['BLOCKS'] = t.BLOCKS = True
ns['MAX_TURN'] = 12


def total(extra, n=300, mode='fight'):
    deck, cmd, colors, combos, _ = prep([('Plains', 20), ('Swamp', 12), ('Savannah Lions', 20), (extra, 25)], 'Isamaru, Hound of Konda')
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s), mode)['damage'] for s in range(n))


check('Revenge of Ravens drains each attacker', total('Revenge of Ravens') > total('Mind Stone'), (total('Mind Stone'), total('Revenge of Ravens')))
print('FAILURES:', fails if fails else 'none')
