"""Cards that can be cast with flash for extra mana, and permanents that clear their taxing permanents by sacrificing."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import fight


def variants(name):
    deck, *_ = prep([(name, 1), ('Island', 1)])
    return [(v['variant'], v['mv']) for v in next(x for x in deck if x['name'] == name).get('variants') or ()]


check('Harbinger of the Tides has a flash version two dearer (2 plus 2)', ('flash', 4) in variants('Harbinger of the Tides'), variants('Harbinger of the Tides'))
check('Ghitu Fire has a flash version', any(v[0] == 'flash' for v in variants('Ghitu Fire')), variants('Ghitu Fire'))
for who, tl, text in (('Felidar Cub', 'Creature — Cat', 'Sacrifice ~: Destroy target enchantment.'),
                      ('Guerrilla Gorilla', 'Creature', 'Sacrifice ~: Destroy target noncreature artifact or noncreature enchantment. Activate only as a sorcery.')):
    got = fight.hate_answer_of(tl, text) or {}
    check(who + ' clears their tax for free by sacrificing', got.get('sacrifice') and got.get('cost') == 0, got)
check('Arcane Denial draws you a card', (fight.counter_of('Instant', "Counter target spell. You draw a card at the beginning of the next turn's upkeep.") or {}).get('draw') == 1, '')
check('Refute loots', (fight.counter_of('Instant', 'Counter target spell. Draw a card, then discard a card.') or {}).get('loot') == 1, '')
check('a plain counter draws nothing', 'draw' not in (fight.counter_of('Instant', 'Counter target spell.') or {}), '')
ns['BLOCKS'] = t.BLOCKS = True
ns['MAX_TURN'] = 12
deck, cmd, colors, combos, _ = prep([('Island', 24), ('Swamp', 10), ('Coral Merfolk', 20), ('Harbinger of the Tides', 4)], 'Arcanis the Omnipotent')
ran = [ns['_play'](deck, cmd, colors, combos, random.Random(s), 'fight') for s in range(60)]
check('games with a flash card still finish', all(r is not None for r in ran), '')
print('FAILURES:', fails if fails else 'none')
