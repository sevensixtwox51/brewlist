import os, sys, random
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# Urza's {5}: whatever comes off the library is played for free, the way it would be from hand
spied = instrumented(swap=('        cast_card = card\n', '        cast_card = card\n        if card.get("free"): PEEK.setdefault("freed", []).append(card.get("name"))\n'))
pool = ['Divination', 'Worn Powerstone', 'Rampant Growth', 'Diabolic Tutor', 'Shivan Dragon', 'Colossal Dreadmaw']
deck = [('Island', 45), *((n, 9) for n in pool)]
freed, lands_from_exile, stuck = set(), 0, 0
for seed in range(150):
    got = peek(deck, 'Urza, Lord High Artificer', 12, seed, None, spied)
    freed.update(got.get('freed', []))
for name in pool:
    check(f'Urza casts {name} from exile', name in freed, sorted(freed))
spied = instrumented(swap=('                for land in table.play_given(card, turn):\n', '                for land in table.play_given(card, turn):\n                    PEEK["lands_free"] = PEEK.get("lands_free", 0) + 1\n'))
played = sum(peek([('Island', 20), ('Worn Powerstone', 40), ('Island', 0)], 'Urza, Lord High Artificer', 14, seed, None, spied).get('lands_free', 0) for seed in range(150))
check('an exiled land is played when a land drop is left', played > 0, played)
# the Dune cards
def flags(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    card = next(x for x in deck if x['name'] == name)
    return (card.get('profile') or card.get('body_profile') or card.get('land_profile') or {}).get('hive', {})
for name, key in (('Chani, Blade of Sietch Tabr', 'chani'), ("Muad'Dib, Prophet Foretold", 'muaddib'), ("Muad'Dib, Prophet Foretold", 'muaddib_mill'),
                  ('Reverend Mother Jessica', 'reverend_mother_jessica'), ('Endless Sands', 'sands'), ('Endless Sands', 'sands_back')):
    check(f'{name}: {key} is read', bool(flags(name).get(key)), flags(name))

def words(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)['profile']['keywords']
check('Jessica: two prowess', 'prowess2' in words('Reverend Mother Jessica'), words('Reverend Mother Jessica'))
for name in ('Elementalist Adept', 'Kree Commandos', 'Crimson Operative'):
    check(f'{name}: one prowess is one', 'prowess2' not in words(name), words(name))
def most(deck, lead, turns, key, spy, seeds=120):
    return sum(key(peek(deck, lead, turns, seed, None, spy)) for seed in range(seeds))

spied = instrumented(swap=('                add_counters(target, 1)\n                if desert:\n', '                add_counters(target, 1)\n                PEEK[desert] = PEEK.get(desert, 0) + 1\n                if desert:\n'))
for land, desert in (('Desert', True), ('Forest', False)):
    hits = most([(land, 25), ('Mountain', 10), ('Forest', 10), ('Grizzly Bears', 20)], 'Chani, Blade of Sietch Tabr', 10, lambda g: g.get(desert, 0), spied)
    check(f'Chani: a {land} entering puts a counter on a creature', hits > 0, hits)
lands = [('Mountain', 20), ('Forest', 20)]
with_sand = total([*lands, ('Desert', 12), ('Grizzly Bears', 30)], 'Chani, Blade of Sietch Tabr')
without = total([*lands, ('Plains', 12), ('Grizzly Bears', 30)], 'Chani, Blade of Sietch Tabr')
check('Chani: Deserts give haste, so the table dies no later', with_sand <= without, (with_sand, without))

spied = instrumented(swap=('            deal_each(resolve(c, turn))\n            for _ in range(copies):', '            PEEK["cast"] = PEEK.get("cast", []) + [c["name"]]\n            deal_each(resolve(c, turn))\n            for _ in range(copies):'))
spells = [('Night\'s Whisper', 8), ('Sol Ring', 2), ('Divination', 8), ('Grizzly Bears', 14), ('Shock', 10)]
got = peek([('Island', 14), ('Forest', 14), ('Mountain', 14), *spells], "Muad'Dib, Prophet Foretold", 12, 3)
check('Muad\'Dib: the landfall mill fills the graveyard', len(got['yard']) >= 3, got['yard'])
spied = instrumented(swap=('            while table.library and table.library[0].get("kind") != "land" and (paid', '            PEEK["top"] = PEEK.get("top", 0) + 1\n            while table.library and table.library[0].get("kind") != "land" and (paid'))
hits = most([('Island', 14), ('Forest', 14), ('Mountain', 14), *spells], "Muad'Dib, Prophet Foretold", 12, lambda g: g.get('top', 0), spied)
check("Muad'Dib: with delirium the top card is played", hits > 0, hits)

jess = instrumented(swap=('                    held_down(turn, 1)\n            for perm in hive("training")', '                    held_down(turn, 1)\n                    PEEK["tapped"] = PEEK.get("tapped", 0) + 1\n            for perm in hive("training")'))
t.BLOCKS = jess['BLOCKS'] = True
hits = most([('Island', 16), ('Mountain', 16), ('Plains', 16), ('Shock', 25), ('Glorious Anthem', 15)], 'Reverend Mother Jessica', 12, lambda g: g.get('tapped', 0), jess)
check('Jessica: attacking taps a smaller blocker', hits > 0, hits)
t.BLOCKS = False

sand = instrumented(swap=('        used_this_turn.add("sands")\n', '        used_this_turn.add("sands")\n        PEEK["sands"] = PEEK.get("sands", 0) + 1\n'))
t_ = [('Desert', 25), ('Island', 20), ('Endless Sands', 12), ('Mulldrifter', 25)]
hits = sum(peek(t_, 'Kenrith, the Returned King', 12, seed, {'spot': 0.8}, sand).get('sands', 0) for seed in range(120))
check('Endless Sands: a creature goes into the sands', hits > 0, hits)

t.BLOCKS = True
def fired(marker, at, deck, lead, scenario=None, seeds=120, turns=12, indent=None):
    spy = instrumented(swap=(marker, at))
    spy['BLOCKS'] = True
    return sum(peek(deck, lead, turns, seed, scenario, spy).get('hit', 0) for seed in range(seeds))
def mark(line):  # a line of the game, with a note added under it
    ind = len(line) - len(line.lstrip(' '))
    return (line + '\n', line + '\n' + ' ' * ind + 'PEEK["hit"] = PEEK.get("hit", 0) + 1\n')
base = [('Island', 14), ('Swamp', 14), ('Mountain', 14)]
check('Shaddam: a creature of theirs is destroyed at the end step',
      fired(*mark('                held_down(turn, 1)\n                creature_died(one_of_theirs(turn), turn, death_watchers(), theirs=True)'.split('\n')[1]), [*base, ('Sol Ring', 10)], 'Padishah Emperor Shaddam IV') > 0, '')
check('Mohiam: the exiled cards cost life', fired(*mark('                    deal_one(int(top.get("mv") or 0))'), [*base, ('Divination', 20)], 'Mohiam, Imperial Truthsayer') > 0, '')
drawing = '        for _ in hive("harkonnen"):\n            table.draw(1)\n'
base_w = [*base, ('Plains', 14)]
check('Baron: the sacrifice draws a card', fired(drawing, drawing + '            PEEK["hit"] = PEEK.get("hit", 0) + 1\n',
      [*base_w, ('Sol Ring', 5), ('Isamaru, Hound of Konda', 25)], 'Baron Vladimir Harkonnen') > 0, '')
t.BLOCKS = False
back = instrumented(swap=('            back, in_the_sands[:] = in_the_sands[:], []\n', '            back, in_the_sands[:] = in_the_sands[:], []\n            PEEK["back"] = PEEK.get("back", 0) + len(back)\n'))
hits = sum(peek(t_, 'Kenrith, the Returned King', 12, seed, {'spot': 0.8}, back).get('back', 0) for seed in range(200))
check('Endless Sands: and comes back out of them', hits > 0, hits)
# the rest of the list: each ability in full
def runs(line, deck, lead, seeds=120, turns=12, scenario=None):
    """How often a line of the game is reached."""
    ind = ' ' * (len(line) - len(line.lstrip(' ')))
    spy = instrumented(swap=(line + '\n', ind + 'PEEK["hit"] = PEEK.get("hit", 0) + 1\n' + line + '\n'))
    return sum(peek(deck, lead, turns, seed, scenario, spy).get('hit', 0) for seed in range(seeds))
rgw = [('Mountain', 12), ('Forest', 14), ('Plains', 14)]
got = [p for seed in range(60) for p, kinds, *_ in peek([*rgw, ('Colossal Dreadmaw', 20)], 'Kudo, King Among Bears', 9, seed)['creatures']]
check('Kudo: waits rather than shrink bigger creatures', got and max(got) >= 6, sorted(set(got)))
sizes = [p for seed in range(60) for p, kinds, *_ in peek([*rgw, ('Kudo, King Among Bears', 20), ('Elvish Visionary', 25)], 'Kenrith, the Returned King', 9, seed)['creatures']]
check('Kudo: the others are 2/2 outside combat too', 2 in sizes, sorted(set(sizes)))
check('Hydra Trainer: counts counters', runs('                    size = counters_out()', [*rgw, ('Grizzly Bears', 20), ('Travel Preparations', 15)], 'Hydra Trainer') > 0, '')
check('Phelia: what she exiles comes back', runs('            deal_each(resolve({**card, "profile": profile}, turn))', [*rgw, ('Island', 10), ('Elvish Visionary', 30)], 'Phelia, Exuberant Shepherd') > 0, '')
check("Sevinne's: from the graveyard it is copied", runs('                return_to_play(twin, turn)', [*rgw, ("Sevinne's Reclamation", 14), ('Faithless Looting', 14), ('Elvish Visionary', 20)], 'Kenrith, the Returned King') > 0, '')
spew = [*rgw, ('Swamp', 10), ('Chaos Spewer', 20), ('Grizzly Bears', 10)]
check('Chaos Spewer: pays when mana is spare', runs('                    sources, spew_paid[0] = extra, True', spew, 'Kenrith, the Returned King') > 0, '')
check('Chaos Spewer: blights when it is not', runs('                blight(a["spew_price"], source)', spew, 'Kenrith, the Returned King') > 0, '')
check('Fowlknight: Kithkin get first strike', runs('                    c["lent_first_strike"] = True', [*rgw, ('Gallant Fowlknight', 30)], 'Kenrith, the Returned King') > 0, '')
slivers = [*rgw, ('Swamp', 8), ('Island', 8), ('Muscle Sliver', 20)]
check('Thrumming Hivepool: Slivers have double strike', runs('                        c["ds"] = c["lent_ds"] = True', [*slivers, ('Thrumming Hivepool', 12)], 'Sliver Overlord', turns=14) > 0, '')
check('Ring of Thune: a counter at the upkeep', runs('                    add_counters(item["on"], 1)', [*rgw, ('Ring of Thune', 20), ('Savannah Lions', 25)], 'Kenrith, the Returned King') > 0, '')
check('Stingcaster: casts from the graveyard as it arrives', runs('                on_spell_cast(found, turn)', [*rgw, ('Island', 12), ('Stingcaster Mage', 15), ("Night's Whisper", 20), ('Swamp', 12)], 'Kenrith, the Returned King') > 0, '')
vision = [*rgw, ('Vision of Love', 18), ('Sol Ring', 8), ('Grizzly Bears', 20)]
check('Vision of Love: an artifact can pay for it', runs('            give_up_land(rock, turn)', vision, 'Kenrith, the Returned King') + runs('            gave_up(turn, token=True, clue=was_clue)', vision, 'Kenrith, the Returned King') + runs('        if table.hand and discard(1):', vision, 'Kenrith, the Returned King') > 0, '')
# the batch K readings, checked against their text
def total_hits(line, note, deck, lead, seeds=120, turns=12):
    ind = ' ' * (len(line) - len(line.lstrip(' ')))
    spy = instrumented(swap=(line + '\n', ind + note + '\n' + line + '\n'))
    return [peek(deck, lead, turns, seed, None, spy).get('hit', 0) for seed in range(seeds)]
ur = [('Island', 14), ('Mountain', 14), ('Forest', 12)]
once = total_hits('                add_counters(body, spare)', 'PEEK["hit"] = PEEK.get("hit", 0) + 1', [*ur, ('Grizzly Bears', 20)], 'Stature, Size Shifter', turns=14)
check('Stature: the power-up is used, and only once', max(once) == 1, (max(once), sum(once)))
got = total_hits('            castable.extend(h for h in table.hand if (h.get("until") == turn or h.get("exiled_now") == turn) and h.get("profile") and not any(h is x for x in castable))', 'PEEK["hit"] = PEEK.get("hit", 0) + int(bool(c.get("glimpsed")))', [*ur, ('Glimpse the Impossible', 14), ('Grizzly Bears', 25)], 'Kenrith, the Returned King')
check('Glimpse the Impossible: the exiled cards are cast that turn', sum(got) > 0, sum(got))
check('Teach by Example: a spell is copied', runs('            teach_turn[0] = None', [*ur, ('Teach by Example', 15), ("Night's Whisper", 20), ('Shock', 10), ('Swamp', 12)], 'Kenrith, the Returned King') > 0, '')
t.BLOCKS = True
spy_b = instrumented(swap=('        creature_died(dead, turn_now, death_watchers(), theirs=True)\n', '        PEEK["hit"] = PEEK.get("hit", 0) + 1\n        creature_died(dead, turn_now, death_watchers(), theirs=True)\n'))
spy_b['BLOCKS'] = True
check('Patron of the Vein: a creature of theirs dies as it enters', sum(peek([('Swamp', 30), ('Island', 10), ('Patron of the Vein', 20)], 'Kenrith, the Returned King', 12, seed, None, spy_b).get('hit', 0) for seed in range(120)) > 0, '')
t.BLOCKS = False
check('Bloodsoaked Insight: their cards are yours to play', runs('                    table.hand.append({**rng.choice(deck), "until": turn + 1, "pips": {}})', [('Swamp', 20), ('Mountain', 20), ('Bloodsoaked Insight // Sanguine Morass', 20), ('Shock', 20)], 'Kenrith, the Returned King', turns=14) > 0, '')
check('The Master of Lake-town: life lost is milled', runs('            foe_yard[0] += max(0, table_damage - theirs_at_start)', [('Swamp', 40), ('Walking Corpse', 20)], 'The Master of Lake-town') > 0, '')
# the gap cards the decks use, in full
def seen(line, deck, lead, seeds=150, turns=14, blocks=False):
    ind = ' ' * (len(line) - len(line.lstrip(' ')))
    spy = instrumented(swap=(line + '\n', ind + 'PEEK["hit"] = PEEK.get("hit", 0) + 1\n' + line + '\n'))
    spy['BLOCKS'] = blocks
    return sum(peek(deck, lead, turns, seed, None, spy).get('hit', 0) for seed in range(seeds))
lead = 'Kenrith, the Returned King'
br = [('Swamp', 20), ('Mountain', 20)]
check('Tablet of Discovery: two mana for instants and sorceries', any(c.get('extra_only') for c in prep([('Mountain', 30), ('Tablet of Discovery', 30)], lead)[0]))
check('Black Gate: a creature gets past blockers', seen('                max(options, key=power_of)["evaded"] = turn', [('Swamp', 30), ('The Black Gate', 25), ('Grizzly Bears', 25), ('Walking Corpse', 10)], lead, blocks=True) > 0, '')
check('Susur Secundi: the draw happens', seen('                pay_life(2)', [('Swamp', 20), ('Susur Secundi, Void Altar', 25), ('Forest', 25), ('Blood Artist', 15), ('Grizzly Bears', 20)], lead, turns=16) > 0, '')
check('Balrog: cycled for Treasures', seen('                treasures(turn_now, gold)', [*br, ('The Balrog of Moria', 25)], lead) > 0, '')
check('Fire Crystal: copies a creature', seen('                made["creature"]["ready"] = turn\n        return sources'.split('\n')[0], [('Mountain', 30), ('Forest', 15), ('The Fire Crystal', 20), ('Grizzly Bears', 25)], lead) > 0, '')
check('Vision Quest: onto the battlefield with counters', seen('                add_counters(made["creature"], x)', [('Island', 20), ('Mountain', 20), ('Vision Quest', 20), ('Solemn Simulacrum', 25)], lead) > 0, '')
check('Windcrag Siege: Mardu when you have attack triggers', seen('                    siege["profile"] = {**siege["profile"], "doubles": {"event": "attack", "types": None}, "each_turn_tokens": []}', [('Mountain', 20), ('Plains', 20), ('Windcrag Siege', 20), ('Hero of Bladehold', 25)], lead) > 0, '')
check('Thief of Blood: takes the counters', seen('            add_counters(source, total)', [('Swamp', 30), ('Forest', 10), ('Thief of Blood', 20), ('Walking Ballista', 20)], lead) > 0, '')
check('Treasure Vault: cracked for a big spell', seen('                treasures(turn, x)', [('Mountain', 14), ('Treasure Vault', 30), ('Colossal Dreadmaw', 10), ('Shivan Dragon', 15), ('Forest', 14)], lead) > 0, '')
ugin = [('Island', 30), ('Sol Ring', 6), ('Ugin, the Ineffable', 15), ('Ugin, Eye of the Storms', 15), ('Solemn Simulacrum', 10)]
check('Ugin the Ineffable: a card goes under the Spirit', seen('                under.append((body, table.library.pop(0)))', ugin, lead, turns=16) > 0, '')
check('Ugin Eye of the Storms: the ultimate is there', any(a.get('ugin_storm') for c in prep(ugin, lead)[0] if c.get('profile') and c['profile'].get('loyalty') for a in c['profile']['loyalty']['abilities']))
check('Way of the Warlord: Jace deals damage', seen('            deal_one(a["warlord"])', [('Mountain', 35), ('Way of the Warlord', 25)], lead) > 0, '')
check('Too Greedily: the creature comes back and hits the rest', seen('        size = power_of(made["creature"])', [*br, ('Too Greedily, Too Deep', 20), ('Colossal Dreadmaw', 25), ("Stitcher's Supplier", 15)], lead, blocks=True) > 0, '')
teth = [('Mountain', 18), ('Forest', 18), ('Tenured Tethermage', 25), ('Sol Ring', 10)]
check('Tenured Tethermage: a land for two Heartwoods', seen('                    add_counters(perm["creature"], 2)', teth, lead) > 0, '')
print('FAILURES:', fails or 'none')
