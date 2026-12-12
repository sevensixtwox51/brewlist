import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms

def getc(name, extra=None):
    deck, *_ = prep([(name, 1), ('Plains', 1)] + (extra or []))
    return next(x for x in deck if x['name'] == name)

# every wording is read into a key the games use
angel = getc('Angel of Vitality')['profile']
check('Angel of Vitality: +1 life on every gain', angel['gain_plus'] == 1, angel['gain_plus'])
archive = getc("Alhammarret's Archive")['profile']
check("Alhammarret's Archive: life doubled and draws doubled", archive['gain_twice'] == 1 and archive['double_draws'], (archive['gain_twice'], archive['double_draws']))
check('Bard: draws doubled', getc('Bard, King of Dale')['profile']['double_draws'], '')
for name in ('The Wandering Minstrel', 'Warp Speed'):
    check(f'{name}: lands enter untapped', getc(name)['profile']['lands_untapped'], '')
hope = getc('Leyline of Hope')
check('Leyline of Hope: +1 life, the anthem at 47 life, starts on the battlefield',
      hope['profile']['gain_plus'] == 1 and hope['profile']['life_anthem'] == (47, 2) and hope['opening_free'], (hope['profile']['gain_plus'], hope['profile']['life_anthem'], hope['opening_free']))
for name, mana in (('Black Market', 'B'), ('Gardenize', 'G')):
    p = getc(name)['profile']
    check(f'{name}: charge counters and {mana} for each', p['charge_count'] is not None and p['charge_mana'] == mana, (p['charge_count'], p['charge_mana']))
check('Black Market counts every creature, Gardenize only yours', getc('Black Market')['profile']['charge_count']['own'] is False and getc('Gardenize')['profile']['charge_count']['own'], '')
check('Terramorph and Ephemerate have rebound', getc('Terramorph')['kind'] == 'landramp' and getc('Terramorph')['rebound'] and getc('Ephemerate')['rebound'], '')
check('Throes of Chaos and Formless Genesis can be retraced', getc('Throes of Chaos')['again']['retrace'] and getc('Formless Genesis')['again']['retrace'], '')

old_bird = getc('Most Decrepit Old Bird')['profile']['self_boost']
check('Threshold: +1/+1 once the graveyard holds seven cards', old_bird and old_bird[0]['cond'] == {'kind': 'yard', 'n': 7}, old_bird)

# found by measuring cards against real games: a conditional evasion is not unconditional, and a teamwork tap is not an attack
runner = getc('Relic Runner')['profile']
check("Relic Runner: can't be blocked only after a historic spell", runner['evade_historic'] and 'unblockable' not in runner['keywords'], (runner['evade_historic'], runner['keywords']))
check("Bilbo, Luckwearer: plain can't be blocked still counts", 'unblockable' in getc('Bilbo, Luckwearer')['profile']['keywords'], '')
hill = getc('Agent Maria Hill')['profile']
check('Agent Maria Hill: the counter and the card come from a teamwork tap, not from attacking', hill['teamwork_tap'] and hill['teamwork_tap']['draw'] == 1 and not hill['on_attack'], (hill['teamwork_tap'], hill['on_attack']))

# a counterspell has nothing to counter in a goldfish game, so its cantrip is never cast; nothing is drawn for what an opponent controls
for name in ('Arcane Denial', 'Remand'):
    check(f'{name}: no cards drawn', getc(name)['draw'] is None, getc(name)['draw'])
isildur = getc('Scroll of Isildur')['profile']['chapters']
check('Scroll of Isildur: nothing is drawn for the opponents\' tapped creatures', not any(ch and ch.get('draw') for ch in isildur), isildur)
check('Secret Rendezvous still draws three for you', getc('Secret Rendezvous')['draw']['net'] == 3, '')
# a body given up at once is worth nothing without its enter trigger being useful: Shriekmaw is cast whole, Mulldrifter is still evoked
check('Shriekmaw has no evoke version', not any(v['variant'] == 'evoke' for v in getc('Shriekmaw').get('variants') or ()), '')
check('Mulldrifter keeps its evoke version', any(v['variant'] == 'evoke' for v in getc('Mulldrifter').get('variants') or ()), '')

# removal with nothing to remove: the surveil, the Ring and the amass are not worth a cast, and its controller's card isn't yours
for name in ('Hour of Defeat', 'Claim the Precious', 'Saruman\'s Trickery', 'Banishing Betrayal'):
    x = getc(name)
    check(f'{name}: not cast for its rider', not x['profile'] and not x['draw'], (bool(x['profile']), x['draw']))
check('Prophesied End: its controller draws, not you', getc('Prophesied End')['draw'] is None, getc('Prophesied End')['draw'])
check('Desculpting Blast: no Drone for an attacker that never comes', not getc('Desculpting Blast')['profile'], '')
check('Lightning Helix is still cast: it burns a player', bool(getc('Lightning Helix')['profile']), '')

# attack triggers with a gate in the middle of the sentence: pack tactics, and an artifact that entered this turn
def gnoll_power(extra, seeds=6):
    out = 0
    for sd in range(seeds):
        r = peek([('Forest', 22), ('Gnoll Hunter', 1), *extra], 'Gnoll Hunter', 9, sd)
        out += max([x[2] for x in r['perms'] if x[0] == 'Gnoll Hunter'] + [0])  # (name, power, counters)
    return out / seeds
check('Gnoll Hunter: pack tactics reads its total-power gate', getc('Gnoll Hunter')['profile']['on_attack'][0]['needs'] == ('pack', 6), getc('Gnoll Hunter')['profile']['on_attack'])
check('Gnoll Hunter alone never reaches 6 attacking power: no counters', gnoll_power([]) == 0, gnoll_power([]))
grown = gnoll_power([('Craw Wurm', 6)])
check('Gnoll Hunter attacking with big creatures grows', grown > 0, grown)
check('Iron Man: the artifact gate is read, not "never"', getc('Iron Man, Master of Machines')['profile']['on_attack'][0]['needs'] == ('artifact',), getc('Iron Man, Master of Machines')['profile']['on_attack'][0]['needs'])

# a tribe named in the plural: Elves are Elf, not "Elve"
check('Thranduil: other Elves get +1/+1 names the Elf type', getc('Thranduil, Sindarin Liege // Silvan Rally')['profile']['tribe_anthem'] == ('Elf', 1), getc('Thranduil, Sindarin Liege // Silvan Rally')['profile']['tribe_anthem'])
check('Imperious Perfect names the Elf type', getc('Imperious Perfect')['profile']['tribe_anthem'][0] == 'Elf', getc('Imperious Perfect')['profile']['tribe_anthem'])

# land-fetching ramp: how many lands reach the battlefield
for name, lands in (('Migration Path', 2), ('Circuitous Route', 2), ('Rampant Growth', 1), ('Cultivate', 1), ('Kodama\'s Reach', 1)):
    ramp = getc(name) if name in ('Migration Path', 'Circuitous Route', 'Rampant Growth', 'Cultivate') else None
    if ramp is not None:
        check(f'{name}: {lands} land(s) onto the battlefield', ramp.get('kind') == 'landramp' and ramp.get('ramp_lands') == lands, (ramp.get('kind'), ramp.get('ramp_lands')))
check('the table adds every fetched land', all(ms._ramp_lands(t) == n for t, n in (
    ('Search your library for up to two basic land cards, put them onto the battlefield tapped, then shuffle.', 2),
    ('Search your library for a basic land card, put it onto the battlefield tapped, then shuffle.', 1),
    ('Search your library for up to two basic land cards, reveal those cards, put one onto the battlefield tapped and the other into your hand, then shuffle.', 1))), '')

# the table: doubled draws leave the first card of the draw step alone, and lands come in untapped
deck, cmd, colors, *_ = prep([('Plains', 30), ('Savannah Lions', 20)])
table = ms.Table(deck, colors, random.Random(1))
table.double_draws = True
before = len(table.hand)
table.draw(1, first=True)
table.draw(1)
check('a draw replacement doubles every draw but the first of the step', len(table.hand) - before == 3, len(table.hand) - before)
tapped = {'kind': 'land', 'makes': {'W'}, 'tapped': True, 'mv': 0, 'amount': 1}
check('a tapped land is tapped without the Minstrel', table.land_entry(tapped, 3)['ready_turn'] == 4, '')
table.untapped_lands = True
check('lands enter untapped with the Minstrel', table.land_entry(tapped, 3)['ready_turn'] == 3, '')

# a game: the life gained is bigger with the Angel
ns2 = instrumented(', life=life_banked + gained - lost')
def gained_with(extra, seeds=60):
    return sum(peek([('Plains', 22), ('Lone Missionary', 4), *extra], 'Adeline, Resplendent Cathar', 8, s, n=ns2)['life'] for s in range(seeds)) / seeds
plain, boosted = gained_with([('Savannah Lions', 4)]), gained_with([('Angel of Vitality', 4)])
check('the Angel adds a life to each gain', boosted > plain, (boosted, plain))

def play(cards, commander, turns, seed, key, flip=None):
    deck, cmd, colors, combos, _ = prep(cards, commander)
    for x in deck:
        if flip and x['name'] == flip[0]:
            x[flip[1]] = flip[2]
    nsx = instrumented(key)
    nsx['MAX_TURN'] = turns
    nsx['_play'](deck, cmd, colors, combos, random.Random(seed), None)
    return dict(nsx['PEEK'])

# Rebound: Terramorph puts a second land onto the battlefield at the next upkeep
def lands_with(rebound, seeds=40):
    return sum(len(play([('Forest', 20), ('Terramorph', 4), ('Llanowar Elves', 4)], 'Yisan, the Wanderer Bard', 6, s, '', ('Terramorph', 'rebound', rebound))['lands']) for s in range(seeds)) / seeds
more, less = lands_with(True), lands_with(False)
check('Terramorph rebounds into a second land', more > less + 0.3, (more, less))

# Retrace: a land from the hand pays for casting it again
def casts_with(retrace, seeds=40):
    total_casts = 0
    for s in range(seeds):
        deck, cmd, colors, combos, _ = prep([('Mountain', 30), ('Throes of Chaos', 4), ('Goblin Piker', 6)], 'Tyrox, Saurid Tyrant')
        for x in deck:
            if x['name'] == 'Throes of Chaos' and not retrace:
                x['again'] = None
        nsx = instrumented(', casts=cast_count')
        nsx['MAX_TURN'] = 9
        nsx['_play'](deck, cmd, colors, combos, random.Random(s), None)
        total_casts += nsx['PEEK']['casts']
    return total_casts / seeds
check('Throes of Chaos is cast again from the graveyard', casts_with(True) > casts_with(False) + 0.3, (casts_with(True), casts_with(False)))

# Leylines start on the battlefield: nothing else could have cast a four-mana enchantment on turn one
started = sum(any(name == 'Leyline of Hope' for name, *_ in play([('Plains', 30), ('Leyline of Hope', 8)], 'Adeline, Resplendent Cathar', 1, s, '')['perms']) for s in range(30))
check('a Leyline in the opening hand starts on the battlefield', started > 5, started)

# Black Market banks a counter for each creature that dies (here one is removed every turn from turn four) and adds that much {B} at the first main phase
kill = ("        harnessed_upkeep(turn)\n", "        harnessed_upkeep(turn)\n        if turn >= 4 and creatures: remove_creature(creatures[0], turn)\n")
def charge_after(name='Black Market', seeds=30):
    best = 0
    for s in range(seeds):
        deck, cmd, colors, combos, _ = prep([('Swamp', 24), (name, 3), ('Walking Corpse', 12)], 'Kothophed, Soul Hoarder')
        nsx = instrumented(', charge=[p.get("charge", 0) for p in permanents]', swap=kill)
        nsx['MAX_TURN'] = 10
        nsx['_play'](deck, cmd, colors, combos, random.Random(s), None)
        best += sum(nsx['PEEK']['charge'])
    return best / seeds
check('Black Market collects a charge counter for each death', charge_after() > 0.5, charge_after())
nsx = instrumented(', charge=[p.get("charge", 0) for p in permanents], mana=commander_and_permanent_mana(99)', swap=kill)
deck, cmd, colors, combos, _ = prep([('Swamp', 24), ('Black Market', 6), ('Walking Corpse', 12)], 'Kothophed, Soul Hoarder')
nsx['MAX_TURN'] = 10
nsx['_play'](deck, cmd, colors, combos, random.Random(2), None)
pk = nsx['PEEK']
check('each charge counter is one {B} at the first main phase', sum(pk['charge']) > 0 and sorted(map(tuple, pk['mana'])) == [('B',)] * sum(pk['charge']), (pk['charge'], pk['mana']))

# a creature whose size is a count: Crusader of Odric is as big as the creatures you control
check('Crusader of Odric counts the creatures you control', getc('Crusader of Odric')['profile']['self_boost'] and getc('Crusader of Odric')['profile']['self_boost'][0]['b'] == 1, getc('Crusader of Odric')['profile']['self_boost'])
check('Zurgo\'s Vanguard has a power that is a count, no toughness', getc("Zurgo's Vanguard")['profile']['self_boost'][0]['b'] == 0, getc("Zurgo's Vanguard")['profile']['self_boost'])
# a trigger that names a type: Lathliss wants another nontoken Dragon
arr = getc('Lathliss, Dragon Queen')['profile']['creature_arrivals']
check('Lathliss: another nontoken Dragon enters', arr and arr[0]['kind'] == 'Dragon' and arr[0]['nontoken'], arr)
check('Scourge of the Throne attacks with a counter (dethrone)', getc('Scourge of the Throne')['profile']['attack_counter'] == 1, getc('Scourge of the Throne')['profile']['attack_counter'])

check('a Plains entering is a land arriving, not a creature trigger', not getc('Koth of the Homestead')['profile']['creature_arrivals'], getc('Koth of the Homestead')['profile']['creature_arrivals'])
check('Mirkwood Pathmaker counts its lands once', not getc('Mirkwood Pathmaker')['profile']['self_boost'] and getc('Mirkwood Pathmaker')['profile']['cda'] == 'lands', (getc('Mirkwood Pathmaker')['profile']['self_boost'], getc('Mirkwood Pathmaker')['profile']['cda']))

# a d20 table of life gains is the table's average on each attack, not its rows added together
sh = getc('Sylvan Shepherd')['profile']
check('Sylvan Shepherd: d20 table is an on-attack gain of its average', sh['gain'] == 0 and any(e.get('gain') == 2 for e in sh['on_attack']), (sh['gain'], sh['on_attack']))

gm = getc("Gideon's Memorial")['body_profile']
check("Gideon's Memorial: creature tokens get +1/+0 (a token-only anthem)", gm['type_anthem'] == (('token',), 1), gm['type_anthem'])


# Eerie: an enchantment arriving sets it off
for name, key in (('Ghostly Dancers', 'tokens'), ('Gremlin Tamer', 'tokens'), ('Erratic Apparition', 'pump'), ('Infernal Phantom', 'pump'), ('Optimistic Scavenger', 'counters')):
    ea = getc(name)['profile']['enchant_arrivals']
    check(f'{name}: eerie is read as an enchantment arriving', bool(ea) and bool(ea[0][key]), ea)

def spirits(extra, seeds=6):
    out = 0
    for sd in range(seeds):
        r = peek([('Plains', 22), ('Island', 6), ('Ghostly Dancers', 1), *extra], 'Ghostly Dancers', 12, sd)
        out += len(r['creatures'])  # its Spirit tokens count as creatures
    return out
check('Ghostly Dancers makes Spirits when enchantments arrive', spirits([('Angelic Destiny', 4), ('Spectral Flight', 4)]) > 2 * spirits([]), (spirits([('Angelic Destiny', 4), ('Spectral Flight', 4)]), spirits([])))

# whenever you scry or surveil
for name, key in (('Chance-Met Elves', 'counters'), ('Denzilore Fatehold', 'counters'), ('Diviner of Victory // Unwind History', 'pump'), ('Saheeli, Consul of Oversight', 'tokens'), ('Nimrodel Watcher', 'pump'), ('Prudent Fateseer // Peer Review', None)):
    os_ = getc(name)['profile']['on_scry']
    check(f'{name}: scry trigger is read', bool(os_) and (key is None or bool(os_[0][key])), os_)

def elf_counters(extra, seeds=6):
    out = 0
    for sd in range(seeds):
        r = peek([('Forest', 14), ('Island', 8), ('Chance-Met Elves', 1), *extra], 'Chance-Met Elves', 10, sd)
        out += max([x[2] for x in r['perms'] if x[0] == 'Chance-Met Elves'] + [0])  # (name, power, counters)
    return out
check('Chance-Met Elves grows when the deck scries', elf_counters([('Opt', 6), ('Preordain', 4)]) > elf_counters([]), (elf_counters([('Opt', 6), ('Preordain', 4)]), elf_counters([])))

# Repartee: an instant or sorcery that targets a creature
for name in ('Graduation Day', 'Stirring Hopesinger', 'Inkshape Demonstrator'):
    oc = [t for t in getc(name)['profile']['on_cast'] if t['spell'] == 'a targeted instant or sorcery spell']
    check(f'{name}: repartee is read as a cast trigger on spells that target a creature', len(oc) == 1, oc)
def hope_counters(extra, seeds=6):
    out = 0
    for sd in range(seeds):
        r = peek([('Plains', 14), ('Forest', 8), ('Stirring Hopesinger', 1), *extra], 'Stirring Hopesinger', 10, sd)
        out += max([x[2] for x in r['perms'] if x[0] == 'Stirring Hopesinger'] + [0])
    return out
check('Stirring Hopesinger grows only when targeting spells are cast', hope_counters([('Giant Growth', 6), ('Gods Willing', 4)]) > hope_counters([]), (hope_counters([('Giant Growth', 6), ('Gods Willing', 4)]), hope_counters([])))

# Survival: the best counter, and the land that becomes a body
check('Reluctant Role Model: Survival puts a counter on itself', getc('Reluctant Role Model')['profile']['end_if'][0]['counters']['self'] == 1, getc('Reluctant Role Model')['profile']['end_if'])
check('Rootwise Survivor: Survival makes a 3/3', getc('Rootwise Survivor')['profile']['end_if'][0]['tokens'][0][1] == 3, getc('Rootwise Survivor')['profile']['end_if'])

# gain-life payoffs, an arrival that copies power, and another artifact entering
check('Nykthos Paragon: that many counters on each creature, once a turn', getc('Nykthos Paragon')['profile']['on_gain'][0]['each_many'] and getc('Nykthos Paragon')['profile']['on_gain'][0]['once'], getc('Nykthos Paragon')['profile']['on_gain'])
check('Heroic Feast: counters on up to that many creatures', getc('Heroic Feast')['profile']['on_gain'][0]['some_many'], getc('Heroic Feast')['profile']['on_gain'])
check('Cat Collector: the first gain each turn makes a Cat', getc('Cat Collector')['profile']['on_gain'][0]['once'] and bool(getc('Cat Collector')['profile']['on_gain'][0]['tokens']), getc('Cat Collector')['profile']['on_gain'])
check('Arni, Renowned Champion: +X/+0 for the newcomer\'s power', getc('Arni, Renowned Champion')['profile']['creature_arrivals'][0]['copy_power'], getc('Arni, Renowned Champion')['profile']['creature_arrivals'])
for name in ('Mechan Assembler', 'Rook Turret'):
    check(f'{name}: another artifact entering is read', bool(getc(name)['profile']['art_arrivals']), getc(name)['profile']['art_arrivals'])

