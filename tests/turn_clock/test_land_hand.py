import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def etb(name):
    return profile_of(name)['etb_special']
check('Sultai Monument fetches a land to the hand', any(x['land_hand'] == 1 for x in etb('Sultai Monument')), etb('Sultai Monument'))
check('Seek the Horizon fetches three', any(x['land_hand'] == 3 for x in etb('Seek the Horizon')), etb('Seek the Horizon'))
check('Curse-Marred Demon tutors any card, then discards at random', any(x['tutor_hand'] == ('', None, 'exact') and x['discard_random'] for x in etb('Curse-Marred Demon')), etb('Curse-Marred Demon'))
check('Micromancer tutors an instant or sorcery of exactly mana value 1', any(x['tutor_hand'] == ('instant or sorcery', 1, 'exact') for x in etb('Micromancer')), etb('Micromancer'))
check('Rampart Hunter pumps a creature +2', any(x['target_pump'] == 2 and x['target_pump_n'] == 1 for x in etb('Rampart Hunter')), etb('Rampart Hunter'))
check('Karfell Kennel-Master pumps two creatures', any(x['target_pump'] == 1 and x['target_pump_n'] == 2 for x in etb('Karfell Kennel-Master')), etb('Karfell Kennel-Master'))
def hand_lands(name, seeds=80):
    return average([(name, 1), ('Grizzly Bears', 24), ('Forest', 11)], None, 8, lambda r: len(r['lands']), games=seeds)
check('Seek the Horizon ramps the land count of a land-light deck', hand_lands('Seek the Horizon') > hand_lands('Grizzly Bears'), (hand_lands('Seek the Horizon'), hand_lands('Grizzly Bears')))
off = instrumented(swap=('carrier["temp"] = carrier.get("temp", 0) + a["target_pump"]', 'carrier["temp"] = carrier.get("temp", 0)'))
def hits(n_, seeds=80):
    return sum(peek([('Rampart Hunter', 2), ('Grizzly Bears', 14), ('Forest', 9), ('Swamp', 9)], None, 6, s, None, n_)['damage'] for s in range(seeds)) / seeds
check('the pump from Rampart Hunter lands damage', hits(ns) > hits(off), (hits(ns), hits(off)))
print('FAILURES:', fails or 'none')
