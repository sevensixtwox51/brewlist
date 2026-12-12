import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
# "each opponent may sacrifice ... if they don't": the choice is theirs, so they pay while they have something to give
DECK = [('Swamp', 45), ('Night\'s Whisper', 54)]     # nothing else hurts an opponent
was = t.BLOCKS
t.BLOCKS = True       # opponents have creatures
paying = total(DECK, 'Fandaniel, Telophoroi Ascian')
t.BLOCKS = False      # an open board: none to give up
helpless = total(DECK, 'Fandaniel, Telophoroi Ascian')
t.BLOCKS = was
check('Fandaniel kills later when opponents can sacrifice creatures to it', paying > helpless + 0.5, (paying, helpless))
print('FAILURES:', fails or 'none')