# pump spells with a rider that changes nothing in a goldfish game: must be blocked, untap it, a dies clause, a type change
for text, amount in (('target creature gets +3/+3 until end of turn and must be blocked this turn if able.', 3), ('target creature gets +2/+2 and gains reach until end of turn. untap it.', 2),
                     ('target creature gets +2/+0 and gains "when ~ dies, return it to the battlefield under its owner\'s control and suspect it." until end of turn.', 2),
                     ('until end of turn, target creature gets +2/+2, gains flying, and becomes a horror enchantment creature in addition to its other types.', 2),
                     ('target creature gets +3/+0 until end of turn. when it dies this turn, manifest dread.', 3)):
    check('pump spell read: ' + text[:44], t._effects_in(text)['target_pump'] == amount, t._effects_in(text)['target_pump'])

# a draw spell that also puts a land from the hand onto the battlefield
check('Growth Spiral: a land goes out untapped', getc('Growth Spiral')['draw'].get('put_land') == 'untapped', getc('Growth Spiral')['draw'])
check('Embrace the Paradox: a land goes out tapped', getc('Embrace the Paradox')['draw'].get('put_land') == 'tapped', getc('Embrace the Paradox')['draw'])
def lands_out(name, seeds=8):
    out = 0
    for sd in range(seeds):
        r = peek([('Forest', 14), ('Island', 8), (name, 4)], name, 5, sd)
        out += len(r['lands'])
    return out
check('Growth Spiral ramps more than a plain cantrip', lands_out('Growth Spiral') > lands_out('Opt'), (lands_out('Growth Spiral'), lands_out('Opt')))

# Saga chapters: a land fetch into the hand, an extra land drop this turn
_dv = getc('Down in the Valley')['profile']['chapters']
check('Down in the Valley I fetches a basic land', _dv[0] and (_dv[0]['draw'] or {}).get('fetch') == 'basic', _dv[:1])
_az = getc("Azusa's Many Journeys // Likeness of the Seeker")['profile']['chapters']
check("Azusa's Many Journeys I plays an extra land", _az[0] and _az[0].get('extra_now') == 1, _az[:1])

# pump spells with more riders
for _s, _n in (("untap target creature you control. it gets +2/+2 until end of turn. if it's a dwarf, you may attach an equipment you control to it.", 2),
               ("target creature gets +2/+2 until end of turn. put a flying counter on it. scry 1.", 2)):
    check('pump read: ' + _s[:40], t._effects_in(_s).get('target_pump') == _n, t._effects_in(_s))

# flagged misreadings now read
check('Heroic Reinforcements makes its two Soldiers', getc('Heroic Reinforcements')['profile']['tokens'] and getc('Heroic Reinforcements')['profile']['tokens'][0][0] == 2, getc('Heroic Reinforcements')['profile']['tokens'])
_rt = getc('Restorative Technique')['profile']['etb_special'][0]
check('Restorative Technique fetches a land and gains 2', _rt['land_fetch'] == 1 and getc('Restorative Technique')['profile']['gain'] == 2, (_rt['land_fetch'], getc('Restorative Technique')['profile']['gain']))
check('H.E.R.B.I.E. puts a land onto the battlefield', getc('H.E.R.B.I.E. Scout Unit')['draw'].get('put_land') == 'tapped', getc('H.E.R.B.I.E. Scout Unit')['draw'])
check("Samurai's Katana grants trample", 'trample' in t._granted_keywords(["equipped creature gets +2/+2, has trample and haste, and is a samurai in addition to its other types."]))

# "Whenever you cast a spell that targets a creature you control"
_mb = [tr for tr in getc('Mockingbird, Ace Agent')['profile']['on_cast'] if tr['spell'] == 'a spell that targets a creature you control']
check('Mockingbird reads its cast trigger', len(_mb) == 1 and _mb[0]['counters']['self'] == 1, _mb)
check('Tethermage\'s Advantage targets your creature', getc("Tethermage's Advantage")['targets_own_creature'] is True)
check('Lightning Bolt does not', getc('Lightning Bolt')['targets_own_creature'] is False)
def mockingbird_counters(spell, seeds=8):
    n = 0
    for sd in range(seeds):
        r = peek([('Plains', 8), ('Forest', 8), ('Mockingbird, Ace Agent', 1), (spell, 10)], 'Mockingbird, Ace Agent', 8, sd)
        n += sum(c for nm, pw, c in r['perms'] if nm == 'Mockingbird, Ace Agent')
    return n
check('Mockingbird grows when you pump it', mockingbird_counters("Tethermage's Advantage") > mockingbird_counters('Opt'), (mockingbird_counters("Tethermage's Advantage"), mockingbird_counters('Opt')))

# upkeep and end-step triggers: "if you control no Snakes", fill the hand, damage to yourself, counters on the enchanted creature
check('Ophiomancer makes a Snake only while you have none', getc('Ophiomancer')['profile']['end_if'][0]['cond'] == ('none_of', 'Snake'), getc('Ophiomancer')['profile']['end_if'])
check('Doctor Octopus refills to eight', any(e.get('fill_hand') == 8 for e in getc('Doctor Octopus, Master Planner')['profile']['end_if']), getc('Doctor Octopus, Master Planner')['profile']['end_if'])
check('Ravenous Giant hurts you each upkeep', getc('Ravenous Giant')['profile']['each_turn_lose'] == 1, getc('Ravenous Giant')['profile']['each_turn_lose'])
check('Forced Adaptation grows the enchanted creature', bool(getc('Forced Adaptation')['profile']['each_turn_counters']), getc('Forced Adaptation')['profile']['each_turn_counters'])

# land fetches into the hand with a second kind named, and a pump aimed at a creature type
check('Spirit of the Aldergard fetches a land', getc('Spirit of the Aldergard')['draw'].get('fetch') == 'land', getc('Spirit of the Aldergard')['draw'])
check('Warp Speed fetches a basic land', getc('Warp Speed')['draw'].get('fetch') == 'basic', getc('Warp Speed')['draw'])
check('pump aimed at a Human is read', t._effects_in('another target human you control gets +2/+2 until end of turn.').get('target_pump') == 2)

# graveyard-sized creatures: Tarmogoyf (card types), Enigma Drake (instants and sorceries), Uurg (lands), Threshold lines
for _nm, _word in (('Tarmogoyf', '__types__'), ('Enigma Drake', 'instant'), ('Uurg, Spawn of Turg', 'land'), ('Winter, Tormented Loner', 'creature')):
    _rules = getc(_nm)['profile']['self_boost']
    check(_nm + ' counts the graveyard', any(_word in r.get('each', [{}])[0].get('words', []) for r in _rules if r.get('each')), _rules)
check('Dreadwing Scavenger reads threshold', any(r.get('cond', {}).get('kind') == 'yard' for r in getc('Dreadwing Scavenger')['profile']['self_boost']), getc('Dreadwing Scavenger')['profile']['self_boost'])
def goyf_power(seeds=8):
    best = 0
    for sd in range(seeds):
        r = peek([('Forest', 14), ('Tarmogoyf', 1), ('Opt', 6), ('Lightning Bolt', 4), ('Divination', 4)], 'Tarmogoyf', 9, sd)
        best += sum(c[0] for c in r['creatures'])
    return best
check('Tarmogoyf grows from the graveyard', goyf_power() > 0, goyf_power())

# "Whenever another creature enters" without "you control", and "~ or another creature you control"
check("Soul's Attendant gains life per creature", getc("Soul's Attendant")['profile']['creature_gain'] == 1, getc("Soul's Attendant")['profile']['creature_gain'])
check('Proctor of Potential surveils on arrival', any(t_.get('surveil') for t_ in getc('Proctor of Potential')['profile']['creature_arrivals']), getc('Proctor of Potential')['profile']['creature_arrivals'])
check('Mabel counters a newcomer', bool(getc('Mabel, Valley Hero')['profile']['creature_arrivals']), getc('Mabel, Valley Hero')['profile']['creature_arrivals'])

# a named token (Mowu, Darkstar) is still a token
check('Jiang Yanggu makes Mowu', any(tk[1] == 3 for tk in getc('Jiang Yanggu, Never Alone')['profile']['tokens']), getc('Jiang Yanggu, Never Alone')['profile']['tokens'])

# tokens sized by what died: Elenda (power), Grakmaw (counters), Hangarback Walker (a Thopter per counter), Hallowed Spiritkeeper (creature cards in the yard)
for _nm, _kind in (('Elenda, the Dusk Rose', 'power'), ('Grakmaw, Skyclave Ravager', 'counters'), ('Hangarback Walker', 'counters'), ('Hallowed Spiritkeeper', 'yard')):
    _d = [e_ for e_ in getc(_nm)['profile']['death'] if e_.get('dead_tokens')]
    check(_nm + ' leaves tokens sized by what it was', bool(_d) and _d[0]['dead_tokens']['count'] == _kind, _d)

# Dictate of Kruphix is a draw engine for you; Verdant Kraken makes a token at every player's upkeep
check('Dictate of Kruphix draws every turn', (getc('Dictate of Kruphix').get('draw') or {}).get('engine') is True, getc('Dictate of Kruphix').get('draw'))
check('Verdant Kraken makes two tokens a turn', len(getc('Verdant Kraken')['profile']['each_turn_tokens']) == 2, getc('Verdant Kraken')['profile']['each_turn_tokens'])

# Dwynen's Elite makes its Elf only when another Elf is already out; a leaving trigger (Spider-Girl) is read like a death
_alone = peek([('Forest', 30)], "Dwynen's Elite", 8, 1)
check("Dwynen's Elite alone makes no token", len(_alone['creatures']) == 1, _alone['creatures'])
_two = peek([('Forest', 30), ("Dwynen's Elite", 1)], "Dwynen's Elite", 8, 1)
check("a second Dwynen's Elite finds an Elf and makes a token", len(_two['creatures']) >= 3, _two['creatures'])
check('Spider-Girl leaves a token', any(e_['tokens'] for e_ in getc('Spider-Girl, Legacy Hero')['profile']['death']), getc('Spider-Girl, Legacy Hero')['profile']['death'])

# the graveyard creature count is counted once (Jarad: self_scaling), not twice (self_boost as well)
check('Jarad counts the graveyard once', not getc('Jarad, Golgari Lich Lord')['profile']['self_boost'] and getc('Jarad, Golgari Lich Lord')['profile']['self_scaling'] == 'count', getc('Jarad, Golgari Lich Lord')['profile']['self_boost'])

# Jarad: sacrificing a creature drains each opponent for its power, and the gollum-style "return from graveyard" line is no outlet
check('Jarad drains for the power fed in', getc('Jarad, Golgari Lich Lord')['profile']['outlet']['drain_power'], getc('Jarad, Golgari Lich Lord')['profile']['outlet'])
check('Gollum has no sacrifice outlet on the battlefield', not getc('Gollum, Patient Plotter')['profile']['outlet'], getc('Gollum, Patient Plotter')['profile']['outlet'])

# lands whose second color needs something in play (Verge lands, Hidden Lair), and any-color taps that only pay for some spells (Maelstrom of the Spirit Dragon)
import random as _random
from brewlist import mana_sim as _ms
_deck_l, *_rest_l = prep([('Hidden Lair', 1), ('Plains', 1), ('Maelstrom of the Spirit Dragon', 1), ('Blazemire Verge', 1), ('Swamp', 1)])
_by_l = {y['name']: y for y in _deck_l}
def _colors(*names, turn=2):
    tb = _ms.Table(_deck_l, {'W', 'U', 'B', 'R', 'G'}, _random.Random(1))
    tb.battlefield = [tb.land_entry(_by_l[nm], 0) for nm in names]
    return [sorted(s_) for s_ in tb.mana_sources(turn)]
check('Hidden Lair alone is colorless', _colors('Hidden Lair') == [[]], _colors('Hidden Lair'))
check('Hidden Lair with a basic makes blue or black', ['B', 'U'] in _colors('Hidden Lair', 'Plains'), _colors('Hidden Lair', 'Plains'))
check('Blazemire Verge alone makes only black', _colors('Blazemire Verge') == [['B']], _colors('Blazemire Verge'))
check('Blazemire Verge with a Swamp makes red too', ['B', 'R'] in _colors('Blazemire Verge', 'Swamp'), _colors('Blazemire Verge', 'Swamp'))
check('Maelstrom makes colorless, any color only for Dragons', _colors('Maelstrom of the Spirit Dragon') == [['C']] and _by_l['Maelstrom of the Spirit Dragon']['upgrade']['only'] == frozenset({'dragon', 'omen'}), _by_l['Maelstrom of the Spirit Dragon']['upgrade'])

check('Villainous Hideout connives only a Villain', _by_l.get('Villainous Hideout') is None and getc('Villainous Hideout')['land_profile']['activated'][0]['connive_type'] == 'Villain', getc('Villainous Hideout')['land_profile']['activated'])

# manifest dread is a face-down 2/2; Danitha's once-a-turn card; The Endstone draws for lands and spells; swarm / greatest-power attack pumps
check('Conductive Machete manifests a 2/2', getc('Conductive Machete')['profile']['tokens'][0][1] == 2, getc('Conductive Machete')['profile']['tokens'])
check('Conductive Machete attaches to what it made', getc('Conductive Machete')['profile']['equipment']['attach_free'] is True, getc('Conductive Machete')['profile']['equipment'])
check('Innocuous Rat leaves a manifest', any(e_['tokens'] for e_ in getc('Innocuous Rat')['profile']['death']), getc('Innocuous Rat')['profile']['death'])
check('Dwarven Mattock goes onto a Dwarf', getc('Dwarven Mattock')['profile']['equipment']['attach_free'] == 'Dwarf', getc('Dwarven Mattock')['profile']['equipment'])
_dan = [t_ for t_ in getc('Danitha, Sword of Hope')['profile']['on_cast'] if t_['draw']]
check('Danitha draws once a turn on equipment or a targeting spell', bool(_dan) and _dan[0]['once'] and 'equipment spell' in _dan[0]['spell'], _dan)
check('The Endstone draws for a land and for a spell', getc('The Endstone')['profile']['landfall'][0]['draw'] == 1 and getc('The Endstone')['profile']['on_cast'][0]['draw'] == 1, getc('The Endstone')['profile']['on_cast'])
check('Seasoned Consultant needs three attackers', getc('Seasoned Consultant')['profile']['self_boost'][0]['cond'] == {'kind': 'swarm', 'n': 3}, getc('Seasoned Consultant')['profile']['self_boost'])
check('Orcish Siegemaster takes the greatest power', getc('Orcish Siegemaster')['profile']['self_boost'][0]['cond']['kind'] == 'greatest', getc('Orcish Siegemaster')['profile']['self_boost'])

# two-colour anthems, flying anthem, enters-with counts, untap-lands mana, Ponder's look
_lg = getc('Wilt-Leaf Liege')['profile']
check('Wilt-Leaf Liege boosts green and white', {_lg['type_anthem'][0][1]} | {w[0][1] for w in _lg['type_anthem_more']} == {'G', 'W'}, _lg['type_anthem_more'])
check('Empyrean Eagle boosts the fliers', getc('Empyrean Eagle')['profile']['type_anthem'][0] == ('flying',), getc('Empyrean Eagle')['profile']['type_anthem'])
check('Centaur Vinecrasher enters with the land cards in graveyards', getc('Centaur Vinecrasher')['profile']['enters_scaled'][0]['term']['yard'], getc('Centaur Vinecrasher')['profile']['enters_scaled'])
check('Dyadrine enters with the mana spent', getc('Dyadrine, Synthesis Amalgam')['profile']['enters_scaled'][0]['spent'], getc('Dyadrine, Synthesis Amalgam')['profile']['enters_scaled'])
check('Frantic Search untaps three lands as mana', len(getc('Frantic Search')['ritual']['makes']) == 3, getc('Frantic Search').get('ritual'))
check('Ponder looks at three', getc('Ponder')['look']['scry'] == 3, getc('Ponder').get('look'))

# Emissary Escort grows with the dearest artifact; Gallia hastes the countered; returns of artifact/enchantment and creature/land
check('Emissary Escort reads the dearest artifact', getc('Emissary Escort')['profile']['self_boost'][0]['cond']['kind'] == 'artifact_mv', getc('Emissary Escort')['profile']['self_boost'])
check('Gallia hastes creatures with counters', getc('Gallia, the Merrymaker')['profile']['haste_who'] == ('counter',), getc('Gallia, the Merrymaker')['profile']['haste_who'])
for _nm, _kind in (('Argivian Find', 'artifact or enchantment'), ('Say Its Name', 'creature or land'), ('Echoing Return', 'creature')):
    check(_nm + ' returns a card to hand', (getc(_nm).get('draw') or {}).get('regrow') == _kind, getc(_nm).get('draw'))

# adapt puts counters once; Llanowar Scout puts extra lands from hand onto the battlefield
check('Basking Broodscale adapts', getc('Basking Broodscale')['profile']['activated'][0]['adapt'], getc('Basking Broodscale')['profile']['activated'])
check('Broodscale adapts only once', peek([('Forest', 30)], 'Basking Broodscale', 8, 1)['perms'][0][2] == 1, peek([('Forest', 30)], 'Basking Broodscale', 8, 1)['perms'])
check('Llanowar Scout gets lands out faster', len(peek([('Forest', 30)], 'Llanowar Scout', 7, 1)['lands']) > 8, len(peek([('Forest', 30)], 'Llanowar Scout', 7, 1)['lands']))

# a card in the graveyard used for its effect (Suspicious Shambler's two Zombies, Seasoned Cryomancer's two cards)
check('Suspicious Shambler gives two Zombies from the graveyard', getc('Suspicious Shambler')['profile']['yard_use']['tokens'][0][0] == 2, getc('Suspicious Shambler')['profile']['yard_use'])
check('Seasoned Cryomancer draws two from the graveyard', getc('Seasoned Cryomancer')['profile']['yard_use']['draw'] == 2, getc('Seasoned Cryomancer')['profile']['yard_use'])

# attack pumps sized by the board
check('Tyvar pumps by the greatest power', getc('Tyvar, the Pummeler')['profile']['team_pump'][0]['amount'] == 'greatest', getc('Tyvar, the Pummeler')['profile']['team_pump'])
check('The Wandering Minstrel pumps by Towns', any(r['amount'] == 'towns' for r in getc('The Wandering Minstrel')['profile']['team_pump']), getc('The Wandering Minstrel')['profile']['team_pump'])

# unusual ability costs: graveyard cards, tapping two creatures, a land given up, discounts, page counters
def _ab(name):
    c = getc(name)
    return (c.get('profile') or c.get('body_profile') or c.get('land_profile'))['activated']
check('Varina exiles two cards for a Zombie', _ab('Varina, Lich Queen')[0]['yard_cost'] == (2, False), _ab('Varina, Lich Queen'))
check('Great Arashin City exiles a creature card', _ab('Great Arashin City')[0]['yard_cost'] == (1, True), _ab('Great Arashin City'))
check('Arnim Zola needs two creature cards in the graveyard', _ab('Arnim Zola, Bio-Fanatic')[0]['min_dead'] == 2, _ab('Arnim Zola, Bio-Fanatic'))
check('Grove of the Guardian taps two creatures', _ab('Grove of the Guardian')[0]['tap_two'], _ab('Grove of the Guardian'))
check('The Lonely Mountain is cheaper with Equipment', _ab('The Lonely Mountain')[0]['less_per'] == 'equipment', _ab('The Lonely Mountain'))
check('Marwyn gives up a land to draw', _ab('Marwyn, the Clearcutter')[0]['land_sac'], _ab('Marwyn, the Clearcutter'))
check('Mazemind Tome fills with page counters', all(a['page_cost'] for a in _ab('Mazemind Tome')), _ab('Mazemind Tome'))
check('Tome of Legends spends page counters', _ab('Tome of Legends')[0]['story_cost'], _ab('Tome of Legends'))
_city = [peek([('Forest', 15), ('Swamp', 15), ('Great Arashin City', 10), ("Stitcher's Supplier", 20)], "Stitcher's Supplier", 9, s) for s in range(6)]
check('Great Arashin City makes Spirits from a stocked graveyard', any('Spirit' in c[1] for r in _city for c in r['creatures']), [r['creatures'][:3] for r in _city[:2]])

