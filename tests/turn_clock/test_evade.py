import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def abilities(name):
    return [a['evade'] for a in profile_of(name)['activated'] if a.get('evade')]
check("Rogue's Passage lets any creature through", abilities("Rogue's Passage") == [99], abilities("Rogue's Passage"))
check('Eardrum Rattler only helps a small creature', abilities('Eardrum Rattler') == [2], abilities('Eardrum Rattler'))
deck = [("Rogue's Passage", 8), ('Mountain', 30), ('Hill Giant', 7), ('Fireball', 0)] if False else [("Rogue's Passage", 8), ('Mountain', 32), ('Hill Giant', 7)]
W = instrumented()
W['BLOCKS'] = True  # the other tests have opponents that never block
def damage(seeds=120):
    return sum(peek(deck, 'Tyrox, Saurid Tyrant', 10, s_, None, W)['damage'] for s_ in range(seeds)) / seeds
on = damage(); saved = t._EVADE_RE; t._EVADE_RE = re.compile('never matches'); off = damage(); t._EVADE_RE = saved
check('the Passage gets one attacker past the blockers', on > off, (on, off))
print('FAILURES:', fails or 'none')
