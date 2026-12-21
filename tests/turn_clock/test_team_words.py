import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# "whenever a white / modified / artifact creature you control attacks or deals combat damage": each card goes out with a creature the
# word names and one it doesn't, and the attack must (or must not) set it off

def attack_result(cards, names, look):
    """`look(game)` at the start of the turn after `names` went out and attacked."""
    seen = {}
    def stage(g, turn):
        if turn == 3:
            for n in names:
                enter(g, n)
            g['table'].hand.clear()
            seen['before'] = look(g)
        if turn == 4:
            seen['after'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep(cards, None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen

def gained(g):
    return g['gain_life'].__closure__[g['gain_life'].__code__.co_freevars.index('gained')].cell_contents
LANDS = ('Mana Confluence', 40)
got = attack_result([('Linden, the Steadfast Queen', 1), ('Isamaru, Hound of Konda', 1), LANDS], ['Linden, the Steadfast Queen', 'Isamaru, Hound of Konda'], gained)
check('Linden gains a life for a white creature attacking', got['after'] - got['before'] >= 1, got)
got = attack_result([('Linden, the Steadfast Queen', 1), ('Grizzly Bears', 1), LANDS], ['Grizzly Bears'], gained)
check('and not for a green one', got['after'] - got['before'] == 0, got)

print('FAILURES:', fails or 'none')
