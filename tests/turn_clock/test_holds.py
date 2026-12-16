"""Holding their creatures down: taps, stun counters, the Pacifism auras, weakening auras and taxes on attacking."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import quell


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


held = lambda name: [(h['when'], h['do']) for h in one(name).get('holds') or ()]
for name, want in [('Pacifism', [('aura', 'lock')]), ('Arrest', [('aura', 'lock')]), ("Enchanted River's Grasp", [('aura', 'lock')]),
                   ('Witness Protection', [('aura', 'meek')]), ('Mists of Littjara', [('aura', 'meek')]),
                   ('Dispatch', [('spell', 'tap')]), ('Inaction Injunction', [('spell', 'tap')]), ('Coeurl', [('activated', 'tap')]),
                   ('Azorius Justiciar', [('enters', 'tap')]), ('Tidus, Blitzball Star', [('attack', 'tap')]),
                   ('Baseball Bat', [('equipped', 'tap')]), ('Summon: Shiva', [('chapter', 'tap')]), ('Quake, Agent of S.H.I.E.L.D.', [('noncreature', 'tap')])]:
    check(name, held(name) == want, held(name))
check('a stun counter costs them a second attack', one('Hands of Binding')['holds'][0]['turns'] == 2, one('Hands of Binding')['holds'])
check('Justiciar detains two', one('Azorius Justiciar')['holds'][0]['n'] == 2, '')
check('Propaganda taxes attackers', one('Propaganda').get('prison') == {'pays': 2}, one('Propaganda').get('prison'))
check('Tyvar tapping your own holds nothing of theirs', held('Tyvar, the Pummeler') == [], held('Tyvar, the Pummeler'))

from brewlist import fight
for name, want in [('Blossombind', [('aura', 'lock')]), ('Frozen in Ice', [('aura', 'lock')]), ('Cryoshatter', [('aura', 'lock')]),
                   ('Divining Duelist', [('enters', 'tap')]), ('Giant-Sized Flying Ant', [('enters', 'tap')]),
                   ('Elven Raft-Steerer', [('landfall', 'tap')]), ('Hawkeye, Master Marksman', [('attack', 'tap')])]:
    check(name, held(name) == want, held(name))
check('Drudge Sentinel pays to survive', one('Drudge Sentinel').get('self_shield') == {'mana': 3}, one('Drudge Sentinel').get('self_shield'))
check('Tyvar taps a friend to survive', one('Tyvar, the Pummeler').get('self_shield', {}).get('tap_other'), '')
check("kicked Orim's Chant stops their attack", one("Orim's Chant").get('fog'), '')

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Isamaru, Hound of Konda'
BASE = [('Plains', 30), ('Savannah Lions', 14), ('Grizzly Bears', 14)]


def damage(extra, mode=None, n=300, turns=10):
    ns['MAX_TURN'] = turns
    deck, cmd, colors, combos, _ = prep(BASE + [(extra, 20)], CMD)
    runs = [ns['_play'](deck, cmd, colors, combos, random.Random(s), mode) for s in range(n)]
    return sum(r['damage'] for r in runs), sum(r['died'] for r in runs)


nothing = damage('Wastes')[0]
for name in ('Pacifism', 'Dispatch', 'Coeurl', 'Azorius Arrester', 'Arrest'):
    got = damage(name)[0]
    check(name + ' gets more damage through', got > nothing, (nothing, got))
free, taxed = damage('Wastes', 'fight', turns=12)[1], damage('Ghostly Prison', 'fight', turns=12)[1]
check('Ghostly Prison keeps you alive', taxed < free, (free, taxed))
# a weakened blocker: the attacker it blocks lives
BASE[:] = [('Plains', 15), ('Island', 15), ('Grizzly Bears', 28)]
idle, weak = damage('Wastes')[0], damage('Witness Protection')[0]
check('Witness Protection lets the blocked attacker live', weak != idle, (idle, weak))
print('FAILURES:', fails if fails else 'none')
