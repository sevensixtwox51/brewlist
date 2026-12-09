import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
deck, *_ = prep([('The Soul Stone', 1), ('Swamp', 1)])
stone = next(x for x in deck if x['name'] == 'The Soul Stone')
body = stone.get('body_profile') or {}
check('The Soul Stone reads its harness price and the upkeep reanimation', (body.get('harness') or {}).get('mana') == 7 and body['harness'].get('back'), body.get('harness'))
W = instrumented()
base = [('Swamp', 20), ('Faithless Looting', 4), ('Kitchen Finks', 4), ('Gray Merchant of Asphodel', 4), ('Raise the Alarm', 4)]
def dmg(extra, seeds=50):
    return sum(peek([*base, *extra], 'Tyrox, Saurid Tyrant', 12, s, None, W)['damage'] for s in range(seeds)) / seeds
more, less = dmg([('The Soul Stone', 1)]), dmg([('Swamp', 1)])
check('and it does not hurt', more >= less - 1, (more, less))
print('FAILURES:', fails or 'none')
