"""Opponents who fight back: the answers in your deck have to count for something."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import fight


def one(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


check('Counterspell is a counter', one('Counterspell').get('counter')['tax'] == 0, one('Counterspell').get('counter'))
check('Mana Leak can be paid for', fight.counter_of('Instant', 'Counter target spell unless its controller pays {3}.') ['tax'] == 3, '')
check('Essence Scatter stops no removal', fight.counter_of('Instant', 'Counter target creature spell.') is None, '')
check('nor does a counter for artifacts and creatures', fight.counter_of('Instant', 'Counter target artifact or creature spell.') is None, '')
check('Dispel stops no wipe', fight.counter_of('Instant', 'Counter target instant spell.')['vs'] == ('instant',), '')
check('Swan Song stops both', fight.counter_of('Instant', 'Counter target enchantment, instant, or sorcery spell.')['vs'] == ('instant', 'sorcery'), '')
check('a color blast only sometimes', fight.counter_of('Instant', 'Counter target blue spell.')['share'] < 1, '')
takes = lambda type_line, text: (fight.hate_answer_of(type_line, text) or {}).get('kinds')
check('Shatter takes only artifacts', takes('Instant', 'Destroy target artifact.') == {'artifact'}, takes('Instant', 'Destroy target artifact.'))
check('a permanent means both', takes('Sorcery', 'Destroy target nonland permanent.') == {'artifact', 'enchantment'}, '')
check('nonartifact creature removal takes neither', takes('Instant', 'Destroy target nonartifact, nonblack creature.') is None, '')
check('nor does flickering your own', takes('Instant', 'Exile target artifact you control, then return it to the battlefield.') is None, '')
check("and theirs is fine", takes('Instant', "Exile target enchantment you don't control.") == {'enchantment'}, takes('Instant', "Exile target enchantment you don't control."))
check('Holy Day is a fog', one('Holy Day').get('fog'), '')
check('ward on the card', fight.warded_of('x', 'Flying\nWard {2}'), '')
check('ward handed to the team', fight.team_ward_of('Goblins you control have menace.\nOther creatures you control have ward {1}.'), '')
check('Disenchant gets rid of their permanent', one('Disenchant').get('hate_answer', {}).get('how') == 'cast', one('Disenchant').get('hate_answer'))
check('an enters trigger does too', fight.hate_answer_of('Creature', 'When this creature enters, destroy target artifact or enchantment.')['how'] == 'enters', '')
check("can't be countered, for your creatures", fight.uncounterable_of("Creature spells you control can't be countered.") == (False, 'creature'), '')

BASE = [('Plains', 20), ('Island', 18), ('Serra Angel', 10), ('Savannah Lions', 10), ('Grizzly Bears', 6), ('Sol Ring', 1)]
CMD = 'Isamaru, Hound of Konda'
ns['BLOCKS'] = t.BLOCKS = True


def games(extra, mode, n=400, turns=12, strip=None):
    ns['MAX_TURN'] = turns
    deck, cmd, colors, combos, _ = prep(BASE + extra, CMD)
    for x in deck:
        if x['name'] == strip:  # the same card, with nothing it can answer
            x['counter'] = None
    return [ns['_play'](deck, cmd, colors, combos, random.Random(s), mode) for s in range(n)]


plain, fought = games([('Wastes', 24)], None), games([('Wastes', 24)], 'fight')
kills = lambda runs: sum(r['kill_turn'] is not None for r in runs)
check('fighting back costs you kills', kills(fought) < kills(plain), (kills(plain), kills(fought)))
check('you can lose', sum(r['died'] for r in fought) > 0 and not any(r['died'] for r in plain), sum(r['died'] for r in fought))
check('the same shuffle without them is unchanged', kills(games([('Wastes', 24)], None)) == kills(plain), '')

damage = lambda runs: sum(r['damage'] for r in runs)
fogs = games([('Holy Day', 24)], 'fight')
check('a fog saves you', sum(r['died'] for r in fogs) < sum(r['died'] for r in fought), (sum(r['died'] for r in fogs), sum(r['died'] for r in fought)))
guarded = games([('Counterspell', 24)], 'fight')
idle = games([('Counterspell', 24)], 'fight', strip='Counterspell')  # the same cards, none of them answering their removal
check('counterspells protect the board', damage(guarded) > damage(idle), (damage(guarded), damage(idle)))
print('FAILURES:', fails if fails else 'none')
