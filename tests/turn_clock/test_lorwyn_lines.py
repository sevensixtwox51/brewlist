"""Doran's pump and discount, Arbor Elf, Kithkeeper, Hellion Crucible, Sunderflock, Uthros, the Eclipsed scouts, Retched Wretch, and what
Auras and Equipment grant (unblockable, small-blocker evasion, keywords that last one turn)."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def quiet(n=ns):
    """A game with nothing in its way, so damage is exact."""
    n['BLOCKS'] = 0
    return n


def getc(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


def summed(cards, commander, turns, key, games=40, n=ns, scenario=None):
    return sum(key(peek(cards, commander, turns, seed, scenario, n=n)) for seed in range(games))


# -- what worn cards grant
trick = getc('Tricks of the Trade')['profile']['aura']
check('Tricks of the Trade: the wearer cannot be blocked', 'unblockable' in trick['kw'], trick)
cloak = getc('Whispersilk Cloak')['profile']['equipment']
check('Whispersilk Cloak: unblockable', 'unblockable' in cloak['kw'], cloak['kw'])
arm = getc('Wrecking Ball Arm')['profile']['equipment']
check('Wrecking Ball Arm: blockers of power 2 or less cannot stop it', 'smalls 2' in arm['kw'], arm['kw'])
leaf = getc("Gilt-Leaf's Embrace")['profile']['aura']
check("Gilt-Leaf's Embrace: trample and indestructible only on the turn it enters", not leaf['kw'] and leaf['kw_turn'] == {'trample', 'indestructible'}, leaf)
speed = getc('Super Speed')['profile']['aura']
check('Super Speed: first strike only on the turn it enters', 'first strike' not in speed['kw'] and speed['kw_turn'] == {'first strike'}, speed)


# blockers on the table: the Cloak gets the hits through
def blocked(n=ns):
    n['BLOCKS'] = True
    return n


lions = [('Plains', 40)]
worn = summed(lions + [('Whispersilk Cloak', 20)], 'Isamaru, Hound of Konda', 9, lambda r: r['damage'], n=blocked())
bare = summed(lions + [('Plains', 20)], 'Isamaru, Hound of Konda', 9, lambda r: r['damage'], n=blocked())
check('a cloaked creature connects through blockers', worn > bare, (worn, bare))
quiet()

# -- Doran: a 0/5 that attacks is a 5/10, and creatures with more toughness than power cost {1} less
three = [('Plains', 20), ('Swamp', 20), ('Forest', 20)]
r = max((peek(three, 'Doran, Besieged by Time', 5, seed, n=quiet()) for seed in range(12)), key=lambda x: x['damage'])
check('Doran: its first attack deals the gap between its power and toughness', r['damage'] == 5, (r['damage'], r['creatures']))
doran = getc('Doran, Besieged by Time')['profile']
check('Doran: the discount is read', any(x.get('tough_over_power') and x['less'] == 1 for x in doran['discounts']), doran['discounts'])

# -- Arbor Elf: with a Forest out it is a second tap of it
elves = summed([('Forest', 20), ('Arbor Elf', 20)], 'Leatherback Baloth', 3, lambda r: r['damage'], n=quiet())
forests = summed([('Forest', 20), ('Forest', 20)], 'Leatherback Baloth', 3, lambda r: r['damage'], n=quiet())
check('Arbor Elf brings a three-drop out a turn early', elves > forests, (elves, forests))
none = summed([('Plains', 20), ('Arbor Elf', 20)], 'Leatherback Baloth', 4, lambda r: r['cmd'] is not None, n=quiet())
check('and makes nothing with no Forest', none == 0, none)

# -- Kithkeeper: a Kithkin for its color, and walls left at home pump it
r = max((peek([('Plains', 40)], 'Kithkeeper', 8, seed, n=quiet()) for seed in range(12)), key=lambda x: x['damage'])
check('Kithkeeper: a Kithkin token arrives with it', any('Kithkin' in kinds for _, kinds, *_ in r['creatures']), r['creatures'])
walled = summed([('Plains', 30), ('Wall of Omens', 25)], 'Kithkeeper', 9, lambda r: r['damage'], n=quiet())
plain = summed([('Plains', 30), ('Plains', 25)], 'Kithkeeper', 9, lambda r: r['damage'], n=quiet())
check('three untapped creatures give it +3/+0', walled >= plain + 3 * 20, (walled, plain))

# -- Hellion Crucible: two counters, then a hasty 4/4
r = max((peek([('Mountain', 20), ('Hellion Crucible', 20)], 'Isamaru, Hound of Konda', 8, seed, n=quiet()) for seed in range(8)), key=lambda x: x['damage'])
check('Hellion Crucible hatches a 4/4 that attacks', r['damage'] >= 4 and any('Hellion' in kinds and power == 4 for power, kinds, *_ in r['creatures']), (r['damage'], r['creatures']))

# -- a 0-power creature is on the battlefield like any other, and a commander's own discount counts
r = peek([('Plains', 40), ('Wall of Omens', 20)], 'Isamaru, Hound of Konda', 6, 3, n=quiet())
check('a 0/4 reaches the battlefield', any(power == 0 for power, *_ in r['creatures']), r['creatures'])

# -- "This spell costs ..." on the printed card, in the deck and in the command zone
for name in ('Ghalta the Unstoppable', 'Tolarian Terror'):
    check(f'{name}: its discount is read from the printed words', getc(name).get('cost_rules'), getc(name).get('cost_rules'))
_, boss, *_ = prep([('Forest', 1)], 'Ghalta the Unstoppable')
check('and a commander keeps its discount', boss.get('cost_rules'), boss.get('cost_rules'))

# -- Sunderflock: cheap beside a big Elemental, held when it would send home too much
flame = summed([('Island', 30), ('Air Elemental', 25)], 'Sunderflock', 8, lambda r: r['cmd'] is not None, n=quiet())
djinn = summed([('Island', 30), ('Mahamoti Djinn', 25)], 'Sunderflock', 8, lambda r: r['cmd'] is not None, n=quiet())
check('Sunderflock costs less beside an Elemental and is held beside Djinns', flame > djinn + 10, (flame, djinn))

# -- the Eclipsed scouts: a card from the top four
grab = summed([('Forest', 30), ('Eclipsed Elf', 30)], 'Isamaru, Hound of Konda', 6, lambda r: r['hand'], n=quiet())
plain = summed([('Forest', 30), ('Leatherback Baloth', 30)], 'Isamaru, Hound of Konda', 6, lambda r: r['hand'], n=quiet())
check('Eclipsed Elf draws a card as it enters', grab > plain + 30, (grab, plain))

# -- Uthros: creatures station it, and at 12 it taps for a blue mana per artifact
watched = instrumented(extra=', station=max((p.get("station_charge", 0) for p in permanents), default=0)')
charged = max(peek([('Island', 20), ('Uthros, Titanic Godcore', 15), ('Mahamoti Djinn', 20)], 'Isamaru, Hound of Konda', 12, seed, n=quiet(watched))['station']
              for seed in range(8))
check('Uthros is stationed by creatures that cannot attack yet', charged >= 5, charged)
ready = quiet(instrumented(swap=('if perm.get("station_charge", 0) >= 12 and extra > 0', 'if extra > 0')))
artifacts = [('Island', 14), ('Ornithopter', 25)]
with_core = summed(artifacts + [('Uthros, Titanic Godcore', 20)], 'Mahamoti Djinn', 4, lambda r: r['cmd'] is not None, n=ready)
without = summed(artifacts + [('Island', 20)], 'Mahamoti Djinn', 4, lambda r: r['cmd'] is not None, n=ready)
check('a stationed Uthros brings a six-drop out sooner', with_core > without, (with_core, without))

# -- Retched Wretch: back only if it died with a -1/-1 counter (forced here), when Chandra's Ignition burns it
wretch = getc('Retched Wretch')['profile']['revive']
check('Retched Wretch: the return is read with its condition', wretch and wretch['clean'] == 'had_minus', wretch)
burn = [('Swamp', 16), ('Mountain', 16), ('Retched Wretch', 16), ("Chandra's Ignition", 20)]
shrunk = quiet(instrumented(swap=('revive = perm["profile"]["revive"]', 'revive = perm["profile"]["revive"]; dead and dead.update(minus=1)')))
back = summed(burn, 'Yargle, Glutton of Urborg', 8, lambda r: r['yard'].count('Retched Wretch'), n=shrunk)
gone = summed(burn, 'Yargle, Glutton of Urborg', 8, lambda r: r['yard'].count('Retched Wretch'), n=quiet())
check('with the counter it comes back instead of staying dead', back < gone, (back, gone))

print('FAILURES:', fails if fails else 'none')
