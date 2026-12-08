import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def hits(name):
    return profile_of(name)['hit_effects']
check('Ancient Copper Dragon makes ten Treasures a hit', hits('Ancient Copper Dragon') and hits('Ancient Copper Dragon')[0]['treasure'] == 10, hits('Ancient Copper Dragon'))
check('Unstoppable Slasher halves their life', hits('Unstoppable Slasher') and hits('Unstoppable Slasher')[0]['halve'], hits('Unstoppable Slasher'))
check('Carnivorous Cultivator brings a land back', any(h['regrow'] == 'land' for h in hits('Carnivorous Cultivator // Enroot')), hits('Carnivorous Cultivator // Enroot'))
slasher = total([('Unstoppable Slasher', 6), ('Swamp', 20)], None)
bears = total([('Grizzly Bears', 6), ('Swamp', 20)], None)
check('half a life total off a hit kills sooner than a plain body', slasher < bears, (slasher, bears))
print('FAILURES:', fails or 'none')