# mana that counts the board, and color-changing creatures
for _nm, _asked in (('Mox Jasper', 'dragon'), ('Powerstone Shard', 'named'), ('The Notary Hobbits', 'halflings'), ('Loot, the Nexus', 'powers'),
                    ('Urza, Lord High Artificer', 'artifacts'), ('Gene Pollinator', 'helper'), ("Dragonbroods' Relic", 'helper_creature')):
    check(_nm + ' counts the board for its mana', getc(_nm).get('board_mana') == _asked, getc(_nm).get('board_mana'))
check('Jeskai Devotee changes a mana to its colors', getc('Jeskai Devotee').get('fixer') == {'U', 'R', 'W'}, getc('Jeskai Devotee').get('fixer'))
_with = sum(any(p[0] == 'Wind Drake' for p in peek([('Wastes', 30), ('Three Tree Mascot', 20), ('Wind Drake', 20)], 'Grizzly Bears', 8, s)['perms']) for s in range(6))
check('a color changer casts a blue spell off Wastes', _with >= 3, _with)
check('The Notary Hobbits bring two copies', getc('The Notary Hobbits')['body_profile']['copy_self'] == 2, getc('The Notary Hobbits')['body_profile']['copy_self'])
check('Prismatic Lens and Stonework Packbeast trade two mana for a missing color', getc('Prismatic Lens').get('lossy_fixer') and getc('Stonework Packbeast').get('lossy_fixer'))

# attack and death triggers that count or trade what is on the board
_aa = getc('Aragorn and Arwen, Wed')['profile']
check('Aragorn and Arwen gain 1 for each other creature, entering and attacking', any(e.get('gain_per') == 'others' for e in _aa['etb_special']) and _aa['on_attack'][0]['gain_per'] == 'others', _aa['etb_special'])
check('Barret Wallace hits for the equipped creatures', getc('Barret Wallace')['profile']['on_attack'][0]['equipped_hit'])
for _nm, _kind in (('Benthic Criminologists', 'artifact'), ('Vampire Gourmand', 'creature'), ('Swarm Culler', 'either')):
    check(_nm + ' trades a spare for a card', getc(_nm)['profile']['on_attack'][0]['trade'] == _kind, getc(_nm)['profile']['on_attack'])
check('Dwynen gains for attacking Elves', getc('Dwynen, Gilt-Leaf Daen')['profile']['on_attack'][0]['gain_per'] == 'elves')
check('Rufus Shinra makes the Dog only without one', getc('Rufus Shinra')['profile']['on_attack'][0]['only_without'] == 'Dog')
check('Repurposed Enforcer empowers by creature count', getc('Repurposed Enforcer')['profile']['on_attack'][0]['empower_jace'] == 'creatures')
for _nm in ('Dockworker Drone', 'Graft Surgeon'):
    check(_nm + ' passes its counters on', getc(_nm)['profile']['death'][0]['move_counters'])
_dog = peek([('Plains', 15), ('Swamp', 15)], 'Rufus Shinra', 10, 1)
check('Rufus Shinra keeps one Darkstar', sum('Dog' in c[1] for c in _dog['creatures']) == 1, _dog['creatures'])

# Exquisite Blood gains what opponents lose; with Sanguine Bond that is the game
for _nm in ('Exquisite Blood', 'Bloodthirsty Conqueror'):
    check(_nm + ' gains the life opponents lose', getc(_nm)['profile']['blood'])

# the Plan enchantments count up and pay off; creature cards hitting the graveyard trigger Robot Domination
for _nm, _need in (('Robot Domination', 3), ('Claim the Kingdom', 4), ('Death to Our Enemies', 4), ('Doom Reigns Supreme', 5), ('Construct a Cosmic Cube', 7)):
    check(_nm + ' counts to its number', getc(_nm)['profile']['plan']['need'] == _need, getc(_nm)['profile']['plan'])
check('Death to Our Enemies pays off with damage', getc('Death to Our Enemies')['profile']['plan']['damage'] == 7)
check('Robot Domination pays off with three Robots', getc('Robot Domination')['profile']['plan']['tokens'][0][0] == 3, getc('Robot Domination')['profile']['plan'])
_kingdom = peek([('Forest', 30), ('Claim the Kingdom', 4)], 'Grizzly Bears', 12, 1)
check('Claim the Kingdom leaves after its fourth counter', 'Claim the Kingdom' in str(_kingdom['yard']), (_kingdom['perms'], _kingdom['yard'][:3]))

# counters echoed, Dragonstorms returning, a tribe boost by toughness, spare mana turned into cards and Vampires
check('Wildwood Scourge grows when another non-Hydra gets counters', getc('Wildwood Scourge')['profile']['on_counters'][0]['not'] == 'Hydra')
for _nm in ('Breaching Dragonstorm', 'Corroding Dragonstorm'):
    check(_nm + ' returns to hand when a Dragon enters', getc(_nm)['profile']['creature_arrivals'][0]['bounce_self'])
check('Captain America boosts the other Heroes by its toughness', getc('Captain America, Wings of Freedom')['profile']['on_attack'][0]['tribe_temp'] == 'Hero')
_elenda = peek([('Plains', 10), ('Island', 10), ('Swamp', 10)], 'Elenda and Azor', 12, 1)
check('Elenda and Azor draw with spare mana and raise Vampire Knights', sum('Vampire' in c[1] and 'Sphinx' not in c[1] for c in _elenda['creatures']) >= 2, _elenda['creatures'])

# upkeep, combat and end-step lines with their own moves
for _nm, _what in (("Azor's Elocutors", 'filibuster'), ('Delver of Secrets // Insectile Aberration', 'reveal_flip'), ('Aberrant Researcher // Perfected Form', 'mill_flip'),
                   ('Eye of Jace', 'eye'), ('Necrogoyf', 'discard_one'), ('Cactuar', 'go_home'), ('Zell Dincht', 'land_home'), ('Go-Shintai of Shared Purpose', 'shrine_spirits'),
                   ('Vaultguard Trooper', 'fresh_hand'), ('Estinien Varlineau', 'hit_draw'), ('Fractal Tender', 'fed_fractal'), ('Guiding Hydra', 'share_counter'),
                   ('Jenova, Ancient Calamity', 'power_gift'), ('Helm of the Host', 'helm')):
    _p = getc(_nm)['profile']
    check(_nm + ' has its step line', any(e.get('special') == _what for e in _p['end_if']), [e.get('special') for e in _p['end_if']])
check("Azor's Elocutors wins on the fifth upkeep", peek([('Plains', 25), ('Island', 5)], "Azor's Elocutors", 14, 1)['kill'] is not None)
check('Helm of the Host makes a copy each combat', len(peek([('Forest', 30), ('Helm of the Host', 10)], 'Grizzly Bears', 14, 1)['creatures']) > 5)
check('Delver of Secrets turns over on an instant', any('Insect' in c[1] for c in peek([('Island', 20), ('Opt', 30)], 'Delver of Secrets // Insectile Aberration', 8, 1)['creatures']))

# cast triggers by color, mana and kicking; land-type landfall; Atarka's double strike; small deaths
def _trigs(name, key):
    c = getc(name)
    return (c.get('profile') or c.get('land_profile') or c.get('body_profile'))[key]
for _nm, _what in (('Namor the Sub-Mariner', 'pip_tokens'), ('Ramos, Dragon Engine', 'color_counters'), ("Liberator, Urza's Battlethopter", 'if_bigger'),
                   ('Magmablood Archaic', 'color_pump'), ('Hallar, the Firefletcher', 'if_kicked'), ('Baron Helmut Zemo', 'connive')):
    check(_nm + ' has its cast trigger', any(t.get(_what) for t in _trigs(_nm, 'on_cast')), _trigs(_nm, 'on_cast'))
check('Koth counts Plains', any(t.get('land_type') == 'plains' for t in _trigs('Koth of the Homestead', 'landfall')))
check('Roiling Canopy waits for six Forests', _trigs('Roiling Canopy', 'landfall')[0]['land_count'] == 6)
check('Necklace of Girion counts green spells and Forests', bool(_trigs('Necklace of Girion', 'landfall')) and bool(_trigs('Necklace of Girion', 'on_cast')))
check('Atarka gives attacking Dragons double strike', getc('Atarka, World Render')['profile']['attack_ds'] == 'Dragon')
check('Arnyn watches small creatures die', _trigs('Arnyn, Deathbloom Botanist', 'death')[0]['max_small'] == 1)
_koth = peek([('Plains', 30)], 'Koth of the Homestead', 8, 1)['creatures']
check('Koth grows with each Plains', _koth[0][0] > 3, _koth)
check('Namor raises Merfolk from blue spells', len(peek([('Island', 30), ('Opt', 20)], 'Namor the Sub-Mariner', 9, 1)['creatures']) > 3)

# pay-when-triggered cards, arrivals by color or type, discard and scry triggers
check('Glaring Fleshraker watches colorless arrivals', _trigs('Glaring Fleshraker', 'creature_arrivals')[0]['colorless'])
check('HYDRA Assault Robot watches Villains and artifacts', bool(_trigs('HYDRA Assault Robot', 'creature_arrivals')) and bool(_trigs('HYDRA Assault Robot', 'art_arrivals')))
for _nm, _key, _price in (('Mentor of the Meek', 'creature_arrivals', 1), ('Oreplate Pangolin', 'art_arrivals', 1), ('Proft, Consulting Detective', 'on_scry', 2)):
    check(_nm + ' pays when it triggers', _trigs(_nm, _key)[0]['price'] == _price, _trigs(_nm, _key))
check('Human Torch needs another Hero', _trigs('Human Torch, Johnny Storm', 'draw_trigger')[0]['needs_other'] == 'Hero')
check('Luminous Broodmoth brings the flightless back', getc('Luminous Broodmoth')['profile']['winged_return'])
check('Elrond draws on a creature ability', getc('Elrond, Moon-Reader')['profile']['ability_draw'])
check('Dyadrine trades counters when you attack', _trigs('Dyadrine, Synthesis Amalgam', 'you_attack')[0]['counter_trade'])
check('Green Goblin pays for discards', getc('Green Goblin, Nemesis')['profile']['discard_land'] and getc('Green Goblin, Nemesis')['profile']['discard_other'] == 'Goblin')

# combat-damage, death and entry lines: Barrowgoyf, Dragon Mage, counters passed on, copies and reanimation, entry tolls
for _nm, _key, _what in (('Barrowgoyf', 'hit_effects', 'hit_dig'), ('Dragon Mage', 'hit_effects', 'wheel'), ('Haakon, Stromgald Scourge', 'death', 'lose'),
                         ('Host of the Hereafter', 'death', 'move_counters'), ('Reluctant Role Model', 'death', 'move_counters'), ('Fiendish Panda', 'death', 'raise_by_power'),
                         ('Sphinx of False Conclusions', 'death', 'copy_back'), ('Kalastria Highborn', 'death', 'price'), ('Dundoolin Weaver', 'etb_special', 'creatures_min'),
                         ('Balduvian Horde', 'etb_special', 'etb_toll'), ('Faerie Impostor', 'etb_special', 'etb_toll'), ('Knollspine Dragon', 'etb_special', 'knoll'),
                         ('MACH-1, Swooping Scoundrel', 'etb_special', 'surveil')):
    check(_nm + ' is read', any(t.get(_what) for t in _trigs(_nm, _key)), _trigs(_nm, _key))
for _nm in ('Mines of Moria', 'Barad-dûr'):
    check(_nm + ' enters tapped without a legend', getc(_nm)['tapped_rule'] == {'kind': 'legend'}, getc(_nm)['tapped_rule'])
check('Faerie Impostor is sacrificed with nothing to return', not peek([('Island', 30), ('Faerie Impostor', 10)], 'Grizzly Bears', 9, 1)['creatures'])

# static abilities: free spells, any mana for creatures, entry counters, extra land drops, life and graveyard sizes
check('Omniscience casts for free', any(p[0] == 'Shivan Dragon' for p in peek([('Island', 30), ('Omniscience', 20), ('Shivan Dragon', 10)], 'Grizzly Bears', 16, 1)['perms']))
check('Vizier of the Menagerie casts a red creature off Forests', any(p[0] == 'Shivan Dragon' for p in peek([('Forest', 30), ('Shivan Dragon', 10)], 'Vizier of the Menagerie', 12, 1)['perms']))
check('Dragonstorm Globe is read', getc('Dragonstorm Globe')['body_profile']['enter_counter'] == 'Dragon')
check("Thranduil's Company gives a land drop with another Elf", getc("Thranduil's Company")['profile']['tribe_drop'] == 'Elf')
check('Elenda grows with life gained', [r['a'] for r in getc('Elenda, Saint of Dusk')['profile']['self_boost']] == [1, 5])
check("Master's Councillors grows with a full graveyard", getc("Master's Councillors")['profile']['self_boost'][0]['cond']['kind'] == 'yard')
check('The Chief Warg draws when something big attacks', _trigs('The Chief Warg', 'you_attack')[0]['big_needed'] == 4)
check('Surrak hastes a creature with total power 8', _trigs('Surrak, the Hunt Caller', 'end_if')[0]['haste_one'])

# "whenever ..., choose one": the trigger is read with its best mode
check('Black Panther makes a Soldier for each Hero', _trigs('Black Panther, Vanguard', 'creature_arrivals')[0]['tokens'])
check('Bejeweled Warg takes a mode on connecting', _trigs('Bejeweled Warg', 'hit_effects'))
check('Felidar Retreat makes Cats on landfall', _trigs('Felidar Retreat', 'landfall')[0]['tokens'])
check('Captain Kirk, called "Captain Kirk" in his text, makes Officers', _trigs('Captain James T. Kirk', 'on_attack')[0]['tokens'], _trigs('Captain James T. Kirk', 'on_attack'))
check('Mister Hyde takes turns growing and drawing', _trigs('Mister Hyde, Monster Within', 'end_if')[0]['special'] == 'grow_or_draw')
check('Sylvan Scavenging chooses by what you control', _trigs('Sylvan Scavenging', 'end_if')[0]['special'] == 'raccoon', _trigs('Sylvan Scavenging', 'end_if'))
check('Wardens of the Cycle draws when something died', _trigs('Wardens of the Cycle', 'end_if')[0]['cond'][0] == 'died' and _trigs('Wardens of the Cycle', 'end_if')[0]['draw'] == 1)

# Ultron copies the artifacts that come in, paying {2} from what the turn left
check('Ultron is read', getc('Ultron, Artificial Malevolence')['profile']['art_copy'] == 2)
ultron = peek([('Island', 30), ('Sol Ring', 20), ('Icy Manipulator', 20)], 'Ultron, Artificial Malevolence', 14, 1)
check('Ultron makes 2/2 Robot Villain copies of artifacts', any('Robot' in c[1] and c[2] for c in ultron['creatures']), ultron['creatures'])

# assimilate: a Borg artifact creature with a counter enters, which Ultron sees
check('Borg Queen assimilates on entering', _trigs('Borg Queen, Perfection Manifest', 'etb_special')[0]['assimilate'] == 1)
check('Death Is Irrelevant assimilates each end step', _trigs('Death Is Irrelevant', 'end_if')[0]['assimilate_own'], _trigs('Death Is Irrelevant', 'end_if'))
check('Borg Cube holds a creature and assimilates it', _trigs('Borg Cube', 'on_attack')[0]['cube'])
queen = peek([('Island', 25), ('Swamp', 25)], 'Borg Queen, Perfection Manifest', 14, 1)
check('the assimilated creature is a Borg artifact with a counter', any('Borg' in c[1] and 'Artifact' in c[1] and not c[2] for c in queen['creatures']), queen['creatures'])
both = peek([('Swamp', 25), ('Island', 25), ('Death Is Irrelevant', 20)], 'Ultron, Artificial Malevolence', 14, 1)
check('each assimilated arrival lets Ultron make a copy', any(c[2] and not c[1] and c[0] >= 3 for c in both['creatures']), both['creatures'])
check('Grasping Tentacles takes an artifact', _trigs('Grasping Tentacles', 'etb_special')[0]['take_rock'])
check('Quicksilver can start on the battlefield', getc('Quicksilver, Brash Blur').get('opening_free'))

# The Borg Queen (the +2/+2 one): assimilates as she enters and attacks, and Ultron sees each arrival
royal = peek([('Island', 20), ('Swamp', 15), ('Plains', 15)], 'The Borg Queen', 16, 1)
check('what The Borg Queen assimilates is a 3 with a counter under +2/+2', any(c[0] == 6 and 'Borg' in c[1] and not c[2] for c in royal['creatures']), royal['creatures'])
hive = peek([('Island', 20), ('Swamp', 15), ('Plains', 15), ('Ultron, Artificial Malevolence', 12)], 'The Borg Queen', 20, 3)
check('Ultron copies what The Borg Queen assimilates', any(c[2] and not c[1] for c in hive['creatures']), hive['creatures'])

# precon fixes: Borg cards, dies-modes, and cards that count the board
check('Atsushi makes Treasures only when it dies', _trigs('Atsushi, the Blazing Sky', 'death')[0]['treasure'] == 3)
check('Junji drains only when it dies', _trigs('Junji, the Midnight Sky', 'death')[0]['each'] == 2)
check('Borg Incursion makes two Borg and is not held back', getc('Borg Incursion')['profile']['tokens'] and not getc('Borg Incursion')['protect'])
check('Locutus gives Borg tokens on connecting, not on entering', _trigs('Locutus of Borg', 'team_hits')[0]['when'] == 'hit' and not getc('Locutus of Borg')['profile']['tokens'])
locutus = peek([('Island', 15), ('Swamp', 15), ('Plains', 15)], 'Locutus of Borg', 14, 1)
check('Locutus connecting makes more Borg', any(c[2] and 'Borg' in c[1] for c in locutus['creatures']), locutus['creatures'])
check('Disciple of Bolas sacrifices for its cards', _trigs('Disciple of Bolas', 'etb_special')[0]['bolas'] and not getc('Disciple of Bolas')['draw'])
check('Grapple with the Past gets a card back', _trigs('Grapple with the Past', 'etb_special')[0]['regrow'] == 'creature or land')
check("Tezzeret's Gambit proliferates", getc("Tezzeret's Gambit")['proliferate'] == 1)
check('Roiling Regrowth costs a land', getc('Roiling Regrowth')['sac_land'])
check('Verix needs the kicker for the token', not getc('Verix Bladewing')['profile']['tokens'] and getc('Verix Bladewing')['variants'][0]['profile']['tokens'])
check('Triarch Praetorian draws only from the graveyard', not getc('Triarch Praetorian')['profile'].get('lose'))
check('Typhoid Mary picks a face', _trigs('Typhoid Mary, Fractured', 'on_attack')[0]['mary'])
check('SOLDIER Military Program is read whole', _trigs('SOLDIER Military Program', 'end_if')[0]['special'] == 'program')
check('Irma copies and grows', _trigs('Irma, Part-Time Mutant', 'end_if')[0]['special'] == 'irma')
check("Nesting Dragon's Eggs can hatch", all('Hatchling' in t[2] for t in _trigs('Nesting Dragon', 'landfall')[0]['tokens']))
check('Technomancer raises artifact creatures', _trigs('Technomancer', 'etb_special')[0]['raise_artifacts'] == 6)
check('Collective Override counts attackers', _trigs('Collective Override', 'etb_special')[0]['override'] and not getc('Collective Override')['draw'])
check('Will of the Temur counts the board', _trigs('Will of the Temur', 'etb_special')[0]['temur_will'] and not getc('Will of the Temur')['draw'])
check("Worldsoul's Rage puts lands in", getc("Worldsoul's Rage")['profile']['x_use']['lands'])
check('Unfinished Business brings gear back', getc('Unfinished Business')['reanimate_gear'])
check('Mona Lisa taps for her power', getc('Mona Lisa, Science Geek')['board_mana'] == 'own_power')
check('Observed Stasis draws nothing without their creature', not getc('Observed Stasis')['draw'])
# played out, so the new moves run
for names, leader in ((['Irma, Part-Time Mutant', 'SOLDIER Military Program', 'Typhoid Mary, Fractured', 'Disciple of Bolas', 'Technomancer'], 'The Borg Queen'),
                      (['Collective Override', 'Will of the Temur', "Worldsoul's Rage", 'Unfinished Business', 'Nesting Dragon', 'Mona Lisa, Science Geek'], 'Locutus of Borg')):
    for seed in (1, 2, 3):
        peek([('Island', 8), ('Swamp', 8), ('Plains', 8), ('Mountain', 8), ('Forest', 8)] + [(n, 6) for n in names], leader, 16, seed)
