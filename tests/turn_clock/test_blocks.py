import os, sys, subprocess
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# what the other side has
check('nothing blocks before turn 4', t._blockers_at(3)[:2] == (0, 0), t._blockers_at(3))
check('turn 8: three blockers, one of which can stop a flyer', t._blockers_at(8) == (2, 1, 3), t._blockers_at(8))
check('never more than four', sum(t._blockers_at(12)[:2]) == t.BLOCKERS_MAX, t._blockers_at(12))

# the switch
def flag(env):
    return subprocess.run([sys.executable, '-c', 'from brewlist import turn_clock as t; print(t.BLOCKS)'], capture_output=True, text=True,
                          env={**os.environ, **env}).stdout.strip()
check('blocks are on by default', flag({'BREWLIST_BLOCKS': '1'}) == 'True', flag({'BREWLIST_BLOCKS': '1'}))
check('BREWLIST_BLOCKS=0 turns them off', flag({'BREWLIST_BLOCKS': '0'}) == 'False', flag({'BREWLIST_BLOCKS': '0'}))

# what it does to a game
W = instrumented(', dmg=damage')
lands = [('Plains', 19), ('Swamp', 19)]
def game(cards, boss, blocks, turns=9, games=60):
    W['BLOCKS'] = blocks
    runs = [peek(cards, boss, turns, seed, None, n=W) for seed in range(games)]
    return (round(sum(r['dmg'] for r in runs) / games, 1), round(sum(len(r['creatures']) for r in runs) / games, 1))
ground = lands + [('Bronze Sable', 30)]
open_dmg, open_board = game(ground, 'Teysa Karlov', False)
shut_dmg, shut_board = game(ground, 'Teysa Karlov', True)
check('blockers cut what plain 2/1s deal', shut_dmg < 0.6 * open_dmg, (open_dmg, shut_dmg))
check('and the creatures that would only die to a block stay home, not die', shut_board >= 0.8 * open_board, (open_board, shut_board))

flyers = lands + [('Vampire Interloper', 30)]
fly_open, _ = game(flyers, 'Teysa Karlov', False)
fly_shut, _ = game(flyers, 'Teysa Karlov', True)
check('flyers are hurt much less than ground creatures', fly_shut / fly_open > shut_dmg / open_dmg + 0.2, (fly_open, fly_shut, open_dmg, shut_dmg))
print('FAILURES:', fails or 'none')
