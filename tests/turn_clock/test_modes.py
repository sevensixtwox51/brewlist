import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
modal = ['choose one —', '• ~ deals 2 damage to target creature.', '• draw two cards.', '• ~ deals 4 damage to each opponent.']
kept = t._pick_modes(modal)
check('a choose-one card keeps only its best mode (damage to each opponent)', kept == [modal[0], modal[3]], kept)
two = ['when ~ enters, choose two —', '• create a 1/1 white soldier creature token.', '• you gain 2 life.', '• draw a card.']
kept2 = t._pick_modes(two)
check('choose two keeps the two best', len([x for x in kept2 if x.startswith('•')]) == 2 and two[2] not in kept2, kept2)
both = ['choose one or both —', '• draw a card.', '• ~ deals 3 damage to each opponent.']
check('one or both keeps every useful mode', len(t._pick_modes(both)) == 3, t._pick_modes(both))
cards_, *_ = prep([('Boros Charm', 1), ('Mountain', 3)], 'Tyrox, Saurid Tyrant')
charm = next(x for x in cards_ if x['name'] == 'Boros Charm')
check('Boros Charm is read as four damage (burn)', charm['profile']['burn'] == 4, charm['profile']['burn'])
print('FAILURES:', fails or 'none')
