"""Things a deck must not get for nothing: cards drawn off triggers that haven't happened, cards only borrowed for a turn,
attack triggers for tokens that never attacked, and costs on top of the mana cost."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())
from brewlist import mana_sim

names = ["Fblthp, Impossibly Lost", "Nutrient Block", "Thalia and The Gitrog Monster", "Call of the Ring", "Doomsday Excruciator",
         "The Arkenstone // Seek the Heart", "Reckless Impulse", "Jeska's Will", "Crimson Wisps", "Divination",
         "Dreadwing Scavenger", "Relic of Sauron", "Bard's Company", "Garna, Bloodfist of Keld", "Viv Vision, Teen Synthezoid",
         "Arbiter of Woe", "Silvergill Mentor", "Proft, Sinister Mastermind", "The Seriema", "Vision Quest",
         "Gallia, the Merrymaker", "Yoshimaru, Beloved Companion"]
deck, *_ = prep([(n, 1) for n in names], 'Sheoldred, the Apocalypse')
by = {x['name']: x for x in deck}
draw = lambda n: by[n]['draw'] or {}
rules = lambda n: by[n]['profile'] or {}

for n in ("Fblthp, Impossibly Lost", "Nutrient Block", "Thalia and The Gitrog Monster", "Call of the Ring"):
    check(n + ': no card just for arriving', not draw(n), draw(n))
check('Fblthp draws two when an opponent is first hit', rules('Fblthp, Impossibly Lost')['connect_draw'] == 2)
check('Call of the Ring: a card for 2 life when a Ring-bearer is chosen', rules('Call of the Ring')['ring_draw'] == 2)
check('an upkeep draw starts next turn', draw('Doomsday Excruciator').get('later') is True, draw('Doomsday Excruciator'))
check('an end step draw is first usable next turn', draw('The Arkenstone // Seek the Heart').get('later') is True)
check('Reckless Impulse: gone after next turn', draw('Reckless Impulse').get('until') == 1, draw('Reckless Impulse'))
check("Jeska's Will: gone this turn, and a ritual draws only with the commander",
      draw("Jeska's Will").get('until') == 0 and draw("Jeska's Will").get('commander') is True, draw("Jeska's Will"))
check('Crimson Wisps needs a creature to target', draw('Crimson Wisps').get('creature') is True, draw('Crimson Wisps'))
check('Divination does not', draw('Divination') == {'net': 2, 'engine': False}, draw('Divination'))
loot = rules('Dreadwing Scavenger')['on_attack'][0]
check('Dreadwing Scavenger discards what it draws', (loot['draw'], loot['discard']) == (1, 1), loot)
relic = rules('Relic of Sauron')['activated'][0]
check('Relic of Sauron: two cards, one discarded', (relic['draw'], relic['discard']) == (2, 1), relic)
recruit = rules("Bard's Company")['on_attack'][0]
check("recruit: the Soldier depends on what is discarded", recruit['recruit'] == 1 and not recruit['tokens'], recruit)
check('Garna: no card on a condition the game does not check', not rules('Garna, Bloodfist of Keld')['death'][0]['draw'])
check('Viv Vision: the condition the game does check still draws', rules('Viv Vision, Teen Synthezoid')['on_attack'][0]['draw'] == 1)
check('Arbiter of Woe wants a creature sacrificed', by['Arbiter of Woe']['toll'] == {'sacrifice': True}, by['Arbiter of Woe']['toll'])
check('Silvergill Mentor pays {2}', by['Silvergill Mentor']['toll']['mana'] == 2, by['Silvergill Mentor']['toll'])
check('Proft needs seven cards in the graveyard', by['Proft, Sinister Mastermind']['needs_yard'] == 7)
check('The Seriema finds a legendary creature only', by['The Seriema']['tutor']['every'] == ['Legendary', 'Creature'])
check('Vision Quest finds an artifact creature only', by['Vision Quest']['tutor']['every'] == ['Artifact', 'Creature'])
check('Gallia: counters only on what just entered', rules('Gallia, the Merrymaker')['activated'][0]['only_target'] == 'entered')
check('Yoshimaru: counters only on legends', rules('Yoshimaru, Beloved Companion')['activated'][0]['only_target'] == 'legendary')


def table_with(*hand):
    table = mana_sim.Table([{"kind": "land", "mv": 0, "makes": set(), "tapped": False, "amount": 1, "name": "", "type_line": "Land"}] * 40,
                           set(), random.Random(1))
    table.auto_draw = False
    table.hand = [dict(by[n]) for n in hand]
    return table


table = table_with("Reckless Impulse")
table.begin_turn(1)
table.hand = [c for c in table.hand if c.get('draw')]
table.cast_draw_spells(5)
check('two cards to play', len(table.hand) == 2, len(table.hand))
table.begin_turn(2)
check('still there next turn (less the land played)', sum('until' in c for c in table.hand) == 1, table.hand)
table.begin_turn(3)
check('gone the turn after', not any('until' in c for c in table.hand), table.hand)

table = table_with("Crimson Wisps")
check('no creature: the cantrip is held', table.cast_draw_spells(5) == 0)
table.has_creature = lambda: True
check('a creature: it is cast', table.cast_draw_spells(5) == 1)


def games(*cards, commander=None):
    brew = {"format": "commander", "commander": card(commander) if commander else None, "cards": [card(n, q) for n, q in cards]}
    return t.simulate_turn_clock(brew_to_card_entries(brew), games=300)


check('Arbiter of Woe alone is never cast', games(('Swamp', 45), ('Arbiter of Woe', 54))['kill_rate'] == 0)
check('Proft with an empty graveyard is never cast', games(('Swamp', 45), ('Proft, Sinister Mastermind', 54))['kill_rate'] == 0)
# Bone-Cairn Butcher has 4 power; only its mobilized Warriors are small enough for Raid Bombardment, and they never "attack"
mana = (('Mountain', 15), ('Plains', 15), ('Swamp', 15), ('Bone-Cairn Butcher', 24))
bombed, plain = games(*mana, ('Raid Bombardment', 30)), games(*mana, ('Mountain', 30))
check('Raid Bombardment does nothing for tokens that come in attacking', bombed['by_turn'][7] <= plain['by_turn'][7] + 1,
      (bombed['by_turn'][7], plain['by_turn'][7]))
print('FAILURES:', fails or 'none')
