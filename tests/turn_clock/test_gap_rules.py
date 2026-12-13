# every rule here has to happen in a real goldfish game, not just be read off the card
exec(open(__file__.replace('test_gap_rules', 'harness')).read())
import os
fails = []
def check(what, ok, shown=''):
    if not ok:
        fails.append(what)
        print('FAIL', what, shown)
lead = 'Kenrith, the Returned King'

def seen(line, deck, commander=lead, seeds=120, turns=14, blocks=False, note=None):
    """How often the game reaches `line` of the engine with this deck."""
    ind = ' ' * (len(line) - len(line.lstrip(' ')))
    found = inspect.getsource(t._game).count(line + '\n')
    if found != 1:
        check('anchor found once: ' + line.strip()[:70], False, found)
        return 1
    spy = instrumented(swap=(line + '\n', ind + (note or 'PEEK["hit"] = PEEK.get("hit", 0) + 1') + '\n' + line + '\n'))
    spy['BLOCKS'] = blocks
    t.BLOCKS = blocks
    total = 0
    for seed in range(seeds):
        total += peek(deck, commander, turns, seed, None, spy).get('hit', 0)
        if total:
            break
    t.BLOCKS = False
    return total

def happens(what, line, deck, **how):
    check(what, seen(line, deck, **how) > 0, 'never happened')

