"""Removal that names what it can hit: toughness, flying, a color. And a retreat or blink of your own is not removal."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import duel, quell, fight

for who, text, key in (('Destroy Evil', 'Destroy target creature with toughness 4 or greater.', 'min_power'),
                       ('Warg Tactics', 'Destroy target creature with flying.', 'fliers'),
                       ('Devout Decree', "Exile target creature or planeswalker that's black or red. Scry 1.", 'half'),
                       ('Repel Calamity', 'Destroy target creature with power or toughness 4 or greater.', 'min_power')):
    got = (duel.read_answer(who, 'Instant', text, '{1}{W}') or {}).get('single') or {}
    check(who + ' keeps its limit', key in got, got)

check('returning your own creature is not removal', duel.read_answer('Retreat', 'Instant', 'Return target creature you control to its owner\'s hand.', '{W}') is None, '')
check('exiling your own creature is not an activated kill', quell._kills('{3}{r}: exile target creature or planeswalker you control. reveal cards') is None, '')
check('a loot is not a discard of theirs', fight.discards_of('{T}: Target player draws a card, then discards a card.') == 0, '')
check('an opponent discarding is', fight.discards_of('Target opponent discards two cards.') == 2, '')
print('FAILURES:', fails if fails else 'none')
