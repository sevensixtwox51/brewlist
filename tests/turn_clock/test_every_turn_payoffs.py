import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# the beginning-of-turn lines of popular cards: a Spawn each upkeep, a Thopter when an artifact is out, a card for Dark Confidant, {G}{G} for Hulking Raptor

def after_upkeep(name, others=(), turns=2):
    """What `name` (entered on turn 3, with `others`) has done once the upkeep of turn 3 + `turns` has run."""
    seen = {}
    def stage(g, turn):
        if turn == 3:
            for n in [name] + list(others):
                enter(g, n)
        if turn == 3 + turns:
            seen['kinds'] = [sorted(c['subtypes']) for c in g['creatures']]
            seen['drawn'] = g['table'].drawn   # the cards of this turn: the draw step and the upkeep
            seen['sources'] = len(g['sources'])
    n = instrumented(swap=('        each_turn_counters("start", turn)\n', '        each_turn_counters("start", turn)\n        STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(name, 1)] + [(o, 1) for o in others] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen

spawn = after_upkeep('Awakening Zone')
check('Awakening Zone makes a Spawn each upkeep', sum('Eldrazi' in k for k in spawn['kinds']) >= 1, spawn['kinds'])
thop = after_upkeep('Thopter Spy Network', ['Ornithopter'])
check('Thopter Spy Network makes a Thopter with an artifact out', sum('Thopter' in k for k in thop['kinds']) >= 2, thop['kinds'])
thop = after_upkeep('Thopter Spy Network')
check('and none without one', sum('Thopter' in k for k in thop['kinds']) == 0, thop['kinds'])
bob, bears = after_upkeep('Dark Confidant'), after_upkeep('Grizzly Bears')
check('Dark Confidant draws a card each turn', bob['drawn'] - bears['drawn'] == 1, (bob['drawn'], bears['drawn']))
raptor, bears = after_upkeep('Hulking Raptor'), after_upkeep('Grizzly Bears')
check('Hulking Raptor adds two mana in the first main phase', raptor['sources'] - bears['sources'] >= 2, (raptor['sources'], bears['sources']))

def mana_after_land(name):
    """Mana sources the turn-5 main phase has, with `name` out since turn 3."""
    seen = {}
    def stage(g, turn):
        if turn == 3:
            enter(g, name)
        if turn == 5:
            seen['n'] = len(g['sources'])
    hook = '        for entry in [e for e in table.battlefield if e.get("saga") and e["land"] and e["saga"]["construct"] and turn - e["came"] == 1 and not e.get("built")]:\n'
    n = instrumented(swap=(hook, '        STAGE[0](locals(), turn)\n' + hook))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(name, 1), ('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['n']
cobra, bears = mana_after_land('Lotus Cobra'), mana_after_land('Grizzly Bears')
check('Lotus Cobra adds a mana when a land is played', cobra - bears >= 1, (cobra, bears))

def after_attack(name, others, look):
    """`look(game)` at the start of turn 4, after `name` and `others` went out on turn 3 and attacked."""
    seen = {}
    def stage(g, turn):
        if turn == 3:
            for n in [name] + list(others):
                enter(g, n)
        if turn == 4:
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(name, 1)] + [(o, 1) for o in others] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['v']
gold = after_attack('Old Gnawbone', ['Grizzly Bears'], lambda g: g['treasures_out']())
none = after_attack('Grizzly Bears', ['Hill Giant'], lambda g: g['treasures_out']())
check('Old Gnawbone makes a Treasure for each point of combat damage', gold - none >= 2, (gold, none))
grown = after_attack('Sphere Grid', ['Grizzly Bears'], lambda g: sum(c['counters'] for c in g['creatures']))
check('Sphere Grid puts a counter on a creature that connects', grown >= 1, grown)
print('FAILURES:', fails or 'none')
