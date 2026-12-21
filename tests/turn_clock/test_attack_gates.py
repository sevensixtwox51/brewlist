import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# "whenever ~ attacks, if <condition>, ...": the card attacks with the condition true and with it false, and only the first does it

def run(cards, names, make_true=None):
    """(damage of the turn-3 attack, cards drawn that turn) with `names` out, after `make_true(game)` if given."""
    seen = {}
    def stage(g, turn):
        if turn == 3:
            for n in names:
                enter(g, n)
            g['table'].hand.clear()
            if make_true:
                make_true(g)
            seen['life'], seen['drawn'] = sum(f['life'] for f in g['standing']()), g['table'].drawn
            seen['board'] = [(c['card']['name'], g['power_of'](c)) for c in g['creatures']]
        if turn == 4:
            seen['hit'], seen['drew'] = seen['life'] - sum(f['life'] for f in g['standing']()), g['table'].drawn - seen['drawn']
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep(cards, None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen

LANDS = ('Mana Confluence', 40)
def yard_of(*names):
    def put(g):
        for n in names:
            g['yard'].append(take(g, n))
    return put

# a power-4 creature out: +2/+0
big = run([('Ornery Dilophosaur', 1), ('Colossal Dreadmaw', 1), LANDS], ['Ornery Dilophosaur', 'Colossal Dreadmaw'])
small = run([('Ornery Dilophosaur', 1), ('Grizzly Bears', 1), LANDS], ['Ornery Dilophosaur', 'Grizzly Bears'])
check('Ornery Dilophosaur gets +2/+0 with a power 4 creature out', big['hit'] == sum(p for _, p in big['board']) + 2 * sum(n == 'Ornery Dilophosaur' for n, _ in big['board']), big)
check('and not without one', small['hit'] == sum(p for _, p in small['board']), small)
# three creature cards in the graveyard: Gaea's Courser draws
full = run([("Gaea's Courser", 1), ('Grizzly Bears', 3), LANDS], ["Gaea's Courser"], yard_of('Grizzly Bears', 'Grizzly Bears', 'Grizzly Bears'))
none = run([("Gaea's Courser", 1), ('Grizzly Bears', 3), LANDS], ["Gaea's Courser"])
check("Gaea's Courser draws with three creature cards in the graveyard", full['drew'] > none['drew'], (full['drew'], none['drew']))
print('FAILURES:', fails or 'none')
