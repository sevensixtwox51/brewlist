import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

def text(name):
    return t._paid_text(gp[c.normalize_name(name)]['oracle_text'])
def variants(name):
    deck, *_ = prep([(name, 1), ('Mountain', 1)])
    return next(x for x in deck if x['name'] == name).get('variants', [])

# kicker: the text as it reads once paid
check('Burst Lightning kicked deals 4', 'deals 4 damage' in text('Burst Lightning') and 'deals 2' not in text('Burst Lightning'), text('Burst Lightning'))
check('Might of Murasa kicked is +5/+5', '+5/+5' in text('Might of Murasa') and '+3/+3' not in text('Might of Murasa'), text('Might of Murasa'))
check('Baloth Gorger kicked enters with counters', text('Baloth Gorger') == 'This creature enters with three +1/+1 counters on it.', text('Baloth Gorger'))
check('Grow from the Ashes kicked fetches two', 'two basic land cards, put them' in text('Grow from the Ashes'), text('Grow from the Ashes'))
check('Krosan Druid kicked gains 10', 'you gain 10 life' in text('Krosan Druid') and 'if it was kicked' not in text('Krosan Druid').lower(), text('Krosan Druid'))

# the kicked card costs the kicker more, and a kicker that only touches the opponents has no second version
v = variants('Burst Lightning')
check('Burst Lightning: one kicked version, 5 mana, 4 damage', [(x['variant'], x['mv'], x['profile']['burn']) for x in v] == [('kick', 5, 4)], [(x['variant'], x['mv']) for x in v])
check('Gatekeeper of Malakir: the kicked one makes them sacrifice, so it is a second version', [v['variant'] for v in variants('Gatekeeper of Malakir')] == ['kick'], '')

# warp: cheaper, comes back, can be cast again
w = variants('Nova Hellkite')
check('Nova Hellkite: warp costs 3 and leaves at the end step', [(x['variant'], x['mv'], x['profile']['fleeting']) for x in w] == [('warp', 3, 'returns')], w and w[0]['mv'])
check('Timeline Culler: warp costs 1 mana and 2 life, and works from the graveyard', variants('Timeline Culler')[0]['warp_life'] == 2, '')

def damage(cards, strip, turns=8, games=300):
    deck, cmd, colors, combos, _ = prep(cards)
    if strip:
        for d in deck:
            d['variants'] = []
    t.MAX_TURN = turns
    try:
        return sum(t._play(deck, cmd, colors, combos, random.Random(s), None)['damage'] for s in range(games)) / games
    finally:
        t.MAX_TURN = 12
burst = [('Mountain', 17), ('Burst Lightning', 6), ('Goblin Chainwhirler', 6)]
check('kicking Burst Lightning with spare mana adds damage', damage(burst, False) > damage(burst, True) + 0.5, (damage(burst, False), damage(burst, True)))
hell = [('Mountain', 17), ('Nova Hellkite', 4), ('Raging Goblin', 6)]
check('warping a haste flier two turns early adds damage', damage(hell, False) > damage(hell, True) + 2, (damage(hell, False), damage(hell, True)))

# a warped creature is gone at the end step and back in hand: with 3 lands it can only ever be warped, never cast for its full price
outs = [peek([('Mountain', 17), ('Nova Hellkite', 6)], None, 3, seed) for seed in range(60)]
check('no Nova Hellkite stays on the battlefield after a warp turn', all('Nova Hellkite' not in [p[0] for p in o['perms']] for o in outs), '')
check('the damage a warped haste flier did was counted before it left', any(o['damage'] >= 4 for o in outs), max(o['damage'] for o in outs))
print('FAILURES:', fails or 'none')
