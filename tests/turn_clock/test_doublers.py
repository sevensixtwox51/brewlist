import os, sys
import random, sys, inspect, re
sys.path.insert(0, '.')
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/test_commander_rules.py').read().split('# Borg Queen')[0])

for name, event, types in (('Isshin, Two Heavens as One', 'attack', frozenset({'creature'})),
                           ('Teysa Karlov', 'death', frozenset({'creature'})), ('Yarok, the Desecrated', 'etb', None),
                           ('Panharmonicon', 'etb', frozenset({'artifact', 'creature'})), ('Elesh Norn, Mother of Machines', 'etb', None),
                           ('Veyran, Voice of Duality', 'cast', None), ('Drivnod, Carnage Dominus', 'death', frozenset({'creature'}))):
    deck, *_ = prep([(name, 1)])
    d = (deck[0]['profile'] or {}).get('doubles')
    check(name + ' read', d == {'event': event, 'types': types}, d)

# the same deck and seeds with and without the doubling
def total(cards, commander, scenario=None, games=400):
    deck, cmd, colors, combos, _ = prep(cards, commander)
    rng = random.Random(1)
    # average kill turn (a game that never kills counts as 13), and the table's too: lower is faster
    runs = [t._play(deck, cmd, colors, combos, rng, scenario) for _ in range(games)]
    return (sum(r['kill_turn'] or 13 for r in runs) + sum(r['table_turn'] or 13 for r in runs)) / (2 * games)
def versus(label, cards, commander, scenario=None):
    on = total(cards, commander, scenario)
    saved = (t._DOUBLE_RE, t._CAST_DOUBLE_RE); t._DOUBLE_RE = t._CAST_DOUBLE_RE = re.compile('never matches this')
    off = total(cards, commander, scenario)
    t._DOUBLE_RE, t._CAST_DOUBLE_RE = saved
    check(label, on < off, ('kill turn', round(off, 2), '->', round(on, 2)))
versus('Isshin: attack-token makers', [('Plains', 20), ('Mountain', 20), ('Swamp', 20), ('Hero of Bladehold', 39)], 'Isshin, Two Heavens as One')
versus('Yarok: enter-drain creatures', [('Swamp', 25), ('Forest', 20), ('Island', 20), ('Gray Merchant of Asphodel', 34)], 'Yarok, the Desecrated')
versus('Yarok: landfall', [('Swamp', 25), ('Forest', 30), ('Island', 20), ('Rampaging Baloths', 24)], 'Yarok, the Desecrated')
versus('Teysa: Blood Artist after a wipe', [('Plains', 25), ('Swamp', 30), ('Blood Artist', 20), ('Walking Corpse', 24)], 'Teysa Karlov', {'wipe': 8})

# exact counts: one death drains once, twice with Teysa out
probe = ('    for name in ns_add:\n'
         '        resolve(next(c for c in table.library if c["name"] == name), turn)\n'
         '    before = damage\n'
         '    remove_creature(next(c for c in creatures if "Bear" in c["subtypes"]), turn)\n'
         '    PEEK["drained"] = damage - before\n'
         '    PEEK["artists"] = sum(1 for p in permanents if p["card"]["name"] == "Blood Artist")\n'
         '    PEEK.update(')
exec(src.replace('    PEEK.update(', probe), ns)
ns['ns_add'] = ['Blood Artist', 'Grizzly Bears']
for commander, want in (('Teysa Karlov', 2), ('Kutzil, Malamet Exemplar', 1)):
    r = peek([('Plains', 33), ('Swamp', 33), ('Grizzly Bears', 20), ('Blood Artist', 13)], commander, 4, seed=5)
    check(f'each Blood Artist drains {want} per death with {commander}', r.get('drained') == want * r.get('artists', 0) > 0, (r.get('drained'), r.get('artists')))
print('FAILURES:', fails or 'none')
