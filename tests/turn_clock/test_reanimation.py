import os, sys
import sys, json, glob
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
ns = instrumented(', waiting=len(returning)')
bad = []
for f in glob.glob('data/projects/brew-*.json'):
    d = json.load(open(f))
    try: t.simulate_turn_clock(brew_to_card_entries(d), games=300)
    except Exception as e: bad.append((d.get('deck_name'), repr(e)))
check('every saved deck simulates', not bad, bad)
# mass reanimation must not leave anything queued to enter a second time
cards = [('Swamp', 45), ('Millikin', 10), ('Walking Corpse', 20), ('Gravedigger', 4), ('Bloodline Bidding', 20)]
print({x['name']: x.get('reanimate') for x in prep(cards, 'Krenko, Mob Boss')[0]})
check('nothing queued after reanimation', all(peek(cards, 'Krenko, Mob Boss', 12, s, n=ns).get('waiting', 0) == 0 for s in range(80)))
print('FAILURES:', fails or 'none')
