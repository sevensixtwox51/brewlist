# the second face or half of a two-part card: cast, played as a land or turned over in real goldfish games
exec(open(__file__.replace('test_two_faced', 'harness')).read())
fails = []
def check(what, ok, shown=''):
    if not ok:
        fails.append(what)
        print('FAIL', what, shown)
lead = 'Kenrith, the Returned King'

def happens(what, line, deck, commander=lead, seeds=200, turns=14, setup=None):
    """The game reaches `line` of the engine with this deck; `setup` is a line put right before it (to force a rare state)."""
    ind = ' ' * (len(line) - len(line.lstrip(' ')))
    if inspect.getsource(t._game).count(line + '\n') != 1:
        return check('anchor found once: ' + line.strip()[:70], False)
    spy = instrumented(swap=(line + '\n', ind + 'PEEK["hit"] = PEEK.get("hit", 0) + 1\n' + line + '\n'))
    total = 0
    for seed in range(seeds):
        total += peek(deck, commander, turns, seed, None, spy).get('hit', 0)
        if total:
            break
    check(what, total > 0, 'never happened')

def cast(name, deck, commander=lead, seeds=200, turns=12):
    """How many games cast the other half of `name`."""
    spy = instrumented(swap=('        nonlocal cast_count\n        table.hand.remove(c)\n', '        nonlocal cast_count\n        PEEK.setdefault("sides", []).append(c["name"])\n        table.hand.remove(c)\n'))
    return sum(name in peek(deck, commander, turns, seed, None, spy).get('sides', []) for seed in range(seeds))

U = ('Island', 30)
both = [('Swamp', 16), ('Forest', 16)]
for name, deck in (('Stormshriek Feral // Flush Out', [('Mountain', 30)]), ('Riling Dawnbreaker // Signaling Roar', [('Plains', 30)]),
                   ('Sagu Wildling // Roost Seek', [('Forest', 30)]), ('Marang River Regent // Coil and Catch', [U]),
                   ('Great Ugly-Looking Goblin // Clap! Snap!', [('Swamp', 30)]), ('Promise of Aclazotz // Foul Rebirth', [('Swamp', 30)])):
    check(name + ': its other half is cast', cast(name, [*deck, (name, 20)], seeds=60) > 0, 'never cast')

# an adventure leaves the creature waiting in exile, to cast later
spy = instrumented(swap=('            table.hand.append({**front, "until": 10 ** 6})', '            PEEK["waiting"] = PEEK.get("waiting", 0) + 1\n            table.hand.append({**front, "until": 10 ** 6})'))
got = peek([('Swamp', 30), ('Gollum, Silent Slinker // Meager Meal', 25), ('Grizzly Bears', 1)], lead, 12, 1, None, spy)
check('an Adventure waits in exile and the creature is cast from there', got.get('waiting', 0) > 0 and any(n.startswith('Gollum') for n, *_ in got['perms']), got.get('perms'))

# a land back side is a land in the opening hand and as a land drop
d = prep([('Beyeen Veil // Beyeen Coast', 1), ('Fell the Profane // Fell Mire', 1)], lead)[0]
check('a modal card carries its land side', all(x.get('land_side') and x['land_side']['kind'] == 'land' for x in d), d)
got = peek([('Beyeen Veil // Beyeen Coast', 30), ('Island', 4)], lead, 8, 1)
check('the land side is played', sum(1 for e in got['lands'] if (e.get('card') or {}).get('name', '').startswith('Beyeen')) >= 3, len(got['lands']))

# split cards: the first half is charged for itself, the second can be cast instead
d = prep([('Hustle // Bustle', 1)], lead)[0][0]
check('a split card costs its first half', d['mv'] == 1 and d['side']['mv'] == 6, (d['mv'], d['side']['mv']))

happens('Huntmaster: Ravager deals 2 as it turns over', '            deal_one(2)\n            if their_creatures(turn_now):', [('Mountain', 16), ('Forest', 16), ('Huntmaster of the Fells // Ravager of the Fells', 20)])
happens('Huntmaster: two spells turn it back and it triggers again', '                gain_life(2)\n                make_tokens([(1, 2, frozenset({"Wolf"}), False, 2, frozenset())], turn)\n                turned_over(perm)',
        [('Mountain', 16), ('Forest', 16), ('Huntmaster of the Fells // Ravager of the Fells', 20), ('Llanowar Elves', 25), ('Ornithopter', 10)])
happens('Vildin-Pack Alpha turns a Werewolf as it enters', '                    transform(perm)\n        sources = unlock_doors(turn, sources, False)',
        [('Mountain', 16), ('Forest', 16), ('Geier Reach Bandit // Vildin-Pack Alpha', 25), ('Village Messenger // Moonrise Intruder', 15)])
