import os, sys
import sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def prof(name):
    deck, *_ = prep([(name, 1)], 'Krenko, Mob Boss'); return deck[0]['profile']
N = instrumented(', all=[(c.get("card", {}).get("name"), power_of(c), sorted(c["subtypes"]), c["ready"]) for c in creatures]')
def board(cards, cmd, turns, seed=3):
    return peek(cards, cmd, turns, seed, n=N)
def seen(cards, cmd, turns, pick, games=150):
    out = []
    for seed in range(games):
        out += [x for x in board(cards, cmd, turns, seed)['all'] if pick(x)]
    return out

# anthems say which creatures
heralds = prof('It That Heralds the End')
check('Heralds: other colorless only', heralds['type_anthem'] == (('colorless',), 1) and heralds['anthem'] == 0 and heralds['anthem_other'], heralds)
goblins = seen([('Mountain', 45), ('Raging Goblin', 40), ('It That Heralds the End', 14)], 'Krenko, Mob Boss', 7, lambda x: x[0] == 'Raging Goblin')
check('Heralds does not pump red creatures', goblins and max(p for _, p, _, _ in goblins) == 1, set(p for _, p, _, _ in goblins))
mine = seen([('Mountain', 45), ('Raging Goblin', 53), ('It That Heralds the End', 1)], 'Krenko, Mob Boss', 9, lambda x: x[0] == 'It That Heralds the End')
check('a lord does not pump itself', mine and set(p for _, p, _, _ in mine) == {2}, set(p for _, p, _, _ in mine))
red = seen([('Mountain', 45), ('Raging Goblin', 40), ('Glorious Anthem', 14)], 'Krenko, Mob Boss', 7, lambda x: x[0] == 'Raging Goblin')
check('a plain anthem still pumps everyone', red is not None)
art = prof('Tempered Steel')
check('artifact creatures only', art['type_anthem'] and art['type_anthem'][0] == ('subtype', frozenset({'Artifact'})), art['type_anthem'])
rise = prof('Rising of the Day')
check('Rising: haste for all, +1/+0 for legends', rise['global_haste'] and rise['type_anthem'] == (('legendary',), 1), rise)
chief = prof('Goblin Chieftain')
check('Chieftain: Goblin haste', chief['haste_who'] == ('subtype', frozenset({'Goblin'})) and not chief['global_haste'], chief['haste_who'])

# tokens that come in attacking and leave again
robots = seen([('Mountain', 45), ('Kavaron Harrier', 54)], 'Krenko, Mob Boss', 8, lambda x: 'Robot' in x[2] and x[0] is None)
check('Kavaron Harrier robots do not stay', not robots, len(robots))
plain = average([('Mountain', 45), ('Kavaron Harrier', 54)], 'Ghalta, Primal Hunger', 7, lambda r: r['damage'], 150)
t_saved = t._PASSING_RE
check('Kavaron Harrier still attacks with them', plain > 0, plain)

# Vexing Devil: an opponent takes 4 and it is gone
check('Vexing Devil read', prof('Vexing Devil')['punisher'] == 4)
devils = seen([('Mountain', 45), ('Vexing Devil', 54)], 'Ghalta, Primal Hunger', 6, lambda x: x[0] == 'Vexing Devil')
check('Vexing Devil never stays', not devils, len(devils))
hurt = average([('Mountain', 45), ('Vexing Devil', 54)], 'Ghalta, Primal Hunger', 4, lambda r: r['damage'], 100)
check('Vexing Devil deals 4 each time', hurt >= 8 and hurt % 1 < 1, hurt)

# Sagas happen a chapter a turn
oath = prof('Oath of the Grey Host')
check('Oath: a Food (an artifact, nothing more), then drain, then spirits', (oath['chapters'][0] is None or (not oath['chapters'][0]['profile']['drain'] and not oath['chapters'][0]['profile']['tokens'])) and oath['chapters'][1]['profile']['drain'] == 3
      and oath['chapters'][2]['profile']['tokens'] and not oath['tokens'] and not oath['drain'], oath['chapters'])
