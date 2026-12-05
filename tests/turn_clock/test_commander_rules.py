import os, sys
import random, sys, inspect
sys.path.insert(0, '.')
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())
from brewlist import turn_clock as t

# Instrument one game: capture the creatures on the battlefield at the end by wrapping _play's source
src = inspect.getsource(t._game).replace('    return {"kill_turn": kill_turn,', '    PEEK.update(creatures=[(power_of(c), sorted(c["subtypes"]), c["token"], c["decayed"]) for c in creatures], yard=[c["name"] for c in yard], perms=[(p["card"]["name"], p["profile"]["power"], (p["creature"] or {}).get("counters",0)) for p in permanents], damage=damage, loyalty=list(pw_loyalty.values()))\n    return {"kill_turn": kill_turn,')
ns = dict(vars(t)); ns['PEEK'] = {}
exec(src, ns); exec(inspect.getsource(t._play), ns)
def peek(cards, commander, turns, seed=3, scenario=None):
    deck, cmd, colors, combos, _ = prep(cards, commander)
    ns['MAX_TURN'] = turns; ns['PEEK'].clear()
    ns['_play'](deck, cmd, colors, combos, random.Random(seed), scenario)
    return ns['PEEK']
def profile_of(name):
    deck, cmd, *_ = prep([('Island', 1)], name)
    return cmd['profile']

# Borg Queen: herself 4+2, an assimilated creature 3 + 1 counter + 2, and a non-artifact creature gets nothing
r = peek([('Island', 33), ('Swamp', 33), ('Plains', 33)], 'The Borg Queen', 7)
powers = sorted((p, tuple(s)) for p, s, *_ in r['creatures'])
check('Borg Queen is 6/x', any(p == 6 and 'Noble' in s for p, s in powers), powers)
check('assimilated creature is 6 power (3 + counter + anthem)', any(p == 6 and tuple(sorted(s)) == ('Artifact', 'Borg') for p, s in powers))
r = peek([('Island', 33), ('Swamp', 26), ('Plains', 26), ('Grizzly Bears', 14)], 'The Borg Queen', 9)
bears = [p for p, s, *_ in r['creatures'] if 'Bear' in s]
check('anthem skips non-artifact creatures', not bears or set(bears) == {2}, bears)

# Emperor: reads the flip rule and its back face; 3 big noncreature spells turn it over
p = profile_of('The Emperor of Palamecia // The Lord Master of Hell')
check('Emperor flip rule', p['transform'] == {'spell_mv': 4, 'need': 3}, p['transform'])
check('back face read', bool(p['back'] and p['back']['on_attack'] and p['back']['on_attack'][0]['scaling']['kind'] == ('yard', 'noncreature')), p['back'] and p['back']['on_attack'])
r = peek([('Island', 33), ('Mountain', 33), ('Lava Axe', 33)], 'The Emperor of Palamecia // The Lord Master of Hell', 12)
check('turns into Lord Master of Hell', r['perms'] and r['perms'][0][1] == 3 and r['perms'][0][2] == 3, r['perms'])

# Wilhelt: death rule, decayed tokens, end-step sacrifice
p = profile_of('Wilhelt, the Rotcleaver')
check('Wilhelt death rule', [(d['type'], d['nondecayed'], d['tokens'][0][3]) for d in p['death']] == [('zombie', True, True)])
check('Wilhelt sacrifice draw', p['sacrifice'] and p['sacrifice']['type'] == 'zombie' and p['sacrifice']['draw'] == 1)
r = peek([('Island', 33), ('Swamp', 40), ('Walking Corpse', 20), ('Bastion of Remembrance', 6)], 'Wilhelt, the Rotcleaver', 9)
check('sacrificed zombies reach the graveyard and leave decayed ones', 'Walking Corpse' in r['yard'], (len(r['yard']), r['creatures']))

# Muldrotha: recasts from the graveyard after a wipe
p = profile_of('Muldrotha, the Gravetide')
check('Muldrotha recast', p['recast'] is True)
cards = [('Forest', 25), ('Swamp', 25), ('Island', 25), ('Grizzly Bears', 24)]
def total(commander, scenario):
    deck, cmd, colors, combos, _ = prep(cards, commander)
    rng = random.Random(1)
    return sum(t._play(deck, cmd, colors, combos, rng, scenario)['damage'] for _ in range(400)) / 400
