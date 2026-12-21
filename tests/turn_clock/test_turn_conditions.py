import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# "At the beginning of combat on your turn, if <condition>, <effect>": the effect happens with the condition true and not with it false

def counters_after(name, others, casts=()):
    """The +1/+1 counters on `name` (summed over the table) at the start of turn 4, after turn 3 with `others` out and `casts` cast."""
    seen = {}
    def stage(g, turn):
        if turn == 3:
            for n in [name] + list(others):
                enter(g, n)
            for c in casts:
                g['on_spell_cast'](take(g, c), turn)
        if turn == 4:
            seen['n'] = next(c['counters'] for c in g['creatures'] if c['card']['name'] == name)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(name, 1)] + [(o, 1) for o in others] + [(c, 1) for c in casts] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['n']

yes = counters_after('Nessian Hornbeetle', ['Colossal Dreadmaw'])
no = counters_after('Nessian Hornbeetle', ['Grizzly Bears'])
check('Nessian Hornbeetle grows beside a power 4 creature', yes >= 1 and no == 0, (yes, no))
yes = counters_after('Packsong Pup', ['Runeclaw Bear', 'Watchwolf'])
no = counters_after('Packsong Pup', ['Runeclaw Bear'])
check('Packsong Pup grows beside another Wolf', yes >= 1 and no == 0, (yes, no))
print('FAILURES:', fails or 'none')