check('the new moves play out', True)

# making things artifacts, and artifacts creatures
def _flag(name, key):
    c = getc(name)
    return (c.get('profile') or c.get('body_profile') or {}).get(key)
for name, key in (('Liquimetal Torque', 'art_lender'), ('Synthesizer Labship', 'art_flyer'), ('Shuri, Wakandan Inventor', 'art_mimic'),
                  ('The Flesh Is Weak', 'flesh'), ('The Prima Vista', 'cast_crews'), ('Ragost, Deft Gastronaut', 'food_ping')):
    check(f'{name} is read', _flag(name, key), name)
check('I Am Iron Man is held for combat', getc('I Am Iron Man')['trick'] == 'iron_man' and not getc('I Am Iron Man')['draw'])
check('Rise and Shine is held for combat', getc('Rise and Shine')['trick'] == 'rise_shine')
shine = peek([('Island', 30), ('Sol Ring', 15), ('Rise and Shine', 15)], 'Locutus of Borg', 12, 2)
check('Rise and Shine stands artifacts up with four counters', any(c[0] >= 4 and 'Artifact' in c[1] and not c[2] for c in shine['creatures']), shine['creatures'])
torque = peek([('Island', 12), ('Swamp', 12), ('Plains', 8), ('Forest', 10), ('Liquimetal Torque', 10), ('Grizzly Bears', 10)], 'The Borg Queen', 12, 4)
check('the artifact moves play out', True)
for names, leader in ((['Liquimetal Torque', 'Synthesizer Labship', 'Shuri, Wakandan Inventor', 'The Flesh Is Weak', 'I Am Iron Man'], 'The Borg Queen'),
                      (['The Prima Vista', 'Ragost, Deft Gastronaut', 'Sol Ring', 'Will of the Sultai', 'Rise and Shine'], 'Locutus of Borg')):
    for seed in (1, 2, 3, 4):
        peek([('Island', 8), ('Swamp', 8), ('Plains', 8), ('Mountain', 8), ('Forest', 8)] + [(n, 6) for n in names], leader, 16, seed)
check('the artifact cards play out', True)
def _hive(name):
    c = getc(name)
    return (c.get('profile') or c.get('body_profile') or {}).get('hive') or {}
for _nm, _key in (('Ambulatory Reactor', 'bot_mana'), ('Optimization Annex', 'charge_plus'), ('Maturation Chamber', 'charge_army'), ('Door of Destinies', 'door'),
                  ('Astral Cornucopia', 'charge_taps'), ("Queen's Diamond", 'commander_charges'), ('Hugh, First of Many', 'replicate'), ('Võx, Child of the Collective', 'undaunted'),
                  ('Forsaken Monument', 'monument'), ('The Immortal Sun', 'no_loyalty'), ('Unwinding Clock', 'clock'), ('Reclamation Specialist', 'bot_sac'),
                  ('Conquest Mission', 'quest'), ('Stonespeaker Crystal', 'flood_cash'), ('One, Borg Evolved', 'kw_for'), ('Extraction Integrant', 'kw_for'),
                  ('Reconnaissance Partition', 'partition'), ('Seven of Nine, Tertiary Adjunct', 'loot_charge')):
    check(_nm + ' is read', _hive(_nm).get(_key), _hive(_nm))
for _nm in ('Supplementation Node', 'Co-Option Adjutant', 'Hive Mind Coprocessor', 'Jurati, Cordial Queen', 'Locutus of Borg'):
    check(_nm + ' gives artifact creatures its combat trigger', _trigs(_nm, 'team_hits'), _trigs(_nm, 'team_hits'))
check('the Partition fetches and draws only when it taps', getc('Reconnaissance Partition')['kind'] == 'spell' and not getc('Reconnaissance Partition')['draw'],
      (getc('Reconnaissance Partition')['kind'], getc('Reconnaissance Partition')['draw']))
