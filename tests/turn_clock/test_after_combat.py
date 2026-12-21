import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# what a turn's attack leaves behind (tapped creatures, "you attacked") and what a dead opposing creature sets off

def played(cards, names, out_at, look):
    """`names` put on the battlefield at turn `out_at`, then `look(game)` at the start of the next turn."""
    seen = {}
    def stage(g, turn):
        if turn == out_at:
            for n in names:
                enter(g, n)
            g['table'].hand.clear()
        if turn == out_at + 1:
            seen.update(look(g))
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= STAGE[1]:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = True
    n['STAGE'] = (stage, out_at)
    deck, cmd, colors, combos, _ = prep(cards, None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen

LANDS = ('Mana Confluence', 40)
got = played([('Frontline War-Rager', 1), ('Grizzly Bears', 2), LANDS], ['Frontline War-Rager', 'Grizzly Bears', 'Grizzly Bears'], 3,
             lambda g: {'counters': [c['counters'] for c in g['creatures']]})
check('two attackers are two tapped creatures at the end step', max(got['counters'], default=0) >= 1, got)
got = played([('Midnight Snack', 1), ('Grizzly Bears', 1), LANDS], ['Midnight Snack', 'Grizzly Bears'], 3, lambda g: {'food': g['junk_artifacts']})
check('raid: having attacked is remembered until the end step', got['food'] >= 1, got)

def kill_one(g):
    cell = lambda: g['gain_life'].__closure__[g['gain_life'].__code__.co_freevars.index('gained')].cell_contents
    life, gained, their = sum(f['life'] for f in g['standing']()), cell(), g['their_creatures'](g['turn'])
    g['foes_hit'](g['turn'], 1, 'destroy')
    return {'drained': life - sum(f['life'] for f in g['standing']()), 'gained': cell() - gained, 'theirs': their}
got = played([('Massacre Wurm', 1), LANDS], ['Massacre Wurm'], 5, kill_one)
check('Massacre Wurm drains when your removal kills one of theirs', got['theirs'] > 0 and got['drained'] == 2, got)
got = played([('The Meathook Massacre', 1), LANDS], ['The Meathook Massacre'], 5, kill_one)
check('The Meathook Massacre gains life when your removal kills one of theirs', got['theirs'] > 0 and got['gained'] == 1, got)

print('FAILURES:', fails or 'none')
