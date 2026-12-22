import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# Jumbo Cactuar, Kangee, Within Range, Mishra Claimed by Gix, Railway Brawler, Enduring Courage

def run(names, look, turn=3, setup=None, at=None, extra=()):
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

cactuar = run(['Jumbo Cactuar'], hurt)
check('Jumbo Cactuar kills on its first attack (+9999 power)', cactuar >= 40, cactuar)

fliers = lambda g: g['damage']
kangee = run(['Kangee, Sky Warden', 'Serra Angel'], hurt)
no_kangee = run(['Rest in Peace', 'Serra Angel'], hurt)
check('Kangee gives every attacking flier +2/+0', kangee - no_kangee >= 4, (kangee, no_kangee))

within = run(['Within Range', 'Craw Wurm'], hurt, at=5)
plain = run(['Rest in Peace', 'Craw Wurm'], hurt, at=5)
check('Within Range drains a life for each attacker', within > plain, (within, plain))

def counters_of(name):
    def look(g):
        before = {id(c) for c in g['creatures']}
        enter(g, name)
        return [c['counters'] for c in g['creatures'] if id(c) not in before]
    return look
brawler = run(['Railway Brawler'], counters_of('Craw Wurm'), at=3, extra=['Craw Wurm'])
check('Railway Brawler puts as many counters as the newcomer has power', brawler == [6], brawler)

def courage(g):
    before = {id(c) for c in g['creatures']}
    enter(g, 'Craw Wurm')
    new = next(c for c in g['creatures'] if id(c) not in before)
    return g['power_of'](new), new['ready'] <= 3
cour = run(['Enduring Courage'], courage, at=3, extra=['Craw Wurm'])
check('Enduring Courage gives a newcomer +2/+0 and haste', cour == (8, True), cour)
print('FAILURES:', fails or 'none')
