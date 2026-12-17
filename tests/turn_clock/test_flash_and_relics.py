"""Flash holds mana up, and fighting opponents destroy artifacts that aren't indestructible."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


for name in ('Brilliant Wings', 'Stasis Snare', 'Sting, Bilbo\'s Sword', 'Dictate of Erebos'):
    check(name + ' has flash', one(name).get('flash_card'), one(name).get('flash_card'))
check('Gandalf gives sorceries flash', one('Gandalf, Friend of the Shire').get('gives_flash') == 'sorcery', one('Gandalf, Friend of the Shire').get('gives_flash'))
for name in ('Darksteel Reactor', 'The One Ring', 'Mithril Coat', 'Silverbluff Bridge'):
    check(name + ' survives', one(name).get('tough_relic'), '')
check('Inspirit guards the others', one('Inspirit, Flagship Vessel').get('guards_relics'), '')

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Arcanis the Omnipotent'


def total(cards, n=400):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep(cards, CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s), 'fight')['damage'] for s in range(n))


BASE = [('Island', 30), ('Coral Merfolk', 20), ('Bonesplitter', 25)]
ns['rivals'].RELIC_CHANCE = 0.0
safe = total(BASE)
ns['rivals'].RELIC_CHANCE = 0.3
hit = total(BASE)
check('losing Equipment costs damage', hit < safe, (safe, hit))
check('a deck with a counter and a flash aura runs', total(BASE + [('Counterspell', 10), ('Brilliant Wings', 10)]) > 0, '')
print('FAILURES:', fails if fails else 'none')
