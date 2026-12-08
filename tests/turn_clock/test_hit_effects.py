import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
for name in ('Stromkirk Noble', 'Undercover Crocodelf', 'Jeskai Shrinekeeper', 'Snooping Page', 'Ragavan, Nimble Pilferer', 'Prowler, Misguided Mentor', 'Corsairs of Umbar'):
    check(name + ' has an effect on connecting', bool(profile_of(name)['hit_effects']), '')
check('a plain creature has none', not profile_of('Grizzly Bears')['hit_effects'], '')
def grown(card, games=60):
    total = 0
    for seed in range(games):
        r = peek([(card, 4), ('Mountain', 18), ('Grizzly Bears', 4)], None, 7, seed)
        total += sum(n for name, _, n in r['perms'] if name == card)
    return total / games
check('Stromkirk Noble grows every time it connects', grown('Stromkirk Noble') > 1.0, grown('Stromkirk Noble'))
off = instrumented(swap=('apply_effects(trigger, turn, perm["creature"])', 'pass'))
def clues(ns):
    return sum(peek([('Undercover Crocodelf', 6), ('Island', 10), ('Forest', 10)], None, 8, s, None, ns)['hand'] for s in range(60)) / 60
check('Undercover Crocodelf investigates', clues(ns) != clues(off), (clues(ns), clues(off)))
print('FAILURES:', fails or 'none')
