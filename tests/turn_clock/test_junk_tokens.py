import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
tracked = instrumented(extra=', junk=junk_artifacts')
def junk(cards, seeds=40):
    return sum(peek(cards, None, 7, s, None, tracked)['junk'] for s in range(seeds)) / seeds
many = junk([('Bill the Pony', 4), ('Orchard Strider', 4), ('Cat Collector', 4), ('Forest', 14), ('Plains', 10)])
none = junk([('Grizzly Bears', 4), ('Forest', 14), ('Plains', 10)])
check('Food and the like count as artifacts on the table', many > 1 and none == 0, (many, none))
print('FAILURES:', fails or 'none')
