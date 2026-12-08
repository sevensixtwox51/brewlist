import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import mana_sim as ms

def draw_of(name):
    deck, cmd, *_ = prep([(name, 1), ('Island', 1)])
    return next(x for x in deck if x['name'] == name).get('draw')
check('Faithless Looting loots two', (draw_of('Faithless Looting') or {}).get('loot') == 2, draw_of('Faithless Looting'))
check('Cloistered Telepath loots one on entering', (draw_of('Cloistered Telepath') or {}).get('loot') == 1, draw_of('Cloistered Telepath'))
check('a plain draw spell is not a loot', 'loot' not in (draw_of('Divination') or {'x': 1}), draw_of('Divination'))

# a loot is cast with spare mana and trades spare lands for fresh cards
def run(cards, games=60, turns=10):
    deck, cmd, colors, combos, _ = prep(cards)
    t.TRACE, t.MAX_TURN = True, turns
    casts = thrown = damage = 0
    try:
        for s in range(games):
            b = t._play(deck, cmd, colors, combos, random.Random(s), None)['board']
            casts += b['history'][-1][1]
            thrown += sum(1 for n in b['yard'] if n == 'Mountain')
            damage += b['history'][-1][0]
    finally:
        t.TRACE, t.MAX_TURN = False, 12
    return casts / games, thrown / games, damage / games
loot, plain = run([('Faithless Looting', 6), ('Mountain', 28), ('Juggernaut', 6)]), run([('Mountain', 34), ('Juggernaut', 6)])
check('a land-heavy deck casts its Faithless Looting', loot[0] > plain[0] + 0.8, (loot, plain))
check('and throws spare lands away for it', loot[1] > plain[1] + 2, (loot, plain))
check('and finds more to cast', loot[2] > plain[2], (loot, plain))
# a land card into the hand
check("Pilgrim's Eye fetches a basic land into the hand", (draw_of("Pilgrim's Eye") or {}).get('fetch') == 'basic', draw_of("Pilgrim's Eye"))
check('Changeling Wayfinder does too', (draw_of('Changeling Wayfinder') or {}).get('fetch') == 'basic', draw_of('Changeling Wayfinder'))
check('a draw spell is not a fetch', 'fetch' not in (draw_of('Divination') or {}), '')
eye, none = run([("Pilgrim's Eye", 8), ('Mountain', 14), ('Juggernaut', 18)], turns=5), run([('Mountain', 22), ('Juggernaut', 18)], turns=5)
check("Pilgrim's Eye helps a land-light deck hit its drops", eye[2] > none[2], (eye, none))
# a card back from the graveyard
check('Eternal Witness brings any card back', (draw_of('Eternal Witness') or {}).get('regrow') == 'card', draw_of('Eternal Witness'))
check('Elvish Regrower brings a permanent back', (draw_of('Elvish Regrower') or {}).get('regrow') == 'permanent', draw_of('Elvish Regrower'))
check('Zealous Lorecaster brings an instant or sorcery back', (draw_of('Zealous Lorecaster') or {}).get('regrow') == 'instant or sorcery', draw_of('Zealous Lorecaster'))
def yard_size(cards, games=60, turns=8):
    deck, cmd, colors, combos, _ = prep(cards)
    t.TRACE, t.MAX_TURN = True, turns
    try:
        return sum(len(t._play(deck, cmd, colors, combos, random.Random(s), None)['board']['yard']) for s in range(games)) / games
    finally:
        t.TRACE, t.MAX_TURN = False, 12
witness = yard_size([('Eternal Witness', 8), ('Faithless Looting', 6), ('Forest', 14), ('Mountain', 6), ('Juggernaut', 6)])
control = yard_size([('Hill Giant', 8), ('Faithless Looting', 6), ('Forest', 14), ('Mountain', 6), ('Juggernaut', 6)])
check('Eternal Witness takes cards out of the graveyard', witness < control - 0.3, (witness, control))
deck, *_ = prep([("Teferi's Protection", 1), ('Island', 1)])
check("Teferi's Protection exiles itself, so nothing can bring it back", next(x for x in deck if x['name'] == "Teferi's Protection")['self_exile'] is True, '')
deck, *_ = prep([('Divination', 1), ('Island', 1)])
check('Divination does not', next(x for x in deck if x['name'] == 'Divination')['self_exile'] is False, '')
print('FAILURES:', fails or 'none')
