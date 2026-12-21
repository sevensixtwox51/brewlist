import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# every card that watches enchantments arrive is played: it goes out, an enchantment is cast, and what it says must happen

def cell(fn, name):
    """The running value of a game variable a closure holds."""
    return fn.__closure__[fn.__code__.co_freevars.index(name)].cell_contents

def state(g):
    p, k = g['power_of'], g['keywords_of']
    bodies = [{'name': (c.get('card') or {}).get('name') or '', 'power': p(c), 'kw': set(k(c)), 'counters': c['counters'], 'unwalled': c.get('unwalled'),
               'possessed': c.get('possessed', 0), 'evaded': c.get('evaded'), 'animated': bool(c.get('animated'))} for c in g['creatures']]
    return {'bodies': bodies, 'hand': len(g['table'].hand), 'library': len(g['table'].library), 'yard': [c['name'] for c in g['yard']],
            'lands': len(g['table'].battlefield), 'foes': sum(f['life'] for f in g['standing']()), 'no_block': g['no_block'][1], 'their_yard': g['foe_yard'][0],
            'scried': g['table'].scried, 'gained': cell(g['gain_life'], 'gained'), 'perms': [x['card']['name'] for x in g['permanents']]}

def total(s): return sum(b['power'] for b in s['bodies'])
def body(s, name): return next(b for b in s['bodies'] if b['name'].startswith(name))
def more(s0, s1, key, n=1): return s1[key] - s0[key] >= n
def made(s0, s1, n=1): return len(s1['bodies']) - len(s0['bodies']) >= n
def milled(s0, s1): return s1['their_yard'] - s0['their_yard'] >= 2 or s0['library'] - s1['library'] >= 2
def tapped_one(s0, s1): return more(s0, s1, 'no_block')

