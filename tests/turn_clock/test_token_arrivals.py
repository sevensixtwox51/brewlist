import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# "whenever a token you control enters" and "outlaws": each card goes out, a token arrives or an outlaw does, and it must act

def cell(fn, name):
    return fn.__closure__[fn.__code__.co_freevars.index(name)].cell_contents

def state(g):
    return {'hand': len(g['table'].hand), 'foes': sum(f['life'] for f in g['standing']()), 'bodies': len(g['creatures']), 'power': sum(g['power_of'](c) for c in g['creatures']),
            'tapped': g['no_block'][1], 'gained': cell(g['gain_life'], 'gained'), 'prepared': sum(bool(p.get('prepared')) for p in g['permanents'])}

def token_in(name, what):
    """What changes when one token arrives, leaving out the token itself."""
    seen = {}
    def stage(g):
        enter(g, name)
        before = state(g)
        if what == 'treasure':
            g['treasure'](g['turn'])
        else:
            g['make_tokens']([(1, 1, frozenset({'Soldier'}), False, 1, frozenset())], g['turn'])
        d = {k: v - before[k] for k, v in state(g).items()}
        if what == 'creature':
            d['bodies'] -= 1
            d['power'] -= 1
        seen.update(d)
    scene([(name, 1), ('Forest', 40)], stage, turn=1)
    return seen

ANY = {'Baron Bertram Graywater': ('bodies', 1), "Caretaker's Talent": ('hand', 1), 'Cloakwood Swarmkeeper': ('power', 1), 'Junk Winder': ('tapped', 1),
       'Kambal, Profiteering Mayor': ('foes', -3), 'Marneus Calgar': ('hand', 1), 'Mister Fantastic, Reed Richards': ('hand', 1), 'Spiritcall Enthusiast': ('prepared', 1),
       'Wildwood Mentor': ('power', 1), 'Woodland Champion': ('power', 1), 'Lucy MacLean, Positively Armed': ('hand', 1)}
CREATURE = {'Anointer Priest': ('gained', 1), 'Nesting Dovehawk': ('power', 1), 'Securitron Squadron': ('power', 1)}
for name, (key, by) in ANY.items():
    d = token_in(name, 'treasure')
    check(f'{name} sees a Treasure arrive', d[key] == by, d)
    d = token_in(name, 'creature')
    check(f'{name} {"keeps to what it may copy" if name.startswith("Lucy") else "sees a creature token arrive"}', d[key] == (0 if name.startswith('Lucy') else by), d)
for name, (key, by) in CREATURE.items():
    d = token_in(name, 'creature')
    check(f'{name} sees a creature token arrive', d[key] == by, d)
    d = token_in(name, 'treasure')
    check(f'{name} does not count a Treasure', d[key] == 0, d)

seen = {}
def batches(g):
    for n in ('Woodland Champion', 'Wildwood Mentor', 'Caretaker\'s Talent'):
        enter(g, n)
    hand = g['table'].drawn
    for _ in range(2):
        g['make_tokens']([(3, 1, frozenset({'Soldier'}), False, 1, frozenset())], g['turn'])
    seen.update(champion=g['creatures'][0]['counters'], mentor=g['creatures'][1]['counters'], drew=g['table'].drawn - hand)
scene([('Woodland Champion', 1), ('Wildwood Mentor', 1), ("Caretaker's Talent", 1), ('Forest', 40)], batches, turn=1)
check('a batch counts each token for "that many" and for "a token", and once a turn where it says so', seen == {'champion': 6, 'mentor': 6, 'drew': 1}, seen)

# outlaws: Assassins, Mercenaries, Pirates, Rogues and Warlocks
ROGUE = 'Rankle, Master of Pranks'
def out(name, stage):
    scene([(name, 1), (ROGUE, 1), ('Grizzly Bears', 1), ('Forest', 40)], stage, turn=1)

def keywords(name):
    got = {}
    def stage(g):
        for n in (name, 'Grizzly Bears', ROGUE):
            g['deal_each'](g['resolve'](take(g, n), g['turn']))
        for c in g['creatures']:
            got[(c.get('card') or {}).get('name', '')[:6]] = (set(g['keywords_of'](c)), c['ready'] <= g['turn'])
    out(name, stage)
    return got

k = keywords('At Knifepoint')
check('At Knifepoint gives outlaws first strike, and only them', 'first strike' in k['Rankle'][0] and 'first strike' not in k['Grizzl'][0], k)
k = keywords('Vihaan, Goldwaker')
check('Vihaan gives other outlaws vigilance and haste', 'vigilance' in k['Rankle'][0] and k['Rankle'][1] and not k['Grizzl'][1] and not k['Vihaan'][1], k)
k = keywords('Hellspur Posse Boss')
check('Hellspur Posse Boss gives other outlaws haste, not itself', k['Rankle'][1] and not k['Grizzl'][1] and not k['Hellsp'][1], k)

def dies(g):
    enter(g, 'Rakish Crew'); enter(g, ROGUE)
    foes = sum(f['life'] for f in g['standing']())
    g['remove_creature'](g['creatures'][-1], g['turn'])
    seen['crew'] = foes - sum(f['life'] for f in g['standing']())
out('Rakish Crew', dies)
check('Rakish Crew drains as an outlaw dies', seen['crew'] > 0, seen)

def smash(g):
    enter(g, 'Vial Smasher, Gleeful Grenadier')
    foes = sum(f['life'] for f in g['standing']())
    enter(g, 'Grizzly Bears')
    seen['bear'] = foes - sum(f['life'] for f in g['standing']())
    enter(g, ROGUE)
    seen['rogue'] = foes - sum(f['life'] for f in g['standing']())
out('Vial Smasher, Gleeful Grenadier', smash)
check('Vial Smasher pings for another outlaw and nothing else', (seen['bear'], seen['rogue']) == (0, 1), seen)

def brute(g):
    enter(g, ROGUE)
    card_ = take(g, 'Hellspur Brute')
    seen['brute'] = (g['pay_for'](card_, [{'R'}] * 4) is not None, g['pay_for'](card_, [{'R'}] * 3) is not None)
out('Hellspur Brute', brute)
check('Hellspur Brute costs one less for each outlaw', seen['brute'] == (True, False), seen)

deck, *_ = prep([('Olivia, Opulent Outlaw', 1), ('Forest', 1)])
olivia = next(c_ for c_ in deck if c_['name'].startswith('Olivia'))['profile']
check('Olivia is an outlaw watching outlaws hit', olivia['team_hits'][0]['types'] == frozenset({'Outlaw'}) and 'Assassin' in olivia['subtypes'], olivia['team_hits'])

print('FAILURES:', fails or 'none')