_one = peek([('Island', 30), ('Swamp', 10), ('Plains', 10), ('Gift of Perfection', 20), ('One, Borg Evolved', 20)], 'Locutus of Borg', 14, 3)
check('an assimilated Borg strikes twice beside One, Borg Evolved', any('Borg' in c[1] and c[0] >= 6 for c in _one['creatures']), _one['creatures'])
for _seed in (1, 2, 3):
    for _extra in (['Maturation Chamber', 'Optimization Annex', 'Astral Cornucopia', 'Conquest Mission', "Queen's Diamond", 'Door of Destinies'],
                   ['Unwinding Clock', 'Seven of Nine, Tertiary Adjunct', 'Reconnaissance Partition', 'Hugh, First of Many', 'Võx, Child of the Collective', 'Ambulatory Reactor'],
                   ['The Best of Both Worlds', 'Transwarp Hub', 'Thirst for Knowledge', 'Korok, Liberated Rage', 'Jurati, Cordial Queen', 'Stonespeaker Crystal'],
                   ['Academy Ruins', 'Spire of Industry', 'Shore Leave Planet', 'Forsaken Monument', 'The Immortal Sun', 'Reclamation Specialist']):
        _p = peek([('Island', 20), ('Swamp', 10), ('Plains', 8)] + [(n, 7) for n in _extra], 'Locutus of Borg', 12, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm in ('Stratagem Emulator', "Elenda's Hierophant"):
    _d = _trigs(_nm, 'death')
    check(_nm + ' leaves a token for each point of power', _d and _d[0]['dead_tokens']['count'] == 'power' and not _d[0]['dead_tokens']['one_big'], _d)
for _nm in ('Command Subadjunct', 'Primary Unimatrix Adjunct', 'Vraska, Soul of Stone'):
    check(_nm + ' gives artifact creatures its keyword', _hive(_nm).get('kw_for'), _hive(_nm))
for _seed in range(1, 5):  # an attack trigger that is a plain effect, not a pump
    _p = peek([('Swamp', 20), ('Forest', 20), ('Colossal Dreadmaw', 20), ('The Chief Warg', 5), ('Grizzly Bears', 10)], 'The Chief Warg', 10, _seed)
    check('The Chief Warg attacks without stopping the game', _p is not None, _p)
for _nm, _key in (('Alisaie Leveilleur', 'second_less'), ("G'raha Tia, Scion Reborn", 'graha'), ('Krile Baldesion', 'krile'), ('Lyse Hext', 'two_spells_ds'),
                  ('Emet-Selch of the Third Seat', 'emet'), ('Urianger Augurelt', 'arcanum_play'), ("Archaeomancer's Map", 'map'), ('Relic of Legends', 'legend_tap'),
                  ('Tome of Legends', 'page_start'), ("Reaper's Scythe", 'soul_size'), ("Astrologian's Planisphere", 'planisphere')):
    check(_nm + ' is read', _hive(_nm).get(_key), _hive(_nm))
for _nm in ("Reaper's Scythe", "Astrologian's Planisphere", "Dancer's Chakrams", "Sage's Nouliths", "Blue Mage's Cane"):
    _g = (getc(_nm).get('profile') or {})
    check(_nm + ' makes its Hero and can be equipped at its own price', _g.get('equipment') and _g['equipment']['equip'] in (2, 3) and _g.get('tokens'), _g.get('equipment'))
check('Temple of the False God waits for five lands', getc('Temple of the False God')['lands_needed'] == 5, getc('Temple of the False God').get('lands_needed'))
check('Sublime Epiphany copies your creature', any(x.get('copy_best') for x in (getc('Sublime Epiphany').get('profile') or {}).get('etb_special', ())), getc('Sublime Epiphany').get('profile'))
check('Rite of Replication makes five when kicked', any(x.get('copy_best') == 5 for v in getc('Rite of Replication')['variants'] for x in v['profile']['etb_special']), 0)
for _seed in (1, 2, 3):
    for _extra in (['Alisaie Leveilleur', "G'raha Tia, Scion Reborn", 'Krile Baldesion', 'Lyse Hext', 'Emet-Selch of the Third Seat', 'Urianger Augurelt'],
                   ["Archaeomancer's Map", 'Relic of Legends', 'Tome of Legends', "Reaper's Scythe", "Astrologian's Planisphere", 'Champions from Beyond'],
                   ['Torrential Gearhulk', 'Sublime Epiphany', 'Rite of Replication', 'Summon: Good King Mog XII', 'Hildibrand Manderville', 'Fandaniel, Telophoroi Ascian'],
                   ['Hermes, Overseer of Elpis', 'Murderous Rider', 'Eye of Nidhogg', 'Temple of the False God', 'Thirst for Knowledge', 'Diabolic Intent']):
        _p = peek([('Island', 14), ('Swamp', 12), ('Plains', 12), ('Opt', 8)] + [(n, 6) for n in _extra], 'Alisaie Leveilleur', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Hearthhull, the Worldseed', 'sac_drain'), ('Hearthhull, the Worldseed', 'hull_draw'), ('Exploration Broodship', 'station_drop'),
                  ('Exploration Broodship', 'yard_cast'), ('Baloth Prime', 'sac_beast'), ('Scouring Swarm', 'sac_swarm'), ('Szarel, Genesis Shepherd', 'sac_szarel'),
                  ('Evendo Brushrazer', 'sac_exile'), ('Evendo Brushrazer', 'land_for_mana'), ('Korvold, Fae-Cursed King', 'sac_feast'), ('Juri, Master of the Revue', 'sac_juri'),
                  ('Mazirek, Kraul Death Priest', 'sac_mazirek'), ('Mayhem Devil', 'sac_devil'), ('Tireless Tracker', 'sac_clue'), ('Titania, Protector of Argoth', 'land_titania'),
                  ('The Gitrog Monster', 'land_gitrog'), ('The Gitrog Monster', 'upkeep_land'), ('Centaur Vinecrasher', 'land_vine'), ("Multani, Yavimaya's Avatar", 'regrow_lands'),
                  ('World Breaker', 'regrow_sac'), ('Groundskeeper', 'groundskeeper'), ('Soul of Windgrace', 'land_shield'), ('Soul of Windgrace', 'land_loot'),
                  ('Augur of Autumn', 'coven'), ('Oracle of Mul Daya', 'top_lands'), ('Moraug, Fury of Akoum', 'moraug_combat'), ('Moraug, Fury of Akoum', 'moraug_grow')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
from brewlist import duel
check('Myriad Landscape splits into two basics', getc('Myriad Landscape').get('splits'), getc('Myriad Landscape').get('makes'))
check('Arid Mesa counts as a land sacrificed', getc('Arid Mesa').get('fetch_sac'), getc('Arid Mesa'))
_gaze = duel.read_answer('Gaze of Granite', 'Sorcery', 'Destroy each nonland permanent with mana value X or less.', '{X}{B}{B}{G}')
check('Gaze of Granite is an X wipe in the Duel', _gaze and _gaze['wipe']['max_mv'] == 4 and _gaze['wipe']['extra'] == 4, _gaze)
for _seed in (1, 2, 3, 4):
    for _extra in (['Hearthhull, the Worldseed', 'Exploration Broodship', 'Baloth Prime', 'Scouring Swarm', 'Titania, Protector of Argoth', 'Evolving Wilds'],
                   ['Korvold, Fae-Cursed King', 'Mayhem Devil', 'Mazirek, Kraul Death Priest', 'The Gitrog Monster', 'Juri, Master of the Revue', 'Evendo Brushrazer'],
                   ['Soul of Windgrace', 'Moraug, Fury of Akoum', 'Augur of Autumn', 'Oracle of Mul Daya', 'Centaur Vinecrasher', "Multani, Yavimaya's Avatar"],
                   ['Szarel, Genesis Shepherd', 'Horizon Explorer', 'Eumidian Wastewaker', 'Loamcrafter Faun', 'World Breaker', 'Groundskeeper'],
                   ['Formless Genesis', 'Pest Infestation', 'Sprouting Goblin', 'Tireless Tracker', 'Eumidian Hatchery', 'Dakmor Salvage']):
        _p = peek([('Forest', 14), ('Swamp', 10), ('Mountain', 10), ('Myriad Landscape', 4)] + [(n, 6) for n in _extra], 'Korvold, Fae-Cursed King', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
check('Ka-Zar brings Zabu', any(x.get('zabu') for x in (getc('Ka-Zar of the Savage Land').get('profile') or {}).get('etb_special', ())), getc('Ka-Zar of the Savage Land').get('profile'))
for _seed in (1, 2, 3):
    _p = peek([('Forest', 24), ('Mountain', 8), ('Evolving Wilds', 4)] + [(n, 6) for n in ('Ka-Zar of the Savage Land', 'Hobbit Hole', 'Escape Tunnel', 'Hearthhull, the Worldseed')], 'Ka-Zar of the Savage Land', 12, _seed)
    check('a game with Ka-Zar and the fetching lands plays through', _p is not None, _p)
for _nm, _key in (('Kotis, Sibsig Champion', 'kotis_cast'), ('Kotis, Sibsig Champion', 'kotis_grow'), ('Floral Evoker', 'evoker'), ('Steward of the Harvest', 'steward'),
                  ('Colossal Grave-Reaver', 'reaver'), ('Gravecrawler', 'crawl'), ('River Kelpie', 'kelpie'), ('River Kelpie', 'kelpie_cast'), ('Lord of the Forsaken', 'yard_mana'),
                  ('Ob Nixilis, the Fallen', 'obnix'), ('Tasigur, the Golden Fang', 'tasigur'), ('Woe Strider', 'escape_counters'), ('Shigeki, Jukai Visionary', 'shigeki_ramp'),
                  ('Shigeki, Jukai Visionary', 'channel'), ('Jarad, Golgari Lich Lord', 'jarad_back'), ('Meren of Clan Nel Toth', 'experience'), ('Meren of Clan Nel Toth', 'meren_end'),
                  ('Hedron Crab', 'crab'), ('Timeless Witness', 'eternalize'), ('Nyx Weaver', 'weaver'), ('Skull Prophet', 'skull_mill'), ("Teval's Judgment", 'judgment'),
                  ('Crawling Sensation', 'sensation'), ('Conduit of Worlds', 'conduit'), ('Essence Anchor', 'anchor')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm, _key in (('Command Beacon', 'beacon'), ('Cephalid Coliseum', 'coliseum')):
    check(_nm + ' is read (' + _key + ')', ((getc(_nm).get('land_profile') or {}).get('hive') or {}).get(_key), getc(_nm).get('land_profile'))
check('Life from the Loam can be dredged', getc('Life from the Loam')['dredge'] == 3, getc('Life from the Loam').get('dredge'))
check('Golgari Rot Farm returns a land', getc('Golgari Rot Farm')['bounce'], 0)
check('Crypt of Agadeem counts the graveyard', (getc('Crypt of Agadeem').get('scale') or {}).get('type') == 'black_yard', getc('Crypt of Agadeem').get('scale'))
check('Lord of Extinction is as big as the graveyards', getc('Lord of Extinction')['profile']['cda'] == 'all_yards', 0)
check('Consuming Aberration counts theirs', getc('Consuming Aberration')['profile']['cda'] == 'foe_yards', 0)
for _seed in (1, 2, 3, 4):
    for _extra in (['Kotis, Sibsig Champion', 'Floral Evoker', 'Steward of the Harvest', 'Colossal Grave-Reaver', 'Gravecrawler', 'River Kelpie'],
                   ['Lord of the Forsaken', 'Ob Nixilis, the Fallen', 'Tasigur, the Golden Fang', 'Woe Strider', 'Shigeki, Jukai Visionary', 'Jarad, Golgari Lich Lord'],
                   ['Meren of Clan Nel Toth', 'Hedron Crab', 'Timeless Witness', 'Nyx Weaver', 'Skull Prophet', "Teval's Judgment"],
                   ['Teval, the Balanced Scale', 'Diviner of Mist', 'Welcome the Dead', 'Life from the Loam', 'Essence Anchor', 'Conduit of Worlds'],
                   ['Crawling Sensation', 'Consuming Aberration', 'Lord of Extinction', 'Command Beacon', 'Cephalid Coliseum', 'Crypt of Agadeem'],
                   ['Golgari Rot Farm', 'Dakmor Salvage', 'Evolving Wilds', 'Kishla Skimmer', "Teval's Judgment", 'Life from the Loam']):
        _p = peek([('Forest', 12), ('Swamp', 12), ('Island', 10), ('Evolving Wilds', 4)] + [(n, 6) for n in _extra], 'Meren of Clan Nel Toth', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (("Eshki, Temur's Roar", 'eshki'), ('Parapet Thrasher', 'parapet'), ('Thundermane Dragon', 'thundermane'), ('Gadrak, the Crown-Scourge', 'needs_artifacts'),
                  ('Gadrak, the Crown-Scourge', 'gadrak_end'), ('Leyline Tyrant', 'red_bank'), ('Leyline Tyrant', 'red_burst'), ('Skarrgan Hellkite', 'riot'),
                  ('Skarrgan Hellkite', 'dragon_ping'), ('Stormbreath Dragon', 'monstrous'), ('Territorial Hellkite', 'territorial'), ('Thunderbreak Regent', 'regent'),
                  ('Sarkhan, Soul Aflame', 'sarkhan_copy'), ('Reflections of Littjara', 'reflections'), ('Frontier Siege', 'siege'),
                  ("Dragon's Hoard", 'hoard_gold'), ("Dragon's Hoard", 'hoard_draw')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm, _key in (('Haven of the Spirit Dragon', 'haven'), ('Kessig Wolf Run', 'wolf_run'), ('Mosswort Bridge', 'hideaway'), ('Mosswort Bridge', 'hideaway_play')):
    check(_nm + ' is read (' + _key + ')', ((getc(_nm).get('land_profile') or {}).get('hive') or {}).get(_key), getc(_nm).get('land_profile'))
check('Spit Flame comes back for a Dragon', getc('Spit Flame')['dragon_back'], 0)
check('Encroaching Dragonstorm returns for a Dragon', getc('Encroaching Dragonstorm')['storm_return'], 0)
check('Temple of the Dragon Queen asks for a Dragon', (getc('Temple of the Dragon Queen').get('tapped_rule') or {}).get('kind') == 'reveal_creature', getc('Temple of the Dragon Queen').get('tapped_rule'))
for _seed in (1, 2, 3, 4):
    for _extra in (["Eshki, Temur's Roar", 'Ureni of the Unwritten', 'Parapet Thrasher', 'Thundermane Dragon', 'Broodcaller Scourge', 'Gadrak, the Crown-Scourge'],
                   ['Hellkite Courser', 'Lathliss, Dragon Queen', 'Leyline Tyrant', 'Nogi, Draco-Zealot', 'Skarrgan Hellkite', 'Stormbreath Dragon'],
                   ['Territorial Hellkite', 'Thunderbreak Regent', 'Sarkhan, Soul Aflame', 'Become the Avalanche', "Selvala's Stampede", 'Reflections of Littjara'],
                   ['Frontier Siege', 'Breaching Dragonstorm', 'Encroaching Dragonstorm', 'Spit Flame', "Dragon's Hoard", 'Shivan Dragon'],
                   ['Haven of the Spirit Dragon', 'Kessig Wolf Run', 'Mosswort Bridge', 'Temple of the Dragon Queen', 'Shivan Dragon', 'Broodcaller Scourge']):
        _p = peek([('Forest', 12), ('Mountain', 14), ('Island', 8), ('Sol Ring', 3)] + [(n, 6) for n in _extra], "Eshki, Temur's Roar", 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Inspirit, Flagship Vessel', 'inspirit'), ('Insight Engine', 'insight'), ('Uthros Research Craft', 'uthros'), ('Uthros Research Craft', 'art_size'),
                  ('Long-Range Sensor', 'sensor'), ('Long-Range Sensor', 'sensor_discover'), ('Solar Array', 'solar'), ('Gavel of the Righteous', 'gavel_charge'),
                  ('Gavel of the Righteous', 'gavel_size'), ('Gavel of the Righteous', 'gavel_ds'), ('Darksteel Reactor', 'reactor_tick'), ('Darksteel Reactor', 'reactor_win'),
                  ('Empowered Autogenerator', 'autogen'), ('Empowered Autogenerator', 'autogen_tapped'), ('Lux Artillery', 'lux_sunburst'), ('Lux Artillery', 'lux_end'),
                  ('Lux Cannon', 'cannon_charge'), ('Titan Forge', 'forge_charge'), ('Titan Forge', 'forge_make'), ('Pentad Prism', 'sunburst'), ('Pentad Prism', 'prism'),
                  ('Golem Foundry', 'foundry_cast'), ('Golem Foundry', 'foundry_make'), ('Moxite Refinery', 'moxite'), ('Patrolling Peacemaker', 'crime'),
                  ('Surge Conductor', 'surge'), ('Chrome Host Seedshark', 'seedshark'), ('Emry, Lurker of the Loch', 'emry'), ('Kappa Cannoneer', 'cannoneer'),
                  ('Tekuthal, Inquiry Dominus', 'double_prolif'), ('Tekuthal, Inquiry Dominus', 'counter_shield'), ('Alibou, Ancient Witness', 'alibou'),
                  ('Crystalline Crawler', 'crawler_mana'), ('Crystalline Crawler', 'crawler_grow'), ('Threefold Thunderhulk', 'hulk_feed'), ('Coretapper', 'tapper'),
                  ('Coretapper', 'tapper_sac'), ('Etched Oracle', 'oracle_draw'), ('Mindless Automaton', 'automaton'), ('Resourceful Defense', 'defense'),
                  ('Resourceful Defense', 'defense_move')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
check('The Mycosynth Gardens copies', ((getc('The Mycosynth Gardens').get('land_profile') or {}).get('hive') or {}).get('gardens'), getc('The Mycosynth Gardens').get('land_profile'))
for _seed in (1, 2, 3, 4):
    for _extra in (['Inspirit, Flagship Vessel', 'Insight Engine', 'Uthros Research Craft', 'Long-Range Sensor', 'Solar Array', 'Gavel of the Righteous'],
                   ['Darksteel Reactor', 'Empowered Autogenerator', 'Lux Artillery', 'Lux Cannon', 'Titan Forge', 'Pentad Prism'],
                   ['Golem Foundry', 'Moxite Refinery', 'Patrolling Peacemaker', 'Surge Conductor', 'Chrome Host Seedshark', 'Cyberdrive Awakener'],
                   ['Depthshaker Titan', 'Deepglow Skate', 'Emry, Lurker of the Loch', 'Kappa Cannoneer', 'Phyrexian Metamorph', 'Tekuthal, Inquiry Dominus'],
                   ['Alibou, Ancient Witness', 'Crystalline Crawler', 'Threefold Thunderhulk', 'Coretapper', 'Etched Oracle', 'Mindless Automaton'],
                   ['Wake the Past', 'Resourceful Defense', 'The Mycosynth Gardens', 'Mindless Automaton', 'Darksteel Reactor', 'Coretapper']):
        _p = peek([('Island', 10), ('Plains', 10), ('Mountain', 10), ('Sol Ring', 3), ('Mind Stone', 4)] + [(n, 6) for n in _extra], 'Alibou, Ancient Witness', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Clavileño, First of the Blessed', 'clavileno'), ('Blade of the Bloodchief', 'bloodchief'), ('Bloodghast', 'ghast_haste'), ('Bloodghast', 'ghast_back'),
                  ('Bloodtracker', 'leave_draw'), ('Carmen, Cruel Skymarcher', 'carmen_grow'), ('Carmen, Cruel Skymarcher', 'carmen_back'), ('Crossway Troublemakers', 'crossway'),
                  ('Dusk Legion Sergeant', 'sergeant'), ('Glass-Cast Heart', 'glass_heart'), ('Heirloom Blade', 'heirloom'), ('Kindred Boon', 'divinity'),
                  ('March of the Canonized', 'canonized'), ('Master of Dark Rites', 'dark_rites'), ('Nighthawk Scavenger', 'foe_types'), ('Oathsworn Vampire', 'oathsworn'),
                  ('Order of Sacred Dusk', 'vamp_exalted'), ('Promise of Aclazotz', 'aclazotz'), ('Radiant Destiny', 'ascend'), ('Radiant Destiny', 'blessed_vigil'),
                  ('Twilight Prophet', 'prophet'), ('Timothar, Baron of Bats', 'timothar'), ('Welcoming Vampire', 'welcoming'), ('Redemption Choir', 'choir')):
    check(_nm + ' is read (' + _key + ')', (_hive(_nm).get(_key)) or ((getc(_nm).get('body_profile') or {}).get('hive') or {}).get(_key), _hive(_nm))
for _nm, _key in (('Vault of the Archangel', 'vault'), ('Voldaren Estate', 'estate'), ('Windbrisk Heights', 'windbrisk')):
    check(_nm + ' is read (' + _key + ')', ((getc(_nm).get('land_profile') or {}).get('hive') or {}).get(_key), getc(_nm).get('land_profile'))
for _seed in (1, 2, 3, 4):
    for _extra in (['Clavileño, First of the Blessed', 'Blade of the Bloodchief', 'Bloodghast', 'Bloodline Necromancer', 'Bloodtracker', 'Carmen, Cruel Skymarcher'],
                   ['Champion of Dusk', 'Crossway Troublemakers', 'Dusk Legion Sergeant', 'Etchings of the Chosen', 'Glass-Cast Heart', 'Heirloom Blade'],
                   ['Kindred Boon', 'March of the Canonized', 'Master of Dark Rites', 'Nighthawk Scavenger', 'Oathsworn Vampire', 'Order of Sacred Dusk'],
                   ['Pact of the Serpent', 'Promise of Aclazotz', 'Radiant Destiny', 'Redemption Choir', 'Timothar, Baron of Bats', 'Twilight Prophet'],
                   ['Vault of the Archangel', 'Voldaren Estate', 'Welcoming Vampire', 'Windbrisk Heights', 'Bloodtracker', 'Timothar, Baron of Bats']):
        _p = peek([('Swamp', 15), ('Plains', 15), ('Sol Ring', 3), ('Vampire Nighthawk', 5)] + [(n, 6) for n in _extra], 'Clavileño, First of the Blessed', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Captain America, Team Leader', 'cap_leader'), ('Avengers Quinjet', 'quinjet'), ("Herald's Horn", 'horn'), ("Hero's Blade", 'hero_blade'),
                  ('Folk Hero', 'folk'), ('Gift of Immortality', 'immortal'), ('Kindred Discovery', 'discovery'), ('Love on the Battlefield', 'love'),
                  ('Ant-Man, Elusive Avenger', 'hit_gold'), ('Captain America, Living Legend', 'living_legend'),
                  ('Captain Marvel, Apex Avenger', 'marvel'), ('Director Nick Fury', 'fury'), ('Falcon and Redwing', 'hit_birds'), ('Firebird, Blazing Ranger', 'firebird'),
                  ('Hercules, Olympian Hero', 'hercules'), ('Iron Man, Armored Avenger', 'iron_wings'), ('Jocasta, Automaton Avenger', 'jocasta_grow'),
                  ('Jocasta, Automaton Avenger', 'jocasta_back'), ('Metallic Mimic', 'mimic_counter'), ('Photon, Mighty Marvel', 'photon'), ('Professor Hulk', 'hit_cards'),
                  ('Scarlet Witch, Chaotic Avenger', 'witch'), ('Shang-Chi and the Ten Rings', 'tenth'), ('She-Hulk, Wallbreaker', 'she_hulk'), ('Speed, Young Avenger', 'speed'),
                  ('The Wasp, Winsome Avenger', 'wasp'), ("Thor, Asgard's Avenger", 'thor'), ('War Machine, Avenging Arsenal', 'war_machine'),
                  ('Winter Soldier, Reborn Avenger', 'winter')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
check('Heroic Sacrifice waits for the blocks', getc('Heroic Sacrifice')['redirect'], 0)
check('West Coast Expansion casts a Hero at five', getc('West Coast Expansion')['hero_free'], 0)
check('Plaza of Heroes taps for legends', getc('Plaza of Heroes')['legend_land'] and getc('Plaza of Heroes')['upgrade']['only'] == frozenset({'legendary'}), getc('Plaza of Heroes'))
for _seed in (1, 2, 3, 4):
    for _extra in (['Captain America, Team Leader', 'Avengers Quinjet', "Herald's Horn", "Hero's Blade", 'Folk Hero', 'Gift of Immortality'],
                   ['Kindred Discovery', 'Love on the Battlefield', 'Heroic Sacrifice', 'Heroic Return', 'Ant-Man, Elusive Avenger', 'Captain America, Living Legend'],
                   ['Captain Marvel, Apex Avenger', 'Director Nick Fury', 'Falcon and Redwing', 'Firebird, Blazing Ranger', 'Hercules, Olympian Hero', 'Iron Man, Armored Avenger'],
                   ['Jocasta, Automaton Avenger', 'Metallic Mimic', 'Photon, Mighty Marvel', 'Professor Hulk', 'Scarlet Witch, Chaotic Avenger', 'Shang-Chi and the Ten Rings'],
                   ['She-Hulk, Wallbreaker', 'Speed, Young Avenger', 'The Wasp, Winsome Avenger', "Thor, Asgard's Avenger", 'War Machine, Avenging Arsenal', 'Winter Soldier, Reborn Avenger'],
                   ['West Coast Expansion', 'Plaza of Heroes', 'Gift of Immortality', 'Captain America, Team Leader', 'Captain Marvel, Apex Avenger', 'Heroic Sacrifice']):
        _p = peek([('Plains', 14), ('Island', 8), ('Mountain', 8), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Captain America, Team Leader', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Doctor Doom, King of Latveria', 'doom_lands'), ('Doctor Doom, King of Latveria', 'doom_connive'), ('Currency Converter', 'converter_keep'),
                  ('Currency Converter', 'converter_make'), ('Damocles Base, Sword of Kang', 'damocles'), ("Doom's Time Platform", 'time_platform'),
                  ('Baron Strucker, HYDRA Overlord', 'strucker'), ('Containment Construct', 'discard_play'), ('Moonstone, Harsh Mistress', 'discard_play'),
                  ('Helmut Zemo, Mastermind', 'zemo'), ('Iron Monger, Sadistic Tycoon', 'monger'), ('Ultron, Unlimited', 'connive_bot'), ('Lady Loki, Agent of Chaos', 'lady_loki'),
                  ('Living Laser', 'laser'), ('Loki, the Deceiver', 'loki_copy'), ('Molecule Man', 'molecule'), ('Puppet Master, String Puller', 'puppet'),
                  ('Superior Foes of Spider-Man', 'superior'), ('Titan of Littjara', 'titan'), ('Titania, Proud Pummeler', 'self_melee'), ('Titania, Proud Pummeler', 'team_melee'),
                  ('Archnemesis', 'archnemesis'), ('Black Market Connections', 'market'), ('Glorious Purpose', 'purpose'), ('Glorious Purpose', 'purpose_six'),
                  ('Endless Ranks of HYDRA', 'endless'), ('Kang Prime', 'kang_prime'), ('Batroc the Leaper', 'kick_counters'), ('Batroc the Leaper', 'kick_ping')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
check('Mayhem is read', getc("Abomination, World Ravager")['mayhem'] == {'pips': {'R': 1}, 'mana': 5}, getc("Abomination, World Ravager")['mayhem'])
check('Batroc can be kicked', getc('Batroc the Leaper')['multikick'] == 2, 0)
for _seed in (1, 2, 3, 4):
    for _extra in (['Doctor Doom, King of Latveria', 'Currency Converter', 'Damocles Base, Sword of Kang', "Doom's Time Platform", "Loki's Scepter", 'Baron Strucker, HYDRA Overlord'],
                   ['Containment Construct', 'Moonstone, Harsh Mistress', 'Helmut Zemo, Mastermind', 'Iron Monger, Sadistic Tycoon', 'Ultron, Unlimited', 'Lady Loki, Agent of Chaos'],
                   ['Living Laser', 'Loki, the Deceiver', 'Molecule Man', 'Puppet Master, String Puller', 'Superior Foes of Spider-Man', 'Titan of Littjara'],
                   ['Titania, Proud Pummeler', 'Tombstone, Career Criminal', 'Archnemesis', 'Black Market Connections', 'Glorious Purpose', 'Endless Ranks of HYDRA'],
                   ['Kang Prime', 'Batroc the Leaper', 'Spark Double', 'Chameleon, Master of Disguise', 'Extract Power', 'Age of Ultron'],
                   ['Abomination, World Ravager', 'The Squadron Sinister', 'Spark Double', 'Chameleon, Master of Disguise', 'Doctor Doom, King of Latveria', 'Glorious Purpose']):
        _p = peek([('Swamp', 13), ('Island', 9), ('Mountain', 9), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Doctor Doom, King of Latveria', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
check('Kang Dynasty draws nothing off creatures the opponents lack', getc('Kang Dynasty')['profile']['chapters'][:2] == [None, None], getc('Kang Dynasty')['profile']['chapters'][:2])
for _nm, _key in (('Tifa, Martial Artist', 'tifa'), ('Tifa, Martial Artist', 'self_melee'), ('Cid, Freeflier Pilot', 'turn_flyer'), ('Cid, Freeflier Pilot', 'gear_back'),
                  ('Heidegger, Shinra Executive', 'soldiers'), ('Heidegger, Shinra Executive', 'recruits'), ('Helitrooper', 'cheap_equip'), ('Cait Sith, Fortune Teller', 'slots'),
                  ('Vincent, Vengeful Atoner', 'chaos'), ('Professor Hojo', 'hojo_less'), ('Professor Hojo', 'hojo_draw'), ('Aerith, Last Ancient', 'aerith'),
                  ('Barret, Avalanche Leader', 'barret'), ('Sephiroth, Fallen Hero', 'jenova'), ('Sephiroth, Fallen Hero', 'reunion'), ('Puresteel Paladin', 'gear_draw'),
                  ('Puresteel Paladin', 'free_equip'), ('Hellkite Tyrant', 'tyrant_win'), ('Professional Face-Breaker', 'breaker'), ('Armory Automaton', 'automaton_gear'),
                  ('Zack Fair', 'zack'), ('Furious Rise', 'furious'), ('Summoning Materia', 'materia'), ('Conformer Shuriken', 'shuriken'), ("Conqueror's Flail", 'per_color'),
                  ('Inspiring Statuary', 'statuary'), ("Explorer's Scope", 'scope'), ("Trailblazer's Boots", 'boots')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm, _key in (("Bonders' Enclave", 'enclave'), ("Slayers' Stronghold", 'stronghold')):
    check(_nm + ' is read (' + _key + ')', ((getc(_nm).get('land_profile') or {}).get('hive') or {}).get(_key), getc(_nm).get('land_profile'))
check('Yuffie has ninjutsu', getc('Yuffie, Materia Hunter')['ninjutsu'], 0)
check('Clever Concealment and Holy wait for blocks', getc('Clever Concealment')['shield_all'] and getc('Ultimate Magic: Holy')['shield_all'], 0)
for _seed in (1, 2, 3, 4):
    for _extra in (['Tifa, Martial Artist', 'Cid, Freeflier Pilot', 'Elena, Turk Recruit', 'Heidegger, Shinra Executive', 'Helitrooper', 'Cait Sith, Fortune Teller'],
                   ['Summon: Kujata', 'Vincent, Vengeful Atoner', 'Yuffie, Materia Hunter', 'Professor Hojo', 'Aerith, Last Ancient', 'Barret, Avalanche Leader'],
                   ['Red XIII, Proud Warrior', 'Sephiroth, Fallen Hero', 'Puresteel Paladin', 'Hellkite Tyrant', 'Professional Face-Breaker', 'Armory Automaton'],
                   ['Zack Fair', 'Ultimate Magic: Holy', 'Clever Concealment', 'Furious Rise', 'Summoning Materia', 'Conformer Shuriken'],
                   ["Conqueror's Flail", 'Inspiring Statuary', "Explorer's Scope", "Trailblazer's Boots", "Bonders' Enclave", "Slayers' Stronghold"],
                   ['Puresteel Paladin', 'Summoning Materia', 'Sephiroth, Fallen Hero', 'Yuffie, Materia Hunter', "Conqueror's Flail", 'Conformer Shuriken']):
        _p = peek([('Forest', 10), ('Plains', 10), ('Mountain', 10), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Tifa, Martial Artist', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Anrakyr the Traveller', 'anrakyr'), ('Biotransference', 'all_artifact'), ('Caged Sun', 'caged_mana'), ('Canoptek Spyder', 'spyder'), ('Canoptek Wraith', 'wraith'),
                  ('Canoptek Wraith', 'wraith_form'), ('Chronomancer', 'transmute'), ('Convergence of Dominion', 'convergence'), ('Convergence of Dominion', 'mill_tap'),
                  ('Cranial Plating', 'plating'), ('Cranial Plating', 'plating_move'), ('Cryptek', 'cryptek'), ('Ghost Ark', 'ghost_ark'), ('Hexmark Destroyer', 'six_block'),
                  ('Illuminor Szeras', 'szeras'), ('Imotekh the Stormlord', 'phaeron'), ('Imotekh the Stormlord', 'strategist'), ('Lychguard', 'lychguard'), ('Mystic Forge', 'forge_top'),
                  ('Mystic Forge', 'forge_dig'), ('Necron Monolith', 'monolith'), ('Necron Overlord', 'overlord'), ('Out of the Tombs', 'eons'), ('Out of the Tombs', 'eons_draw'),
                  ('Psychomancer', 'psycho'), ('Resurrection Orb', 'orb'), ('Sautekh Immortal', 'death_counters'), ('Sceptre of Eternal Glory', 'sceptre'),
                  ('Shard of the Void Dragon', 'foe_sac'), ('Shard of the Void Dragon', 'absorb'), ('Skorpekh Destroyer', 'thresher'), ('Tomb Blade', 'tomb_blade'),
                  ('Trazyn the Infinite', 'trazyn'), ('Triarch Stalker', 'stalker'), ('Triarch Stalker', 'stalker_pick'), ('Dread Return', 'dread_back'), ('Their Number Is Legion', 'recast_yard')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
check('Tomb Fortress is read', ((getc('Tomb Fortress').get('land_profile') or {}).get('hive') or {}).get('fortress'), getc('Tomb Fortress').get('land_profile'))
check('Caged Sun pumps the chosen color', getc('Caged Sun')['profile']['color_anthem'] == 1, getc('Caged Sun')['profile']['color_anthem'])
check('Their Number Is Legion exiles itself and makes X tokens', getc('Their Number Is Legion')['self_exile'] and getc('Their Number Is Legion')['profile']['x_use'].get('tokens'), getc('Their Number Is Legion')['profile']['x_use'])
_necrons = [['Anrakyr the Traveller', 'Beacon of Unrest', 'Biotransference', 'Caged Sun', 'Canoptek Scarab Swarm', 'Canoptek Spyder'],
            ['Canoptek Wraith', 'Chronomancer', 'Convergence of Dominion', 'Cranial Plating', 'Cryptek', 'Dread Return'],
            ['Ghost Ark', 'Hexmark Destroyer', 'Illuminor Szeras', 'Imotekh the Stormlord', 'Lokhust Heavy Destroyer', 'Lychguard'],
            ['Mystic Forge', 'Necron Deathmark', 'Necron Monolith', 'Necron Overlord', 'Out of the Tombs', 'Psychomancer'],
            ['Resurrection Orb', 'Sautekh Immortal', 'Sceptre of Eternal Glory', 'Sculpting Steel', 'Shard of the Nightbringer', 'Shard of the Void Dragon'],
            ['Skorpekh Destroyer', 'The War in Heaven', 'Their Number Is Legion', 'Tomb Blade', 'Tomb Fortress', 'Trazyn the Infinite'],
            ['Triarch Stalker', 'Psychomancer', 'Shard of the Void Dragon', 'Imotekh the Stormlord', 'Biotransference', 'Ashnod\'s Altar']]
for _seed in (1, 2, 3, 4):
    for _extra in _necrons:
        _p = peek([('Swamp', 30), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Imotekh the Stormlord', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Leonardo, the Balance', 'leo_tokens'), ("April O'Neil, Live on the Scene", 'april'), ('Baxter, Fly in the Ointment', 'baxter'), ('Bebop, Skull & Crossbones', 'bebop'),
                  ('Big Mother Mouser', 'double_attack'), ('Big Mother Mouser', 'mouser'), ('Casey Jones, Back Alley Brute', 'casey'), ('Vigor', 'vigor'), ('Vigor', 'vigor_back'),
                  ('Heroes in a Half Shell', 'half_shell'), ('Krang, the All-Powerful', 'krang_double'), ('Lita, Little Orphan Amphibian', 'lita'), ('Donatello, the Brains', 'donatello'),
                  ('Raphael, the Muscle', 'raph_double'), ('Rat King, Pale Piper', 'ratking'), ('Rat King, Pale Piper', 'ratking_draw'), ('Roadkill Rodney', 'rodney'),
                  ('Splinter, the Mentor', 'splinter'), ('Tokka & Rahzar, Unsupervised', 'tokka'), ('Shredder, Shadow Master', 'shredder_copies'), ('Tempestra, Dame of Games', 'tempestra'),
                  ('Together Forever', 'forever'), ('Arcade Cabinet', 'arcade'), ('Coin of Mastery', 'coin'), ('Everything Pizza', 'everything_pizza'), ('Foot Chopper', 'chopper'),
                  ('Mole Module', 'mole'), ('High Score', 'high_score'), ('Level Up', 'level_up'), ('Ninja Pizza', 'pizza_food'), ('Ninja Pizza', 'pizza_mana'), ('Voracious Hydra', 'double_enter')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm, _key in (('Big Apple, 3 a.m.', 'big_apple'), ('Hidden Hideout', 'hideout'), ('Turtle Lair', 'lair_slip')):
    check(_nm + ' is read (' + _key + ')', ((getc(_nm).get('land_profile') or {}).get('hive') or {}).get(_key), getc(_nm).get('land_profile'))
for _nm, _kind in (('Continue?', 'continue'), ('Double Jump // Flying Kick', 'jump'), ('Shellshock', 'shellshock'), ('Special Move', 'special_move'), ('Fast Forward', 'goad'),
                   ('Here Comes a New Hero!', 'new_hero'), ('Super Combo', 'combo'), ('Wave Goodbye', 'wave')):
    check(_nm + ' waits for its moment', getc(_nm)['waits'] == _kind, getc(_nm)['waits'])
check('squad costs are read', getc('Roadkill Rodney')['squad'] == 3 and getc('Endless Foot Assault')['squad'] == 2, (getc('Roadkill Rodney')['squad'], getc('Endless Foot Assault')['squad']))
check('City of Brass hurts', getc('City of Brass')['pain'] == 1, getc('City of Brass')['pain'])
check('Turtle Lair: any color only for Ninjas and Turtles', getc('Turtle Lair')['makes'] == {'C'} and getc('Turtle Lair')['upgrade']['only'] == frozenset({'ninja', 'turtle'}), (getc('Turtle Lair')['makes'], getc('Turtle Lair')['upgrade']))
_thr = prep([('Thriving Grove', 1), ('Counterspell', 4), ('Forest', 2)])[0]
check('Thriving Grove picks the other color the deck needs', next(x for x in _thr if x['name'] == 'Thriving Grove')['makes'] == {'G', 'U'}, next(x for x in _thr if x['name'] == 'Thriving Grove')['makes'])
_turtles = [['Leonardo, the Balance', "April O'Neil, Live on the Scene", 'Baxter, Fly in the Ointment', 'Bebop, Skull & Crossbones', 'Rocksteady, Mutant Marauder', 'Big Mother Mouser'],
            ['Casey Jones, Back Alley Brute', 'Vigor', 'Heroes in a Half Shell', 'Krang, the All-Powerful', 'Lita, Little Orphan Amphibian', 'Donatello, the Brains'],
            ['Raphael, the Muscle', 'Rat King, Pale Piper', 'Roadkill Rodney', 'Splinter, the Mentor', 'Tokka & Rahzar, Unsupervised', 'Shredder, Shadow Master'],
            ['Tempestra, Dame of Games', 'Together Forever', 'Arcade Cabinet', 'Coin of Mastery', 'Everything Pizza', 'Foot Chopper'],
            ['Mole Module', 'High Score', 'Level Up', 'Ninja Pizza', 'Voracious Hydra', 'Endless Foot Assault'],
            ['Continue?', 'Double Jump // Flying Kick', 'Shellshock', 'Special Move', 'Fast Forward', 'Here Comes a New Hero!'],
            ['Super Combo', 'Wave Goodbye', 'Big Apple, 3 a.m.', 'Hidden Hideout', 'Turtle Lair', 'City of Brass']]
for _seed in (1, 2, 3, 4):
    for _extra in _turtles:
        _p = peek([('Forest', 8), ('Plains', 6), ('Island', 6), ('Swamp', 6), ('Mountain', 6), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Heroes in a Half Shell', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Acrobatic Cheerleader', 'survival_fly'), ('Angelic Destiny', 'destiny'), ('Anzrag, the Quake-Mole', 'anzrag_block'), ('Anzrag, the Quake-Mole', 'anzrag_lure'),
                  ('Araña, Heart of the Spider', 'arana'), ('Archangel Avacyn // Avacyn, the Purifier', 'avacyn_falls'), ('Ardyn, the Usurper', 'demon_lord'), ('Ardyn, the Usurper', 'starscourge'),
                  ('Armored Transport', 'block_proof'), ('Armory Guard', 'gate_vigil'), ('Arni, Humble Scribe', 'arni'), ('Ashaya, Soul of the Wild', 'ashaya'), ('Atomic Microsizer', 'microsizer'),
                  ('Balin, Loremaster', 'balin'), ('Baron Helmut Zemo', 'zemo_boast'), ('Belladonna Took', 'belladonna'), ("Beorn's Hospitality", 'beorn'), ('Berta, Wise Extrapolator', 'berta_mana'),
                  ('Berta, Wise Extrapolator', 'fractal_x'), ('Bifur, Melodic Rider', 'bifur'), ('Bill Ferny, Bree Swindler', 'ferny'), ('Bill the Pony', 'pony'),
                  ('Black Widow, Double Agent', 'alone_edge'), ('Black Widow, Super Spy', 'spy'), ('Blazing Torch', 'torch'), ('Blood Petal Celebrant', 'fs_attacking'),
                  ('Bloodchief Ascension', 'ascension'), ('Bloodchief Ascension', 'ascension_drain'), ('Bloodstone Goblin', 'kick_pump'), ('Bombur, Gentle Dreamer', 'slumber'),
                  ('Born to Drive', 'born'), ('Brilliant Wings', 'wings'), ('Bronze Cudgels', 'cudgels'), ('Broodspinner', 'broodspin'), ('Bullseye, Death Dealer', 'bullseye'), ('Cackling Slasher', 'died_counter')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
check('Barad-dûr amasses', ((getc('Barad-dûr').get('land_profile') or {}).get('hive') or {}).get('barad'), getc('Barad-dûr').get('land_profile'))
for _nm, _field in (('Abundant Maw', 'emerge'), ('Akroma, Angel of Fury', 'morph'), ("Alchemist's Assistant", 'renew'), ("Alchemist's Greeting", 'mayhem'),
                    ('Altanak, the Thrice-Called', 'land_back'), ('Born to Drive', 'pilots'), ('Blitzball', 'blitz'), ('Biosynthic Burst', 'burst')):
    check(_nm + ' is read (' + _field + ')', getc(_nm).get(_field), getc(_nm).get(_field))
check('Abundant Maw emerges for its printed cost', getc('Abundant Maw')['emerge'] == {'pips': {'B': 1}, 'mana': 7}, getc('Abundant Maw')['emerge'])
check('Arc Reactor comes in tapped', getc('Arc Reactor')['profile']['mana'].get('tapped'), getc('Arc Reactor')['profile']['mana'])
check('Atlantis Attacks takes its own Leviathan', getc('Atlantis Attacks')['profile']['tokens'], getc('Atlantis Attacks')['profile'])
_batch_a = [['Abundant Maw', 'Acrobatic Cheerleader', 'Akroma, Angel of Fury', "Alchemist's Assistant", "Alchemist's Greeting", 'Altanak, the Thrice-Called'],
            ['Altered Ego', 'Angelic Destiny', 'Anzrag, the Quake-Mole', 'Araña, Heart of the Spider', 'Arc Reactor', 'Archangel Avacyn // Avacyn, the Purifier'],
            ['Archway Angel', 'Ardyn, the Usurper', 'Armor Wars', 'Armored Transport', 'Armory Guard', 'Arni, Humble Scribe'],
            ['Ashaya, Soul of the Wild', 'Atlantis Attacks', 'Atomic Microsizer', 'Avengers: Under Siege', "Azusa's Many Journeys // Likeness of the Seeker", 'Balin, Loremaster'],
            ['Barad-dûr', 'Baron Helmut Zemo', "Be'lakor, the Dark Master", 'Beastie Beatdown', 'Belladonna Took', "Beorn's Hospitality"],
            ['Berta, Wise Extrapolator', "Betor, Ancestor's Voice", 'Bifur, Melodic Rider', 'Bill Ferny, Bree Swindler', 'Bill the Pony', 'Biosynthic Burst'],
            ['Black Widow, Double Agent', 'Black Widow, Super Spy', 'Blazing Torch', 'Blitzball', 'Blood Petal Celebrant', 'Bloodchief Ascension'],
            ['Bloodstone Goblin', 'Bolg of the North', 'Bombur, Gentle Dreamer', 'Born to Drive', 'Breaker of Creation', 'Brilliant Wings'],
            ['Bringer of the Last Gift', 'Bronze Cudgels', 'Broodspinner', 'Bullseye, Death Dealer', 'Burn, Burn, Tree and Fern', 'Call Damage Control']]
for _seed in (1, 2, 3):
    for _extra in _batch_a:
        _p = peek([('Forest', 8), ('Plains', 6), ('Island', 6), ('Swamp', 6), ('Mountain', 6), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Ardyn, the Usurper', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Captain America, Super-Soldier', 'shield_counter'), ('Captain Jean-Luc Picard', 'picard'), ('Captain Lannery Storm', 'lannery'), ("Captain Marvel, Earth's Protector", 'marvel_up'),
                  ('Case of the Gateway Express', 'gateway'), ('Case of the Gateway Express', 'gateway_solved'), ('Cecil, Dark Knight // Cecil, Redeemed Paladin', 'cecil'), ("Chief Warg's Company", 'warg_pack'),
                  ('Choco, Seeker of Paradise', 'choco'), ('Cloud, Midgar Mercenary', 'cloud_double'), ('Colossus of the Blood Age', 'colossus'), ("Conciliator's Duelist", 'banish_repartee'),
                  ('Connecting the Dots', 'dots'), ('Connecting the Dots', 'dots_cash'), ('Corsairs of Umbar', 'corsairs'), ('Crossbones, Malicious Mercenary', 'crossbones'),
                  ('Crowd of True Believers', 'believers'), ('Cryptid Inspector', 'inspector'), ('Crystal Skull, Isu Spyglass', 'skull_top'), ('Cult Healer', 'eerie_link'), ('Curiosity', 'curiosity'),
                  ('Cynical Loner', 'entomb_second'), ('Daredevil, Man Without Fear', 'daredevil'), ('Dark Matter Manipulator', 'yard_sevens'), ('Darklight Phoenix', 'phoenix_back'),
                  ('Desert Were-Worm', 'wereworm'), ('Desperate Futurescribe', 'futurescribe'), ('Diamond Mare', 'mare'), ("Dion, Bahamut's Dominant // Bahamut, Warden of Light", 'dion'),
                  ('Disciple of the Vault', 'vault_disciple'), ('Dance of the Dead', 'dance_wake'), ('Captain James T. Kirk', 'kirk'), ('Demonic Pact', 'demonic')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm, _field in (('Champion of Dusan', 'renew'), ('Daring Fiendbonder', 'renew'), ('Call of the Nightwing', 'cipher'), ('Dimir House Guard', 'transmute'), ('Command the Stage', 'comes_back'),
                    ('Concealed Weapon', 'morph'), ('Carnelian Orb of Dragonkind', 'dragon_haste'), ("Council's Deliberation", 'scry_return')):
    check(_nm + ' is read (' + _field + ')', getc(_nm).get(_field), getc(_nm).get(_field))
check('Champion of Dusan renews with both counters', getc('Champion of Dusan')['renew'] == {'pips': {'G': 1}, 'mana': 2, 'counters': 1, 'kw': frozenset({'trample'})}, getc('Champion of Dusan')['renew'])
_batch_b = [['Call of the Nightwing', 'Call the Mountain Chocobo', 'Cantankerous Keepers', 'Captain America, Super-Soldier', 'Captain James T. Kirk', 'Captain Jean-Luc Picard'],
            ['Captain Lannery Storm', "Captain Marvel, Earth's Protector", 'Carnage, Crimson Chaos', 'Carnelian Orb of Dragonkind', 'Case of the Gateway Express', 'Cecil, Dark Knight // Cecil, Redeemed Paladin'],
            ['Champion of Dusan', 'Chandra, Awakened Inferno', 'Chandra, Chill of Compliance', 'Change of Plans', 'Charming Prince', "Chief Warg's Company"],
            ['Choco, Seeker of Paradise', 'Choco-Comet', 'Clarion Conqueror', 'Clash of the Eikons', 'Cloud, Midgar Mercenary', 'Colossus of the Blood Age'],
            ['Combat Tutorial', 'Command the Stage', 'Concealed Weapon', "Conciliator's Duelist", 'Conduit of Ruin', 'Conduit of Storms // Conduit of Emrakul'],
            ['Connecting the Dots', 'Corsairs of Umbar', 'Cost of Brilliance', "Council's Deliberation", 'Crossbones, Malicious Mercenary', 'Crowd of True Believers'],
            ['Cryptid Inspector', 'Crystal Skull, Isu Spyglass', 'Cult Healer', 'Curiosity', 'Cynical Loner', 'Dack Fayden, Helping Hand'],
            ['Dance of the Dead', 'Daredevil, Man Without Fear', 'Daring Fiendbonder', 'Dark Matter Manipulator', 'Darklight Phoenix', 'Decoy Ploy'],
            ['Delivery Moogle', 'Demonic Pact', 'Desert Were-Worm', 'Desolation of Smaug', 'Desperate Futurescribe', 'Devastating Onslaught'],
            ['Diamond Mare', 'Diluvian Primordial', 'Dimir House Guard', "Dion, Bahamut's Dominant // Bahamut, Warden of Light", 'Disciple of the Vault', 'Divining Duelist']]
for _seed in (1, 2, 3):
    for _extra in _batch_b:
        _p = peek([('Forest', 8), ('Plains', 6), ('Island', 6), ('Swamp', 6), ('Mountain', 6), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Captain James T. Kirk', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Doubling Cube', 'cube'), ('Dragonstorm Forecaster', 'forecaster'), ('Driver of the Dead', 'dead_driver'), ('Dwalin, Weaponmaster', 'hone'), ('Dáin Ironfoot', 'dain_ds'), ('Echo, Perceptive Prodigy', 'echo'), ('Elesh Norn // The Argent Etchings', 'norn_turn'), ('Elrond, Lord of Rivendell', 'elrond_ring'), ('Elrond, Moon-Reader', 'elrond_moon'), ('Elven Raft-Steerer', 'raft'), ('Elvish Dreadlord', 'dreadlord'), ('Enduring Tenacity', 'stays_enchantment'), ('Ent-Draught Basin', 'basin'), ('Etched Champion', 'etched'), ('Evolutionary Leap', 'leap'), ("Exdeath, Void Warlock // Neo Exdeath, Dimension's End", 'exdeath'), ('Experimental Synthesizer', 'synth'), ('Fear of Burning Alive', 'fear_burn'), ('Fear of Missing Out', 'fomo'), ('Ferocity of the Hunt', 'ferocity'), ('Flanking Licid', 'licid'), ('Flaring Cinder', 'cinder'), ('Fleshtaker', 'fleshtaker'), ('Fly', 'fly_aura'), ('Eccentric Apprentice', 'bird_maker'), ('Falkenrath Torturer', 'torturer'), ('Expressive Firedancer', 'firedancer')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm, _field in (('Dog Walker', 'faceup_dogs'), ('Drag to the Roots', 'delirium_less'), ('Dreg Mangler', 'scavenge'), ('Drowner of Truth // Drowned Jungle', 'spawn_cast'), ("Edgar's Awakening", 'edgar_back'), ('Eldrazi Ravager', 'eldrazi_back'), ("Eagle's Rescue", 'rescue'), ('Emrakul, the Exigent Doom', 'untap_cast'), ('Emrakul, the Exigent Doom', 'land_booster'), ('Final Frontier', 'beam'), ("Fell Beast's Shriek", 'splice_goad'), ('Flow State', 'flow_extra'), ('Follow the Lumarets', 'infusion_dig'), ('Dragonclaw Strike', 'waits'), ('Epic Fight', 'waits'), ('Dread Summons', 'waits'), ('Drill Too Deep', 'waits'), ("Druid's Deliverance", 'waits'), ('Duty Beyond Death', 'waits'), ('Eldritch Evolution', 'waits')):
    check(_nm + ' is read (' + _field + ')', getc(_nm).get(_field), getc(_nm).get(_field))
check('Farideh deals 2 to each opponent, not 4', getc("Farideh's Fireball")['profile']['drain'] == 2, getc("Farideh's Fireball")['profile'])
_batch_c = [['Dog Walker', 'Doomsday Excruciator', 'Doubling Cube', 'Drag to the Roots', 'Dragonclaw Strike', 'Dragonstorm Forecaster'], ['Dread Summons', 'Dreg Mangler', 'Drill Too Deep', 'Driver of the Dead', 'Drowner of Truth // Drowned Jungle', "Druid's Deliverance"], ['Duty Beyond Death', 'Dwalin, Weaponmaster', 'Dáin Ironfoot', "Eagle's Rescue", "Earth's Mightiest Heroes", 'Eastfarthing Farmer'], ['Eccentric Apprentice', 'Echo, Perceptive Prodigy', "Edgar's Awakening", 'Eldrazi Ravager', 'Eldritch Evolution', 'Elesh Norn // The Argent Etchings'], ['Elrond, Lord of Rivendell', 'Elrond, Moon-Reader', 'Elven Raft-Steerer', 'Elvish Dreadlord', 'Embermouth Sentinel', 'Emrakul, the Exigent Doom'], ['Emrakul, the Promised End', 'Enduring Tenacity', 'Ent-Draught Basin', 'Epic Fight', 'Etched Champion', 'Evendo, Waking Haven'], ['Evolutionary Leap', "Exdeath, Void Warlock // Neo Exdeath, Dimension's End", 'Experimental Synthesizer', 'Expressive Firedancer', 'Extract from Darkness', 'Eye of Ugin'], ['Fact or Fiction', 'Falkenrath Torturer', "Farideh's Fireball", 'Fblthp, Knows the Way', 'Fear of Burning Alive', 'Fear of Missing Out'], ["Fell Beast's Shriek", 'Fell Gravship', 'Ferocity of the Hunt', 'Final Frontier', 'Flanking Licid', 'Flaring Cinder'], ['Fleshtaker', 'Flow State', 'Fly', 'Fog Bank', 'Follow the Lumarets']]
for _seed in (1, 2, 3):
    for _extra in _batch_c:
        _p = peek([('Forest', 8), ('Plains', 6), ('Island', 6), ('Swamp', 6), ('Mountain', 6), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Elrond, Lord of Rivendell', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
for _nm, _key in (('Eye of Ugin', 'ugin_search'), ('Evendo, Waking Haven', 'evendo')):
    check(_nm + ' is read (' + _key + ')', ((getc(_nm).get('land_profile') or {}).get('hive') or {}).get(_key), getc(_nm).get('land_profile'))
for _nm, _key in (('Foraging Wickermaw', 'filter_one'), ('Formation Breaker', 'formation'), ('Forum Necroscribe', 'necroscribe'), ('Frenzied Raider', 'raider'), ('Future Sight', 'future_sight'), ('Fíli the Pathfinder', 'fili'), ("G'raha Tia", 'tia'), ("Galion, Elvenking's Butler", 'galion'), ('Gandalf, Friend of the Shire', 'gandalf_ring'), ('Gandalf, Wandering Wizard', 'wanderer'), ('Ghost Vacuum', 'vacuum'), ('Ghost Vacuum', 'vacuum_back'), ('Giant Cindermaw', 'no_gain'), ('Gilgamesh, Master-at-Arms', 'gilgamesh'), ('Ginger, Queen of Sweets', 'gingerbrutes'), ('Glimmer Seeker', 'glimmer'), ('Gloom Sower', 'gloom'), ('Gluttonous Guest', 'guest'), ('Gnarlback Rhino', 'rhino'), ('Goblin Javelineer', 'javelineer'), ('Gollum, Riddle Master', 'riddles'), ('Grakmaw, Skyclave Ravager', 'grakmaw'), ('Gran Pulse Ochu', 'ochu'), ('Gratuitous Violence', 'violence'), ('Green Goblin, Revenant', 'revenant'), ('Grim Reaper, Lethal Legionnaire', 'reaper'), ('Grond, the Gatebreaker', 'grond'), ('Gutsplitter Gang', 'gutsplitter'), ('Guy in the Chair', 'chair'), ('Gwenom, Remorseless', 'gwenom'), ('Haakon, Stromgald Scourge', 'haakon'), ('Gríma Wormtongue', 'grima')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm, _key in (('Goblin-town', 'goblin_town'), ('Great Hall of Starnheim', 'starnheim')):
    check(_nm + ' is read (' + _key + ')', ((getc(_nm).get('land_profile') or {}).get('hive') or {}).get(_key), getc(_nm).get('land_profile'))
for _nm, _field in (('Gargadon', 'suspend_n'), ('Gallia, Tragic Host', 'gallia_back'), ('Garland, Knight of Cornelia // Chaos, the Endless', 'chaos_back'), ('Gate Colossus', 'gate_top'), ('Glimpse the Cosmos', 'glimpse'), ('Granite Witness', 'faceup_tap'), ('Gollum, Patient Plotter', 'gollum_back'), ('Gollum the Abandoned', 'gollum_back'), ('Grim Repriser', 'repriser'), ('Group Project', 'convoke_back'), ('Glacial Dragonhunt', 'hunt'), ('Fractalize', 'waits'), ('Germinate Recruits', 'waits'), ('Get Out', 'waits'), ('Haakon, Stromgald Scourge', 'waits')):
    check(_nm + ' is read (' + _field + ')', getc(_nm).get(_field) is not None and getc(_nm).get(_field) is not False, getc(_nm).get(_field))
check('Gollum the Abandoned is no sacrifice outlet', not getc('Gollum the Abandoned')['profile']['outlet'], getc('Gollum the Abandoned')['profile']['outlet'])
_batch_d = [['Foraging Wickermaw', 'Formation Breaker', 'Forum Necroscribe', 'Fractalize', 'Frenzied Raider', 'From the Catacombs'], ['Future Sight', 'Fíli the Pathfinder', "G'raha Tia", "Galion, Elvenking's Butler", 'Gallia, Tragic Host', 'Gandalf, Friend of the Shire'], ['Gandalf, Wandering Wizard', 'Gargadon', 'Garland, Knight of Cornelia // Chaos, the Endless', 'Garruk, Veiled Butcher', 'Gate Colossus', 'Gathering of Darkness'], ['Gearbane Orangutan', 'Geothermal Kami', 'Germinate Recruits', 'Get Out', 'Ghost Vacuum', "Ghouls' Night Out"], ['Giant Cindermaw', 'Giant-Sized Flying Ant', 'Gilgamesh, Master-at-Arms', 'Ginger, Queen of Sweets', 'Glacial Dragonhunt', 'Glimmer Seeker'], ['Glimpse the Cosmos', 'Gloom Sower', 'Glorious Protector', 'Gluttonous Guest', 'Glóin the Mighty // Easy Pickings', 'Gnarlback Rhino'], ['Goblin Dark-Dwellers', 'Goblin Javelineer', 'Goblin-town', 'Gollum the Abandoned', 'Gollum, Patient Plotter', 'Gollum, Riddle Master'], ['Grakmaw, Skyclave Ravager', 'Gran Pulse Ochu', 'Granite Witness', 'Gratuitous Violence', 'Gravebreaker Lamia', 'Great Hall of Starnheim'], ['Green Goblin, Revenant', 'Grim Reaper, Lethal Legionnaire', 'Grim Repriser', 'Grist, the Hunger Tide', 'Grond, the Gatebreaker', 'Group Project'], ['Gríma Wormtongue', "Gríma, Saruman's Footman", 'Guardians of Koilos', 'Gurmag Nightwatch', 'Gutsplitter Gang', 'Guy in the Chair'], ['Gwenom, Remorseless', 'Haakon, Stromgald Scourge', 'Hapatra, the Desert Frost']]
for _seed in (1, 2, 3):
    for _extra in _batch_d:
        _p = peek([('Forest', 8), ('Plains', 6), ('Island', 6), ('Swamp', 6), ('Mountain', 6), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], "G'raha Tia", 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
# batch E: Haunt of the Dead Marshes to Kinscaer Sentry, and cards that turn over
from collections import Counter as _Counter
from brewlist import turn_clock as _tc
import inspect as _inspect, re as _re
_flags = {k for k, n in _Counter(k for _, k, _ in _tc._HIVE_FLAGS).items() if n > 1}
check('two different card rules never share a flag', _flags <= {'cast_charge', 'enter_charge', 'discard_play'}, _flags)
_enters = _Counter(k for _, eff in _tc._HIVE_ENTERS for k in eff)
check('two different entering rules never share a name', {k for k, n in _enters.items() if n > 1} <= {'metamorph', 'partner_with', 'awaken', 'tempt'}, _enters.most_common(8))
_coded = set(_re.findall(r'etb_special"\]\.(?:append|insert)\([^\n]*?"([a-z_0-9]+)":', _inspect.getsource(_tc)))
check('no entering rule reuses a name the reader sets itself', not (set(_enters) & _coded), set(_enters) & _coded)
for _nm, _key in (('Hawkeye, Master Marksman', 'arrows'), ('Hawkeye, Young Avenger', 'bow'), ('Hercules, Prince of Power', 'might_up'), ('Hemosymbic Mite', 'mite'), ("Heroes' Bane", 'bane'), ('Hexhaven Invigorator', 'invigorator'), ("Historian's Wisdom", 'wisdom'), ('Hoarding Dragon', 'hoard_back'), ('Honored Knight-Captain', 'knight_captain'), ('Hungering Puppetbeast', 'puppetbeast'), ('Insatiable Skittermaw', 'void_grow'), ('Kavaron Skywarden', 'void_grow'), ('Idol of False Gods', 'idol'), ('Ignis Scientia', 'recipe'), ('Imperial Recovery Unit', 'recovery'), ('Ingris Stingerquill', 'ingris'), ('Inside Source', 'inside'), ('Inspired Tethermage', 'tethermage'), ('Invisible Woman, Sue Storm', 'sue'), ('Iron Fist, Living Weapon', 'iron_fist'), ('Iron Lad, Diverging Destiny', 'iron_lad'), ('Ironheart, Clever Champion', 'ironheart'), ('Item Shopkeep', 'shopkeep'), ('Jaded Analyst', 'analyst'), ('Jenova, Ancient Calamity', 'jenova_draw'), ('Jessica Jones, Private Eye', 'jessica'), ('Jiang Yanggu, Alone', 'yanggu'), ('Jin Sakai, Ghost of Tsushima', 'jin'), ('Justice, Vance Astrovik', 'justice'), ('Kami of Transience', 'transience'), ('Kavaron Turbodrone', 'turbodrone'), ('Kinscaer Sentry', 'kinscaer')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm in ("Dion, Bahamut's Dominant // Bahamut, Warden of Light", 'Elesh Norn // The Argent Etchings', "Jill, Shiva's Dominant // Shiva, Warden of Ice", "Joshua, Phoenix's Dominant // Phoenix, Warden of Fire", 'Garland, Knight of Cornelia // Chaos, the Endless', "Azusa's Many Journeys // Likeness of the Seeker"):
    check(_nm + ' loads its back face', (getc(_nm).get('profile') or {}).get('back'), getc(_nm).get('profile'))
_phoenix = getc("Joshua, Phoenix's Dominant // Phoenix, Warden of Fire")['profile']['back']
check('Phoenix: two chapters of 2 damage to each opponent', [ch['profile']['drain'] for ch in _phoenix['chapters'][:2]] == [2, 2], _phoenix['chapters'])
for _nm, _n in (("Jill, Shiva's Dominant // Shiva, Warden of Ice", 3), ("Joshua, Phoenix's Dominant // Phoenix, Warden of Fire", 3), ('Terra, Magical Adept // Esper Terra', 4), ('Elesh Norn // The Argent Etchings', 3)):
    _ch = getc(_nm)['profile']['back']['chapters']
    check(_nm + ': every chapter of the back face does something or ends it', len(_ch) == _n and _ch[0] and _ch[1], _ch)
check('Hellcat comes back with no abilities but haste', getc('Hellcat, Undying Vigilante')['profile']['revive'].get('bare'), getc('Hellcat, Undying Vigilante')['profile']['revive'])
for _nm, _only in (('Heartwood Crafter // Soul Tether', {'ability'}), ('Hydraulic Helper', {'artifact', 'ability'})):
    check(_nm + ': its mana is restricted', getc(_nm).get('only') == frozenset(_only), (getc(_nm)['kind'], getc(_nm).get('only')))
check('Terra can turn over', getc('Terra, Magical Adept // Esper Terra')['dominant'], '')
_knights = [peek([('Plains', 66)], "Dion, Bahamut's Dominant // Bahamut, Warden of Light", 13, s) for s in (1, 2, 3)]
check('Dion turns into Bahamut and back: more than one Knight, grown by Wings of Light', all(sum(1 for c in r['creatures'] if 'Knight' in c[1] and c[2]) >= 2 and max(c[0] for c in r['creatures'] if c[2]) > 2 for r in _knights), [r['creatures'] for r in _knights])
_batch_e = [['Haunt of the Dead Marshes', 'Hawkeye, Master Marksman', 'Hawkeye, Young Avenger', 'Heartwood Crafter // Soul Tether', 'Hellcat, Undying Vigilante', 'Hemosymbic Mite'], ['Henzie "Toolbox" Torre', 'Hercules, Prince of Power', "Heroes' Bane", 'Hexhaven Invigorator', "Historian's Wisdom", 'Hoarding Dragon'], ['Hollowmurk Siege', 'Honor', 'Honored Knight-Captain', 'Hungering Puppetbeast', 'Hydraulic Helper', 'Hydro-Channeler'], ['Hymn of the Faller', 'Idol of False Gods', 'Ignis Scientia', 'Imperial Recovery Unit', 'Ingris Stingerquill', 'Inquisitive Glimmer'], ['Insatiable Skittermaw', 'Inside Source', 'Inspired Tethermage', 'Invisible Woman, Sue Storm', 'Iron Fist, Living Weapon', 'Iron Hills Blacksmith'], ['Iron Hills Stalwart', 'Iron Lad, Diverging Destiny', 'Ironheart, Clever Champion', 'Item Shopkeep', 'Izzet Charm', 'Jaded Analyst'], ['Jenova, Ancient Calamity', 'Jeskai Devotee', 'Jessica Jones, Private Eye', 'Jhoira, Weatherlight Corsair', 'Jiang Yanggu, Alone', "Jill, Shiva's Dominant // Shiva, Warden of Ice"], ['Jin Sakai, Ghost of Tsushima', "Joshua, Phoenix's Dominant // Phoenix, Warden of Fire", 'Jukai Preserver', 'Justice, Vance Astrovik', "K'un-Lun Warrior", 'Kami of Transience'], ["Kardur's Vicious Return", 'Kavaron Skywarden', 'Kavaron Turbodrone', 'Kazandu Stomper', "King Harald's Revenge", 'Kinscaer Sentry']]
for _seed in (1, 2, 3):
    for _extra in _batch_e:
        _p = peek([('Forest', 8), ('Plains', 6), ('Island', 6), ('Swamp', 6), ('Mountain', 6), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Ingris Stingerquill', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
# batch F: Kiora of Salt and Sand to Monastery Messenger
for _nm, _key in (('Kiora of Salt and Sand', 'kiora_swim'), ('Knight of Grace', 'grace'), ('Knight of Malice', 'malice'), ('Korlessa, Scale Singer', 'korlessa'), ('Korozda Guildmage', 'korozda'), ('Koth, the Geomancer', 'koth_land'), ('Krenko, Baron of Tin Street', 'krenko_scrap'), ('Laboratory Maniac', 'labman'), ("Last Light of Durin's Day", 'durin_quest'), ('Lavaleaper', 'lavaleaper'), ('Lazotep Chancellor', 'lazotep'), ('Leader, Super-Genius', 'leader_connive'), ('Leyline Phantom', 'phantom_home'), ('Lightless Evangel', 'evangel'), ('Likeness Looter', 'looter_copy'), ('Liliana the Repentant', 'liliana_mill'), ('Living Phone', 'phone'), ('Loki, God of Mischief', 'loki_draw'), ('Loot, the Anomaly', 'loot_sink'), ('Lord of the Nazgûl', 'nazgul'), ("Lozhan, Dragons' Legacy", 'lozhan'), ('Lt. Cmdr. Geordi La Forge', 'geordi'), ("Lullmage's Familiar", 'lullmage'), ('March from the Black Gate', 'march'), ('Mardu Siegebreaker', 'mardu_copies'), ('Massacre Girl, Most Wanted', 'massacre_grow'), ('Master of Barbs', 'barbs'), ('Mechan Shieldmate', 'shieldmate'), ('Mica, Reader of Ruins', 'mica'), ('Midnight Snack', 'snack'), ('Mind Meanderer', 'meanderer'), ('Mirkwood Meditator', 'meditator'), ('Misty Knight, Hero for Hire', 'misty')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm, _key in (('Maelstrom of the Spirit Dragon', 'maelstrom'), ("Maze's End", 'mazes_end'), ('Mirkwood', 'mirkwood_grow')):
    check(_nm + ' is read (' + _key + ')', ((getc(_nm).get('land_profile') or {}).get('hive') or {}).get(_key), getc(_nm).get('land_profile'))
for _nm, _field in (('Moment of Glory', 'glory'), ('Martial Coup', 'coup'), ('Lunarch Veteran // Luminous Phantom', 'disturb'), ("Mizzix's Mastery", 'overload_spells'), ('Massive Raid', 'waits'), ('Mission Briefing', 'waits'), ('Malakir Rebirth // Malakir Mire', 'protect')):
    check(_nm + ' is read (' + _field + ')', getc(_nm).get(_field), getc(_nm).get(_field))
check('Manifest Dread manifests', getc('Manifest Dread')['profile'] and getc('Manifest Dread')['profile']['tokens'], getc('Manifest Dread')['profile'])
check('The Leader does not draw just for being cast', getc('Leader, Super-Genius')['draw'] is None, getc('Leader, Super-Genius')['draw'])
_batch_f = [['Kiora of Salt and Sand', 'Kishla Trawlers', 'Knight of Grace', 'Knight of Malice', 'Korlessa, Scale Singer', 'Korozda Guildmage'], ['Koth, the Geomancer', "Kraven's Last Hunt", 'Krenko, Baron of Tin Street', 'Laboratory Maniac', 'Larval Scoutlander', "Last Light of Durin's Day"], ['Lavaleaper', 'Lazotep Chancellor', 'Leader, Super-Genius', 'Leyline Phantom', 'Lidless Gaze', 'Lightless Evangel'], ['Likeness Looter', 'Liliana the Repentant', 'Little Bear', 'Living Phone', 'Lluwen, Exchange Student // Pest Friend', 'Loki, God of Mischief'], ['Loot, the Anomaly', 'Lord of the Nazgûl', 'Lotuslight Dancers', "Lozhan, Dragons' Legacy", 'Lt. Cmdr. Geordi La Forge', "Lullmage's Familiar"], ['Maelstrom of the Spirit Dragon', 'Malakir Rebirth // Malakir Mire', 'Manifest Dread', 'Marang River Regent // Coil and Catch', 'March from the Black Gate', 'Mardu Siegebreaker'], ['Martial Coup', 'Masked Vandal', 'Mass Polymorph', 'Massacre Girl, Most Wanted', 'Massive Raid', 'Master of Barbs'], ["Maze's End", 'Mechan Shieldmate', 'Merciless Executioner', 'Mica, Reader of Ruins', "Michiko's Reign of Truth // Portrait of Michiko", 'Midnight Snack'], ['Mind Meanderer', 'Mirkwood', 'Mirkwood Meditator', "Mishra's Factory", 'Mission Briefing', 'Misty Knight, Hero for Hire'], ["Mizzix's Mastery", 'Moldering Gym // Weight Room', 'Moment of Glory', 'Moment of Reckoning', 'Monastery Messenger']]
for _seed in (1, 2, 3):
    for _extra in _batch_f:
        _p = peek([('Forest', 8), ('Plains', 6), ('Island', 6), ('Swamp', 6), ('Mountain', 6), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Lord of the Nazgûl', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
_evangel = [peek([('Swamp', 34), ('Merciless Executioner', 16), ('Lightless Evangel', 16)], 'Lightless Evangel', 10, s) for s in (1, 2, 3)]
check('Lightless Evangel grows when a creature is sacrificed (Merciless Executioner)', any(c[0] > 2 for r in _evangel for c in r['creatures'] if 'Vampire' in c[1]), [r['creatures'] for r in _evangel])
# batch G: Moria Scavenger to Ponder
for _nm, _key in (('Moria Scavenger', 'moria'), ('Mushroom Watchdogs', 'watchdogs'), ('Nanoform Sentinel', 'nanoform'), ('Need for Speed', 'need_speed'), ('Nezumi Bladeblesser', 'bless_touch'), ('Niko, Light of Hope', 'niko_shards'),
                  ('Nissa, Leyline Tamer', 'nissa_land'), ('Ob Nixilis, Captive Kingpin', 'nixilis_ping'), ('Oblivious Bookworm', 'bookworm'), ('Obstinate Gargoyle', 'gargoyle'),
                  ('Ogre Jailbreaker', 'gate_break'), ('Old-Growth Troll', 'troll'), ('Omnath, Locus of the Void', 'omnath_bank'), ('Omnipresence', 'omnipresence'), ('Orah, Skyclave Hierophant', 'orah'),
                  ('Orcrist, Goblin-cleaver', 'orcrist'), ('Ordeal of Nylea', 'ordeal_lands'), ('Ori, Keeper of Songs', 'ori'), ('Orvar, the All-Form', 'orvar'), ('Osseous Sticktwister', 'sticktwister'), ('Pack Rat', 'pack_rat'),
                  ('Papercraft Decoy', 'decoy_leaves'), ('Part in Friendship', 'friendship'), ('Pearl-Ear, Imperial Advisor', 'pearl_cost'), ('Pelargir Survivor', 'pelargir'), ('Perforating Artist', 'perforate'),
                  ('Phial of Galadriel', 'phial_draw'), ('Phoenix Down', 'phoenix_down'), ('Pia, Determined Rebuilder', 'pia_pump'), ('Pixie Guide', 'pixie'), ('Overlord of the Balemurk', 'balemurk')):
    check(_nm + ' is read (' + _key + ')', _hive(_nm).get(_key), _hive(_nm))
for _nm, _field in (('Moss-Pit Skeleton', 'mosspit'), ('Painful Truths', 'truths'), ('Plunder the Trollshaws', 'plunder'), ('Plasma Bolt', 'void_burn'), ('Photon Blast Barrage', 'barrage_copies'), ('Naga Fleshcrafter', 'copy_all'),
                    ('Overwhelming Stampede', 'waits'), ('Panther Pounce', 'waits'), ("Pippin's Bravery", 'waits'), ('Perfected Theory', 'waits'), ('Occult Epiphany', 'waits'), ('Peer Past the Veil', 'waits'), ('Plumb the Forbidden', 'waits')):
    check(_nm + ' is read (' + _field + ')', getc(_nm).get(_field), getc(_nm).get(_field))
for _nm in ('Murasa Sproutling', 'Nullpriest of Oblivion', 'Myriad Construct'):
    check(_nm + ' has a kicked version that does something', [v.get('variant') for v in getc(_nm).get('variants') or ()] == ['kick'], getc(_nm).get('variants'))
for _nm in ('Overlord of the Balemurk', 'Overlord of the Mistmoors'):
    _v = [v for v in getc(_nm).get('variants') or () if v.get('variant') == 'impend']
    check(_nm + ' can be cast for its impending cost, not yet a creature', _v and not _v[0]['profile']['creature'] and _v[0]['profile']['impending'][0] >= 4, _v and _v[0]['profile'].get('impending'))
_ring = [[k for x in ch['profile']['etb_special'] for k, v in x.items() if v and str(k).startswith('ring_') and k != 'ring_bearer'] for ch in getc('One Ring to Rule Them All')['profile']['chapters']]
check('Nine-Lives Familiar comes back eight times', (getc('Nine-Lives Familiar')['profile']['revive'] or {}).get('times') == 8, getc('Nine-Lives Familiar')['profile']['revive'])
check('One Ring to Rule Them All plays all three chapters', _ring == [['ring_one'], ['ring_two'], ['ring_three']], _ring)
_mace = getc('Nazgûl Battle-Mace')['profile']['equipment']
check('Nazgûl Battle-Mace is an Equipment with annihilator', _mace and 'annihilator 1' in _mace['kw'], _mace)
_arms = [peek([("Paladin's Arms", 20), ('Plains', 40)], 'Isamaru, Hound of Konda', 4, s) for s in (1, 2, 3)]
check("Paladin's Arms arrives on its Hero (job select)", any(c[0] == 3 for r in _arms for c in r['creatures'] if 'Hero' in c[1]), [r['creatures'] for r in _arms])
_batch_g = [['Moria Scavenger', 'Moss-Pit Skeleton', 'Murasa Sproutling', 'Mushroom Watchdogs', 'Myriad Construct', 'Mysterio, Master of Illusion'],
            ['Naga Fleshcrafter', 'Nanoform Sentinel', 'Nazgûl Battle-Mace', 'Need for Speed', 'Nezumi Bladeblesser', 'Night Nurse, Healer of Heroes'],
            ['Niko, Light of Hope', 'Nine-Lives Familiar', 'Nissa, Leyline Tamer', 'Nullpriest of Oblivion', 'Ob Nixilis, Captive Kingpin', 'Oblivious Bookworm'],
            ['Obstinate Gargoyle', 'Occult Epiphany', 'Ogre Jailbreaker', 'Old-Growth Educator', 'Old-Growth Troll', 'Omnath, Locus of the Void'],
            ['Omnipresence', 'One Ring to Rule Them All', 'Orah, Skyclave Hierophant', 'Orcrist, Goblin-cleaver', 'Ordeal of Nylea', 'Ori, Keeper of Songs'],
            ['Orvar, the All-Form', 'Osseous Sticktwister', 'Overlord of the Balemurk', 'Overlord of the Mistmoors', 'Overwhelming Stampede', 'Pack Rat'],
            ['Painful Truths', "Paladin's Arms", 'Panther Pounce', 'Papercraft Decoy', 'Part in Friendship', 'Past in Flames'],
            ['Pearl-Ear, Imperial Advisor', 'Peer Past the Veil', 'Pelargir Survivor', 'Perfected Theory', 'Perforating Artist', 'Phial of Galadriel'],
            ['Phoenix Down', 'Photon Blast Barrage', 'Pia, Determined Rebuilder', "Pippin's Bravery", 'Pixie Guide', 'Plaguecrafter'],
            ['Plasma Bolt', 'Plumb the Forbidden', 'Plunder the Trollshaws', 'Ponder']]
for _seed in (1, 2, 3):
    for _extra in _batch_g:
        _p = peek([('Forest', 8), ('Plains', 6), ('Island', 6), ('Swamp', 6), ('Mountain', 6), ('Sol Ring', 3), ('Mind Stone', 3)] + [(n, 6) for n in _extra], 'Lord of the Nazgûl', 13, _seed)
        check('a game with ' + _extra[0] + ' plays through', _p is not None, _p)
# batch H: Port of Karfell to Roving Actuator
for _nm, _key in (("Potioner's Trove", 'trove'), ('Powerful Broker', 'broker'), ('Predator Ooze', 'ooze'), ('Proctor of Potential', 'proctor_back'), ('PuPu UFO', 'ufo_towns'), ("Pyromancer's Goggles", 'goggles'), ('Quicksilver, Brash Blur', 'quick_up'), ('Quina, Qu Gourmet', 'quina_frog'), ("Raiders' Karve", 'karve'), ('Rakdos, Lord of Riots', 'rakdos_gate'), ('Ramos, Dragon Engine', 'ramos'), ('Rankle, Master of Pranks', 'rankle'), ('Raphael, the Nightwatcher', 'raphael'), ('Raubahn, Bull of Ala Mhigo', 'raubahn'), ('Ravenous Amulet', 'soul_burst'), ('Raving Visionary', 'visionary'), ('Razorkin Needlehead', 'needlehead'), ('Red Hulk', 'red_hulk'), ("Red Mage's Rapier", 'rapier'), ('Relic Vial', 'relic_vial'), ('Reptil, Dinomorpher', 'bronto'), ('Rescue Girl, First Responder', 'rescue'), ('Reverberating Summons', 'summons'), ('Ride the Shoopuf', 'shoopuf'), ('Riku of Many Paths', 'riku'), ('Rip, Spawn Hunter', 'rip'), ('Ronin, Shadow Stalker', 'ronin_mana'), ('Rooftop Storm', 'rooftop')):
    check(_nm + " is read (" + _key + ")", _hive(_nm).get(_key), _hive(_nm))
for _nm, _field in (("Prishe's Wanderings", 'ramp_counter'), ('Quandrix Charm', 'waits'), ('Rain of Filth', 'waits'), ('Raphael, the Nightwatcher', 'sneak_cost'), ('Recursive Recruitment', 'recruit_cadets'), ('Retrieve the Esper', 'esper_two'), ('Reprocess', 'waits'), ('Restoration Magic', 'waits'), ('Return to the Ranks', 'waits'), ('Ringwraiths', 'tempt_home'), ('Rise of the Deathbringer', 'waits'), ("Roamer's Routine", 'harmonize_ramp'), ('Rite of Renewal', 'shuffle_back'), ('Pull Through the Weft', 'regrow_lands')):
    check(_nm + " is read (" + _field + ")", getc(_nm).get(_field), getc(_nm).get(_field))
for _nm, _key in (('Practiced Scrollsmith', 'scrollsmith'), ('Predictive Preparations', 'two_counters'), ('Primal Witchstalker', 'witchstalker'), ('Puppet Crafting', 'puppet'), ('Quiet Speculation', 'speculation'), ('Quistis Trepe', 'quistis'), ("Relm's Sketching", 'sketch'), ('Resistance Is Futile', 'futile'), ('Rewrite Regrets', 'regrets'), ('Riddles in the Dark', 'riddles'), ('Roaring Furnace // Steaming Sauna', 'furnace'), ('Roving Actuator', 'actuator')):
    _c = getc(_nm)
    check(_nm + " is read (" + _key + ")", any(x.get(_key) for x in (_c.get("profile") or _c.get("body_profile") or {}).get("etb_special", ())), _c.get("profile"))
for _nm, _key in (("Port of Karfell", "karfell"), ("Riptide Laboratory", "riptide")):
    check(_nm + " is read (" + _key + ")", ((getc(_nm).get("land_profile") or {}).get("hive") or {}).get(_key), getc(_nm).get("land_profile"))
_roads = [sorted(k for x in ch["profile"]["etb_special"] for k, v in x.items() if v and str(k).startswith("roads_")) for ch in getc("Roads Go Ever, Ever On")["profile"]["chapters"] if ch]
check("Roads Go Ever, Ever On plays every chapter", _roads == [["roads_search"], ["roads_back"], ["roads_back"], ["roads_march"]], _roads)
_batch_h = [['Port of Karfell', "Potioner's Trove", 'Powerful Broker', 'Practiced Scrollsmith', 'Predator Ooze', 'Predictive Preparations'], ['Primal Witchstalker', "Prishe's Wanderings", 'Proctor of Potential', 'Proft, Sinister Mastermind', 'PuPu UFO', 'Pull Through the Weft'], ['Puppet Crafting', "Pyromancer's Goggles", 'Quandrix Charm', 'Quicksilver, Brash Blur', 'Quiet Speculation', 'Quina, Qu Gourmet'], ['Quistis Trepe', 'Ragavan, Nimble Pilferer', "Raiders' Karve", 'Rain of Filth', 'Rakdos, Lord of Riots', 'Ramos, Dragon Engine'], ['Rampaging War Mammoth', 'Rankle, Master of Pranks', 'Raphael, the Nightwatcher', 'Raubahn, Bull of Ala Mhigo', 'Ravenous Amulet', 'Raving Visionary'], ['Razorkin Needlehead', 'Recursive Recruitment', 'Red Hulk', "Red Mage's Rapier", 'Relic Vial', "Relm's Sketching"], ['Reprocess', 'Reptil, Dinomorpher', 'Rescue Girl, First Responder', 'Resistance Is Futile', 'Restoration Magic', 'Retrieve the Esper'], ['Return to the Ranks', 'Reverberating Summons', 'Rewrite Regrets', 'Riddles in the Dark', 'Ride the Shoopuf', 'Riku of Many Paths'], ['Ringwraiths', 'Rip, Spawn Hunter', 'Riptide Laboratory', 'Rise of the Deathbringer', 'Rite of Renewal', 'Roads Go Ever, Ever On'], ["Roamer's Routine", 'Roaring Furnace // Steaming Sauna', 'Ronin, Shadow Stalker', 'Rooftop Storm', 'Rootwise Survivor', 'Roving Actuator']]
for _seed in (1, 2, 3):
    for _extra in _batch_h:
        _p = peek([("Forest", 8), ("Plains", 6), ("Island", 6), ("Swamp", 6), ("Mountain", 6), ("Sol Ring", 3), ("Mind Stone", 3)] + [(n, 6) for n in _extra], "Lord of the Nazgûl", 13, _seed)
        check("a game with " + _extra[0] + " plays through", _p is not None, _p)
_frog = [peek([("Mountain", 20), ("Forest", 20), ("Quina, Qu Gourmet", 12), ("Dragon Fodder", 12)], "Isamaru, Hound of Konda", 8, s) for s in (1, 2, 3, 4, 5)]
check("Quina adds a Frog to other tokens", any("Frog" in c[1] for r in _frog for c in r["creatures"]), [r["creatures"] for r in _frog])
_riot = [peek([("Swamp", 20), ("Mountain", 20), ("Walking Corpse", 20)], "Rakdos, Lord of Riots", 10, s) for s in (1, 2, 3)]
check("Rakdos, Lord of Riots is cast once an opponent has lost life", any("Demon" in c[1] for r in _riot for c in r["creatures"]), [r["creatures"] for r in _riot])
# batch I: Rune of Sustenance to Spectacular Tactics
for _nm, _key in (('Rune of Sustenance', 'rune_life'), ('Ruthless Technomancer', 'techno_raise'), ('Sai, Master Thopterist', 'sai_draw'), ('Savage Ventmaw', 'ventmaw'), ('Saw', 'saw'), ('Sawblade Skinripper', 'skinripper'), ('Scaled Nurturer', 'nurturer'), ("Scavenger's Talent", 'talent'), ('Scientist Supreme of A.I.M.', 'scientist'), ('Scrapyard Steelbreaker', 'steelbreaker'), ('Sculptor of Winter', 'sculptor'), ('Scute Swarm', 'scute'), ('Seedship Broodtender', 'broodtender'), ('Serah Farron // Crystallized Serah', 'serah'), ('Shadow, Mysterious Assassin', 'throw'), ('Shadowfax, Lord of Horses', 'shadowfax'), ('Shang-Chi, Master of Kung Fu', 'shang'), ('Shiny Impetus', 'impetus'), ("Shirei, Shizo's Caretaker", 'shirei'), ('Shortcut Seeker', 'seeker'), ('Shriek, Treblemaker', 'shriek'), ("Shuri's Fabricator", 'fabricator'), ('Sidequest: Catch a Fish // Cooking Campsite', 'fish'), ('Siege Zombie', 'siege_zombie'), ("Skyblade's Boon", 'skyblade'), ('Smaug, Wicked Worm', 'smaug'), ('Snowmelt Stag', 'stag'), ('Solitary Cell', 'cell'), ('Sonic the Hedgehog', 'sonic'), ("Sin, Spira's Punishment", 'sin')):
    check(_nm + " is read (" + _key + ")", _hive(_nm).get(_key), _hive(_nm))
for _nm, _field in (('Sagu Pummeler', 'renew'), ('Scavenged Brawler', 'renew'), ("Sarkhan's Resolve", 'waits'), ('Self-Destruct', 'waits'), ('Shields Up!', 'waits'), ('Snakeskin Veil', 'waits'), ('Slip Out the Back', 'waits'), ('Spectacular Tactics', 'waits'), ("Shambling Cie'th", 'cieth'), ('Silvan Reveler', 'reveler'), ('Scrounge for Eternity', 'toll')):
    check(_nm + " is read (" + _field + ")", getc(_nm).get(_field), getc(_nm).get(_field))
for _nm, _key in (('Ruthless Technomancer', 'technomancer'), ('Samwise the Stouthearted', 'samwise'), ('Scour for Scrap', 'scour'), ('Seize the Storm', 'storm_elemental'), ('Selfcraft Mechan', 'selfcraft'), ('Shimmerwilds Growth', 'shimmer'), ('Sin, Unending Cataclysm', 'cataclysm'), ('Slime Against Humanity', 'slime'), ('Songcrafter Mage', 'songcraft'), ("Sorceress's Schemes", 'schemes'), ('Specimen Freighter', 'freighter')):
    _c = getc(_nm)
    check(_nm + " is read (" + _key + ")", any(x.get(_key) for x in (_c.get("profile") or _c.get("body_profile") or {}).get("etb_special", ())), _c.get("profile"))
check("Sagu Pummeler renews two counters", getc("Sagu Pummeler")["renew"]["counters"] == 2, getc("Sagu Pummeler")["renew"])
check("Scavenged Brawler renews four counters and its keywords", getc("Scavenged Brawler")["renew"]["counters"] == 4 and "lifelink" in getc("Scavenged Brawler")["renew"]["kw"], getc("Scavenged Brawler")["renew"])
_kat = getc("Samurai's Katana")["profile"]["equipment"]
check("Samurai's Katana gives trample, haste and +2/+2 and costs 5 to equip", "trample" in _kat["kw"] and _kat["haste"] and _kat["bonus"] == 2 and _kat["equip"] == 5, _kat)
_batch_i = [['Rune of Sustenance', 'Rust Scarab', 'Ruthless Technomancer', 'Sagu Pummeler', 'Sai, Master Thopterist', "Samurai's Katana"], ['Samwise the Stouthearted', "Sarkhan's Resolve", "Saruman's Trickery", 'Savage Ventmaw', 'Saw', 'Sawblade Skinripper'], ['Scaled Nurturer', 'Scatter Arc', 'Scavenged Brawler', "Scavenger's Talent", 'Scientist Supreme of A.I.M.', 'Scour for Scrap'], ['Scrapyard Steelbreaker', 'Scrounge for Eternity', 'Sculptor of Winter', 'Scute Swarm', 'Seedship Broodtender', 'Seize the Storm'], ['Self-Destruct', 'Selfcraft Mechan', 'Sepulchral Primordial', 'Serah Farron // Crystallized Serah', 'Shadow, Mysterious Assassin', 'Shadowfax, Lord of Horses'], ["Shambling Cie'th", 'Shang-Chi, Master of Kung Fu', 'Shelob, Dread Weaver', 'Shields Up!', 'Shimmerwilds Growth', 'Shiny Impetus'], ["Shirei, Shizo's Caretaker", 'Shortcut Seeker', 'Shriek, Treblemaker', "Shuri's Fabricator", 'Sidequest: Catch a Fish // Cooking Campsite', 'Siege Zombie'], ['Silvan Reveler', "Sin, Spira's Punishment", 'Sin, Unending Cataclysm', "Skyblade's Boon", 'Slime Against Humanity', 'Slip Out the Back'], ['Sliver Overlord', 'Smaug, Wicked Worm', 'Sméagol, Helpful Guide', 'Snakeskin Veil', 'Snowmelt Stag', 'Solitary Cell'], ['Songcrafter Mage', 'Sonic the Hedgehog', "Sorceress's Schemes", 'Sowing Mycospawn', 'Specimen Freighter', 'Spectacular Tactics']]
for _seed in (1, 2, 3):
    for _extra in _batch_i:
        _p = peek([("Forest", 8), ("Plains", 6), ("Island", 6), ("Swamp", 6), ("Mountain", 6), ("Sol Ring", 3), ("Mind Stone", 3)] + [(n, 6) for n in _extra], "Lord of the Nazgûl", 13, _seed)
        check("a game with " + _extra[0] + " plays through", _p is not None, _p)
_scute = [peek([("Forest", 44), ("Scute Swarm", 16)], "Isamaru, Hound of Konda", 10, s) for s in (1, 2, 3)]
check("Scute Swarm copies itself with six lands", any(sum(1 for c in r["creatures"] if "Insect" in c[1]) >= 4 for r in _scute), [r["creatures"] for r in _scute])
print('FAILURES:', fails or 'none')
