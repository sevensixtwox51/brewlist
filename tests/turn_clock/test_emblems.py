"""Emblems: what each kind does once it is held, and what it takes to get one."""
import os, sys
import random, inspect
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())

GIVE = {}  # turn -> emblems handed over at the start of it
src = inspect.getsource(t._game)
src = src.replace('        each_turn_counters("start", turn)\n',
                  '        each_turn_counters("start", turn)\n        for e in GIVE.get(turn, []):\n            gain_emblem(e)\n')
src = src.replace('    return {"kill_turn": kill_turn,',
                  '    PEEK.update(creatures=[(power_of(c), sorted(c["subtypes"]), c["counters"]) for c in creatures], damage=damage,\n'
                  '                table=table_damage, poison=poison, hand=len(table.hand), held=len(held_emblems),\n'
                  '                loyalty=list(pw_loyalty.values()), yard=[c["name"] for c in yard], cast=cast_count)\n'
                  '    return {"kill_turn": kill_turn,')
ns = dict(vars(t)); ns.update(PEEK={}, GIVE=GIVE)
exec(src, ns); exec(inspect.getsource(t._play), ns)


def play(cards, turns, give=None, commander=None, seed=3):
    deck, cmd, colors, combos, _ = prep(cards, commander)
    GIVE.clear(); GIVE.update(give or {})
    ns['MAX_TURN'] = turns; ns['PEEK'].clear()
    ns['_play'](deck, cmd, colors, combos, random.Random(seed))
    return dict(ns['PEEK'])


def walker(name):
    return prep([(name, 1), ('Mountain', 99)])[0]


def loyalty(name):
    found = next(x for x in walker(name) if x['name'] == name)['profile']
    return (found or {}).get('loyalty') or {}


def emblem(name):
    return next((a['emblem'] for a in loyalty(name).get('abilities', []) if a['emblem']), None)


def rules(name):
    return (emblem(name) or {}).get('rules')


def ultimate(name):
    return next(a for a in loyalty(name)['abilities'] if a['emblem'])


# -- reading: the emblem's words don't happen as it is made
a = ultimate('Ajani, Adversary of Tyrants')
check('Ajani makes no Cats on the spot', a['tokens'] == [] and a['emblem']['rules']['end_tokens'][0] == 3, (a['tokens'], a['emblem']['rules']))
a = ultimate('Narset of the Ancient Way')
check('Narset burns nothing until you cast', a['one'] == 0 and a['emblem']['profile']['on_cast'][0]['one'] == 2, a['one'])
a = ultimate('Kiora, Master of the Depths') if emblem('Kiora, Master of the Depths') else None
check("Kiora's emblem that only fights is nothing, her Octopuses still arrive",
      a is None and any(x['tokens'] and x['tokens'][0][:2] == (3, 8) for x in loyalty('Kiora, Master of the Depths').get('abilities', [])))
check('a defensive emblem is not read', emblem('Serra the Benevolent') is None)
check('Chandra gives opponents hers', emblem('Chandra, Awakened Inferno')['theirs'] and rules('Chandra, Awakened Inferno') == {'opp_upkeep': 1})
check('-X spends loyalty', sorted(x['cost'] for x in loyalty('Chandra, Chill of Compliance')['abilities']) == [-6, -3, 1, 1],
      [x['cost'] for x in loyalty('Chandra, Chill of Compliance')['abilities']])
check('Tezzeret charges on artifacts', next(x for x in walker('Tezzeret, Cruel Captain') if x['name'] == 'Tezzeret, Cruel Captain')['profile']['loyalty_gain'] == 'artifact')
check('Ajani Resolute charges on life', next(x for x in walker('Ajani Resolute') if x['name'] == 'Ajani Resolute')['profile']['loyalty_gain'] == 'life')

