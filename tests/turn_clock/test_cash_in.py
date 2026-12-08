import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def hand(name, seeds=60):
    return average([(name, 5), ('Island', 22), ('Grizzly Bears', 4)], None, 10, lambda r: r['hand'], games=seeds)
check('a Mind Stone is cashed in for a card once the lands are plenty', hand('Mind Stone') > hand('Arcane Signet'), (hand('Mind Stone'), hand('Arcane Signet')))
check("Commander's Sphere sacrifices itself for a card too", hand("Commander's Sphere") > hand('Arcane Signet'), (hand("Commander's Sphere"), hand('Arcane Signet')))
print('FAILURES:', fails or 'none')
