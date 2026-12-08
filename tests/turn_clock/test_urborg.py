import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def bodies(extra, seeds=60):
    deck = [*extra, ('Island', 30), ('Vampire Nighthawk', 14)]
    return sum(len(peek(deck, 'Tyrox, Saurid Tyrant', 8, s)['creatures']) for s in range(seeds)) / seeds
with_it = bodies([('Urborg, Tomb of Yawgmoth', 8)]); without = bodies([('Island', 8)])
check('Urborg lets Islands pay for black spells', with_it > without + 0.3, (with_it, without))
def vampires(land, seeds=40):
    deck = [(land, 24), ('Vampire Nighthawk', 14)]
    return sum(len(peek(deck, 'Tyrox, Saurid Tyrant', 8, s)['creatures']) for s in range(seeds)) / seeds
cavern, plain = vampires('Cavern of Souls'), vampires('Mountain')
check('Cavern of Souls pays any color for creatures of the type most of the deck shares', cavern > plain + 0.5, (cavern, plain))
print('FAILURES:', fails or 'none')
