import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# Ticket Booth // Tunnel of Hate, Gix, Goldnight Commander, Devilish Valet, Kolaghan, Dromoka, Najeela, Bitter Work

def run(names, look, turn=3, setup=None, at=None, extra=()):
    at = at or turn + 1
    seen = {}
    def stage(g, now):
        if now == turn:
            for n in names:
                enter(g, n)
            if setup:
                setup(g)
            if at == turn:
                seen['v'] = look(g)
        if now == at and at != turn and 'v' not in seen:
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(x, 1) for x in list(names) + list(extra)] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['v']

hurt = lambda g: g['damage']
library = lambda g: len(g['table'].library)

door = prep([('Ticket Booth // Tunnel of Hate', 1)], 'Krenko, Mob Boss')[0][0]
check('Tunnel of Hate (Ticket Booth\'s other door) gives an attacker double strike', door['locked']['profile']['hive'].get('k_booth'), door['locked']['profile'])

gix = run(['Gix, Yawgmoth Praetor', 'Craw Wurm'], library)
none = run(['Rest in Peace', 'Craw Wurm'], library)
check('Gix draws a card when a creature connects', gix < none, (gix, none))

def newcomer_power(g):
    before = {id(c) for c in g['creatures']}
    enter(g, 'Grizzly Bears')
    new = next(c for c in g['creatures'] if id(c) not in before)
    return sorted(g['power_of'](c) for c in g['creatures'] if id(c) != id(new)), g['power_of'](new)
gold = run(['Goldnight Commander', 'Craw Wurm'], newcomer_power, at=3, extra=['Grizzly Bears'])
check('Goldnight Commander gives every creature +1/+1 when another arrives', gold[1] == 3 and gold[0] == [4, 8], gold)  # the Wurm and the Bears both arrived after it: Commander 2+2, Wurm 6+2; the Bears themselves 2+1

def valet(g):
    body = next(c for c in g['creatures'] if (c.get('card') or {}).get('name') == 'Devilish Valet')
    before = g['power_of'](body)
    enter(g, 'Grizzly Bears')
    return before, g['power_of'](body)
val = run(['Devilish Valet'], valet, at=3, extra=['Grizzly Bears'])
check('Devilish Valet doubles its power when another creature arrives', val[1] == 2 * val[0], val)

def swing(names, extra=()):
    return run(names, hurt, extra=extra)
kol = swing(['Kolaghan, the Storm\'s Fury', 'Craw Wurm'])
check('Kolaghan gives every attacker +1/+0 for each Dragon that attacks', kol == 4 + 6 + 2, kol)  # Kolaghan 4, the Wurm 6, and one more each (10 without it)

dromoka = run(['Dromoka, the Eternal', 'Grizzly Bears'], lambda g: sorted(c['counters'] for c in g['creatures']))
check('Dromoka bolsters 2 each time a Dragon attacks', sum(dromoka) >= 2, dromoka)

naj = run(['Najeela, the Blade-Blossom'], lambda g: sum(1 for c in g['creatures'] if 'Warrior' in c['subtypes']), at=5)
check('Najeela makes a Warrior token for each Warrior that attacks', naj >= 3, naj)

bitter = run(['Bitter Work', 'Craw Wurm'], library)
check('Bitter Work draws when a creature with power 4 or more attacks', bitter < none, (bitter, none))
print('FAILURES:', fails or 'none')
