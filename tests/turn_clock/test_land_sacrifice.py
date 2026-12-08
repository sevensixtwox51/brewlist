import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
W = instrumented(', left=len(table.library), landcount=sum(1 for q in table.battlefield if q["land"]), monarch_now=monarch')
def avg(extra, key, turns=10, seeds=50, cmd='Tyrox, Saurid Tyrant'):
    base = [('Swamp', 20), ('Typhoid Rats', 20), ('Walking Corpse', 10), *extra]
    return sum(peek(base, cmd, turns, s, None, W)[key] for s in range(seeds)) / seeds
drew = avg([('Swamp', 8)], 'left') - avg([('Cryptic Caves', 8)], 'left')
check('Cryptic Caves is sacrificed for a card once there are five lands', drew > 0.5, drew)
lands = avg([('Swamp', 8)], 'landcount', 12) - avg([('Cryptic Caves', 8)], 'landcount', 12)
check('and the land is gone afterwards', lands > 0.3, lands)
early = avg([('Swamp', 8)], 'left', 4) - avg([('Cryptic Caves', 8)], 'left', 4)
check('but not before there are five lands', abs(early) < 0.6, early)
archive = avg([('Swamp', 4)], 'left') - avg([('Hedron Archive', 4)], 'left')
check('Hedron Archive gives itself up for two cards', archive > 0.5, archive)
monarch = avg([('Swamp', 4)], 'monarch_now', 12) - avg([('Throne of the High City', 4)], 'monarch_now', 12)
check('Throne of the High City makes you the monarch', monarch < -0.1, monarch)
print('FAILURES:', fails or 'none')
