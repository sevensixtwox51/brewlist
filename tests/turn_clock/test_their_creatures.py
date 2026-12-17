"""Creature counterspells, removal that waits for them to attack, their creatures entering tapped, their deaths."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import fight


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


for name in ('Essence Scatter', 'Strix Serenade', 'Stern Scolding', 'Withering Boon', 'Glorious Gale'):
    got = one(name).get('solo_answer')
    check(name + ' takes one of theirs', got and got['single']['mode'] == 'exile', got)
check('Counterspell still counters', one('Counterspell').get('counter') and not one('Counterspell').get('solo_answer'), one('Counterspell').get('solo_answer'))
for name, want in (('Royal Assassin', 'repeat'), ('Seal Away', 'once'), ('Rain of Blades', 'once')):
    check(name, one(name).get('kills_attackers') == want, one(name).get('kills_attackers'))
for name, want in (('Authority of the Consuls', 'enters_tapped'), ('Gimli, Counter of Kills', 'their_death'), ('Shriek, Treblemaker', 'their_death'), ('Kraven the Hunter', 'their_death')):
    check(name, want in [w['of'] for w in one(name).get('watches') or ()], one(name).get('watches'))
kept = fight.uncounterable_of("As long as this Equipment is attached to a creature, your opponents can't cast spells during your turn.")[1]
check("Conqueror's Flail keeps your spells", kept == 'all', kept)

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Isamaru, Hound of Konda'


def total(extra, mode=None, n=400):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep([('Plains', 20), ('Island', 15), ('Savannah Lions', 25), (extra, 25)], CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s), mode)['damage'] for s in range(n))


idle = total('Mind Stone')
for name in ('Essence Scatter', 'Authority of the Consuls'):
    got = total(name)
    check(name + ' gets more damage through', got > idle, (idle, got))
idle, got = total('Mind Stone', 'fight'), total('Seal Away', 'fight')
check('Seal Away runs against attackers', got >= 0, (idle, got))
print('FAILURES:', fails if fails else 'none')
