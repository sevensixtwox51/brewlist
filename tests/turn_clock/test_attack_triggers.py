import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# attack and combat triggers of popular creatures: Krenko's Goblins, Kalonian Hydra's doubling, Goreclaw's pump, Unnatural Growth, Shared Animosity

def after_combat(name, others, look, off=None, setup=None):
    """`look(game)` at the start of turn 4, after `name` and `others` went out on turn 3 and attacked.
    `off` names a reading to switch off (a module regex set to never match), for the same board without the fix."""
    seen = {}
    def stage(g, turn):
        if turn == 3:
            for n in [name] + list(others):
                enter(g, n)
            if setup:
                setup(g)
        if turn == 4 and 'v' not in seen:
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    kept = None
    if off:
        kept = getattr(t, off)
        setattr(t, off, re.compile(r'^never$'))
    try:
        deck, cmd, colors, combos, _ = prep([(name, 1)] + [(o, 1) for o in others] + [('Forest', 40)], None)
        n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    finally:
        if off:
            setattr(t, off, kept)
    return seen['v']

hit = lambda g: g['damage']
goblins = lambda g: sum(1 for c in g['creatures'] if c['token'] and 'Goblin' in c['subtypes'])
krenko = after_combat('Krenko, Tin Street Kingpin', [], lambda g: (goblins(g), sum(c['counters'] for c in g['creatures'])))
check('Krenko gets a counter and then as many Goblins as its power', krenko[1] >= 1 and krenko[0] >= 2, krenko)

hydra = after_combat('Kalonian Hydra', [], lambda g: max((c['counters'] for c in g['creatures']), default=0))
check('Kalonian Hydra doubles its counters when it attacks', hydra >= 8, hydra)
team = after_combat('Kalonian Hydra', ['Grizzly Bears'], lambda g: sorted(c['counters'] for c in g['creatures']), setup=lambda g: [c.update(counters=2) for c in g['creatures'] if c['counters'] == 0])
check('and the counters of every other creature too', len(team) >= 2 and team[-1] == 8 and set(team[:-1]) == {4}, team)

claw = after_combat('Goreclaw, Terror of Qal Sisma', ['Craw Wurm', 'Grizzly Bears'], hit)
plain = after_combat('Goreclaw, Terror of Qal Sisma', ['Craw Wurm', 'Grizzly Bears'], hit, off='_BIG_PUMP_RE')
check('Goreclaw gives each creature with power 4 or more +1/+1', claw - plain == 2, (claw, plain))

growth = after_combat('Unnatural Growth', ['Craw Wurm', 'Grizzly Bears'], hit)
none = after_combat('Rest in Peace', ['Craw Wurm', 'Grizzly Bears'], hit)
check('Unnatural Growth doubles every attacker', growth - none == 8, (growth, none))

def pairs(g):
    """(damage, the +1/+0 Shared Animosity should have given): each creature for each other one that shares a type with it."""
    kinds = [{w for w in c['subtypes'] if w not in ('Artifact', 'Enchantment', 'Land', 'Creature')} for c in g['creatures']]
    return g['damage'], sum(1 for i, a in enumerate(kinds) for j, b in enumerate(kinds) if i != j and a & b)
mates, shared = after_combat('Shared Animosity', ['Goblin Piker', 'Goblin Chariot', 'Grizzly Bears'], pairs)
alone, _ = after_combat('Rest in Peace', ['Goblin Piker', 'Goblin Chariot', 'Grizzly Bears'], pairs)
check('Shared Animosity adds +1/+0 for each attacker of a shared type', shared >= 2 and mates - alone == shared, (mates, alone, shared))
print('FAILURES:', fails or 'none')