happens('Avacyn the Purifier: 3 to each opponent', '            deal_each(3)\n            for c in [c for c in creatures if c is not perm["creature"] and toughness_of(c) <= 3]:',
        [('Plains', 16), ('Swamp', 16), ('Archangel Avacyn // Avacyn, the Purifier', 20), ('Village Rites', 20), ('Raise the Alarm', 15)])
happens('Iron Man puts an artifact from hand onto the battlefield', '                table.hand.remove(best)\n                if best.get("profile"):',
        [U, ('Tony Stark // The Invincible Iron Man', 30), ('Sword of Vengeance', 15)], seeds=200, turns=16)
happens('Incited Rabble is pumped', '                perm["creature"]["temp"] = perm["creature"].get("temp", 0) + 1\n        for perm in hive("valgavoth_faithful"):',
        [('Mountain', 30), ('Town Gossipmonger // Incited Rabble', 6), ('Raise the Alarm', 10), ('Plains', 16)], commander='Isamaru, Hound of Konda')
happens("Tergrid's Lantern untaps", '            while (paid := _pay(sources, {"B": 1}, 4)) is not None:\n                sources = paid', [('Swamp', 30), ("Tergrid, God of Fright // Tergrid's Lantern", 30)], turns=16)
happens('Ultimecia takes an extra turn', '                extra_turns += 1  # Time Compression',
        [('Swamp', 16), ('Island', 16), ('Ultimecia, Time Sorceress // Ultimecia, Omnipotent', 20), ("Stitcher's Supplier", 20), ('Thought Scour', 15)], turns=18)
happens('Luminous Phantom gains life', '        for _ in hive("phantom"):  # a token leaving\n            gain_life(1)',
        [('Plains', 16), ('Swamp', 16), ('Lunarch Veteran // Luminous Phantom', 25), ('Village Rites', 20), ('Mogg War Marshal', 10), ('Mountain', 8)], turns=16)
happens('Scrollboost before the attack', '                    for c in sorted((c for c in creatures if c["ready"] <= turn), key=power_of, reverse=True)[:2]:',
        [('Plains', 30), ('Spiritcall Enthusiast // Scrollboost', 25), ('Raise the Alarm', 20)])
happens('Enroot puts a land in the graveyard', '                        yard.append(found)\n                        rng.shuffle(table.library)\n                if spell["ramp"]:',
        [('Forest', 30), ('Carnivorous Cultivator // Enroot', 30)])

# Portrait of Michiko grows with your artifacts and enchantments; Neo Exdeath is as big as your graveyard's permanents
got = peek([('Plains', 30), ("Michiko's Reign of Truth // Portrait of Michiko", 20), ('Sol Ring', 15)], lead, 14, 3)
portrait = [p for n, p, _ in got['perms'] if n.startswith('Michiko')]
check("Michiko's Saga turns into the Portrait", bool(portrait), got['perms'][:6])
back = prep([('Exdeath, Void Warlock // Neo Exdeath, Dimension\'s End', 1)], lead)[0][0]['profile']['back']
check('Neo Exdeath counts permanent cards', back['cda'] == 'yard_permanents', back['cda'])
tide = prep([('Pyre Rhymer // Molten Tide', 1)], lead)[0][0]['profile']['prepare']
check('Molten Tide adds mana from Mountains', tide['ritual'].get('mountains'), tide['ritual'])
spell = {n: prep([(n, 1)], lead)[0][0] for n in ('Elite Interceptor // Rejoinder', 'Tam, Observant Sequencer // Deep Sight', 'Scheming Silvertongue // Sign in Blood')}
spell = {n.split(' // ')[1]: (c.get('profile') or c.get('body_profile'))['prepare'] for n, c in spell.items()}
check('Rejoinder draws its card', spell['Rejoinder'] and spell['Rejoinder']['cards'] == 1, spell['Rejoinder'])
check('Deep Sight gains its life', spell['Deep Sight']['life_up'] == 1, spell['Deep Sight'])
check('Sign in Blood costs its life', spell['Sign in Blood']['life_down'] == 2, spell['Sign in Blood'])
happens('a prepared spell charges its life', '                    pay_life(spell["life_down"])', [('Swamp', 30), ('Scheming Silvertongue // Sign in Blood', 25)])
def with_blockers(what, line, deck, **how):
    t.BLOCKS = True
    ind = ' ' * (len(line) - len(line.lstrip(' ')))
    if inspect.getsource(t._game).count(line + '\n') != 1:
        return check('anchor found once: ' + line.strip()[:70], False)
    spy = instrumented(swap=(line + '\n', ind + 'PEEK["hit"] = PEEK.get("hit", 0) + 1\n' + line + '\n'))
    spy['BLOCKS'] = True
    total = 0
    for seed in range(200):
        total += peek(deck, how.get('commander', lead), how.get('turns', 16), seed, None, spy).get('hit', 0)
        if total:
            break
    t.BLOCKS = False
    check(what, total > 0, 'never happened')

