import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# more popular triggers: a big attack (Twenty-Toed Toad, Aurelia), Tribute to the World Tree, Xenagos, Maester Seymour, Endrek Sahr, Bred for the Hunt

def at_turn_4(names, look, off=None, setup=None, extra=()):
    """`look(game)` at the start of turn 4, after `names` went out on turn 3 and attacked; `off` switches a module regex off."""
    seen = {}
    def stage(g, turn):
        if turn == 3:
            for n in names:
                enter(g, n)
            if setup:
                setup(g)
        if turn == 4 and 'v' not in seen:
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    kept = getattr(t, off) if off else None
    if off:
        setattr(t, off, re.compile(r'^never$'))
    try:
        deck, cmd, colors, combos, _ = prep([(x, 1) for x in list(names) + list(extra)] + [('Forest', 40)], None)
        n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    finally:
        if off:
            setattr(t, off, kept)
    return seen['v']

counters = lambda g: sorted(c['counters'] for c in g['creatures'])
library = lambda g: len(g['table'].library)
board = ['Grizzly Bears', 'Hill Giant', 'Craw Wurm']

toad = at_turn_4(['Twenty-Toed Toad'] + board[:1], counters)
alone = at_turn_4(['Twenty-Toed Toad'], counters)
check('Twenty-Toed Toad grows when it attacks with another creature', max(toad) >= 1 and max(alone) == 0, (toad, alone))

big = at_turn_4(['Aurelia, the Law Above'] + board, library)
big_off = at_turn_4(['Aurelia, the Law Above'] + board, library, off='_ATTACK_MANY_RE')
small = at_turn_4(['Aurelia, the Law Above'], library)
small_off = at_turn_4(['Aurelia, the Law Above'], library, off='_ATTACK_MANY_RE')
check('Aurelia draws when four creatures attack', big_off - big == 1, (big, big_off))
check('and not when it attacks alone', small == small_off, (small, small_off))

tribute = at_turn_4(['Tribute to the World Tree', 'Grizzly Bears', 'Craw Wurm'], counters)
check('Tribute to the World Tree puts two counters on a small creature and none on a big one', tribute.count(2) >= 1 and max(tribute) == 2 and 0 in tribute, tribute)
cards = at_turn_4(['Tribute to the World Tree', 'Craw Wurm'], library)
none = at_turn_4(['Rest in Peace', 'Craw Wurm'], library)
check('and draws for the big one', none - cards == 1, (cards, none))

hurt = lambda g: g['damage']
xen = at_turn_4(['Xenagos, God of Revels', 'Craw Wurm'], hurt)
plain = at_turn_4(['Rest in Peace', 'Craw Wurm'], hurt)
check('Xenagos adds the creature\'s power to itself at combat', xen - plain == 6, (xen, plain))
def sick(g):
    for c in g['creatures']:
        c['ready'] = 4
hasty = at_turn_4(['Xenagos, God of Revels', 'Grizzly Bears'], hurt, setup=sick)
slow = at_turn_4(['Rest in Peace', 'Grizzly Bears'], hurt, setup=sick)
check('and lets one that just arrived attack', hasty - slow == 4, (hasty, slow))

seymour = at_turn_4(['Maester Seymour', 'Grizzly Bears'], counters)
check('Maester Seymour puts counters equal to its power on another creature', max(seymour) >= 1, seymour)

def thrulls(g):
    return sum(1 for c in g['creatures'] if 'Thrull' in c['subtypes']), any(p['card']['name'] == 'Endrek Sahr, Master Breeder' for p in g['permanents'])
def cast(g):
    g['on_spell_cast'](take(g, 'Hill Giant'), 3)
before = at_turn_4(['Endrek Sahr, Master Breeder'], thrulls, extra=['Hill Giant', 'Craw Wurm'])
once = at_turn_4(['Endrek Sahr, Master Breeder'], thrulls, setup=cast, extra=['Hill Giant', 'Craw Wurm'])
def cast_twice(g):
    cast(g)
    g['on_spell_cast'](take(g, 'Craw Wurm'), 3)
twice = at_turn_4(['Endrek Sahr, Master Breeder'], thrulls, setup=cast_twice, extra=['Hill Giant', 'Craw Wurm'])
check('Endrek Sahr makes a Thrull for each point of a creature spell\'s mana value', once[0] - before[0] == 4 and once[1], (before, once))
check('and is sacrificed once seven Thrulls are out', twice[0] - before[0] == 10 and not twice[1], (before, twice))

marks = []
def marked(g):
    marks.clear()
    for c in g['creatures']:
        if c['power'] == 2:
            c['counters'] = 1
            marks.append(c)
bred = at_turn_4(['Bred for the Hunt', 'Grizzly Bears'], library, setup=marked)
bare = at_turn_4(['Bred for the Hunt', 'Grizzly Bears'], library)
check('Bred for the Hunt draws for each creature with a counter that connects', marks and bare - bred == len(marks), (bred, bare, len(marks)))
print('FAILURES:', fails or 'none')
