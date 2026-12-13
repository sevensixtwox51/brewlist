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

jess = instrumented(swap=('                    held_down(turn, 1)\n            for perm in hive("kudo")', '                    held_down(turn, 1)\n                    PEEK["tapped"] = PEEK.get("tapped", 0) + 1\n            for perm in hive("kudo")'))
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
print('FAILURES:', fails or 'none')
