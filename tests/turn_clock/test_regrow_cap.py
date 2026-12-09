import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def draw_info(name):
    deck, *_ = prep([(name, 1), ('Island', 1)])
    return next(x for x in deck if x['name'] == name).get('draw')
check('Disciple of the Sun brings back a permanent of mana value 3 or less', (draw_info('Disciple of the Sun') or {}).get('regrow') == 'permanent<=3', draw_info('Disciple of the Sun'))
check('Wayspeaker Bodyguard a nonland one of 2 or less', (draw_info('Wayspeaker Bodyguard') or {}).get('regrow') == 'nonland<=2', draw_info('Wayspeaker Bodyguard'))
print('FAILURES:', fails or 'none')
