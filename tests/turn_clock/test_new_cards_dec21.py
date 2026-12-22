import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# Cards added to the collection on 2026-12-20/21 that the coverage audit found unread: Craterhoof Behemoth, Midnight Mayhem

def run(names, look, turn=3, extra=(), at=None):
    at = at or turn
    seen = {}
    def stage(g, now):
        if now == turn:
            for n in names:
                enter(g, n)
        if now == at and 'v' not in seen:
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    deck, cmd, colors, combos, _ = prep([(x, 1) for x in list(names) + list(extra)] + [('Forest', 40)], None)
    n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    return seen['v']

def hoof(g):
    for c in g['creatures']:
        c['ready'] = 0  # an old board, ready to swing
    before = len(g['creatures'])
    enter(g, 'Craterhoof Behemoth')
    return [(g['power_of'](c), 'trample' in c['kw']) for c in g['creatures']], before
boosted, before = run(['Grizzly Bears', 'Hill Giant'], hoof, extra=['Craterhoof Behemoth'])
check('Craterhoof Behemoth gives every creature trample and +X/+X, X the number of creatures',
      before == 3 and all(tr for _, tr in boosted) and sorted(p for p, _ in boosted) == [2 + 4, 2 + 4, 3 + 4, 5 + 4], (boosted, before))  # a Bear, another 2/2, Hill Giant, itself

mayhem = run(['Midnight Mayhem'], lambda g: sorted((c['ready'] <= 3) for c in g['creatures'] if 'Gremlin' in c['subtypes']), extra=[])
check('Midnight Mayhem makes three Gremlins that can attack at once', mayhem == [True] * 3, mayhem)
print('FAILURES:', fails or 'none')
