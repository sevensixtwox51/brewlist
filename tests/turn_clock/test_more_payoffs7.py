import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# Good-Fortune Unicorn, Shaman of the Great Hunt, Quilled Greatwurm, Windreader Sphinx, Rigo

seen = {}

def run(names, look, turn=3, at=5, extra=()):
    def stage(g, now):
        if now == turn:
            for n in names:
                enter(g, n)
        if now == at:
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(x, 1) for x in list(names) + list(extra)] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['v']

library = lambda g: len(g['table'].library)
counters = lambda g: sum(c['counters'] for c in g['creatures'])

def unicorn(g):
    enter(g, 'Good-Fortune Unicorn')
    before = counters(g)
    enter(g, 'Grizzly Bears')
    seen['u'] = counters(g) - before
scene([('Good-Fortune Unicorn', 1), ('Grizzly Bears', 1), ('Forest', 40)], unicorn, turn=1)
check('Good-Fortune Unicorn puts a counter on each creature that arrives', seen['u'] == 1, seen)

shaman = run(['Shaman of the Great Hunt', 'Grizzly Bears'], counters)
plain = run(['Rest in Peace', 'Grizzly Bears'], counters)
check('Shaman of the Great Hunt grows each creature that connects', shaman > plain, (shaman, plain))
wurm = run(['Quilled Greatwurm', 'Grizzly Bears'], counters)
check('Quilled Greatwurm adds as many counters as the damage dealt', wurm >= plain + 6, (wurm, plain))

sphinx = run(['Windreader Sphinx', 'Grizzly Bears'], library)
base = run(['Rest in Peace', 'Grizzly Bears'], library)
check('Windreader Sphinx draws when it (a flier) attacks', sphinx < base, (sphinx, base))
rigo = run(['Rigo, Streetwise Mentor', 'Soul Warden'], library)
base = run(['Rest in Peace', 'Soul Warden'], library)
check('Rigo draws when a creature with power 1 or less attacks', rigo < base, (rigo, base))

regent = run(['Necropolis Regent', 'Grizzly Bears'], counters)
check('Necropolis Regent adds as many counters as the damage dealt', regent >= plain + 6, (regent, plain))

def tread(g):
    enter(g, 'Where Ancients Tread')
    foes = lambda: sum(f['life'] for f in g['standing']())
    before = foes()
    enter(g, 'Grizzly Bears')
    small = before - foes()
    enter(g, 'Craw Wurm')
    seen['tread'] = (small, before - small - foes() if False else (before - small) - foes())
scene([('Where Ancients Tread', 1), ('Grizzly Bears', 1), ('Craw Wurm', 1), ('Forest', 40)], tread, turn=1)
check('Where Ancients Tread deals 5 only when a creature with power 5 or more arrives', seen['tread'] == (0, 5), seen)
print('FAILURES:', fails or 'none')