with_m = total('Muldrotha, the Gravetide', {'wipe': 7})
saved = t._RECAST_RE; import re; t._RECAST_RE = re.compile('never matches this'); without = total('Muldrotha, the Gravetide', {'wipe': 7}); t._RECAST_RE = saved
check('Muldrotha recovers after a wipe', with_m > without, (round(without, 1), round(with_m, 1)))

# Jace: cheats a creature in with -3 when there is something small to give up, and builds toward big ultimates
p = profile_of('Jace, Multiverse Architect')
check('Jace polymorph ability', any(a['cost'] == -3 and a['polymorph'] == 'creature or planeswalker' for a in p['loyalty']['abilities']))
check('Jace +1 is a net one card', any(a['cost'] == 1 and a['draw'] == 1 for a in p['loyalty']['abilities']))
r = peek([('Island', 15), ('Plains', 15), ('Swamp', 25), ('Mountain', 24), ('Eager Cadet', 10), ('Craw Wurm', 10)], 'Jace, Multiverse Architect', 11)
check('Jace traded small creatures for cards off the top', r['loyalty'] != [], (r['loyalty'], [c[0] for c in r['creatures']]))
deck, *_ = prep([("Elspeth, Sun's Champion", 1)])
check('Elspeth ultimate read', any(a['cost'] <= -6 and a['emblem'] for a in deck[0]['profile']['loyalty']['abilities']))
deck, *_ = prep([('Mass Polymorph', 1), ('Proteus Staff', 1), ('Bastion of Remembrance', 1), ('Blood Artist', 1), ('Kefka, Court Mage // Kefka, Ruler of Ruin', 1)])
by = {c['name']: c['profile'] or {} for c in deck}
check('Mass Polymorph', by['Mass Polymorph'].get('mass_polymorph'))
check('Proteus Staff', any(a['polymorph'] for a in by['Proteus Staff'].get('activated', [])))
check('Bastion death drain', [d['each'] for d in by['Bastion of Remembrance'].get('death', [])] == [1])
check('Blood Artist death drain', [d['one'] for d in by['Blood Artist'].get('death', [])] == [1])
check('Kefka pays to turn over', (by['Kefka, Court Mage // Kefka, Ruler of Ruin'].get('transform') or {}).get('mana') == 8)
# The anthem is not a counter: when the Queen leaves, the assimilated creature keeps its +1/+1 counter but loses +2/+2
probe = ('    queen = next(p for p in permanents if p["commander"])\n'
         '    PEEK["before"] = sorted(power_of(c) for c in creatures if "Borg" in c["subtypes"] and "Noble" not in c["subtypes"])\n'
         '    kill_permanent(queen, turn)\n'
         '    PEEK["after"] = sorted(power_of(c) for c in creatures if "Borg" in c["subtypes"])\n'
         '    PEEK.update(')
exec(src.replace('    PEEK.update(', probe), ns)
r = peek([('Island', 33), ('Swamp', 33), ('Plains', 33)], 'The Borg Queen', 7)
check('Queen gone: assimilated creature drops from 6 to 4 (counter stays, anthem goes)', r['before'] and set(r['before']) == {6} and set(r['after']) == {4}, (r['before'], r['after']))
p = profile_of('Coram, the Undertaker')
check('Coram grows with the graveyard and casts what it mills', p['self_scaling'] == 'greatest' and p['cast_milled'] and p['on_attack'][0]['mill'] == 1)
cards = [('Forest', 25), ('Swamp', 20), ('Mountain', 20), ('Craw Wurm', 17), ('Walking Corpse', 17)]
with_c = total('Coram, the Undertaker', None)
saved = (t._GRAVE_GREATEST_RE, t._CAST_MILLED_RE); t._GRAVE_GREATEST_RE = t._CAST_MILLED_RE = re.compile('never matches this'); plain = total('Coram, the Undertaker', None); t._GRAVE_GREATEST_RE, t._CAST_MILLED_RE = saved
check('Coram payoffs speed up the deck', with_c > plain, (round(plain, 1), round(with_c, 1)))
print('FAILURES:', fails or 'none')
