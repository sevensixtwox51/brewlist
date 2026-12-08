import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
cards_, *_ = prep([("Witch's Cottage", 1), ('Swamp', 3)], 'Tyrox, Saurid Tyrant')
cottage = next(x for x in cards_ if x['name'] == "Witch's Cottage")
prof = cottage.get('land_profile')
check("Witch's Cottage reads its graveyard-to-library line", bool(prof) and any(s.get('yard_top') for s in prof['etb_special']), None)
W = instrumented()
base = [('Swamp', 20), ("Witch's Cottage", 4), ('Gray Merchant of Asphodel', 4), ('Vampire Nighthawk', 8), ('Doom Blade', 4)]
dmg = sum(peek(base, 'Tyrox, Saurid Tyrant', 8, s, None, W)['damage'] for s in range(40)) / 40
plain = sum(peek([*base[:1], ('Swamp', 4), *base[2:]], 'Tyrox, Saurid Tyrant', 8, s, None, W)['damage'] for s in range(40)) / 40
check('a deck with Witch\'s Cottage plays out and does not do worse than the same deck on plain Swamps', dmg >= plain - 1, (dmg, plain))
print('FAILURES:', fails or 'none')
