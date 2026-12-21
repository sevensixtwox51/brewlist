import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# "{T}: deal 1 damage ... Whenever you cast a (noncreature | instant or sorcery) spell, untap this creature": each spell is one more ping

def lost(name, casts):
    """Life the opponents lose over turn 4 with `name` out and `casts` spells cast that turn, less what a plain creature does."""
    seen = {}
    def stage(g, turn):
        if turn == 4:
            enter(g, name)
            for _ in range(casts):
                g['on_spell_cast'](take(g, 'Opt'), turn)
            seen['life'] = sum(f['life'] for f in g['standing']())
        if turn == 5:
            seen['lost'] = seen['life'] - sum(f['life'] for f in g['standing']())
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 4:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(name, 1), ('Opt', 5), ('Island', 30)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['lost']

for name, per in (('Thermo-Alchemist', 3), ('Kindlespark Duo', 1)):   # it hits each of three opponents, the Duo one
    none, two = lost(name, 0), lost(name, 2)
    check(f'{name} pings once untouched and once more for each spell', two == none + 2 * per and none >= per, (none, two))
print('FAILURES:', fails or 'none')