W = [('Plains', 30)]
U = [('Island', 30)]
B = [('Swamp', 30)]
R = [('Mountain', 30)]
G = [('Forest', 30)]
ub = [('Island', 16), ('Swamp', 16)]
br = [('Swamp', 16), ('Mountain', 16)]
gw = [('Forest', 16), ('Plains', 16)]
happens('Survey Mechan: sacrificed for its ability', '                give_up_permanent(perm, turn)\n                deal_one(3)', [*U, ('Survey Mechan', 20)], turns=16)
happens('Way of the Paradox: life and a land', '            gain_life(1)\n            land = next((c for c in table.hand if c.get("kind") == "land"), None)', [*G, ('Way of the Paradox', 20)])
happens('Way of the Mind Sculptor: a card for a big activation', '            for _ in hive("way_sculptor"):', [*U, ('Way of the Mind Sculptor', 20)], turns=16)
happens('Way of the Necromancer: loyalty from a death', '                    add_loyalty(walker, 1)', [*B, ('Way of the Necromancer', 20), ('Village Rites', 20), ('Bitterblossom', 20), ('Mogg War Marshal', 10)])
happens('Way of the Deathbringer: a Beast for a creature', '            make_tokens([(1, 4, frozenset({"Beast"}), False, 4, frozenset({"trample"}))], turn)', [*B, ('Way of the Deathbringer', 20), ("Stitcher's Supplier", 20)])
happens('Way of the Cryomancer: a spell is copied', '                teach_turn[0] = turn', [*U, ('Way of the Cryomancer', 20), ('Divination', 25)])
happens('Thorin: the gathered gear kills a blocker', '                they_lost(one_of_theirs(turn))\n        if a.get("uldaros") and was_cast:', [*R, ('Thorin, Mountain-king', 20), ('Sword of Vengeance', 15), ('Bonesplitter', 10)], blocks=True)
happens('Weatherlight: a historic card off the top', '                take_best(5, lambda x: "Legendary" in (x.get("type_line") or "") or "Artifact" in (x.get("type_line") or "") or "Saga" in (x.get("type_line") or ""))', [*W, ('Weatherlight', 20), ('Grizzly Bears', 25)])
happens('Uldaros Theorix: copies are cast', '                free_cast({**c, "is_copy": True, "is_token": bool(c.get("permanent"))}, turn)', [*ub, ('Uldaros Theorix', 20), ("Night's Whisper", 20), ("Stitcher's Supplier", 20)], turns=16)
happens('Ulamog: counters as it arrives', '            add_counters(source, 7)  # casting it exiled half of an opponent\'s library, which all but surely holds a seven-drop', [('Wastes', 30), ('Sol Ring', 15), ('Thran Dynamo', 15), ('Ulamog, the Defiler', 20)])
happens("Ugin's Labyrinth: a big card under it", '                    entry["imprint"], entry["amount"] = big, 2', [('Wastes', 25), ("Ugin's Labyrinth", 20), ('Ulamog, the Defiler', 20)])
happens('The Eldest Reborn: a creature comes back', '                return_to_play(found, turn)\n        if a.get("teyo_gift"):', [*B, ('The Eldest Reborn', 20), ("Stitcher's Supplier", 20)])
happens('Teyo, Lightshield Expert: a counter', '                add_counters(max(creatures, key=lambda c: (may_attack(c), power_of(c))), 1)\n        if a.get("mouth_of_sauron"):', [*W, ('Teyo, Lightshield Expert', 20), ('Grizzly Bears', 1)])
happens('Teyo, Diamondblade Mage: a counter', '                add_counters(max(creatures, key=lambda c: (may_attack(c), power_of(c))), 1)\n        if a.get("mouth_of_sauron"):', [*B, ('Teyo, Diamondblade Mage', 25)])
happens('The Mouth of Sauron: mill, then amass', '                amass(n, "Orc", turn)', [*ub, ('The Mouth of Sauron', 20), ("Night's Whisper", 25)])
happens('Wisdom of Ages: the spells come back', '                table.hand.append(c)\n        if a.get("hoshi_look"):', [*U, ('Sol Ring', 15), ('Thran Dynamo', 10), ('Wisdom of Ages', 15), ('Divination', 30)], turns=16)
happens('Hoshi Sato: a look by creature types', '            take_best(len(kinds), lambda c: True)', [*U, ('Hoshi Sato, Exolinguist', 20), ('Merfolk of the Pearl Trident', 20)])
happens('Spock: a noncreature card', '                table.hand.append(found)\n            table.library.extend(c for c in top if c is not found)', [*U, ('Spock, Always Your Friend', 20), ('Mountain', 10), ('Divination', 20)])
happens('In the Pale Moonlight: two Romulans', '                make_tokens([(2, 2, frozenset({"Romulan"}), False, 2, frozenset())], turn)', [*B, ('In the Pale Moonlight', 30)])
happens('Strongbox Raider: a card to play', '            table.hand.append({**best, "until": turn + 1})', [*R, ('Strongbox Raider', 20), ('Raging Goblin', 25)])
happens('Summit Intimidator: a blocker stands down', '            clear_the_way(turn, 1)\n        if a.get("ramuh_bolt") and their_creatures(turn):', [*R, ('Summit Intimidator', 25)], blocks=True)
happens('Summon: Esper Ramuh: the bolt', '                they_lost(one_of_theirs(turn))\n        if a.get("ramuh_wizards"):', [*R, ('Summon: Esper Ramuh', 20), ('Shock', 30)], blocks=True)
happens('Summon: Fenrir: the next creature is bigger', '            add_counters(c, 1)\n        if c.get("token"):', [*G, ('Summon: Fenrir', 25), ('Grizzly Bears', 30)])
happens('Tale of Tinúviel: lifelink', '                c["linked"] = turn', [*W, ('Sol Ring', 10), ('Tale of Tinúviel', 25), ('Savannah Lions', 25)])
happens('Temporal Conqueror: a land or a Treasure', '            land = next((c for c in yard if c.get("kind") == "land"), None)\n            if land is not None:\n                yard.remove(land)\n                left_this_turn.append(land)', [*G, ('Temporal Conqueror', 25)])
happens('The Hunger Tide Rises: the search', '                deal_each(resolve(best, turn))\n        if a.get("sackville_in"):', [*G, ('The Hunger Tide Rises', 25), ('Steel Leaf Champion', 15)])
happens('The Sackville-Bagginses: a card and a Treasure', '                table.draw(1)\n                treasures(turn, 1)', [*B, ('The Sackville-Bagginses', 20), ('Ornithopter', 20), ('Bitterblossom', 10)])
happens('The Spear of Bashenga: the monarch', '            crown(True)', [*W, ('The Spear of Bashenga', 25)])
happens('Reluctant Dounguard: a counter comes off', '                body["power"] += 1', [*W, ('Reluctant Dounguard', 20), ('Savannah Lions', 25)])
happens('Spider-Punk: riot for other Spiders', '                wake(c, turn_now)\n            else:', [*R, ('Forest', 8), ('Spider-Punk', 20), ('Giant Spider', 10), ('Spider-Man, Brooklyn Visionary', 15)])
happens('Support Mission: quest counters', '            add_counters(c, 2 if perm["quest"] >= 5 else 1)', [*G, ('Support Mission', 20), ('Grizzly Bears', 25)])
happens('Spiritcall Enthusiast: prepared by a token', '                perm["prepared"] = bool(perm["profile"]["prepare"])', [*W, ('Spiritcall Enthusiast // Scrollboost', 20), ('Raise the Alarm', 25)])
happens('The Necrobloom: a token from a land', '                make_tokens([(1, 0, frozenset({"Plant"}), False, 1, frozenset())], turn)', [('Swamp', 16), ('Forest', 10), ('Plains', 10), ('The Necrobloom', 20)])
happens("Theorist's Sanctum: untapped with a Jace", '                    entry["ready_turn"] = turn', [*U, ("Theorist's Sanctum", 20), ('Way of the Mind Sculptor', 20)])
happens('Taskmaster: copies the biggest', '                body["power"] = max(perm["profile"]["power"], max(sizes))', [*ub, ('Taskmaster, Mercenary Mimic', 20), ('Grizzly Bears', 25)])
happens('Strength of the Harvest: grows with the board', '                c["harvest"] = size', [*gw, ('Strength of the Harvest // Haven of the Harvest', 20), ('Grizzly Bears', 30)])
happens('The Eagles Are Coming!: a creature goes home', '                late["birds"] += 1', [*W, ('The Eagles Are Coming!', 20), ('Blade Splicer', 25)])
happens('Terminal Velocity: a big card for a turn', '                table.hand.remove(big)\n                before = len(permanents)', [('Mountain', 34), ('Terminal Velocity', 20), ('Impervious Greatwurm', 20)], turns=18)
happens('Terrific Team-Up: the bite', '                they_lost(one_of_theirs(turn))\n        if attackers:', [*G, ('Terrific Team-Up', 20), ('Grizzly Bears', 30)], blocks=True)
happens('Suppression Ray: their creatures tapped', '            clear_the_way(turn, their_creatures(turn))\n        return sources', [('Plains', 16), ('Island', 16), ('Suppression Ray // Orderly Plaza', 20), ('Savannah Lions', 30)], blocks=True, turns=18)
happens('Perils of the Past: the pump', '                best["temp"] = best.get("temp", 0) + 3', [*R, ('Perils of the Past', 20), ('Raging Goblin', 30)])
happens('Splinter Twin: a copy attacks', '                        copy["ready"], copy["doomed"] = turn, turn', [*R, ('Splinter Twin', 20), ('Raging Goblin', 30)])
happens('Tersa Lightshatter: a card from the graveyard', '                table.hand.append({**card, "until": turn})\n                if card.get("kind") != "land":', [*R, ('Tersa Lightshatter', 20), ('Faithless Looting', 30)], turns=18)
happens('Ulamog: annihilator', '                clear_the_way(turn, body["counters"])', [('Wastes', 30), ('Sol Ring', 15), ('Thran Dynamo', 15), ('Ulamog, the Defiler', 20)], blocks=True, turns=16)
happens('Tal Shiar Operative: surveil on attack', '                table.scry(1, to_yard=fell)\n                yard.extend(fell)', [*B, ('Tal Shiar Operative', 30)])
happens("The Wandering Minstrel: the Ballad's Elemental", '                make_tokens([(1, 2, frozenset({"Elemental"}), False, 2, frozenset())], turn)', [('Forest', 6), ('Island', 6), ('Baron, Airship Kingdom', 8), ('Gongaga, Reactor Town', 8), ('Insomnia, Crown City', 8), ('The Wandering Minstrel', 20)])
happens('Tactical Officer: a counter', '                add_counters(body, 1)\n        for perm in hive("surly_farrier"):  # when +1 on another attacker goes at least as far as its own hit', [*W, ('Tactical Officer', 20), ('Savannah Lions', 30)])
happens('Surly Farrier: a pump while it stays home', '                        best["temp"] = best.get("temp", 0) + 1', [('Forest', 16), ('Plains', 16), ('Surly Farrier', 20), ('Fencing Ace', 25)])
happens('Suus Mahna Practitioner: a blocker tapped', '                    body["tapped"] = turn\n                    attackers[:] = [c for c in attackers if c is not body]\n                    clear_the_way(turn, 1)', [*U, ('Suus Mahna Practitioner', 20), ('Wind Drake', 30)], blocks=True)
happens('Thespian\'s Stage: copies a better land', '                own["amount"], own["makes"] = best["amount"], best["makes"]', [('Mountain', 20), ("Thespian's Stage", 15), ('Ancient Tomb', 15), ('Shivan Dragon', 20)])
happens('Zask: an Insect from the graveyard', '                sources = cast_from_yard(c, turn, sources, paid)\n        for perm in [p for p in permanents if p["card"].get("sliver_search")]:', [*G, ('Zask, Skittering Swarmlord', 20), ('Saber Ants', 5), ('Nantuko Vigilante', 5), ("Stitcher's Supplier", 20), ('Swamp', 10)], turns=18)
happens('Sliver Overlord: a Sliver to hand', '            if found is not None and (paid := _pay(sources, {}, 3)) is not None:\n                sources = paid\n                table.library.remove(found)', [('Forest', 7), ('Island', 7), ('Swamp', 7), ('Plains', 7), ('Mountain', 7), ('Sliver Overlord', 15), ('Muscle Sliver', 20)], turns=16)
happens('The Unbeatable Squirrel Girl: more Squirrels', '                sources = paid\n                make_tokens([(n, 1, frozenset({"Squirrel"}), False, 1, frozenset())], turn)', [*G, ('The Unbeatable Squirrel Girl', 25)])
happens('Tavern Swindler: the coin', '                if rng.random() < 0.5:\n                    gain_life(6)', [('Swamp', 16), ('Plains', 16), ('Tavern Swindler', 20), ("Ajani's Pridemate", 25)])
happens('The Masters of Evil: discarded for a Plan', '                table.hand.append(plan)', [*B, ('The Masters of Evil', 30), ('Doom Reigns Supreme', 10)], turns=6)
happens('Unbreakable Formation: counters in the main phase', '            for c in list(creatures):\n                add_counters(c, 1)\n        card = next((c for c in table.hand if c.get("waits") == "saruman"), None)', [*W, ('Unbreakable Formation', 20), ('Savannah Lions', 30)])
happens('Summons of Saruman: cast, and a spell from the mill', '            free_cast(found, turn)\n', [('Island', 16), ('Mountain', 16), ('Summons of Saruman', 20), ('Shock', 30)])
happens('Sweep the Skies: Thopters for colors', '                make_tokens([(len(colors), 1, frozenset({"Thopter", "Artifact"}), False, 1, frozenset({"flying"}))], turn)', [('Island', 12), ('Mountain', 12), ('Plains', 12), ('Sweep the Skies', 25)])
happens('Stray from History: two creatures back', '                table.hand.append(c)\n        return sources', [*B, ('Stray from History', 20), ("Stitcher's Supplier", 30)])
happens('Spider-Man, Brooklyn Visionary: web-slinging', '                remove_creature(tapped, turn, exiled=True)', [*G, ('Plains', 6), ('Raise the Alarm', 25), ('Spider-Man, Brooklyn Visionary', 20)])
happens('Superior Spider-Man: a copy from the graveyard', '                left_this_turn.append(model)', [*ub, ('Superior Spider-Man', 20), ("Stitcher's Supplier", 30)])
happens('Through the Forest Gate: the lands come down', '            rng.shuffle(table.library)\n            for land in found:', [*G, ('Sol Ring', 10), ('Thran Dynamo', 10), ('Through the Forest Gate', 20)], turns=16)
happens('Tend the Sprigs: a Treefolk', '                make_tokens([(1, 3, frozenset({"Treefolk"}), False, 4, frozenset({"reach"}))], turn)', [*G, ('Tend the Sprigs', 30)], turns=16)
happens('Tidings of War: more from the graveyard', '            amass(2, "Goblin", turn)', [*R, ('Tidings of War', 30)])
happens('The Final Days: a Horror for each creature card', '                make_tokens([(more, 2, frozenset({"Horror"}), False, 2, frozenset())], turn)', [*B, ('The Final Days', 25), ("Stitcher's Supplier", 30)])
happens('Path of Annihilation: Eldrazi make mana', '                extra.append(set("WUBRG"))\n        if hive("ashaya"):  # the small ones tap as Forests', [*G, ('Path of Annihilation', 20), ('Eldrazi Skyspawner', 1), ('Matter Reshaper', 25), ('Wastes', 5), ('Island', 6)])
happens('Thanos: the power-up sweeps', '            pick = min((1, 0), key=lost_of.get)  # the quality that costs you less', [('Mountain', 10), ('Plains', 10), ('Swamp', 10), ('Island', 10), ('Forest', 10), ('Wastes', 10), ('Thanos, the Mad Titan', 25)], turns=20, commander='Isamaru, Hound of Konda')
happens('Scavenger\'s Talent: level three brings one back', '                    return_to_play(best, turn)\n        return sources', [*B, ("Scavenger's Talent", 20), ('Bitterblossom', 15), ('Colossal Dreadmaw', 1), ("Stitcher's Supplier", 15), ('Serra Angel', 1), ('Gurmag Angler', 10), ('Ophiomancer', 10)], turns=18)
happens('Sword of Wealth and Power: a copy after the hit', '                sources = play_now(found, turn, sources)', [*R, ('Sword of Wealth and Power', 20), ('Raging Goblin', 25), ('Shock', 25)])
happens('Essence Reliquary: an arrival a second time', '                bounce_home(home)\n                if card in table.hand:', [('Plains', 30), ('Essence Reliquary', 20), ('Blade Splicer', 25)])
happens('Spelltwine: two spells copied', '                free_cast({**spell, "is_copy": True}, turn)', [*U, ('Sol Ring', 10), ('Spelltwine', 20), ('Opportunity', 20), ('Thirst for Knowledge', 10)], turns=18)
print('FAILURES:', fails or 'none')
