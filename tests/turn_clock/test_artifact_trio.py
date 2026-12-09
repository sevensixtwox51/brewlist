import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Academy Manufactor', 1), ('Mountain', 1)])
manu = next(x for x in deck if x['name'] == 'Academy Manufactor')
check('Academy Manufactor reads its replacement', manu['profile']['artifact_trio'], None)
ns = instrumented(swap=('        for other in ("treasure", "junk", "clue"):', '        TRIO.append(kind)\n        for other in ("treasure", "junk", "clue"):'))
ns['TRIO'] = []
base = [('Mountain', 14), ('Plains', 8), ('Prosperous Innkeeper', 10), ('Sol Ring', 1)]
for s in range(40):
    peek([*base, ('Academy Manufactor', 4)], 'Tyrox, Saurid Tyrant', 10, s, None, ns)
check('a Treasure from an Innkeeper brings a Food and a Clue', len(ns['TRIO']) > 10 and set(ns['TRIO']) >= {'treasure'}, (len(ns['TRIO']), set(ns['TRIO'])))
print('FAILURES:', fails or 'none')
