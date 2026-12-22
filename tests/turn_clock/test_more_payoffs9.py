# Omnath (Locus of All), Cosmic Crucible, Ephara, Mephitic Draught, Nadir Kraken, Rashmi,
# Iron Man (Modern Marvel), Liliana's Devotee, Price of Knowledge, Madame Null, Jacked Rabbit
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

def once(cards, fn):
    seen = {}
    scene([(x, 1) for x in cards] + [('Forest', 40)], lambda g: seen.__setitem__('v', fn(g)), turn=1)
    return seen['v']

def note(key, look):
    return lambda g, seen: seen.__setitem__(key, look(g))

library = lambda g: len(g['table'].library)
foes = lambda g: sum(f['life'] for f in g['standing']())
of_type = lambda g, kind: sum(1 for c in g['creatures'] if kind in c['subtypes'])
body = lambda g, name: next(c for c in g['creatures'] if (c.get('card') or {}).get('name') == name)

def drawn(names, turns=(3, 6)):
    """Cards gone from the library between two turns' starts."""
    seen = play(names, {turns[0]: note('a', library), turns[1]: note('b', library)})
    return seen['a'] - seen['b']

plain = drawn(['Grizzly Bears'])
check('Omnath puts an extra card in hand at each first main phase', drawn(['Omnath, Locus of All']) == plain + 3, plain)

def crucible(g):
    enter(g, 'Cosmic Crucible')
    return sum(len(p['profile']['main_mana']) for p in g['permanents'])

check('Cosmic Crucible adds four mana at each first main phase', once(['Cosmic Crucible'], crucible) == 4)

def copied(g):
    enter(g, 'Cosmic Crucible')
    before = library(g)
    g['on_spell_cast'](take(g, 'Divination'), g['turn'])
    first = before - library(g)
    g['on_spell_cast'](take(g, 'Divination'), g['turn'])
    return first, before - library(g)

got = once(['Cosmic Crucible', 'Divination', 'Divination'], copied)
check('... and copies one noncreature spell each turn', got[0] >= 2 and got[1] - got[0] <= 1, got)

check('Ephara draws after a turn a creature came in', drawn(['Ephara, God of the Polis', 'Grizzly Bears'], (3, 4)) == drawn(['Grizzly Bears'], (3, 4)) + 1)

def draught(g):
    before = library(g)
    enter(g, 'Mephitic Draught')
    return before - library(g)

check('Mephitic Draught draws a card as it arrives', once(['Mephitic Draught'], draught) == 1)

kraken = play(['Nadir Kraken'], {6: note('t', lambda g: (of_type(g, 'Tentacle'), body(g, 'Nadir Kraken')['counters']))})
check('Nadir Kraken pays for a counter and a Tentacle on each draw', kraken['t'][0] >= 2 and kraken['t'][0] == kraken['t'][1], kraken)

def rashmi(g):
    enter(g, 'Rashmi, Eternities Crafter')
    g['table'].library.insert(0, take(g, 'Grizzly Bears'))
    g['cast_this_turn'].clear()
    spell = take(g, 'Craw Wurm')
    g['cast_this_turn'].append(spell)
    g['on_spell_cast'](spell, g['turn'])
    return sorted(c['card']['name'] for c in g['creatures'] if c.get('card'))

got = once(['Rashmi, Eternities Crafter', 'Grizzly Bears', 'Craw Wurm'], rashmi)
check('Rashmi casts a cheaper card off the top for free', 'Grizzly Bears' in got, got)

marvel = drawn(['Iron Man, Modern Marvel', 'Ornithopter'])
check('Iron Man draws when it attacks beside another artifact creature', marvel >= drawn(['Iron Man, Modern Marvel', 'Grizzly Bears']) + 2, marvel)

zombie = play(["Liliana's Devotee", 'Daemogoth Titan', 'Soul Warden'], {5: note('z', lambda g: of_type(g, 'Zombie'))}, land='Swamp')
check("Liliana's Devotee pays for a Zombie after a creature died", zombie['z'] == 1, zombie)

price = play(['Price of Knowledge'], {3: note('a', foes), 5: note('b', foes)})
check('Price of Knowledge burns each opponent for the cards they hold', price['a'] - price['b'] == 2 * 3 * 4, price)

def null(g):
    enter(g, 'Madame Null, Power Broker')
    enter(g, 'Craw Wurm')
    return body(g, 'Craw Wurm')['counters']

check('Madame Null pays life to double a newcomer', once(['Madame Null, Power Broker', 'Craw Wurm'], null) == 6)

def rabbit(g):
    profile = next(c for c in g['deck'] if c['name'] == 'Jacked Rabbit')['profile']
    big, small = t._with_x(profile, 5), t._with_x(profile, 2)
    return big['enters_counters'], len(big['etb_special']) - len(small['etb_special'])

check('Jacked Rabbit enters with X counters and draws when X is 5', once(['Jacked Rabbit'], rabbit) == (5, 1))

print('FAILURES:', fails or 'none')
