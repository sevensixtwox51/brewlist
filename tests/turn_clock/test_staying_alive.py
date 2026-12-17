"""Against opponents who fight back: you can't lose, their damage is prevented, their creatures are exiled instead of dying."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


for name in ('Platinum Angel', 'Darksteel Angel'):
    check(name, one(name).get('no_lose'), '')
for name in ('Comeuppance', 'Deflecting Palm', "Gideon's Sacrifice"):
    check(name + ' is a fog', one(name).get('fog'), '')
check('Spore Frog', one('Spore Frog').get('dies_fog'), '')
for name in ('Stone of Erech', 'Garruk, Veiled Butcher', 'Shelob, Dread Weaver', 'Leyline of the Void'):
    check(name + ' keeps their graveyard empty', (one(name).get('grave_hate') or {}).get('how') == 'static', one(name).get('grave_hate'))
check('Leyline starts out', one('Leyline of the Void').get('opening_free'), '')

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Isamaru, Hound of Konda'


def deaths(extra, n=600):
    ns['MAX_TURN'] = 14
    deck, cmd, colors, combos, _ = prep([('Plains', 45), (extra, 30)], CMD)
    return sum(bool(ns['_play'](deck, cmd, colors, combos, random.Random(s), 'fight').get('died')) for s in range(n))


bare = deaths('Mind Stone')
check('Platinum Angel means dying less', deaths('Platinum Angel') < bare, (bare, deaths('Platinum Angel')))
print('FAILURES:', fails if fails else 'none')