CASES = {
    "Daxos's Torment": lambda a, b: any(x['animated'] and x['power'] == 5 and {'flying', 'haste'} <= x['kw'] for x in b['bodies']),
    "Ajani's Chosen": made,
    'Dreadbringer Lampads': lambda a, b: any(x['evaded'] is not None for x in b['bodies']),
    'Underworld Coinsmith': lambda a, b: more(a, b, 'gained'),
    "Nylea's Colossus": lambda a, b: total(b) >= total(a) + 3,
    'Whitewater Naiads': lambda a, b: any(x['evaded'] is not None for x in b['bodies']),
    'Eidolon of Blossoms': lambda a, b: more(a, b, 'hand'),
    'Boon of the Spirit Realm': lambda a, b: body(b, 'Grizzly Bears')['power'] == body(a, 'Grizzly Bears')['power'] + 1,
    'Ondu Spiritdancer': lambda a, b: b['perms'].count('Anointed Procession') == 2,
    'Cacophony Unleashed': lambda a, b: any(x['animated'] and x['power'] == 6 and {'menace', 'deathtouch'} <= x['kw'] for x in b['bodies']),
    'Composer of Spring': lambda a, b: more(a, b, 'lands'),
    "Archon of Sun's Grace": made,
    'Nessian Wanderer': lambda a, b: more(a, b, 'hand'),
    'Setessan Champion': lambda a, b: more(a, b, 'hand') and body(b, 'Setessan Champion')['counters'] == 1,
    'Steelclad Spirit': lambda a, b: body(b, 'Steelclad Spirit')['unwalled'] is not None,
    "Historian's Boon": made,
    'Fear of Sleep Paralysis': tapped_one,
    'Cult Healer': lambda a, b: 'lifelink' in body(b, 'Cult Healer')['kw'],
    'Ghostly Dancers': made,
    'Optimistic Scavenger': lambda a, b: sum(x['counters'] for x in b['bodies']) == 1,
    'Entity Tracker': lambda a, b: more(a, b, 'hand'),
    'Erratic Apparition': lambda a, b: body(b, 'Erratic Apparition')['power'] > body(a, 'Erratic Apparition')['power'],
    'Scrabbling Skullcrab': milled,
    'Stalked Researcher': lambda a, b: body(b, 'Stalked Researcher')['unwalled'] is not None,
    'Unwilling Vessel': lambda a, b: body(b, 'Unwilling Vessel')['possessed'] == 1,
    'Balemurk Leech': lambda a, b: b['foes'] == a['foes'] - 3,
    'Dashing Bloodsucker': lambda a, b: body(b, 'Dashing Bloodsucker')['power'] == body(a, 'Dashing Bloodsucker')['power'] + 2 and 'lifelink' in body(b, 'Dashing Bloodsucker')['kw'],
    'Infernal Phantom': lambda a, b: body(b, 'Infernal Phantom')['power'] == body(a, 'Infernal Phantom')['power'] + 2,
    'Gremlin Tamer': made,
    'Skullsnap Nuisance': lambda a, b: more(a, b, 'scried'),
    "Victor, Valgavoth's Seneschal": lambda a, b: more(a, b, 'scried') and a['library'] - b['library'] == len(b['yard']) - len(a['yard']),
    'Captivating Unicorn': tapped_one,
    'Favored of Iroas': lambda a, b: body(b, 'Favored of Iroas')['power'] == 2 * body(a, 'Favored of Iroas')['power'],
    'Pious Wayfarer': lambda a, b: total(b) == total(a) + 1,
    'Eidolon of Astral Winds': lambda a, b: any(x['power'] == 4 and 'flying' in x['kw'] for x in b['bodies']),
    'Harvestguard Alseids': lambda a, b: any('indestructible' in x['kw'] for x in b['bodies']),
    'Skybind': lambda a, b: more(a, b, 'hand'),   # Elvish Visionary leaves and comes back
    "Thassa's Devourer": milled,
    'Grim Guardian': lambda a, b: b['foes'] == a['foes'] - 3,
    'Forgeborn Oreads': lambda a, b: b['foes'] == a['foes'] - 1,
    'Goldenhide Ox': lambda a, b: more(a, b, 'no_block'),
    'Humbler of Mortals': lambda a, b: all('trample' in x['kw'] for x in b['bodies']),
    'Oakheart Dryads': lambda a, b: total(b) == total(a) + 1,
    'Strength from the Fallen': lambda a, b: total(b) == total(a) + 1,   # one creature card in the graveyard
    'Oath of the Ancient Wood': lambda a, b: sum(x['counters'] for x in b['bodies']) == 1,
    'Calix, Guided by Fate': lambda a, b: sum(x['counters'] for x in b['bodies']) == sum(x['counters'] for x in a['bodies']) + 1,
    'Ephara, Ever-Sheltering': lambda a, b: more(a, b, 'hand'),
    'Eutropia the Twice-Favored': lambda a, b: any(x['counters'] == 1 and 'flying' in x['kw'] for x in b['bodies']),
    'Protean Thaumaturge': lambda a, b: sum(1 for x in b['bodies'] if x['power'] == 3) == 2,   # a second Hill Giant
    'Elvish Archivist': lambda a, b: more(a, b, 'hand'),
    'Killian, Decisive Mentor': tapped_one,
    'Sage of Mysteries': milled,
    'Shoal Kraken': lambda a, b: b['library'] == a['library'] - 1 and len(b['yard']) == len(a['yard']) + 1,
    'Triton Waverider': lambda a, b: 'flying' in body(b, 'Triton Waverider')['kw'],
    'Nexus Wardens': lambda a, b: more(a, b, 'gained', 2),
    'Setessan Skirmisher': lambda a, b: body(b, 'Setessan Skirmisher')['power'] == body(a, 'Setessan Skirmisher')['power'] + 1,
    'Rimefur Reindeer': tapped_one,
    'Slumbering Keepguard': lambda a, b: more(a, b, 'scried'),
}
FROM_YARD = {'Fear of Infinity', 'Redtooth Vanguard'}

