import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def lands(deck, turns=6, seeds=60):
    return sum(sum(1 for p in peek(deck, None, turns, s)['lands'] if p['land']) for s in range(seeds)) / seeds
big = lands([('Spider-Man, Brooklyn Visionary', 6), ('Forest', 20)])
plain = lands([('Grizzly Bears', 6), ('Forest', 20)])
check('a creature that fetches a land onto the battlefield puts more lands in play', big > plain + 1, (big, plain))
ramp = lands([("Kodama's Reach", 8), ('Wood Elves', 4), ('Forest', 20)])
check('the ramp spells the mana table casts are not counted twice', 10.5 <= ramp <= 11.5, ramp)
check('Fierce Empath tutors a big creature', profile_of('Fierce Empath')['etb_special'] and profile_of('Fierce Empath')['etb_special'][0]['tutor_hand'] == ('creature', 6, 'greater'), profile_of('Fierce Empath')['etb_special'])
def big_in_hand_or_play(seeds=60):
    out = 0
    for s in range(seeds):
        r = peek([('Fierce Empath', 4), ('Craw Wurm', 2), ('Forest', 20)], None, 7, s)
        out += sum(1 for n, *_ in r['perms'] if n == 'Craw Wurm')
    return out / seeds
def none_tutored(seeds=60):
    out = 0
    for s in range(seeds):
        r = peek([('Grizzly Bears', 4), ('Craw Wurm', 2), ('Forest', 20)], None, 7, s)
        out += sum(1 for n, *_ in r['perms'] if n == 'Craw Wurm')
    return out / seeds
check('so the big creature turns up more often', big_in_hand_or_play() > none_tutored(), (big_in_hand_or_play(), none_tutored()))
print('FAILURES:', fails or 'none')