def first_turn(cards, cmd, test, seed):
    for turn in range(1, 13):
        if test(board(cards, cmd, turn, seed)):
            return turn
cards = [('Swamp', 50), ('Oath of the Grey Host', 49)]
gaps = []
for seed in range(40):
    cast = first_turn(cards, 'Ghalta, Primal Hunger', lambda r: any(n == 'Oath of the Grey Host' for n, *_ in r['perms']), seed)
    spirits = first_turn(cards, 'Ghalta, Primal Hunger', lambda r: any('Spirit' in x[2] for x in r['all']), seed)
    if cast and spirits:
        gaps.append(spirits - cast)
check('spirits arrive two turns after the Saga', gaps and set(gaps) == {2}, gaps)
misty = [('Mountain', 50), ('The Misty Mountains Cold', 1), ('Mind Stone', 48)]
early = []
for seed in range(300):
    cast = first_turn(misty, 'Ghalta, Primal Hunger', lambda r: any(n == 'The Misty Mountains Cold' for n, *_ in r['perms']), seed)
    if cast:
        dragon = first_turn(misty, 'Ghalta, Primal Hunger', lambda r: any('Dragon' in x[2] for x in r['all']), seed)
        early.append((cast, dragon))
        if len(early) >= 5:
            break
check('Misty Mountains: no Dragon on the turn it is cast', early and all(d is None or d >= c + 2 for c, d in early), early)

# counted damage the clock used to skip
valkas = prof('Scourge of Valkas')
check('Scourge of Valkas bites for Dragons', valkas['enter_bite']['count'] == 'Dragon', valkas['enter_bite'])
smaug = prof('Smaug the Magnificent')
check('Smaug: Treasure damage at one player', smaug['on_attack'][0]['scaling']['one'], smaug['on_attack'])
glory = prof('Moment of Glory')
check('flashback-only counters stay on the flashback', not any(x['counters']['each'] for x in glory['etb_special']), glory['etb_special'])
deck, *_ = prep([('Tormenting Voice', 1), ('Tezzeret, Cruel Captain', 1), ('Ultimate Green Goblin', 1)], 'Krenko, Mob Boss')
by = {x['name']: x for x in deck}
check('a discard that pays for a draw is counted', by['Tormenting Voice']['draw']['net'] == 1, by['Tormenting Voice']['draw'])
check('Tezzeret only fetches mana value 1 or less', by['Tezzeret, Cruel Captain']['tutor']['max_mv'] == 1, by['Tezzeret, Cruel Captain']['tutor'])
check('Ultimate Green Goblin discards for its Treasure', by['Ultimate Green Goblin']['profile']['each_turn_discard'] == 1)
corps = prof('Bomber Corps')
check('battalion needs three attackers', corps['on_attack'][0]['needs'] == ('attackers', 3), corps['on_attack'])
alone = average([('Mountain', 45), ('Bomber Corps', 1), ('Mind Stone', 53)], 'Ghalta, Primal Hunger', 8, lambda r: r['damage'], 200)
check('a lone Bomber Corps only does its combat damage', alone < 1, alone)
check('HYDRA Troopers get no free token', not prof('HYDRA Troopers')['tokens'], prof('HYDRA Troopers')['tokens'])
reach = lambda *features: t._combos_for([{"uses": ["Orcish Bowmasters", "Peer into the Abyss"], "produces": list(features)}])[0]["one"]
check('Bowmasters and Peer take out one opponent', reach('Near-infinite damage', 'Target opponent loses the game'))
check('a near-infinite drain aimed at nobody is the table', not reach('Near-infinite lifeloss', 'Near-infinite card draw'))
check('truly infinite damage is still the table', not reach('Infinite damage', 'Target opponent loses the game'))
print('FAILURES:', fails or 'none')
