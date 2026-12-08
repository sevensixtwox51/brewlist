import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
W = instrumented(', rocks=sum(1 for p in table.battlefield if not p["land"]), saga=sum(1 for p in table.battlefield if p.get("saga")), land_count=sum(1 for p in table.battlefield if p["land"]), constructs=sum(1 for c in creatures if "Construct" in c["subtypes"]), cpower=[power_of(c) for c in creatures if "Construct" in c["subtypes"]]')
def avg(cards, turns, key, seeds=60):
    return sum(key(peek(cards, 'Tyrox, Saurid Tyrant', turns, s, None, W)) for s in range(seeds)) / seeds
deck = [("Urza's Saga", 6), ('Mountain', 20), ('Sol Ring', 6), ('Grizzly Bears', 10)]
check("Urza's Saga is a land that taps for {C}", prep([("Urza's Saga", 1), ('Mountain', 1)], 'Tyrox, Saurid Tyrant')[0][0]['makes'] == {'C'}, prep([("Urza's Saga", 1)], 'Tyrox, Saurid Tyrant')[0][0]['makes'])
check('chapter III fetches a cheap artifact and the Saga is sacrificed', avg(deck, 14, lambda r: r['saga']) < 0.4, avg(deck, 14, lambda r: r['saga']))
more = avg(deck, 8, lambda r: r['rocks']) - avg([("Urza's Saga", 6), ('Mountain', 20), ('Sol Ring', 6), ('Grizzly Bears', 10)][:1] + [('Mountain', 26), ('Grizzly Bears', 10)], 8, lambda r: r['rocks'])
check("the Saga's third chapter finds a Sol Ring", more > 0.5, more)
built = avg([("Urza's Saga", 10), ('Mountain', 30), ('Sol Ring', 3)], 8, lambda r: r['constructs'])
check('chapter II makes a Construct when there is mana to pay for it', built > 0.3, built)
print('FAILURES:', fails or 'none')
