import os, sys
import sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
ns = instrumented(', gained=gained, lost=lost, mana=len(table.battlefield)')

def nc(name):
    deck, cmd, *_ = prep([('Island', 1)], name)
    return [x['text'][:60] for x in cmd['not_counted']]
for n in ('Kwia Vigorbloom', "Betor, Ancestor's Voice", 'Valgavoth, Harrower of Souls'):
    check(n + ' fully read', nc(n) == [], nc(n))

# Kwia: lifelink attacks make a Lotus (mana that is spent once)
cards = [('Forest', 40), ('Plains', 40), ('Grizzly Bears', 19)]
r = peek(cards, 'Kwia Vigorbloom', 10, n=ns)
lotus = [s for s in r['lands'] if s.get('once')]
check('Kwia makes Lotus tokens', lotus and lotus[-1]['amount'] <= 3, lotus)

# Vito / Sanguine Bond: life gained comes back as damage
base = [('Swamp', 30), ('Plains', 22), ('Forest', 18), ('Walking Corpse', 9)]
a = total(base + [('Sanguine Bond', 20)], "Betor, Ancestor's Voice")
b = total(base + [('Colossal Dreadmaw', 20)], "Betor, Ancestor's Voice")
check('Sanguine Bond speeds the kill', a < b, (a, b))

# Betor: counters from life gained, creature back for life lost
r = average([('Forest', 30), ('Plains', 30), ('Swamp', 30), ('Grizzly Bears', 9)], "Betor, Ancestor's Voice", 9, lambda r: max((p[0] for p in r['creatures'] if 'Bear' in p[1]), default=0), n=None) if False else None
def biggest_bear(turns):
    out = 0
    for seed in range(100):
        r = peek([('Forest', 25), ('Plains', 25), ('Swamp', 25), ('Grizzly Bears', 24)], "Betor, Ancestor's Voice", turns, seed, n=ns)
        out += max((p[0] for p in r['creatures'] if 'Bear' in p[1]), default=0)
    return out / 100
check('Betor grows another creature by the life gained', biggest_bear(9) > 5, biggest_bear(9))

# Valgavoth: grows only when opponents lose life on their own turns
def valg(extra):
    out = 0
    for seed in range(100):
        r = peek([('Swamp', 35), ('Mountain', 35)] + extra, 'Valgavoth, Harrower of Souls', 9, seed, n=ns)
        out += next((p[2] for p in r['perms'] if p[0].startswith('Valgavoth')), 0)
    return out / 100
with_it, without = valg([('Underworld Dreams', 29)]), valg([('Swamp', 29)])
check('Valgavoth counters need life lost on their turns', with_it > 2 and without == 0, (with_it, without))

# Treasures last until they are needed
from brewlist.mana_sim import Table
tb = Table([{'kind': 'land', 'makes': {'R'}, 'tapped': False, 'amount': 1, 'mv': 0}] * 30, {'R'}, random.Random(1))
tb.begin_turn(1); tb.battlefield.append({'makes': {'W'}, 'amount': 3, 'ready_turn': 1, 'land': False, 'once': True})
tb.settle(1, 1, 0); check('unneeded one-shot mana is kept', [p['amount'] for p in tb.battlefield if p.get('once')] == [3])
tb.settle(1, 3, 0); check('only what was needed is used up', [p['amount'] for p in tb.battlefield if p.get('once')] == [1])
print('FAILURES:', fails or 'none')
