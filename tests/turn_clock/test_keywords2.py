import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

check('Unleash: enters with a +1/+1 counter', profile_of('Rakdos Cackler')['enters_counters'] == 1, profile_of('Rakdos Cackler')['enters_counters'])
types = profile_of('Guardian Gladewalker')['subtypes']
check('Changeling: every creature type', {'Dragon', 'Elf', 'Goblin', 'Shapeshifter'} <= types and 'Artifact' not in types, len(types))
check('a creature that is not a changeling is only its own types', profile_of('Serra Angel')['subtypes'] == {'Angel'}, profile_of('Serra Angel')['subtypes'])
check('Increment is read', profile_of('Hungry Graffalon')['increment'], '')

# increment: casting a spell that costs more than the creature's power or toughness puts a counter on it
outs = [peek([('Forest', 17), ('Hungry Graffalon', 4), ('Juggernaut', 6)], None, 8, seed) for seed in range(80)]
grew = [p for o in outs for p in o['perms'] if p[0] == 'Hungry Graffalon' and p[2] > 0]
check('Hungry Graffalon grows when a 4-drop is cast beside it', len(grew) > 10, len(grew))

# overload, foretell and harmonize
def variants(name):
    deck, *_ = prep([(name, 1), ('Forest', 1)])
    return next(x for x in deck if x['name'] == name).get('variants', [])
check('Fangs of Kalonia: overload is a second version at 6 mana', [(v['variant'], v['mv']) for v in variants('Fangs of Kalonia')] == [('overload', 6)], '')
check('Cyclonic Rift: overload bounces everything of theirs, so it is a second version', [v['variant'] for v in variants('Cyclonic Rift')] == ['overload'], '')
check('Scorn Effigy: foretold, it costs {0}', [(v['variant'], v['mv']) for v in variants('Scorn Effigy')] == [('foretell', 0)], '')
deck, *_ = prep([('Wild Ride', 1), ('Mountain', 1)])
check('Harmonize is cast from the graveyard like flashback', next(x for x in deck if x['name'] == 'Wild Ride').get('again') is not None, '')
deck, *_ = prep([('Mammoth Bellow', 1), ('Forest', 1)])
check('Mammoth Bellow can be cast again from the graveyard for its harmonize price', next(x for x in deck if x['name'] == 'Mammoth Bellow')['again']['mv'] == 8, '')
outs = [peek([('Island', 17), ('Scorn Effigy', 6)], None, 6, seed) for seed in range(60)]
check('foretold Scorn Effigies come down for nothing', any(sum(1 for p in o['perms'] if p[0] == 'Scorn Effigy') >= 2 for o in outs), '')

# a trick adds its power to the best attacker
def damage_of(cards, games=200, turns=8):
    deck, cmd, colors, combos, _ = prep(cards)
    t.MAX_TURN = turns
    try:
        return sum(t._play(deck, cmd, colors, combos, random.Random(s), None)['damage'] for s in range(games)) / games
    finally:
        t.MAX_TURN = 12
check('Mammoth Growth is read as +4 for one creature', profile_of('Mammoth Growth')['pump_one'] == 4, profile_of('Mammoth Growth')['pump_one'])
check('a trick makes the creatures hit harder', damage_of([('Forest', 17), ('Grizzly Bears', 8), ('Mammoth Growth', 6)]) > damage_of([('Forest', 17), ('Grizzly Bears', 8), ('Forest', 6)]) + 0.2, '')
print('FAILURES:', fails or 'none')
