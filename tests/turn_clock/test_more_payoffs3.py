import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# Skyline Despot, Primordial Hydra, Throne of the God-Pharaoh, Goring Ceratops, Jaws of Defeat, Lifeblood Hydra, Tervigon, Impostor Syndrome

def run(names, look, turn=3, setup=None, extra=(), at=None):
    """`look(game)` at the start of turn `at` (default the next one), after `names` went out on `turn` and `setup(game)` ran."""
    at = at or turn + 1
    seen = {}
    def stage(g, now):
        if now == turn:
            for n in names:
                enter(g, n)
            if setup:
                setup(g)
            if at == turn:
                seen['v'] = look(g)
        if now == at and at != turn and 'v' not in seen:
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(x, 1) for x in list(names) + list(extra)] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['v']

hurt = lambda g: g['damage']
life = lambda g: sum(f['life'] for f in g['standing']())
count = lambda word: (lambda g: sum(1 for c in g['creatures'] if word in c['subtypes']))

despot = run(['Skyline Despot'], count('Dragon'), at=5)
check('Skyline Despot makes a Dragon each upkeep while it is the monarch', despot >= 2, despot)  # itself and one more

def grown(g):
    for c in g['creatures']:
        c['counters'] = 3
        c['power'] = 0
hydra = run(['Primordial Hydra'], lambda g: max(c['counters'] for c in g['creatures']), setup=grown, at=5)
check('Primordial Hydra doubles its counters each upkeep', hydra >= 6, hydra)

rule = prep([('Throne of the God-Pharaoh', 1)], 'Krenko, Mob Boss')[0][0]['profile']['end_if'][0]
def throne_end(g):
    for c in g['creatures']:
        c['attacked'] = 3  # swung this turn and stayed tapped
    before = g['pings'][0]
    g['apply_effects'](rule, 3, None)
    return g['pings'][0] - before
throne = run(['Craw Wurm'], throne_end, at=3)
check('Throne of the God-Pharaoh costs a life for each tapped creature at the end step', throne == 1, throne)

ceratops = run(['Goring Ceratops', 'Craw Wurm'], hurt)
alone = run(['Goring Ceratops'], hurt)
check('Goring Ceratops gives every other attacker double strike', ceratops - alone == 12, (ceratops, alone))

jaws = run(['Jaws of Defeat', 'Craw Wurm'], life, at=3)
none = run(['Rest in Peace', 'Craw Wurm'], life, at=3)
check('Jaws of Defeat costs them the gap between a creature\'s power and toughness', none - jaws == 2, (jaws, none))

def hydra_dies(g):
    before = len(g['table'].library)
    g['give_up'](next(c for c in g['creatures'] if c['counters'] == 3), 3)
    return before - len(g['table'].library)
lifeblood = run(['Lifeblood Hydra'], hydra_dies, setup=grown, at=3)
check('Lifeblood Hydra draws a card for each point of power when it dies', lifeblood == 3, lifeblood)
def big(g):
    for c in g['creatures']:
        c['counters'] = 3
terv = run(['Tervigon'], count('Tyranid'), setup=big)
check('Tervigon makes a token for each point of damage it deals', terv - 1 == 3, terv)  # itself is a Tyranid

imp = run(['Impostor Syndrome', 'Craw Wurm'], count('Wurm'))
check('Impostor Syndrome copies a nontoken creature that connects', imp >= 2, imp)
print('FAILURES:', fails or 'none')
