import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
for name in ('Desert Were-Worm', 'Gigantoad', 'Snarling Warg', 'Gaelicat', 'Tempest Djinn', 'Boneclub Berserker', 'Angel of Vitality', 'Multani, Yavimaya\'s Avatar', 'Zell Dincht'):
    check(name + ' has a self boost', bool(profile_of(name)['self_boost']), profile_of(name)['self_boost'])
check('a plain creature has none', profile_of('Grizzly Bears')['self_boost'] == [], '')
def top(cards, turns, name, games=40):
    out = 0
    for seed in range(games):
        r = peek(cards, None, turns, seed)
        out += max([p for p, *_ in r['creatures']], default=0)
    return out / games
worms = top([('Desert Were-Worm', 6), ('Mountain', 20)], 8, 'worm')
island = top([('Desert Were-Worm', 6), ('Island', 20)], 8, 'worm')
check('a creature grows with the Mountains it counts', worms > island + 4, (worms, island))
big = top([('Gigantoad', 6), ('Forest', 20)], 9, 'toad')
small = top([('Gigantoad', 6), ('Forest', 20)], 5, 'toad')
check('"seven or more lands" turns on only once the lands are there', big > small + 1, (big, small))
warg = top([('Snarling Warg', 4), ('Goblin Chainwhirler', 4), ('Mountain', 20)], 6, 'warg')
bare = top([('Snarling Warg', 4), ('Grizzly Bears', 4), ('Mountain', 20)], 6, 'warg')
check('a Goblin or Orc turns the other condition on', warg >= bare, (warg, bare))
print('FAILURES:', fails or 'none')
