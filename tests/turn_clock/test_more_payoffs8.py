# Steel-Plume Marshal, Skanos Dragonheart, Nested Shambler, Ayara's Oathsworn, Spawning Kraken,
# Questing Druid, the spore-counter Thallids, Tinybones Joins Up, Cultist of the Absolute
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *

def play(names, steps, extra=()):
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
    deck, cmd, colors, combos, _ = prep([(x, 1) for x in list(names) + list(extra)] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen

def note(key, look):
    return lambda g, seen: seen.__setitem__(key, look(g))

body = lambda g, name: next(c for c in g['creatures'] if (c.get('card') or {}).get('name') == name)
counters = lambda g, name: body(g, name)['counters']
of_type = lambda g, kind: sum(1 for c in g['creatures'] if kind in c['subtypes'])
foes = lambda g: sum(f['life'] for f in g['standing']())

marshal = play(['Steel-Plume Marshal', 'Serra Angel'], {3: note('before', foes), 4: note('after', foes)})
check('Steel-Plume Marshal gives the other flying attackers +2/+2', marshal['before'] - marshal['after'] == 3 + 6, marshal)

skanos = play(['Skanos Dragonheart', 'Shivan Dragon'], {3: note('before', foes), 4: note('after', foes)})
check('Skanos Dragonheart adds the greatest power among your other Dragons', skanos['before'] - skanos['after'] == 4 + 5 + 5, skanos)

def shambler(g):
    enter(g, 'Nested Shambler')
    it = body(g, 'Nested Shambler')
    g['add_counters'](it, 2)
    before = of_type(g, 'Squirrel')
    g['remove_creature'](it, g['turn'])
    return of_type(g, 'Squirrel') - before

seen = {}
scene([('Nested Shambler', 1), ('Forest', 40)], lambda g: seen.__setitem__('n', shambler(g)), turn=1)
check('Nested Shambler leaves a Squirrel for each point of power', seen['n'] == 3, seen)

def grown(g, seen):
    g['add_counters'](body(g, "Ayara's Oathsworn"), 3)
    dragon = take(g, 'Shivan Dragon')
    g['table'].library.append(dragon)

oath = play(["Ayara's Oathsworn"], {3: grown, 4: lambda g, seen: seen.update(
    counters=counters(g, "Ayara's Oathsworn"), found=any(c['name'] == 'Shivan Dragon' for c in g['table'].hand))}, extra=['Shivan Dragon'])
check("Ayara's Oathsworn reaches four counters and searches for a card", oath['counters'] == 4 and oath['found'], oath)

kraken = play(['Spawning Kraken'], {4: note('new', lambda g: sum(1 for c in g['creatures'] if c['token'] and 'Kraken' in c['subtypes']))})
check('Spawning Kraken makes a Kraken when a Kraken connects', kraken['new'] == 1, kraken)

def druid(g):
    enter(g, 'Questing Druid')
    g['on_spell_cast'](take(g, 'Lightning Bolt'), g['turn'])
    bolt = counters(g, 'Questing Druid')
    g['on_spell_cast'](take(g, 'Giant Growth'), g['turn'])
    return bolt, counters(g, 'Questing Druid')

seen = {}
scene([('Questing Druid', 1), ('Lightning Bolt', 1), ('Giant Growth', 1), ('Forest', 40)], lambda g: seen.__setitem__('q', druid(g)), turn=1)
check('Questing Druid grows on a red spell, not on a green one', seen['q'] == (1, 1), seen)

spores = play(['Thallid'], {5: note('early', lambda g: of_type(g, 'Saproling')), 7: note('later', lambda g: of_type(g, 'Saproling'))})
check('Thallid makes a Saproling every third upkeep', spores['early'] == 0 and spores['later'] == 1, spores)

sower = play(['Thallid', 'Sporesower Thallid'], {6: note('n', lambda g: of_type(g, 'Saproling'))})
check('Sporesower Thallid speeds up the other Fungus and makes its own', sower['n'] >= 2, sower)

titan = play(['Daemogoth Titan', 'Soul Warden'], {4: note('left', lambda g: sorted(c['card']['name'] for c in g['creatures']))})
check('Daemogoth Titan sacrifices a creature when it attacks', titan['left'] == ['Daemogoth Titan'], titan)

def bones(g):
    enter(g, 'Tinybones Joins Up')
    start = foes(g)
    enter(g, 'Grizzly Bears')
    plain = start - foes(g)
    enter(g, 'Isamaru, Hound of Konda')
    return plain, start - foes(g)

seen = {}
scene([('Tinybones Joins Up', 1), ('Grizzly Bears', 1), ('Isamaru, Hound of Konda', 1), ('Forest', 40)], lambda g: seen.__setitem__('t', bones(g)), turn=1)
check('Tinybones Joins Up drains each opponent when a legendary creature arrives', seen['t'] == (0, 3), seen)

def lead(g, seen):
    enter(g, 'Cultist of the Absolute')
    body(g, 'Grizzly Bears')['cmd'] = True
    boss = body(g, 'Grizzly Bears')
    seen['size'] = g['power_of'](boss), 'flying' in g['keywords_of'](boss)

cult = play(['Grizzly Bears', 'Soul Warden'], {3: lead, 4: note('left', lambda g: sorted(c['card']['name'] for c in g['creatures']))},
            extra=['Cultist of the Absolute'])
check('Cultist of the Absolute makes the commander bigger and flying', cult['size'] == (5, True), cult)
check('... and costs a creature each upkeep', 'Soul Warden' not in cult['left'], cult)

print('FAILURES:', fails or 'none')
