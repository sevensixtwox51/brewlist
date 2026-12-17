"""Every owned card that lets you play from the top of the library really does: the library runs down faster with it than with a
plain card of the same price, in a deck full of what it can play."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
CMD = 'Kothophed, Soul Hoarder'
W = instrumented(extra=', lib=len(table.library), lands_out=sum(1 for e in table.battlefield if e["land"])')
BASICS = [('Swamp', 4), ('Island', 4), ('Forest', 4), ('Mountain', 4), ('Plains', 4)]


def library_left(cards, seeds=50, turns=10):
    return sum(peek(cards, CMD, turns, s, None, W)['lib'] for s in range(seeds)) / seeds


def lands_out(cards, seeds=50, turns=10):
    return sum(peek(cards, CMD, turns, s, None, W)['lands_out'] for s in range(seeds)) / seeds


# card -> (what the rest of the deck is full of, a plain stand-in)
CASES = (
    ('Future Sight', [('Hill Giant', 14), ('Island', 20)], 'Grizzly Bears'),
    ('Vizier of the Menagerie', [('Hill Giant', 22), ('Forest', 14)], 'Grizzly Bears'),
    ('Mystic Forge', [('Sol Ring', 1), ('Mind Stone', 1), ('Hill Giant', 6), ('Forest', 20), ('Wayfarer\'s Bauble', 1), ('Arcane Signet', 1), ('Thran Dynamo', 1), ('Gilded Lotus', 1), ('Everflowing Chalice', 1)], 'Mind Stone'),
    ('Korlessa, Scale Singer', [('Firespitter Whelp', 20), ('Mountain', 16)], 'Grizzly Bears'),
    ('Thundermane Dragon', [('Serra Angel', 20), ('Plains', 8), ('Mountain', 8)], 'Grizzly Bears'),
    ('Ka-Zar of the Savage Land', [('Forest', 30), ('Hill Giant', 6)], 'Grizzly Bears'),
    ('Oracle of Mul Daya', [('Forest', 30), ('Hill Giant', 6)], 'Grizzly Bears'),
    ('Augur of Autumn', [('Forest', 30), ('Hill Giant', 6)], 'Grizzly Bears'),
)
for name, filler, stand_in in CASES:
    with_it = library_left([*BASICS, *filler, (name, 4)])
    without = library_left([*BASICS, *filler, (stand_in, 4)])
    check(f'{name} plays cards off the top', with_it < without - 0.05, (round(with_it, 2), round(without, 2)))
print('FAILURES:', fails if fails else 'none')
