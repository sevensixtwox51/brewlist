# Earthbend (Avatar Kyoshi and the family), Kindred Charge, Chandra Flameshaper, The Jolly Balloon Man,
# Deep Space 9, Dowsing Dagger, Lolth (Spider Queen), Vito (Fanatic of Aclazotz), Octavia
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *

def play(names, steps, extra=(), land='Forest'):
    """`names` enter at turn 3; `steps` is {turn: function of the game}, run as that turn starts."""
    seen = {}
    def stage(g, now):
        if now == 3:
            for name in names:
                enter(g, name)
        if now in steps:
            steps[now](g, seen)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(land, 40)] + [(x, 1) for x in list(names) + list(extra)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen

def once(cards, fn, turn=1):
    seen = {}
    scene([(x, 1) for x in cards] + [('Forest', 40)], lambda g: seen.__setitem__('v', fn(g)), turn=turn)
    return seen['v']

def note(key, look):
    return lambda g, seen: seen.__setitem__(key, look(g))

library = lambda g: len(g['table'].library)
foes = lambda g: sum(f['life'] for f in g['standing']())
of_type = lambda g, kind: sum(1 for c in g['creatures'] if kind in c['subtypes'])
body = lambda g, name: next(c for c in g['creatures'] if (c.get('card') or {}).get('name') == name)

kyoshi = play(['Avatar Kyoshi, Earthbender'], {3: note('a', foes), 5: note('b', foes), 6: note('lands', lambda g: sorted(g['power_of'](c) for c in g['creatures'] if 'Land' in c['subtypes']))})
check('Avatar Kyoshi earthbends an 8/8 land that attacks each turn', kyoshi['a'] - kyoshi['b'] >= 8 + 6 + 8, kyoshi)

def cub(g):
    enter(g, 'Badgermole Cub')
    return sorted(g['power_of'](c) for c in g['creatures'] if 'Land' in c['subtypes'])

def lesson(g):
    enter(g, 'Earthbending Lesson')
    return sorted(g['power_of'](c) for c in g['creatures'] if 'Land' in c['subtypes'])

check('"When this creature enters, earthbend 1" makes a 1/1 land creature', once(['Badgermole Cub'], cub, turn=4) == [1])
check('Earthbending Lesson makes a 4/4 land creature', once(['Earthbending Lesson'], lesson, turn=4) == [4])

def charge(g):
    for name in ('Elvish Visionary', 'Elvish Warrior', 'Grizzly Bears'):
        enter(g, name)
    before = of_type(g, 'Elf')
    enter(g, 'Kindred Charge')
    return of_type(g, 'Elf') - before

check('Kindred Charge copies every creature of the commonest type', once(['Elvish Visionary', 'Elvish Warrior', 'Grizzly Bears', 'Kindred Charge'], charge) == 2)

def chandra(g):
    enter(g, 'Craw Wurm')
    enter(g, 'Chandra, Flameshaper')
    ability = next(a for a in next(p for p in g['permanents'] if p['card']['name'] == 'Chandra, Flameshaper')['profile']['loyalty']['abilities'] if a['cost'] == 1)
    g['apply_effects'](ability, g['turn'], None)
    return of_type(g, 'Wurm')

check("Chandra's +1 makes a copy of a creature with haste", once(['Craw Wurm', 'Chandra, Flameshaper'], chandra) == 2)

balloon = play(['The Jolly Balloon Man', 'Elvish Visionary'], {4: note('a', library), 5: note('b', library)})
check('The Jolly Balloon Man copies a creature, and its arrival happens again', balloon['a'] - balloon['b'] == 1 + 1, balloon)

def station(g):
    enter(g, 'Grizzly Bears')
    before = library(g), len(g['table'].battlefield)
    enter(g, 'Deep Space 9')
    return before[0] - library(g), len(g['table'].battlefield) - before[1]

got = once(['Grizzly Bears', 'Deep Space 9'], station)
check('Deep Space 9 puts the permanents of the top four onto the battlefield', got == (5, 4), got)  # the Spacecraft itself, then four

dagger = play(['Grizzly Bears', 'Dowsing Dagger'], {3: lambda g, seen: g['attach'](g['equipment'][0], body(g, 'Grizzly Bears'), g['turn']),
                                                  4: note('gear', lambda g: (len(g['equipment']), g['vales'][0]))})
check('Dowsing Dagger turns into a land for three mana once it connects', dagger['gear'] == (0, 1), dagger)

def lolth(g):
    enter(g, 'Lolth, Spider Queen')
    enter(g, 'Grizzly Bears')
    perm = next(p for p in g['permanents'] if p['card']['name'] == 'Lolth, Spider Queen')
    before = g['pw_loyalty'].get(id(perm), g['starting_loyalty'](perm))
    g['remove_creature'](body(g, 'Grizzly Bears'), g['turn'])
    return g['pw_loyalty'].get(id(perm), g['starting_loyalty'](perm)) - before

check('Lolth gains loyalty when a creature of yours dies', once(['Lolth, Spider Queen', 'Grizzly Bears'], lolth) == 1)

def vito(g):
    enter(g, 'Vito, Fanatic of Aclazotz')
    start = foes(g)
    g['gave_up'](g['turn'], token=True)
    first = start - foes(g)
    g['gave_up'](g['turn'], token=True)
    second = start - foes(g)
    g['gave_up'](g['turn'], token=True)
    return first, second, of_type(g, 'Demon')

got = once(['Vito, Fanatic of Aclazotz'], vito)
check('Vito pays off the first, second and third sacrifice of a turn', got == (0, 6, 2), got)

def octavia(g):
    enter(g, 'Octavia, Living Thesis')
    enter(g, 'Grizzly Bears')
    g['on_spell_cast'](take(g, 'Lightning Bolt'), g['turn'])
    return g['power_of'](body(g, 'Grizzly Bears'))

check('Octavia makes a creature 8/8 on an instant or sorcery', once(['Octavia, Living Thesis', 'Grizzly Bears', 'Lightning Bolt'], octavia) == 8)

print('FAILURES:', fails or 'none')
