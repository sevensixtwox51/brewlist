import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/common.py').read())
from brewlist import brewlist_core as core

index = core.gameplay_data_in_index()


def classed(name):
    deck, *_ = prep([(name, 1)], 'Krenko, Mob Boss')
    return deck[0]


def ramp(name):
    card = classed(name)
    return card['mv'] if card['kind'] == 'landramp' else None


# what casting it really gets you, and for how much
for name, mana in (('Rampant Growth', 2), ('Cultivate', 3), ("Nature's Lore", 2), ('Farseek', 2), ('Grow from the Ashes', 3),
                   ('Solemn Simulacrum', 4), ('Springbloom Druid', 3), ("Wayfarer's Bauble", 3), ('Burnished Hart', 6),
                   ("Sami's Curiosity", 3), ('Biomechan Engineer', 4)):
    if core.normalize_name(name) in index:
        check(f'{name}: a land for {mana} mana', ramp(name) == mana, ramp(name))
# waits for a death, a counter or a payment; hangs on a condition; or trades land for land
for name in ('Beamsaw Prospector', 'Divert Disaster', 'Ordeal of Nylea', 'Sword of the Animist', 'Viridian Emissary',
             'Seedship Agrarian', 'Wight of the Reliquary', 'Scapeshift', 'Elvish Reclaimer'):
    if core.normalize_name(name) in index:
        check(f'{name}: no land for casting it', ramp(name) is None, ramp(name))


def info(name):
    deck, *_ = prep([(name, 1)], 'Krenko, Mob Boss')
    return deck[0]


check('Hex Magic: "draw that many" is no known number', not info('Hex Magic').get('draw'), info('Hex Magic').get('draw'))
check('Return of the Wildspeaker needs a creature', info('Return of the Wildspeaker')['draw'].get('creature') is True)
check('Muse Seeker draws and discards', info('Muse Seeker')['profile']['on_cast'][0]['discard'] == 1)
check('an unsolved Case gives nothing', not (info('Case of the Gateway Express')['profile'] or {}).get('anthem'))
check('a threshold sacrifice is no free outlet', not (info('Loot, the Anomaly')['profile'] or {}).get('outlet'))
check('Relic Vial drains nobody without a Cleric', not info('Relic Vial')['profile']['outlet'].get('each'),
      info('Relic Vial')['profile']['outlet'])

relic = info('Relic of Sauron')['profile']
check('Relic of Sauron: a mana ability and a {T} draw on one permanent', relic['mana']['tap'] and relic['activated'][0]['tap'])
print('FAILURES:', fails or 'none')
