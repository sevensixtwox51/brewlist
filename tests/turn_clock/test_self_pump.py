import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# "~ gets +N until end of turn" is played whatever sets it off: each card goes out and the attack is measured

BOARD_SEEN = []
def attack(cards, names):
    """Damage done by the one attack of turn 3 with `names` on the battlefield, casting `hand` first."""
    seen = []
    def stage(g):
        for n in names:
            enter(g, n)
        BOARD_SEEN[:] = [(c['card']['name'], g['power_of'](c)) for c in g['creatures']]     # the game may have cast some itself
        g['table'].hand[:] = []
        seen.append(sum(f['life'] for f in g['standing']()))
        if os.environ.get('SHOW'):
            print([(c['card']['name'] if c.get('card') else c['subtypes'], g['power_of'](c), c['ds'], c['counters']) for c in g['creatures']], g['creatures'] and g['turn'])
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn == 3:\n            STAGE[0](locals())\n        if turn == 4:\n            STAGE[1].append(sum(f["life"] for f in standing()))\n            return\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage, seen)
    deck, cmd, colors, combos, _ = prep(cards, None)
    n['_play'](deck, cmd, colors, combos, random.Random(1), None)
    return seen[0] - seen[1]

BOARD = [('Grizzly Bears', 2), ('Hill Giant', 1), ('Mana Confluence', 40)]
hit = attack([('Warmind Infantry', 1), *BOARD], ['Warmind Infantry', 'Grizzly Bears', 'Grizzly Bears', 'Hill Giant'])
want = sum(p for _, p in BOARD_SEEN) + 2 * sum(n == 'Warmind Infantry' for n, _ in BOARD_SEEN)
check('Warmind Infantry gets +2/+0 attacking with two others', hit == want, (hit, want, BOARD_SEEN))
hit = attack([('Nighthowl Pursuer', 1), ('Colossal Dreadmaw', 1), *BOARD], ['Nighthowl Pursuer', 'Colossal Dreadmaw'])
want = sum(p for _, p in BOARD_SEEN) + 2 * sum(n == 'Nighthowl Pursuer' for n, _ in BOARD_SEEN)
check('Nighthowl Pursuer grows while a creature with power 4 is out', hit == want, (hit, want, BOARD_SEEN))

print('FAILURES:', fails or 'none')
