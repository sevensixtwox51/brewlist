"""Hexproof, indestructible and ward that come from somewhere: they count against opponents who fight back."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import fight


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


gear = lambda name, kind: ((one(name).get('profile') or {}).get(kind) or {}).get('kw', set())
check('Darksteel Plate', 'indestructible' in gear('Darksteel Plate', 'equipment'), gear('Darksteel Plate', 'equipment'))
check('Alpha Authority', 'hexproof' in gear('Alpha Authority', 'aura'), gear('Alpha Authority', 'aura'))
check('Secret Invasion gives ward', 'ward' in gear('Secret Invasion', 'aura'), gear('Secret Invasion', 'aura'))
for name in ('Horrid Vigor', 'Valorous Stance'):
    check(name + ' is protection', one(name).get('protect'), '')
check('Sylvan Safekeeper', one('Sylvan Safekeeper').get('team_shield', {}).get('land'), one('Sylvan Safekeeper').get('team_shield'))
check('Liliana discards for it', one('Liliana the Faultless').get('team_shield', {}).get('discard'), one('Liliana the Faultless').get('team_shield'))
check('hexproof from black is part of their removal', 0 < (one('Knight of Grace').get('hex_share') or 0) < 1, one('Knight of Grace').get('hex_share'))
check('Paradise Druid', one('Paradise Druid').get('hex_share') == 1.0, one('Paradise Druid').get('hex_share'))
check('you have hexproof', one('Keen-Eared Sentry').get('you_hexproof'), '')
check('Avacyn flashes in to save the team', one('Archangel Avacyn // Avacyn, the Purifier').get('flash_guard'), '')

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Isamaru, Hound of Konda'
BASE = [('Plains', 30), ('Serra Angel', 14), ('Grizzly Bears', 14)]


def damage(extra, stripped=False, n=600):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep(BASE + [(extra, 20)], CMD)
    if stripped:  # the same card with its protection taken off
        for x in deck:
            if x['name'] == extra:
                x['profile'] = {**x['profile'], 'equipment': {**x['profile']['equipment'], 'kw': x['profile']['equipment']['kw'] - {'hexproof', 'indestructible'}}}
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s), 'fight')['damage'] for s in range(n))


for name in ('Darksteel Plate', 'Swiftfoot Boots'):
    bare, got = damage(name, True), damage(name)
    check(name + ' keeps your creatures alive', got > bare, (bare, got))
print('FAILURES:', fails if fails else 'none')
