"""A spell held for one of its modes does that mode only when it is cast for it."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
seen = {}

def rise(g):
    for name in ('Colossal Dreadmaw', 'Savannah Lions'):
        enter(g, name)
    spell = take(g, 'Rise of the Deathbringer')
    g['table'].hand[:] = [spell]
    seen['wipe_on'] = g['answer_wanted'](spell['solo_answer'])
    g['eighth_end'](g['turn'], [{'B'}] * 6)
    seen.update(creatures=len(g['creatures']), hand=len(g['table'].hand), yard=[c['name'] for c in g['yard']])

scene([('Colossal Dreadmaw', 1), ('Savannah Lions', 1), ('Rise of the Deathbringer', 1), ('Swamp', 40)], rise)
check('the wipe mode of Rise of the Deathbringer could be cast here', seen['wipe_on'], seen)
check('cast to draw, it does not give -3/-3 as well: both creatures stay', seen['creatures'] == 2, seen)
check('and draws the greatest power', seen['hand'] == 6 and 'Rise of the Deathbringer' in seen['yard'], seen)

def bite(g):
    enter(g, 'Colossal Dreadmaw')
    spell = take(g, 'Burrog Barrage')
    g['table'].hand[:] = [spell]
    before = g['thinned'][0]
    g['spend'](spell, g['turn'])     # the caller does the bite; casting it must not do another
    seen['thinned'] = g['thinned'][0] - before

scene([('Colossal Dreadmaw', 1), ('Burrog Barrage', 1), ('Forest', 40)], bite)
check('a held bite is not also cast as removal', seen['thinned'] == 0, seen)
print('FAILURES:', fails or 'none')
