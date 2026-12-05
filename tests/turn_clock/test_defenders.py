import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())


def rules(name):
    deck, commander, *_ = prep([(name, 1)], 'Krenko, Mob Boss')
    return deck[0]['profile'] or {}


check('High Alert: everything attacks and hits with toughness', (rules('High Alert')['walls_attack'], rules('High Alert')['toughness_hits']) == ('all', 'all'))
check('Arcades: defenders attack and hit with toughness', (rules('Arcades, the Strategist')['walls_attack'], rules('Arcades, the Strategist')['toughness_hits']) == ('all', 'defender'))
check('Ghalta the Immovable: only where toughness is bigger', rules('Ghalta the Immovable')['toughness_hits'] == 'bigger')
gargoyle = rules('Wakestone Gargoyle')
check('Wakestone Gargoyle pays {1}{W} for all defenders',
      not gargoyle['walls_attack'] and (gargoyle['unwall']['who'], gargoyle['unwall']['mana'], gargoyle['unwall']['pips']) == ('all', 2, {'W': 1}), gargoyle['unwall'])
check('and the ability is not also a general one', not gargoyle['activated'], gargoyle['activated'])
check('Assault Formation: one defender at a time', rules('Assault Formation')['unwall']['who'] == 'one')
check('Drowsing Tyrannodon waits for 4 power', rules('Drowsing Tyrannodon')['own_attack'] == 'big_friend')
check('Demon Wall waits for a counter', rules('Demon Wall')['own_attack'] == 'countered')
check('an unreadable condition keeps it home', rules('Expedition Lookout').get('own_attack') is None)
check('Bark of Doran gives its wearer the rule', rules('Bark of Doran')['equipment']['toughness_hits'] == 'bigger')
check('Gauntlets of Light: +0/+2 counts', (rules('Gauntlets of Light')['aura']['tough'], rules('Gauntlets of Light')['aura']['toughness_hits']) == (2, 'all'))
deck, *_ = prep([('Wall of Frost', 1), ('High Alert', 1)], 'Krenko, Mob Boss')
check('a 0-power wall is cast when the deck hits with toughness', bool({x['name']: x for x in deck}['Wall of Frost']['profile']))


# whole games: the same walls with and without the cards that let them hit
def table_of(extra, walls=(('Wall of Omens', 20), ('Wall of Swords', 20))):
    cards = [('Plains', 23), ('Island', 22), *walls, (extra, 14)]
    return t.simulate_turn_clock(brew_to_card_entries({"format": "commander", "commander": None, "cards": [card(n, q) for n, q in cards]}), games=300)


alone, alert, gargoyle = table_of('Plains'), table_of('High Alert'), table_of('Wakestone Gargoyle')
check('walls on their own never attack', alone['kill_rate'] == 0, alone['by_turn'])
check('High Alert gets them there', alert['kill_rate'] > 90, alert['by_turn'])
check('Gargoyle, paying each turn, is slower', 0 < gargoyle['by_turn'][10] < alert['by_turn'][10], (gargoyle['by_turn'], alert['by_turn']))
omens = table_of('High Alert', walls=(('Wall of Omens', 40),))
check('0-power walls hit for their toughness', omens['kill_rate'] > 50, omens['by_turn'])
deck, commander, *_ = prep([('Wingmantle Chaplain', 1)], 'Arcades, the Strategist')
check('Arcades draws for each wall that enters', [w['draw'] for w in commander['profile']['wall_enters']] == [1], commander['profile']['wall_enters'])
check('nothing about Arcades is left uncounted', not commander['not_counted'], commander['not_counted'])
check('Wingmantle Chaplain makes a Bird for each', bool(deck[0]['profile']['wall_enters'][0]['tokens']), deck[0]['profile']['wall_enters'])
led = lambda name: t.simulate_turn_clock(brew_to_card_entries({"format": "commander", "commander": card(name), "cards": [
    card(n, q) for n, q in (('Forest', 14), ('Plains', 14), ('Island', 14), ('Wall of Omens', 28), ('Wall of Swords', 29))]}), games=300)
arcades = led('Arcades, the Strategist')
check('an Arcades wall deck attacks', arcades['kill_rate'] > 50, arcades['by_turn'])
print('FAILURES:', fails or 'none')
