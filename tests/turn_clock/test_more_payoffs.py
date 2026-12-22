import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# more popular lines: Psychic Frog, Curiosity Crafter, Goldvein Hydra, Ouroboroid, Surrak and Goreclaw, Shelinda, Tocasia's Welcome, Anim Pakal,
# Seizan, Duelist's Heritage, Chocobo Knights, Defiler of Vigor

def run(names, look, turn=3, off=None, setup=None, extra=(), at=None):
    """`look(game)` at the start of turn `at` (default the next one), after `names` went out on `turn` and `setup(game)` ran."""
    at = at or turn + 1
    seen = {}
    def stage(g, now):
        if now == turn:
            for n in names:
                enter(g, n)
            if setup:
                setup(g)
            if at == turn:
                seen['v'] = look(g)
        if now == at and at != turn and 'v' not in seen:
            seen['v'] = look(g)
    n = instrumented(swap=('        turn_now = turn\n', '        turn_now = turn\n        if turn >= 3:\n            STAGE[0](locals(), turn)\n'))
    n['BLOCKS'] = t.BLOCKS = False
    n['STAGE'] = (stage,)
    kept = getattr(t, off) if off else None
    if off:
        setattr(t, off, re.compile(r'^never$'))
    try:
        deck, cmd, colors, combos, _ = prep([(x, 1) for x in list(names) + list(extra)] + [('Forest', 40)], None)
        n['_play'](deck, cmd, colors, combos, random.Random(2), None)
    finally:
        if off:
            setattr(t, off, kept)
    return seen['v']

library = lambda g: len(g['table'].library)
counters = lambda g: sorted(c['counters'] for c in g['creatures'])
hurt = lambda g: g['damage']

frog = run(['Psychic Frog'], library)
no_frog = run(['Psychic Frog'], library, off='_HIT_DRAW_RE')
check('Psychic Frog draws when it hits a player', no_frog - frog == 1, (frog, no_frog))

def token(g):
    g['make_tokens']([(1, 1, frozenset({'Goblin'}), False, 1, frozenset())], 3)
    for c in g['creatures']:
        c['ready'] = 0
crafter = run(['Curiosity Crafter'], library, setup=token)
no_crafter = run(['Curiosity Crafter'], library, setup=token, off='_TEAM_HIT_DRAW_RE')
check('Curiosity Crafter draws for a token that connects, not for itself', no_crafter - crafter == 1, (crafter, no_crafter))

def grown(g):
    for c in g['creatures']:
        c['counters'] = 3
        c['power'] = 0
def death(g):
    before = g['treasures_out']()
    g['give_up'](next(c for c in g['creatures'] if c['counters'] == 3), 3)
    return g['treasures_out']() - before
hydra = run(['Goldvein Hydra'], lambda g: death(g), setup=grown, at=3)
check('Goldvein Hydra leaves a Treasure for each point of power', hydra == 3, hydra)

ouro = run(['Ouroboroid', 'Grizzly Bears'], counters)
check('Ouroboroid puts counters on every creature at combat', ouro and min(ouro) >= 1, ouro)

def newcomer(g, name):
    before = {id(c) for c in g['creatures']}
    g['deal_each'](g['resolve'](take(g, name), 3))
    return next(c for c in g['creatures'] if id(c) not in before)
def surrak(g):
    bear = newcomer(g, 'Grizzly Bears')
    return bear['counters'], bear['ready']
got = run(['Surrak and Goreclaw'], surrak, extra=['Grizzly Bears'], at=3)
check('Surrak and Goreclaw gives a new creature a counter and haste', got == (1, 3), got)
def shelinda(g, name):
    other = newcomer(g, name)
    return other['counters'], next(c['counters'] for c in g['creatures'] if (c.get('card') or {}).get('name') == 'Shelinda, Yevon Acolyte')
small = run(['Shelinda, Yevon Acolyte'], lambda g: shelinda(g, 'Mother of Runes'), extra=['Mother of Runes'], at=3)
big = run(['Shelinda, Yevon Acolyte'], lambda g: shelinda(g, 'Craw Wurm'), extra=['Craw Wurm'], at=3)
check('Shelinda grows a smaller newcomer, and itself for a bigger one', small == (1, 0) and big == (0, 1), (small, big))

def drawn_by(g, names):
    before = g['table'].drawn
    for n in names:
        newcomer(g, n)
    return g['table'].drawn - before
cheap = run(['Tocasia\'s Welcome'], lambda g: drawn_by(g, ['Grizzly Bears', 'Mother of Runes']), extra=['Grizzly Bears', 'Mother of Runes'], at=3)
dear = run(['Tocasia\'s Welcome'], lambda g: drawn_by(g, ['Craw Wurm']), extra=['Craw Wurm'], at=3)
check('Tocasia\'s Welcome draws once a turn for creatures with mana value 3 or less', cheap == 1 and dear == 0, (cheap, dear))

def gnomes(g):
    return sum(1 for c in g['creatures'] if 'Gnome' in c['subtypes']), max(c['counters'] for c in g['creatures'])
pakal = run(['Anim Pakal, Thousandth Moon', 'Grizzly Bears'], gnomes)
check('Anim Pakal grows and sends a Gnome in attacking', pakal == (1, 1), pakal)

seizan = prep([('Seizan, Perverter of Truth', 1)], 'Krenko, Mob Boss')[0][0]['profile']
check('Seizan costs each opponent 2 life every upkeep and draws you two', seizan['opp_upkeep'] == 2 and seizan['confidant'] == 2, (seizan['opp_upkeep'], seizan['confidant']))

def marked(g):
    for c in g['creatures']:
        c['counters'] = 1
heritage = run(['Duelist\'s Heritage', 'Craw Wurm'], hurt)
no_heritage = run(['Rest in Peace', 'Craw Wurm'], hurt)
check('Duelist\'s Heritage doubles the biggest attacker', heritage - no_heritage == 6, (heritage, no_heritage))
knights = run(['Chocobo Knights', 'Craw Wurm'], hurt, setup=marked)
no_knights = run(['Rest in Peace', 'Craw Wurm'], hurt, setup=marked)
check('Chocobo Knights doubles the attackers with counters', knights - no_knights == 4 + 7 + 4, (knights, no_knights))  # its own hit, the Wurm's doubled, its own doubled

def defiler(g, name):
    g['on_spell_cast'](take(g, name), 3)
    return next(c['counters'] for c in g['creatures'] if (c.get('card') or {}).get('name') == 'Defiler of Vigor')
green = run(['Defiler of Vigor'], lambda g: defiler(g, 'Grizzly Bears'), extra=['Grizzly Bears', 'Giant Growth'], at=3)
spell = run(['Defiler of Vigor'], lambda g: defiler(g, 'Giant Growth'), extra=['Grizzly Bears', 'Giant Growth'], at=3)
check('Defiler of Vigor puts a counter on each creature for a green permanent spell only', green == 1 and spell == 0, (green, spell))
print('FAILURES:', fails or 'none')
