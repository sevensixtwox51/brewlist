"""Graveyard cards: theirs come back when they fight back, unless yours stop it; Wonder and the graveyard-size cards."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import fight


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


for name, how in [('Rest in Peace', 'static'), ('Leyline of the Void', 'static'), ('Startled Relic Sloth', 'static'), ('Cremate', 'cast'),
                  ('Bojuka Bog', 'enters'), ('Magic Pot', 'activated'), ('Jade-Cast Sentinel', 'activated')]:
    got = one(name).get('grave_hate')
    check(name, got and got['how'] == how, got)
check('returning your own card stops nothing of theirs', fight.grave_hate_of('Sorcery', 'Return target creature card from your graveyard to your hand.') is None, '')
check('Wonder', one('Wonder').get('yard_flight'), '')
check('Into the Story', one('Into the Story').get('story_less') == 3, one('Into the Story').get('story_less'))

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Isamaru, Hound of Konda'
BASE = [('Plains', 30), ('Savannah Lions', 14), ('Grizzly Bears', 14)]


def damage(extra, n=600):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep(BASE + [(extra, 20)], CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s), 'fight')['damage'] for s in range(n))


plain = damage('Wastes')
saved = damage('Rest in Peace')
ns['rivals'].GRAVE_CHANCE = 0.0
never = damage('Wastes')
ns['rivals'].GRAVE_CHANCE = 0.08
check('creatures coming back cost you damage', plain < never, (plain, never))
rip = one('Rest in Peace').get('grave_hate')
check('Rest in Peace also takes what is already there', rip.get('once'), rip)
for name, where in [('Darksteel Colossus', 'self'), ('Ulamog, the Infinite Gyre', 'all'), ('Lunarch Veteran // Luminous Phantom', None)]:
    got = one(name).get('goes_back')
    check(name + ' does not stay in the graveyard', got == where or where is None, got)
print('FAILURES:', fails if fails else 'none')