# Protect: the life-loss condition is dropped here, so he becomes the Paladin on his first hit
t.BLOCKS = True
line = '                    dies = False  # Protect: while the guard attacks, the others can\'t be destroyed'
spy = instrumented(swap=(line + '\n', '                    PEEK["hit"] = PEEK.get("hit", 0) + 1\n' + line + '\n'))
src = inspect.getsource(t._game).replace(line + '\n', '                    PEEK["hit"] = PEEK.get("hit", 0) + 1\n' + line + '\n')
src = src.replace('if life_banked + gained - lost <= -LIFE // 2 and perm["profile"]["back"]:', 'if perm["profile"]["back"]:')
src = src.replace('    return {"kill_turn": kill_turn,', '    PEEK.update(perms=[])\n    return {"kill_turn": kill_turn,')
ns2 = dict(vars(t)); ns2.update(PEEK={}, BLOCKS=True)
exec(src, ns2); exec(inspect.getsource(t._play), ns2)
total = 0
for seed in range(200):
    deck = prep([('Plains', 16), ('Swamp', 16), ('Cecil, Dark Knight // Cecil, Redeemed Paladin', 20), ('Grizzly Bears', 1), ('Raise the Alarm', 20)], lead)
    ns2['MAX_TURN'] = 16; ns2['PEEK'].clear()
    ns2['_play'](deck[0], deck[1], deck[2], deck[3], random.Random(seed), None)
    total += ns2['PEEK'].get('hit', 0)
    if total:
        break
t.BLOCKS = False
check('Cecil Redeemed keeps the other attackers alive', total > 0, 'never happened')

with_blockers('Hunt the Mark turns into Yiazmat', '                    turn_over(perm, turn)\n        for _ in hive("lantern"):  # "{3}{B}: Untap": each payment is one more use',
              [('Swamp', 16), ('Mountain', 16), ('Sidequest: Hunt the Mark // Yiazmat, Ultimate Mark', 20), ('Raging Goblin', 1), ('Dragon Fodder', 15), ('Hill Giant', 1)], turns=20)
# a token's own ability is played by the game, again each time
happens('Black Mage tokens ping on noncreature spells', '            if pings:\n                deal_each(pings)', [('Island', 15), ('Mountain', 15), ('Mysidian Elder', 12), ('Divination', 20), ('Opt', 10)])
happens('a Pest gains life as it attacks', '                gain_life(1)\n            mine = next((p for p in permanents if p["creature"] is c), None)\n            if mine and mine["profile"]["attack_counter"]:', [('Forest', 20), ('Swamp', 20), ('Lluwen, Exchange Student // Pest Friend', 20)], turns=14)
happens('a Pest gains life as it dies', '        if not theirs and "death_gain" in dead.get("tags", ()):\n            gain_life(1)', [('Forest', 20), ('Swamp', 20), ('Pest Infestation', 10), ('Village Rites', 20), ('Divination', 5)], turns=18)
d = prep([('Mysidian Elder', 1)], lead)[0][0]['profile']
check('the token ping is not also a one-time drain', d['drain'] == 0 and any('tag:ping' in tk[5] for tk in d['tokens']), d['drain'])
smaug = t._tokens_in('create smaug, a legendary 6/6 red dragon creature token with flying, haste, and "when smaug dies, create fourteen treasure tokens."')
check('Smaug has haste', smaug and 'haste' in smaug[5], smaug)
from brewlist import mana_sim as M
def odds(cards):
    brew = {"format": "commander", "commander": card(lead), "cards": [card(n, q) for n, q in cards]}
    return M.simulate_mana(brew_to_card_entries(brew), 300)
plain = odds([('Island', 14), ('Mountain', 14), ('Grizzly Bears', 71)])
modal = odds([('Island', 14), ('Mountain', 2), ('Malakir Rebirth // Malakir Mire', 12), ("Emeria's Call // Emeria, Shattered Skyclave", 12), ('Grizzly Bears', 59)])
check('Mana odds: modal land backs count toward opening lands', modal['avg_opening_lands'] > plain['avg_opening_lands'] + 0.3 and modal['mulligan_rate'] < plain['mulligan_rate'], (plain['avg_opening_lands'], modal['avg_opening_lands']))
print('FAILURES:', fails or 'none')