def played(name, extra=()):
    seen = {}
    def stage(g):
        if name in FROM_YARD:
            g['yard'].append(take(g, name))
        else:
            enter(g, name)
        for other in ('Grizzly Bears', 'Hill Giant', 'Elvish Visionary'):
            enter(g, other)
        g['yard'].append(take(g, 'Craw Wurm'))
        g['table'].hand.append(take(g, 'Forest'))
        arriving = take(g, 'Anointed Procession')
        seen['before'] = state(g)
        g['deal_each'](g['resolve'](arriving, g['turn']))
        if extra:
            extra[0](g)
        seen['after'] = state(g)
    scene([(name, 1), ('Grizzly Bears', 1), ('Hill Giant', 1), ('Elvish Visionary', 1), ('Craw Wurm', 1), ('Anointed Procession', 1), ('Forest', 40)], stage, turn=1)
    return seen['before'], seen['after']

for name, happened in CASES.items():
    before, after = played(name)
    check(f'{name} does it as an enchantment arrives', happened(before, after), {k: (before[k], after[k]) for k in before if before[k] != after[k] and k != 'bodies'})

before, after = played('Fear of Infinity')
check('Fear of Infinity comes back from the graveyard', 'Fear of Infinity' in before['yard'] and 'Fear of Infinity' not in after['yard'], after['yard'])
before, after = played('Redtooth Vanguard', (lambda g: g['pay_owed'](g['turn'], [{'G'}] * 4),))
check('Redtooth Vanguard is paid back from the graveyard', 'Redtooth Vanguard' in before['yard'] and 'Redtooth Vanguard' not in after['yard'], after['yard'])

# the three that need their own setting
seen = {}
def withering(g):
    enter(g, 'Doomwake Giant')
    seen['hit'] = [a['foe_hit'] for a in g['permanents'][-1]['profile']['enchant_arrivals']]
scene([('Doomwake Giant', 1), ('Forest', 40)], withering, turn=1)
check('Doomwake Giant shrinks all of theirs by one', seen['hit'] == [[(99, 'shrink', 1, 1)]], seen)
deck, *_ = prep([('Thoughtrender Lamia', 1), ('Forest', 1)])
lamia = next(c for c in deck if c['name'] == 'Thoughtrender Lamia')['profile']['enchant_arrivals']
check('Thoughtrender Lamia is a discard a duel plays', bool(lamia and lamia[0]['foe_discard']), lamia)

def vessel(g):
    enter(g, 'Unwilling Vessel')
    for n in ('Anointed Procession', 'Glorious Anthem'):
        g['deal_each'](g['resolve'](take(g, n), g['turn']))
    g['remove_creature'](g['creatures'][0], g['turn'])
    seen['spirit'] = [(c['power'], 'flying' in c['kw']) for c in g['creatures']]
scene([('Unwilling Vessel', 1), ('Anointed Procession', 1), ('Glorious Anthem', 1), ('Forest', 40)], vessel, turn=1)
check('Unwilling Vessel dies into a Spirit as big as its counters', (2, True) in seen['spirit'], seen)

# Rooms: casting one is an enchantment arriving; unlocking its other door fully unlocks it and is not a second enchantment
def room(g):
    for n in ('Setessan Champion', 'Entity Tracker'):
        enter(g, n)
    card = take(g, 'Bottomless Pool // Locker Room')
    g['deal_each'](g['resolve'](card, g['turn']))
    champion = g['creatures'][0]
    seen['cast'] = champion['counters']
    hand = len(g['table'].hand)
    g['unlock_doors'](g['turn'], [{'U'}] * 8, False)
    seen.update(unlocked=champion['counters'], drew=len(g['table'].hand) - hand)
