import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# "At the beginning of combat on your turn, ..." pumps in every common wording must raise the damage of the attack

def hit(name, others):
    """Damage dealt to the table on turn 3 with `name` and `others` out."""
    seen = {}
    def stage(g, turn):
        if turn == 3:
            for n in [name] + others:
                enter(g, n)
            seen['before'] = sum(f['life'] for f in g['standing']())
        if turn == 4:
            seen['hit'] = seen['before'] - sum(f['life'] for f in g['standing']())
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(name, 1)] + [(o, 1) for o in others] + [('Mountain', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['hit']

import re
bears = ['Grizzly Bears', 'Runeclaw Bear']
for name, extra in (('Battle-Rattle Shaman', 2), ('Kamahl, Heart of Krosa', 9)):
    real = (t._COMBAT_PUMP_RE, t._COMBAT_TEAM_RE)
    t._COMBAT_PUMP_RE = t._COMBAT_TEAM_RE = re.compile('^never$')   # the same board with the line unread
    plain = hit(name, bears)
    t._COMBAT_PUMP_RE, t._COMBAT_TEAM_RE = real
    boosted = hit(name, bears)
    check(f'{name} adds {extra} damage to the attack', boosted - plain >= extra, (plain, boosted))
# "Whenever this creature attacks, it gets +1/+0 until end of turn for each other attacking creature"
real = t._attack_boosts
t._attack_boosts = lambda lines: []
plain = hit('Rampaging Classmate', bears)
t._attack_boosts = real
boosted = hit('Rampaging Classmate', bears)
check('Rampaging Classmate gets +1/+0 for each other attacker', boosted - plain >= 2, (plain, boosted))
print('FAILURES:', fails or 'none')
