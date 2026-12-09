import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Anger', 1), ('Mountain', 1)])
anger = next(x for x in deck if x['name'] == 'Anger')
check('Anger reads its graveyard haste', anger['profile']['yard_haste'], None)
ns = instrumented(swap=('        return global_haste or (any((c.get("profile") or {}).get("yard_haste") for c in yard)', '        HASTE.append(1) if any((c.get("profile") or {}).get("yard_haste") for c in yard) else None\n        return global_haste or (any((c.get("profile") or {}).get("yard_haste") for c in yard)'))
ns['HASTE'] = []
for s in range(30):
    peek([('Mountain', 20), ('Faithless Looting', 8), ('Anger', 6), ('Hill Giant', 10)], 'Tyrox, Saurid Tyrant', 9, s, None, ns)
check('with Anger in the graveyard and a Mountain, creatures are hasty', len(ns['HASTE']) > 10, len(ns['HASTE']))
print('FAILURES:', fails or 'none')