scene([('Setessan Champion', 1), ('Entity Tracker', 1), ('Bottomless Pool // Locker Room', 1), ('Island', 40)], room, turn=1)
check('a Room cast counts for both', seen['cast'] == 1, seen)
check('its second door counts only for "fully unlock a Room"', seen['unlocked'] == 1 and seen['drew'] == 1, seen)

# the other lines on these cards
def cacophony(g):
    for n in ('Grizzly Bears', 'Eidolon of Blossoms'):
        enter(g, n)
    card = take(g, 'Cacophony Unleashed')
    g['deal_each'](g['resolve'](card, g['turn']))
    seen['left'] = sorted((p['card']['name'] for p in g['permanents']))
    seen['demon'] = [c['power'] for c in g['creatures'] if c.get('animated')]
    again = take(g, 'Cacophony Unleashed')
    for _ in range(4):
        g['new_creature'](3, set(), False, g['turn'])
    seen['held'] = g['pay_for'](again, [{'B'}] * 9) is None
scene([('Cacophony Unleashed', 2), ('Grizzly Bears', 1), ('Eidolon of Blossoms', 1), ('Forest', 40)], cacophony, turn=1)
check('Cacophony Unleashed destroys the creatures that are not enchantments, and only those', seen['left'] == ['Cacophony Unleashed', 'Eidolon of Blossoms'] and seen['demon'] == [6], seen)
check('and is held while your own creatures are worth more than it', seen['held'], seen)

def ephara(g):
    enter(g, 'Ephara, Ever-Sheltering')
    god = g['creatures'][0]
    seen['bare'] = sorted(g['keywords_of'](god))
    for n in ('Anointed Procession', 'Glorious Anthem', 'Intangible Virtue'):
        g['deal_each'](g['resolve'](take(g, n), g['turn']))
    seen['three'] = sorted(g['keywords_of'](god))
ENCH = [('Anointed Procession', 1), ('Glorious Anthem', 1), ('Intangible Virtue', 1)]
scene([('Ephara, Ever-Sheltering', 1), *ENCH, ('Forest', 40)], ephara, turn=1)
check('Ephara has lifelink and indestructible with three other enchantments', seen['bare'] == [] and {'lifelink', 'indestructible'} <= set(seen['three']), seen)

def killian(g):
    for n in ('Killian, Decisive Mentor', 'Grizzly Bears'):
        enter(g, n)
    hand = len(g['table'].hand)
    g['deal_each'](g['resolve'](take(g, 'Ethereal Armor'), g['turn']))
    seen['auraed'] = [bool(c.get('auraed')) for c in g['creatures']]
scene([('Killian, Decisive Mentor', 1), ('Grizzly Bears', 1), ('Ethereal Armor', 1), ('Forest', 40)], killian, turn=1)
deck, *_ = prep([('Killian, Decisive Mentor', 1), ('Forest', 1)])
check('Killian draws when an enchanted creature attacks', next(c for c in deck if c['name'].startswith('Killian'))['profile']['hive'].get('aura_attack_draw'), '')
check('a creature an Aura went to is known to be enchanted by one', any(seen['auraed']), seen['auraed'])

def archivist(g):
    enter(g, 'Elvish Archivist')
    for n in ('Ornithopter', 'Steel Wall'):
        g['deal_each'](g['resolve'](take(g, n), g['turn']))
    seen['counters'] = g['creatures'][0]['counters']
    drawn = g['table'].drawn
    for n in ('Anointed Procession', 'Glorious Anthem'):
        g['deal_each'](g['resolve'](take(g, n), g['turn']))
    seen['drew'] = g['table'].drawn - drawn
scene([('Elvish Archivist', 1), ('Ornithopter', 1), ('Steel Wall', 1), ('Anointed Procession', 1), ('Glorious Anthem', 1), ('Forest', 40)], archivist, turn=1)
check('Elvish Archivist grows for artifacts and draws for enchantments, once each a turn', seen['counters'] == 2 and seen['drew'] == 1, seen)

print('FAILURES:', fails or 'none')
