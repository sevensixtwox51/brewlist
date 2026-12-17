"""Cards that use what is theirs: their graveyard, their library, their hand."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


for name in ('Diluvian Primordial', 'Arcane Heist', 'Assimilate the Wounded', 'Supper for Spiders', 'Dream Harvest', "Gríma, Saruman's Footman",
             'Klaw, Master of Sound', 'Nightveil Specter', 'Jhoira, Weatherlight Corsair', 'Ensign Pavel Chekov', 'Geth, Lord of the Vault'):
    check(name, one(name).get('theirs'), one(name).get('theirs'))
for name in ('Unscrupulous Agent', 'Lightstall Inquisitor', 'Null Summoner', 'Severance Priest', "Myojin of Night's Reach"):
    check(name + ' takes from their hand', one(name).get('strips'), one(name).get('strips'))

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Gisa, the Hellraiser'


def seen(extra, n=200):
    ns['MAX_TURN'] = 10
    deck, cmd, colors, combos, _ = prep([('Island', 20), ('Swamp', 15), ('Walking Corpse', 25), (extra, 25)], CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] for s in range(n))


check('they play', seen('Nightveil Specter') > 0 and seen('Arcane Heist') > 0, '')
print('FAILURES:', fails if fails else 'none')
