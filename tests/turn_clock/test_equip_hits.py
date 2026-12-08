import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def hits(name):
    deck, cmd, *_ = prep([(name, 1)], None)
    return deck[0]['profile']['equipment']['hits']
check('Sword of Fire and Ice: two damage and a card', any(h['one'] == 2 and h['draw'] == 1 for h in hits('Sword of Fire and Ice')), hits('Sword of Fire and Ice'))
check('Sword of Wealth and Power: a Treasure', any(h['treasure'] == 1 for h in hits('Sword of Wealth and Power')), hits('Sword of Wealth and Power'))
check('Buster Sword: a card', any(h['draw'] == 1 for h in hits('Buster Sword')), hits('Buster Sword'))
off = instrumented(swap=('                    for trigger in item["hits"] * times(bearer):', '                    for trigger in []:'))
deck = [('Sword of Fire and Ice', 2), ('Grizzly Bears', 14), ('Island', 8), ('Forest', 8)]
def took(n_, seeds=100):
    return sum(peek(deck, None, 6, s, None, n_)['hand'] for s in range(seeds)) / seeds
check('the Sword adds cards when its creature connects', took(ns) > took(off), (took(ns), took(off)))
def swings(name):
    deck, cmd, *_ = prep([(name, 1)], None)
    return deck[0]['profile']['equipment']['swings']
check('Sword of the Animist fetches a land when its creature attacks', any(h['land_fetch'] == 1 for h in swings('Sword of the Animist')), swings('Sword of the Animist'))
check('Baseball Bat taps something of theirs: nothing to read', not swings('Baseball Bat'), swings('Baseball Bat'))
off2 = instrumented(swap=('                    for trigger in item["swings"] * (1 + extra_triggers("attack")):', '                    for trigger in []:'))
deck2 = [('Sword of the Animist', 2), ('Grizzly Bears', 14), ('Forest', 12)]
def lands(n_, seeds=100):
    return sum(len(peek(deck2, None, 7, s, None, n_)['lands']) for s in range(seeds)) / seeds
check('the Animist adds lands as it swings', lands(ns) > lands(off2), (lands(ns), lands(off2)))
check("Reaper's Talisman: two life lost by the defender, only when its creature swings alone", any(h['alone'] and h['one'] == 2 and h['gain'] == 2 for h in swings("Reaper's Talisman")), swings("Reaper's Talisman"))
print('FAILURES:', fails or 'none')
