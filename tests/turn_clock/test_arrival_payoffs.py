import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# creature-arrival and death payoffs of popular cards: Ayara's drain for black creatures, Marionette Apprentice, Guardian Project, Jadar, a Lieutenant

def at_turn_3(names, look, commander=None, with_commander=False, turn=3):
    """`look(game)` after `names` were put onto the battlefield one by one at the start of turn 3."""
    seen = {}
    def stage(g, turn_now):
        if turn_now == turn and 'v' not in seen:
            for n in names:
                if callable(n):
                    n(g)
                else:
                    enter(g, n)
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(x, 1) for x in names if isinstance(x, str)] + [('Swamp', 40)], commander)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['v']

hurt = lambda g: g['pings'][0]  # one-point hits so far (a snapshot of the game's plain numbers would not move)
black = at_turn_3(['Ayara, First of Locthwain', 'Vampire Nighthawk'], hurt)
green = at_turn_3(['Ayara, First of Locthwain', 'Grizzly Bears'], hurt)
check('Ayara drains for each black creature, itself included, and not for a green one', black - green == 1 and green >= 1, (black, green))

def lose_one(g):
    g['give_up'](next(c for c in g['creatures'] if 'Bear' in c['subtypes'] or c['power'] == 2 and not c['token']), g['turn'])
dead = at_turn_3(['Marionette Apprentice', 'Hill Giant', lambda g: g['give_up'](next(c for c in g['creatures'] if c['power'] == 3), 3)], hurt)
quiet = at_turn_3(['Marionette Apprentice', 'Hill Giant'], hurt)
check('Marionette Apprentice drains when one of your creatures dies', dead - quiet >= 1, (dead, quiet))

drawn = lambda g: g['table'].drawn
first = at_turn_3(['Guardian Project', 'Hill Giant'], drawn)
twice = at_turn_3(['Guardian Project', 'Hill Giant', 'Hill Giant'], drawn)
none = at_turn_3(['Hill Giant', 'Hill Giant'], drawn)
check('Guardian Project draws for a creature with a new name', first - at_turn_3(['Hill Giant'], drawn) == 1, first)
check('and not for a second one with the same name', twice == first, (twice, first))

def decayed_zombies(g):
    return sum(1 for c in g['creatures'] if c['token'] and 'Zombie' in c['subtypes'])
import itertools
jadar = after = None
seen = {}
def stage(g, turn):
    if turn == 3:
        enter(g, 'Jadar, Ghoulcaller of Nephalia')
    if turn == 4:
        seen['n'] = sum(1 for c in g['creatures'] if c['token'] and 'Zombie' in c['subtypes'])
n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
n['BLOCKS'] = t.BLOCKS = False
n['STAGE'] = (stage,)
deck, cmd, colors, combos, _ = prep([('Jadar, Ghoulcaller of Nephalia', 1), ('Swamp', 40)], None)
n['_play'](deck, cmd, colors, combos, random.Random(2), None)
check('Jadar makes a decayed Zombie at the end step when it has none', seen['n'] >= 1, seen)

apprentice = prep([('Loyal Apprentice', 1)], 'Krenko, Mob Boss')[0][0]['profile']['end_if']
check('Loyal Apprentice reads as a combat trigger needing the commander, with a hasty Thopter', apprentice and apprentice[0]['cond'] == ('commander', 1) and apprentice[0]['when'] == 'combat'
      and 'haste' in apprentice[0]['tokens'][0][5], apprentice)

def thopters(g):
    return sum(1 for c in g['creatures'] if 'Thopter' in c['subtypes'])
def play_cmd(g):
    g['deal_each'](g['resolve'](g['commander'], g['turn']))
def swing(names, cmd):
    seen = {}
    def stage(g, turn):
        if turn == 3:
            for x in names:
                x(g) if callable(x) else enter(g, x)
        if turn == 4 and 'v' not in seen:
            seen['v'] = thopters(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cm, colors, combos, _ = prep([(x, 1) for x in names if isinstance(x, str)] + [('Mountain', 40)], cmd)
    n['_play'](deck, cm, colors, combos, random.Random(2), None)
    return seen['v']
withcmd = swing(['Loyal Apprentice', play_cmd], 'Krenko, Mob Boss')
without = swing(['Loyal Apprentice'], 'Krenko, Mob Boss')
check('Loyal Apprentice makes a Thopter at combat only with the commander out', withcmd >= 1 and without == 0, (withcmd, without))
print('FAILURES:', fails or 'none')