# -- reached in a game
r = play([('Mountain', 99)], 10, commander='Chandra, Awakened Inferno')
n = r['held']
check('Chandra stacks an emblem a turn', n >= 3 and r['damage'] == n * (n - 1) // 2, (n, r['damage']))
r = play([('Plains', 99)], 11, commander='Ajani Resolute')
check('Ajani charges himself to his ultimate', r['held'] >= 1, (r['held'], r['loyalty']))
r = play([('Mountain', 50), ('Memnite', 49)], 9, commander='Tezzeret, Cruel Captain')
check('Tezzeret reaches his emblem and builds up an artifact',
      r['held'] >= 1 and max((c[2] for c in r['creatures']), default=0) >= 3, (r['held'], r['creatures']))


# -- what each kind does, handed over directly
def held(name, cards, turns=9, at=5, **more):
    return play(cards, turns, {at: [emblem(name)]}, **more)


plain = [('Mountain', 99)]
bears = [('Forest', 40), ('Grizzly Bears', 59)]
base = play(bears, 9)

r = held('Elspeth, Sun\'s Champion', bears)
check('a team anthem', all(p == 4 for p, *_ in r['creatures']) and r['creatures'], r['creatures'])
r = held('Domri Rade', bears)
check('double strike for the team', all(p == 4 for p, *_ in r['creatures']) and r['damage'] > base['damage'], (r['creatures'], r['damage'], base['damage']))
r = held('Chandra, Torch of Defiance', bears)
check('damage for each spell cast', r['damage'] >= base['damage'] + 5, (r['damage'], base['damage']))
r = held("Chandra, Chill of Compliance", bears)
check('a card for each spell cast', r['cast'] > base['cast'], (r['cast'], base['cast']))
r = held('Ajani, Sleeper Agent', bears)
check('poison for creature spells', r['poison'] >= 2 and r['poison'] % 2 == 0, r['poison'])
r = held('Chandra, Awakened Inferno', plain, turns=9, at=5)
check('their upkeep damage hits all three', r['damage'] == 4 and r['table'] == 12, (r['damage'], r['table']))
r = held('Ob Nixilis Reignited', plain, turns=9, at=5)
check('Ob Nixilis: one opponent, two for each of four draws a round', r['damage'] == 4 * 8 and r['table'] == 32, (r['damage'], r['table']))
r = held('Garruk, Apex Predator', bears)
check('+5/+5 against the one holding it', r['damage'] > base['damage'] + 4, (r['damage'], base['damage']))
r = held('Kiora, the Crashing Wave', plain, turns=8, at=5)
check('a Kraken each end step', sum(1 for p, s, _ in r['creatures'] if 'Kraken' in s) == 4, r['creatures'])
r = held('Domri, Chaos Bringer', plain, turns=7, at=5)
check('a Beast on every end step, theirs included', sum(1 for p, s, _ in r['creatures'] if 'Beast' in s) == 3 + 2 * 3, len(r['creatures']))
r = held('Liliana, the Last Hope', plain, turns=7, at=5)
check('Zombies that count Zombies', len(r['creatures']) == 2 + 4 + 8, len(r['creatures']))
r = held('Vraska, Golgari Queen', bears)
check('combat damage ends a player', r['damage'] >= t.LIFE, r['damage'])
r = held('Sarkhan, the Dragonspeaker', plain, turns=7, at=5)
check('extra draws, then the hand goes', r['hand'] == 0, r['hand'])
r = held('Teferi, Who Slows the Sunset', plain, turns=7, at=5)
check('a card on each of their draw steps (the hand tops out at seven)', r['hand'] >= play(plain, 7)['hand'] + 2, (r['hand'], play(plain, 7)['hand']))
big = [('Mountain', 30), ('Craw Wurm', 69)]
r = held('Tamiyo, Field Researcher', big, turns=7, at=5)
check('everything in hand for free', len(r['creatures']) > len(play(big, 7)['creatures']) + 2, (len(r['creatures']), len(play(big, 7)['creatures'])))
r = held('Lukka, Wayward Bonder', bears)
check('arriving creatures bite', r['damage'] > base['damage'], (r['damage'], base['damage']))
r = held('Koth of the Hammer', plain, turns=7, at=5)
check('idle Mountains ping', r['damage'] > 0, r['damage'])
metal = [('Mountain', 50), ('Memnite', 49)]
r = held('Karn, Living Legacy', metal, turns=8, at=5)
check('an artifact that stays home pings', r['damage'] > play(metal, 8)['damage'], (r['damage'], play(metal, 8)['damage']))
r = held('Tezzeret the Schemer', [('Mountain', 50), ('Memnite', 49)], turns=8, at=5)
check('an artifact becomes 5/5', any(p == 5 for p, *_ in r['creatures']), r['creatures'])

check("a sacrifice nobody can make is worth nothing alone", t._emblem_value(emblem('Sorin, Solemn Visitor')) == 0
      and t._emblem_value(emblem('Sorin, Solemn Visitor'), duel=True) > 0)
check("an emblem whose sacrifices pay out in uncounted cards isn't read", emblem('Ob Nixilis of the Black Oath') is None)

# -- Sephiroth's is still heard on every death
face = prep([('Swamp', 99)], 'Sephiroth, Fabled SOLDIER // Sephiroth, One-Winged Angel')[1]['profile']['back']
given = face['emblem']
check("Sephiroth's emblem drains for any death", [(d['whose'], d['one'], d['gain']) for d in given['profile']['death']] == [('any', 1, 1)],
      given['profile']['death'])
print('FAILURES:', fails or 'none')
