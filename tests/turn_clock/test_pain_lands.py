import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms

# a pain land costs life only for a colored pip, and only when nothing else could pay it
check('Battlefield Forge costs 1 life', ms.pain_of(gp[c.normalize_name('Battlefield Forge')]['oracle_text']) == 1, '')
check('a horizon land that costs life for its mana counts too', ms.pain_of('{T}, Pay 1 life: Add {G} or {U}.') == 1, '')
check('a basic land costs nothing', ms.pain_of(gp[c.normalize_name('Mountain')]['oracle_text']) == 0, '')
check('a gain land costs nothing', ms.pain_of(gp[c.normalize_name('Swiftwater Cliffs')]['oracle_text']) == 0, '')

def life_after(land, turns=8, games=30):
    deck, cmd, colors, combos, _ = prep([(land, 16), ('Goblin Chainwhirler', 10), ('Lightning Bolt', 6)])
    t.TRACE, t.MAX_TURN = True, turns
    try:
        return sum(t._play(deck, cmd, colors, combos, random.Random(s), None)['board']['life'] for s in range(games)) / games
    finally:
        t.TRACE, t.MAX_TURN = False, 12
pain, plain = life_after('Battlefield Forge'), life_after('Mountain')
check('red spells paid with pain lands lose life, with Mountains none', pain < plain - 5 and plain == 40, (pain, plain))

# the colorless mode is free: a land that only pays generic costs nothing
deck, cmd, colors, combos, _ = prep([('Battlefield Forge', 16), ('Juggernaut', 10), ('Sol Ring', 4)])
t.TRACE, t.MAX_TURN = True, 8
lives = [t._play(deck, cmd, colors, combos, random.Random(s), None)['board']['life'] for s in range(20)]
t.TRACE, t.MAX_TURN = False, 12
check('colorless spells with pain lands cost no life', min(lives) == 40, min(lives))
print('FAILURES:', fails or 'none')
