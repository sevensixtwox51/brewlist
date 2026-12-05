import os, sys
import sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
ns = instrumented(', cast=cast_count, poison=poison, tpoison=table_poison, monarch=monarch, clues=clues, extra=extra_turns, library=len(table.library), gained=gained, power=[power_of(c) for c in creatures], ctr=sum(c["counters"] for c in creatures), table=table_turn')
def run(cards, cmd='Krenko, Mob Boss', turns=9, key=None, n=60):
    return round(sum(key(peek(cards, cmd, turns, s, n=ns)) for s in range(n)) / n, 3)
def kill(cards, cmd='Krenko, Mob Boss', games=400):
    deck, c, colors, combos, _ = prep(cards, cmd); rng = random.Random(1)
    return round(sum(t._play(deck, c, colors, combos, rng)['kill_turn'] or 13 for _ in range(games)) / games, 2)
def without(keys, fn):
    """fn() with those profile keys / keywords blanked."""
    saved = t._profile
    def blank(*a):
        p = saved(*a)
        if p:
            for k in keys:
                if k in p: p[k] = type(p[k])()
            p['keywords'] = p['keywords'] - set(keys)
        return p
    t._profile = blank
    try: return fn()
    finally: t._profile = saved
def read(name):
    deck, *_ = prep([(name, 1)], 'Krenko, Mob Boss'); return deck[0]
def eff(name, key):
    return sum(e.get(key, 0) for e in (read(name)['profile'] or {}).get('etb_special', []))
for name, key in [('Palace Jailer', 'monarch'), ('Time Warp', 'extra_turn'), ('Temporal Mastery', 'extra_turn'), ('Thraben Inspector', 'investigate'),
                  ("Raffine's Informant", 'connive'), ('Merfolk Branchwalker', 'explore')]:
    check(f'{name}: {key} read', eff(name, key) == 1, eff(name, key))
check('Thraben Inspector draws only when the Clue is cracked', not read('Thraben Inspector').get('draw'))
check('flashback read', read('Think Twice').get('again', {}).get('mv') == 3 and read('Firebolt')['again']['mv'] == 5 and read('Deep Analysis')['again']['mv'] == 2)
check('escape read', read('Cling to Dust')['again'] == {'pips': {'B': 1}, 'mv': 4, 'exiles': 5})
for kws, name, land in [(['prowess'], 'Monastery Swiftspear', 'Mountain'), (['exalted'], 'Aven Squire', 'Plains'), (['mobilize'], 'Voice of Victory', 'Plains')]:
    cards = [(land, 50), (name, 20), ('Shock' if land == 'Mountain' else 'Grizzly Bears' if land == 'Forest' else 'Savannah Lions', 29)]
    a = kill(cards); b = without(kws, lambda: kill(cards))
    check(f'{kws[0]} speeds the kill', a < b, (a, b))
cards = [('Plains', 45), ('Syndic of Tithes', 20), ('Savannah Lions', 34)]
a = run(cards, key=lambda r: r['damage'] ); b = without(['extort'], lambda: run(cards, key=lambda r: r['damage']))
check('extort drains', a > b, (a, b))
cards = [('Mountain', 50), ('Shock', 30), ('Grapeshot', 19)]
a = run(cards, turns=7, key=lambda r: r['damage']); b = without(['storm'], lambda: run(cards, turns=7, key=lambda r: r['damage']))
check('storm copies add damage', a > b, (a, b))
cards = [('Forest', 40), ('Island', 10), ('Blighted Agent', 30), ('Grizzly Bears', 19)]
r = [peek(cards, 'Krenko, Mob Boss', 12, s, n=ns) for s in range(40)]
check('infect gives poison, and poison kills', sum(x['poison'] for x in r) > 0 and any(x['kill'] for x in r), (max(x['poison'] for x in r), sum(bool(x['kill']) for x in r)))
cards = [('Plains', 50), ('Jawbone Duelist', 30), ('Savannah Lions', 19)]
check('toxic gives poison', run(cards, key=lambda r: r['poison']) > 1)
cards = [('Plains', 50), ('Palace Jailer', 20), ('Savannah Lions', 29)]
a = run(cards, turns=10, key=lambda r: r['library']); b = run([('Plains', 50), ('Savannah Lions', 49)], turns=10, key=lambda r: r['library'])
check('the monarch draws extra cards', a < b - 1, (a, b))
cards = [('Island', 50), ('Temporal Mastery', 20), ('Wind Drake', 29)]
a = run(cards, turns=12, key=lambda r: r['damage']); saved = t._EXTRA_TURN_RE; import re
t._EXTRA_TURN_RE = re.compile(r'(?!x)x'); b = run(cards, turns=12, key=lambda r: r['damage']); t._EXTRA_TURN_RE = saved
check('extra turns add attacks', a > b, (a, b))
cards = [('Plains', 50), ('Thraben Inspector', 25), ('Savannah Lions', 24)]
a = run(cards, turns=10, key=lambda r: r['library']); b = run([('Plains', 50), ('Savannah Lions', 49)], turns=10, key=lambda r: r['library'])
check('Clues get cracked', a < b, (a, b))
cards = [('Plains', 50), ("Raffine's Informant", 25), ('Savannah Lions', 24)]
check('connive grows the creature', run(cards, key=lambda r: r['ctr']) > 0.2)
cards = [('Forest', 50), ('Merfolk Branchwalker', 25), ('Grizzly Bears', 24)]
check('explore grows the creature', run(cards, key=lambda r: r['ctr']) > 0.2)
cards = [('Mountain', 55), ('Firebolt', 44)]
a = run(cards, turns=10, key=lambda r: r['damage']); saved = t._FLASHBACK_RE; t._FLASHBACK_RE = re.compile(r'(?!x)x')
b = run(cards, turns=10, key=lambda r: r['damage']); t._FLASHBACK_RE = saved
check('flashback casts a second time', a > b, (a, b))
d = t._effects_in('if you control a wizard, investigate')
check('a conditional investigate is not free', d['investigate'] == 0)
check("a 'whenever you become the monarch' line is not becoming it", not t._effects_in('whenever you become the monarch, draw a card')['monarch'])
print('FAILURES:', fails or 'none')
