"""Tiered spells, blitz, bestow, prototype and dash."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


thunder = one('Thunder Magic')['solo_answer']
check('Thunder Magic has three tiers, the cheapest first', [(x['amount'], x['extra']) for x in thunder['tiers']] == [(2, 0), (4, 3), (8, 6)], thunder['tiers'])
ice = one('Ice Magic')['solo_answer']
check('Ice Magic prefers to get rid of the creature for good', [x['mode'] for x in ice['tiers']] == ['exile', 'exile', 'bounce'], ice['tiers'])
frog = one('Frogmyr Enforcer')['variants'][0]
check('Frogmyr Enforcer can be cast as a 2/2 for four', (frog['variant'], frog['mv'], frog['profile']['power']) == ('prototype', 4, 2), (frog['variant'], frog['mv']))
uni = one('Nyxborn Unicorn')['variants'][0]
check('Nyxborn Unicorn bestows as an Aura with mentor', uni['variant'] == 'bestow' and uni['profile']['aura']['bonus'] == 2 and uni['profile']['hive'].get('aura_mentor'), uni['profile']['hive'])
bird = next(v for v in one("Detective's Phoenix")['variants'] if v['variant'] == 'bestow')
check('the Phoenix bestows for R and six in evidence, from the graveyard too', (bird['mv'], bird['evidence'], bird['from_yard']) == (1, 6, True), (bird['mv'], bird['evidence']))
monkey = one('Ragavan, Nimble Pilferer')['variants'][0]
check('Ragavan can be dashed', monkey['variant'] == 'dash' and monkey['profile']['haste'] and monkey['profile']['fleeting'] == 'returns', monkey['variant'])


def games(cards, commander, turns, blocks=False, n=40):
    ns['BLOCKS'] = t.BLOCKS = blocks
    return [peek(cards, commander, turns, s, None) for s in range(n)]


# Henzie: with four lands the five-drops are blitzed, and each one is a card when it goes
deck = [('Swamp', 2), ('Mountain', 2), ('Forest', 2), ('Craw Wurm', 4)]
big = [('Swamp', 14), ('Mountain', 14), ('Forest', 14), ('Craw Wurm', 25)]
with_h = games(big, 'Henzie "Toolbox" Torre', 7)
check('blitzed creatures end up in the graveyard', sum('Craw Wurm' in o['yard'] for o in with_h) > 5, sum('Craw Wurm' in o['yard'] for o in with_h))

# bestow: the card is on the battlefield as an Aura (no body of its own) on top of a creature
def worn(out, name):
    return sum(any(p[0] == name and not p[1] for p in o['perms']) for o in out)


uni = games([('Plains', 30), ('Nyxborn Unicorn', 20), ('Savannah Lions', 10)], 'Isamaru, Hound of Konda', 8)
check('the Unicorn is bestowed on an attacker', worn(uni, 'Nyxborn Unicorn') > 10, worn(uni, 'Nyxborn Unicorn'))
# put the Phoenix and six mana's worth of cards in the graveyard on turn four: it is cast from there, the cards are exiled
seeded = instrumented(swap=('''        for c in [*table.hand, *yard]:
            v = next((v for v in c.get("variants")''', '''        if turn == 4:
            for name in ("Detective's Phoenix", "Craw Wurm"):
                found = next((c for c in table.library if c["name"] == name), None)
                if found is not None:
                    table.library.remove(found)
                    yard.append(found)
        for c in [*table.hand, *yard]:
            v = next((v for v in c.get("variants")'''))
ns['BLOCKS'] = t.BLOCKS = False
birds = [peek([('Mountain', 20), ('Plains', 20), ("Detective's Phoenix", 3), ('Craw Wurm', 20), ('Savannah Lions', 17)], 'Isamaru, Hound of Konda', 6, s, None, seeded) for s in range(40)]
check('the Phoenix is bestowed with evidence from the graveyard', worn(birds, "Detective's Phoenix") > 10, worn(birds, "Detective's Phoenix"))

# tiered removal is cast against the blockers
thrown = sum('Thunder Magic' in o['yard'] for o in games([('Mountain', 20), ('Plains', 20), ('Thunder Magic', 15), ('Savannah Lions', 5)], 'Isamaru, Hound of Konda', 9, blocks=True))
check('Thunder Magic gets cast', thrown > 20, thrown)
print('FAILURES:', fails if fails else 'none')
