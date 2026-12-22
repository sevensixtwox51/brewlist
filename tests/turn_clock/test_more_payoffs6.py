import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# Synapse Sliver, Requiem Angel, Death's Presence

seen = {}

def library(g): return len(g['table'].library)

def sliver(g):
    enter(g, 'Synapse Sliver')
    enter(g, 'Muscle Sliver')
    seen['hit'] = g['permanents'][0]['profile']['team_hit_draw']
scene([('Synapse Sliver', 1), ('Muscle Sliver', 1), ('Forest', 40)], sliver, turn=1)
check('Synapse Sliver draws only for Slivers that connect', seen['hit'] == {'each': True, 'counters': False, 'tokens': False, 'type': 'Sliver'}, seen['hit'])

def swing_cards(names, turn=3, at=5):
    def stage(g, now):
        if now == turn:
            for n in names:
                enter(g, n)
        if now == at:
            seen['lib'] = library(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(x, 1) for x in names] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['lib']
with_sliver = swing_cards(['Synapse Sliver', 'Muscle Sliver'])
plain = swing_cards(['Rest in Peace', 'Muscle Sliver'])
check('Synapse Sliver draws a card each time a Sliver connects', with_sliver < plain, (with_sliver, plain))

def angel(g):
    enter(g, 'Requiem Angel')
    enter(g, 'Grizzly Bears')
    bears = next(c for c in g['creatures'] if 'Bear' in c['subtypes'])
    before = len(g['creatures'])
    g['remove_creature'](bears, g['turn'])
    seen['angel'] = [(c['power'], 'flying' in c['kw']) for c in g['creatures'] if 'Spirit' in c['subtypes']]
    spirit = next(c for c in g['creatures'] if 'Spirit' in c['subtypes'])
    g['remove_creature'](spirit, g['turn'])
    seen['angel2'] = sum(1 for c in g['creatures'] if 'Spirit' in c['subtypes'])
scene([('Requiem Angel', 1), ('Grizzly Bears', 1), ('Forest', 40)], angel, turn=1)
check('Requiem Angel makes a 1/1 flying Spirit when another creature dies', seen['angel'] == [(1, True)], seen)
check('and nothing when a Spirit itself dies', seen['angel2'] == 0, seen)

def presence(g):
    g['deal_each'](g['resolve'](take(g, "Death's Presence"), g['turn']))
    enter(g, 'Craw Wurm')
    enter(g, 'Grizzly Bears')
    wurm = next(c for c in g['creatures'] if 'Wurm' in c['subtypes'])
    bears = next(c for c in g['creatures'] if 'Bear' in c['subtypes'])
    g['remove_creature'](wurm, g['turn'])
    seen['presence'] = bears['counters']
scene([("Death's Presence", 1), ('Craw Wurm', 1), ('Grizzly Bears', 1), ('Forest', 40)], presence, turn=1)
check("Death's Presence puts the dead creature's power on another creature as counters", seen['presence'] == 6, seen)

def knights(names, turn=3, at=5):
    def stage(g, now):
        if now == turn:
            for n in names:
                enter(g, n)
        if now == at:
            seen['k'] = sum(1 for c in g['creatures'] if 'Knight' in c['subtypes'] and 'Human' not in c['subtypes'])
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(x, 1) for x in names] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['k']
check('Silverwing Squadron makes a 2/2 Knight for each opponent whenever it attacks', knights(['Silverwing Squadron']) >= 3, seen)

deck, *_ = prep([('Spawn of Mayhem', 1), ('Forest', 1)])
spawn = next(c for c in deck if c['name'] == 'Spawn of Mayhem')['profile']
check('Spawn of Mayhem pings the table every upkeep', spawn['each_turn_drain'] == 1, spawn['each_turn_drain'])
print('FAILURES:', fails or 'none')
