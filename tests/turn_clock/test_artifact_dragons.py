import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Draconic Visitor', 1), ('Mountain', 1)])
visitor = next(x for x in deck if x['name'] == 'Draconic Visitor')
check('Draconic Visitor reads its replacement', visitor['profile']['artifact_dragons'], None)
W = instrumented()
base = [('Mountain', 14), ('Plains', 8), ('Prosperous Innkeeper', 10), ('Sol Ring', 1)]
def dmg(extra, seeds=60):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 10, s, None, W)['damage'] for s in range(seeds)) / seeds
more, less = dmg([('Draconic Visitor', 4)]), dmg([('Mountain', 4)])
check('and Treasures from a deck of Innkeepers become Dragons that hit', more > less + 2, (more, less))

# with Ganax, each Dragon that enters makes a Treasure, which is a Dragon instead: a loop nothing can stop
PIECES = [('Draconic Visitor', 1), ('Ganax, Astral Hunter', 1), ('Dragon Tempest', 1), ('Mountain', 40)]
seen = {}
def loop(g, payoff):
    for name in ['Draconic Visitor'] + (['Dragon Tempest'] if payoff else []):
        enter(g, name)
    ganax = take(g, 'Ganax, Astral Hunter')
    g['table'].hand[:] = [ganax]
    seen['held'] = g['closes_dragon_loop'](ganax)
    seen['castable'] = g['pay_for'](ganax, [{'R'}] * 8) is not None
    seen['dragons'] = -len(g['creatures'])
    try:
        g['deal_each'](g['resolve'](ganax, g['turn']))   # put onto the battlefield all the same
    finally:
        seen['dragons'] += len(g['creatures'])

# staged on turn one, before the deck has cast any of the pieces by itself
got = scene(PIECES, lambda g: loop(g, False), turn=1)
check('with nothing to end it, Ganax is kept in hand', seen['held'] and not seen['castable'], seen)
check('and the loop, if it starts anyway, draws the game: no win', got and got['kill_turn'] is None and got['table_turn'] is None, got)
got = scene(PIECES, lambda g: loop(g, True), turn=1)
check('with Dragon Tempest out it is cast', not seen['held'] and seen['castable'], seen)
check('and the loop kills the table that turn', got and got['table_turn'] == 1 and got['kill_turn'] == 1, got)
check('the game ending as the last opponent dies, not after every turn of the loop', 0 < seen['dragons'] < 30, seen)

# "whenever Ganax or another Dragon enters" counts Ganax's own arrival, and so does every "a creature of yours" like it
def own(g):
    rocks = lambda: sum(1 for e in g['table'].battlefield if not e.get('land'))
    before = rocks()
    g['deal_each'](g['resolve'](take(g, 'Ganax, Astral Hunter'), g['turn']))
    seen['treasures'] = rocks() - before
    life = g['standing']()[0]['life']
    g['deal_each'](g['resolve'](take(g, 'Kalastria Healer'), g['turn']))
    seen['drained'] = life - g['standing']()[0]['life']

seen.clear()
scene([('Ganax, Astral Hunter', 1), ('Kalastria Healer', 1), ('Mountain', 40)], own, turn=1)
check('a creature cast sees its own arrival, once', seen == {'treasures': 1, 'drained': 1}, seen)

print('FAILURES:', fails or 'none')
