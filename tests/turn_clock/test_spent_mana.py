import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())

# "Mana spent" is the mana that was taken to pay, not the card's mana value: nothing for a spell cast free, less with a cost
# reducer, more with X. And a keyword line may start with ward ("Ward {1}, haste").

check('Colorstorm Stallion has haste behind its ward', profile_of('Colorstorm Stallion')['haste'], profile_of('Colorstorm Stallion').get('haste'))

DECK = [(name, 1) for name in ('Colorstorm Stallion', 'Omniscience', 'Goblin Electromancer', 'Banefire', 'Increasing Devotion', 'Sahagin',
                               'Manaform Hellkite', 'Cultivate')] + [('Plains', 40), ('Mountain', 20)]
MANA = [set('WUBRG') for _ in range(12)]

def take(g, name):  # the harness's, but a land in hand carries no name
    for zone in (g['table'].hand, g['table'].library):
        for c in zone:
            if c.get('name') == name:
                zone.remove(c)
                return c
    return dict(next(c for c in g['deck'] if c.get('name') == name))

def stallions(g):
    return sum(1 for p in g['permanents'] if p['card']['name'] == 'Colorstorm Stallion')

def held(g, name):
    """That card, in hand."""
    card = take(g, name)
    g['table'].hand.append(card)
    return card

def stage(what, first=('Colorstorm Stallion',), turn=6):
    got = {}
    def setup(g):
        g['permanents'][:], g['creatures'][:] = [], []
        for name in first:
            enter(g, name)
        got['out'] = what(g)
    scene(DECK, setup, None, turn)
    return got.get('out')

def cast(g, name, x=None, cost=None, pool=12):
    """Cast `name` from hand through the game's own payment; how many Stallions that added."""
    card = held(g, name)
    if x is not None:
        card['_x'] = x
    before = stallions(g)
    left = g['cast_from_hand'](card, g['turn'], list(MANA[:pool]), cost, as_itself=False)
    assert left is not None, name + ' could not be paid for'
    return stallions(g) - before

def free(g, name):
    before = stallions(g)
    g['free_cast'](held(g, name), g['turn'])
    return stallions(g) - before

got = stage(lambda g: cast(g, 'Increasing Devotion'))
check('five mana paid earns the bonus', got == 1, got)
got = stage(lambda g: free(g, 'Increasing Devotion'))
check('a spell cast free (cascade) does not', got == 0, got)
got = stage(lambda g: cast(g, 'Increasing Devotion', pool=0), first=('Colorstorm Stallion', 'Omniscience'))
check('nor one Omniscience pays for', got == 0, got)
got = stage(lambda g: cast(g, 'Increasing Devotion'), first=('Colorstorm Stallion', 'Goblin Electromancer'))
check('a cost reducer makes a five-drop cost four: no bonus', got == 0, got)
got = stage(lambda g: cast(g, 'Banefire', x=4))
check('mana put into X counts', got == 1, got)
got = stage(lambda g: cast(g, 'Banefire', x=2))
check('but only what was put in', got == 0, got)
got = stage(lambda g: cast(g, 'Increasing Devotion', cost=({}, 4)))
check('a cheaper price paid another way (flashback, retrace) is what was spent', got == 0, got)

def after_looking(g):
    card = held(g, 'Increasing Devotion')
    g['pay_for'](card, list(MANA))  # only asked whether it could be paid for
    before = stallions(g)
    g['free_cast'](card, g['turn'])
    return stallions(g) - before
got = stage(after_looking)
check('asking what a card would cost is not spending it', got == 0, got)

# "if at least four mana was spent to cast it" and "where X is the amount of mana spent"
def sahagin(how):
    def run(g):
        body = next(p for p in g['permanents'] if p['card']['name'] == 'Sahagin')['creature']
        before = body['counters']
        how(g, 'Increasing Devotion')
        return body['counters'] - before
    return stage(run, first=('Sahagin',))
got = sahagin(cast), sahagin(free)
check('Sahagin counts the mana spent, not the mana value', got == (1, 0), got)

def hellkite(how):
    def run(g):
        before = len(g['creatures'])
        how(g, 'Increasing Devotion')
        return [c['power'] for c in g['creatures'][before:] if 'Dragon' in c['subtypes']]
    return stage(run, first=('Manaform Hellkite',))
got = hellkite(cast), hellkite(free)
check('Manaform Hellkite makes a Dragon as big as the mana spent', got == ([5], []), got)

print('FAILURES:', len(fails) if fails else 'none')
