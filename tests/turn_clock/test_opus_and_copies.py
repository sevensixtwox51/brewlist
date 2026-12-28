import os, sys
# Two crashes seen in a budget Fastest search: Opus's "+2/+2 instead" flag sharing Goreclaw's key, and Hugh's replicate copying
# an artifact whose abilities are kept as a creature body (mana creatures, land fetchers, Thought Vessel)
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

LANDS = [('Island', 14), ('Plains', 8), ('Swamp', 8), ('Mountain', 8)]


def stage(cards, what, commander=None, turn=8):
    """`what(g)` run once inside a game; its answer."""
    got = {}
    scene(cards + LANDS, lambda g: got.update(out=what(g)), commander, turn)
    return got.get('out')


# --- Deluge Virtuoso: Opus
def cast(g, body, mv):
    spell = {'name': 'Probe', 'type_line': 'Instant', 'mv': mv, 'devo': {}, 'permanent': False, 'profile': None, 'draw': None}
    body['temp'] = 0
    g['on_spell_cast'](spell, g['turn'])
    return body.get('temp', 0)


def opus(g):
    enter(g, 'Deluge Virtuoso')
    body = g['creatures'][-1]
    return cast(g, body, 2), cast(g, body, 5)


got = stage([('Deluge Virtuoso', 1)], opus)
check('Deluge Virtuoso gets +1/+1 for a small instant and +2/+2 for one five mana went into', got == (1, 2), got)


# --- Hugh: a replicate copy does what the artifact itself does
def copy_of(name, plain=True):
    def run(g):
        table = g['table']
        card = take(g, name)
        before = len(table.battlefield), sum(1 for e in table.battlefield if e['land']), len(g['creatures']), len(g['permanents']), len(table.hand)
        g['copy_artifact'](card, g['turn'], plain=plain)
        mana = [e for e in table.battlefield if not e['land'] and (e.get('card') or {}).get('name') == name]
        return {'lands': sum(1 for e in table.battlefield if e['land']) - before[1], 'bodies': len(g['creatures']) - before[2],
                'perms': len(g['permanents']) - before[3], 'mana': mana, 'drawn': len(table.hand) - before[4],
                'linked': bool(mana and mana[0].get('body') is not None)}
    return stage([(name, 1)], run)


got = copy_of('Solemn Simulacrum')
check('a copy of Solemn Simulacrum fetches a basic land', got['lands'] == 1, got['lands'])
check('and is a creature', got['bodies'] == 1 and got['perms'] == 1, (got['bodies'], got['perms']))


def solemn_dies(g):
    g['copy_artifact'](take(g, 'Solemn Simulacrum'), g['turn'], plain=True)
    body = g['creatures'][-1]
    hand = len(g['table'].hand)
    g['give_up'](body, g['turn'])
    return len(g['table'].hand) - hand


got = stage([('Solemn Simulacrum', 1)], solemn_dies)
check('and draws a card when it dies', got == 1, got)

got = copy_of('Thought Vessel')
check('a copy of Thought Vessel taps for mana', len(got['mana']) == 1 and got['mana'][0]['amount'] == 1, got['mana'])
check('and keeps the hand-size rule', got['perms'] == 1 and got['bodies'] == 0, (got['perms'], got['bodies']))

got = copy_of('Basalt Monolith')
check('a copy of Basalt Monolith is spent once, like the Monolith', len(got['mana']) == 1 and got['mana'][0]['once'], got['mana'])

got = copy_of('Mind Stone')
check('a copy of Mind Stone can be cashed in for a card', len(got['mana']) == 1 and got['mana'][0]['cash'], got['mana'])

got = copy_of('Palladium Myr')
check('a copy of a mana creature is a creature whose mana dies with it', got['bodies'] == 1 and len(got['mana']) == 1 and got['linked'], (got['bodies'], got['mana']))

got = copy_of('Sky Diamond')
check('a copy of a tapped mana rock waits a turn', len(got['mana']) == 1 and got['mana'][0]['ready_turn'] > 8, got['mana'])

got = copy_of('Prophetic Prism')
check('a copy of Prophetic Prism draws as it enters', got['drawn'] == 1, got['drawn'])
got = copy_of('Baleful Strix')
check('a copy of Baleful Strix draws as it enters, and is a creature', got['drawn'] == 1 and got['bodies'] == 1, (got['drawn'], got['bodies']))


def myr_damage(g):
    named = lambda: sum(p['card']['name'] == 'Weftstalker Ardent' for p in g['permanents'])
    if not named():  # the game may have cast it already
        enter(g, 'Weftstalker Ardent')
    life = g['standing']()[0]['life']
    g['copy_artifact'](take(g, 'Palladium Myr'), g['turn'], plain=True)
    return life - g['standing']()[0]['life'], named()


dealt, ardents = stage([('Palladium Myr', 1), ('Weftstalker Ardent', 1)], myr_damage)
check('a copied artifact creature is one arrival to Weftstalker Ardent', dealt == ardents, (dealt, ardents))


# Wayfarer's Bauble finds its land only when {2} is paid to sacrifice it: the replicate price covers that
def bauble(g):
    enter_hugh(g)
    table = g['table']
    card = take(g, "Wayfarer's Bauble")
    g['owed'].clear()
    g['on_spell_cast'](card, g['turn'])
    prices = [price for price, effect, _ in g['owed'] if effect.get('replicate')]
    lands = sum(1 for e in table.battlefield if e['land'])
    g['pay_owed'](g['turn'], [{'U'}] * 5)
    return prices, sum(1 for e in table.battlefield if e['land']) - lands


def enter_hugh(g):
    if not any(p['card']['name'] == 'Hugh, First of Many' for p in g['permanents']):
        enter(g, 'Hugh, First of Many')


got = stage([("Wayfarer's Bauble", 1), ('Hugh, First of Many', 1)], bauble)
check("a copy of Wayfarer's Bauble costs replicate and its own activation, then finds a land", got == ([5, 5], 1), got)


# --- the games themselves: the decks that raised, played through
def plays(cards, commander, games=60):
    deck, cmd, colors, combos, _ = prep(cards, commander)
    rng = random.Random(5)
    for _ in range(games):
        t._play(deck, cmd, colors, combos, rng, None)
    return True


check('Hugh games with creature artifacts play through', plays([('Solemn Simulacrum', 6), ('Thought Vessel', 6), ('Palladium Myr', 6), ('Island', 22), ('Plains', 8), ('Swamp', 8)], 'Hugh, First of Many'))
check('Opus games with cheap instants play through', plays([('Deluge Virtuoso', 8), ('Opt', 16), ('Island', 30)], 'Echo, Perceptive Prodigy'))
print('FAILURES:', fails or 'none')
