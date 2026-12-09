import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('Living Death', 1), ('Breach the Multiverse', 1), ('Afterlife from the Loam', 1), ('Rise of the Dark Realms', 1), ('Swamp', 1)])
kinds = {x['name']: (x.get('reanimate'), x.get('reanimate_mill')) for x in deck}
check('Living Death swaps, Breach mills ten and takes one, Afterlife takes one', kinds['Living Death'][0] == 'swap' and kinds['Breach the Multiverse'] == ('single', 10) and kinds['Afterlife from the Loam'][0] == 'single' and kinds['Rise of the Dark Realms'][0] == 'mass', kinds)
ns = instrumented(swap=('                wipe_board(turn)\n                for back in revived:', '                SWAPS.append(len(revived))\n                wipe_board(turn)\n                for back in revived:'))
ns['SWAPS'] = []
for s in range(60):
    peek([('Swamp', 20), ('Faithless Looting', 6), ('Hill Giant', 12), ('Living Death', 6)], 'Tyrox, Saurid Tyrant', 11, s, {'wipe': 6}, ns)
check('Living Death is cast when the graveyard outweighs the board', len(ns['SWAPS']) > 0, len(ns['SWAPS']))
ns2 = instrumented(swap=('                mill(milling)\n                revived = pick_revived()', '                MILLS.append(len(revived))\n                mill(milling)\n                revived = pick_revived()'))
ns2['MILLS'] = []
for s in range(60):
    peek([('Swamp', 24), ('Gray Merchant of Asphodel', 8), ('Kitchen Finks', 6), ('Breach the Multiverse', 4)], 'Tyrox, Saurid Tyrant', 11, s, None, ns2)
check('Breach the Multiverse mills first', len(ns2['MILLS']) > 0, len(ns2['MILLS']))
print('FAILURES:', fails or 'none')
