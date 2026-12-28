import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# Opus: "If five or more mana was spent to cast that spell, ..." on top of what every instant or sorcery does.
# Increasing Devotion is the five-mana spell, Shock the cheap one.
DECK = [(name, 1) for name in ('Colorstorm Stallion', 'Expressive Firedancer', 'Elemental Mascot', 'Molten-Core Maestro', 'Anointed Procession',
                               'Increasing Devotion', 'Shock', 'Dragon Fodder', 'Raise the Alarm')] + [('Plains', 40)]

def cast(g, name):
    g['on_spell_cast'](take(g, name), g['turn'])

def named(g, name):
    return [p for p in g['permanents'] if p['card']['name'] == name]

def staged(setup, later=None, after=1, turn=6):
    """A game in which `setup` is handed everything at the start of a turn, and `later` the same `after` turns on."""
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn == STAGE[0]:\n            STAGE[1](locals())\n'
                                                       '        if turn == STAGE[0] + STAGE[3]:\n            STAGE[2](locals())\n            return\n'))
    def from_scratch(g):  # whatever the game played by itself on the way here is cleared away
        g['permanents'][:], g['creatures'][:] = [], []
        setup(g)
    n['STAGE'] = (turn, from_scratch, later or (lambda g: None), after)
    deck, cmd, colors, combos, _ = prep(DECK, None)
    n['_play'](deck, cmd, colors, combos, random.Random(1), None)

def table_of(g, lands, hand, library=()):
    """Only these cards: `lands` untapped Plains, this hand, this library."""
    table = g['table']
    plains = take(g, 'Plains')
    cards, top = [take(g, name) for name in hand], [take(g, name) for name in library]
    table.hand[:], table.library[:] = cards, top
    table.battlefield[:] = [table.land_entry(plains, 0, False) for _ in range(lands)]

# -- Colorstorm Stallion: a token that's a copy of it
seen = {}
def stallion(g):
    enter(g, 'Colorstorm Stallion')
    cast(g, 'Shock'); seen['small'] = len(named(g, 'Colorstorm Stallion'))
    cast(g, 'Increasing Devotion'); both = named(g, 'Colorstorm Stallion'); seen['big'] = len(both)
    copy = both[-1]
    seen['copy'] = (bool(copy['card'].get('is_token')), copy['creature']['token'], g['power_of'](copy['creature']), g['power_of'](both[0]['creature']))
    cast(g, 'Increasing Devotion'); seen['again'] = len(named(g, 'Colorstorm Stallion'))
staged(stallion)
check('Stallion: no token from a cheap spell', seen['small'] == 1, seen)
check('Stallion: a big spell makes a copy', seen['big'] == 2, seen)
check('the copy is a token, without the pump the original has', seen['copy'] == (True, True, 3, 5), seen['copy'])
check('the copy has Opus too: each makes another', seen['again'] == 4, seen)

def doubled(g):
    enter(g, 'Anointed Procession'); enter(g, 'Colorstorm Stallion')
    cast(g, 'Increasing Devotion'); seen['doubled'] = len(named(g, 'Colorstorm Stallion'))
staged(doubled)
check('a token doubler doubles the copy', seen['doubled'] == 3, seen['doubled'])

# -- Expressive Firedancer: double strike until end of turn
def dancer(g):
    enter(g, 'Expressive Firedancer')
    body = named(g, 'Expressive Firedancer')[0]['creature']
    cast(g, 'Shock'); seen['cheap'] = (g['power_of'](body), 'double strike' in g['keywords_of'](body))
    cast(g, 'Increasing Devotion'); seen['dear'] = (g['power_of'](body), 'double strike' in g['keywords_of'](body))
def danced(g):
    body = named(g, 'Expressive Firedancer')[0]['creature']
    seen['after'] = (g['power_of'](body), 'double strike' in g['keywords_of'](body))
staged(dancer, danced, after=2)
check('Firedancer: a cheap spell only pumps', seen['cheap'] == (3, False), seen['cheap'])
check('Firedancer: a big spell pumps and gives double strike, which doubles its damage', seen['dear'] == (8, True), seen['dear'])
check('Firedancer: it wears off', seen['after'] == (2, False), seen['after'])

# -- Elemental Mascot: the top card exiled, to be played until the end of your next turn
def mascot(g):
    enter(g, 'Elemental Mascot')
    table_of(g, 0, [], ['Raise the Alarm', 'Plains'])
    table = g['table']
    cast(g, 'Shock'); seen['kept'] = (len(table.library), len(table.hand))
    drawn = table.drawn
    cast(g, 'Increasing Devotion')
    seen['exiled'] = ([(c['name'], c.get('until') == g['turn'] + 1) for c in table.hand], len(table.library), table.drawn - drawn)
staged(mascot)
check('Mascot: a cheap spell exiles nothing', seen['kept'] == (2, 0), seen['kept'])
check('Mascot: a big spell exiles the top card, playable through next turn, and it is not a draw', seen['exiled'] == ([('Raise the Alarm', True)], 1, 0), seen['exiled'])

def soldiers(g):
    return sum(1 for c in g['creatures'] if 'Soldier' in c['subtypes'])
def mascot_turn(lands, after):
    def setup(g):
        enter(g, 'Elemental Mascot')
        table_of(g, lands, ['Increasing Devotion'], ['Plains', 'Raise the Alarm'])  # the Plains is this turn's draw
    staged(setup, lambda g: seen.update(soldiers=soldiers(g), hand=[c['name'] for c in g['table'].hand]), after=after)
    return seen['soldiers'], seen['hand']
now = mascot_turn(8, 1)
check('the exiled card is played the same turn when the mana is there', now[0] == 2, now)
later = mascot_turn(4, 1), mascot_turn(4, 2)  # four Plains and the drawn one pay for Devotion and nothing else
check('and on the next turn when it is not', later[0][0] == 0 and later[1][0] == 2, later)

# -- Molten-Core Maestro: {R} equal to its power
def maestro(g):
    enter(g, 'Molten-Core Maestro')
    body = named(g, 'Molten-Core Maestro')[0]['creature']
    cast(g, 'Shock'); seen['cold'] = (body['counters'], g['cast_red'][0])
    cast(g, 'Increasing Devotion'); seen['hot'] = (body['counters'], g['cast_red'][0], g['power_of'](body))
staged(maestro)
check('Maestro: a cheap spell gives a counter and no mana', seen['cold'] == (1, 0), seen['cold'])
check('Maestro: a big spell gives the counter, then mana equal to its new power', seen['hot'] == (2, 4, 4), seen['hot'])

def forge(creature):
    def setup(g):
        if creature:
            enter(g, creature)
        table_of(g, 5, ['Increasing Devotion', 'Dragon Fodder'])  # no red source but the Maestro
    staged(setup, lambda g: seen.update(goblins=sum(1 for c in g['creatures'] if c['token'] and 'Goblin' in c['subtypes']), left=g['cast_red'][0]))
    return seen['goblins'], seen['left']
hot, cold = forge('Molten-Core Maestro'), forge(None)
check('the mana casts a red spell that same turn', hot == (2, 0), hot)
check('without the Maestro there is no red mana for it', cold == (0, 0), cold)

print('FAILURES:', len(fails) if fails else 'none')
