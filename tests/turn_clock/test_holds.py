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

# a card that becomes a copy has the copied card's abilities, what they read off it included
seen = {}
def looter(g, model):
    enter(g, 'Likeness Looter')
    g['yard'].append(take(g, model))
    g['sixth_moves'](g['turn'], [{'U'}] * 12)
    body = next(p for p in g['permanents'] if p['card']['name'] == 'Likeness Looter')
    text = t._text_of(body)
    seen.update(name=text['name'], card=body['card']['name'], shrinks=text.get('shrinks'), watches=text.get('watches'), holds=text.get('holds'))
    g['blockers_facing']([])
    g['their_doings'](g['turn'])

for model, key in (('M.O.D.O.K.', 'shrinks'), ('Taurean Mauler', 'watches'), ('Coeurl', 'holds')):
    scene([('Likeness Looter', 1), (model, 1), ('Island', 40)], lambda g: looter(g, model))
    check('Likeness Looter copying ' + model + ' has its ability, and is still the Looter card', seen['name'] == model and seen['card'] == 'Likeness Looter' and seen[key], seen)

def irma(g):
    enter(g, 'Irma, Part-Time Mutant')
    enter(g, 'M.O.D.O.K.')
    body = next(p for p in g['permanents'] if p['card']['name'].startswith('Irma'))
    g['step_special'](next(a for a in body['profile']['end_if'] if a.get('special') == 'irma'), g['turn'])
    seen.clear()
    seen.update(copy=t._text_of(body)['name'], card=body['card']['name'], shrinks=t._text_of(body).get('shrinks'))
    g['blockers_facing']([])

scene([('Irma, Part-Time Mutant', 1), ('M.O.D.O.K.', 1), ('Island', 40)], irma)
check('Irma copying M.O.D.O.K. shrinks their creatures too', seen == {'copy': 'M.O.D.O.K.', 'card': 'Irma, Part-Time Mutant', 'shrinks': 1}, seen)

print('FAILURES:', fails if fails else 'none')
