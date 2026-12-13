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
print('FAILURES:', fails or 'none')
