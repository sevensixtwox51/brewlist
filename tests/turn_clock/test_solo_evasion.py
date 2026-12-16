"""Evasion against the solo game's blockers (fear, shadow, protection, needing three) and keywords handed to a group of your creatures."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def getc(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return next(x for x in deck if x['name'] == name)


def group(line):
    return t._group_grant(line)


check('"Other Birds you control have vigilance" is a grant to Birds', group('other birds you control have vigilance.') == (('subtype', frozenset({'Bird'})), frozenset({'vigilance'})), group('other birds you control have vigilance.'))
check('counters name the group', group('each creature you control with a +1/+1 counter on it has menace.') == (('counter',), frozenset({'menace'})), group('each creature you control with a +1/+1 counter on it has menace.'))
check('tokens', group('creature tokens you control have deathtouch.') == (('token',), frozenset({'deathtouch'})), group('creature tokens you control have deathtouch.'))
check('lands are not creatures', group('lands you control have hexproof.') is None, group('lands you control have hexproof.'))
check('the plain team grant is left to its own reading', group('creatures you control have trample.') is None, group('creatures you control have trample.'))
check('small creatures can be made unblockable', group("creatures you control with power or toughness 1 or less can't be blocked.")[1] == {'unblockable'}, '')
own = t._keyword_evasion(["~ can't be blocked except by three or more creatures.", 'protection from black and from red'])
check('own limits on blockers are read', own == {'need3', 'pro:B', 'pro:R'}, own)


# against blockers: a lone attacker with shadow is never stopped
def damage(extra):
    ns['BLOCKS'] = True
    return sum(peek([('Plains', 40), (extra, 20)], 'Isamaru, Hound of Konda', 9, seed, None)['damage'] for seed in range(30))


shadow, plain = damage('Soltari Priest'), damage('Glory Seeker')
check('a shadow creature connects where a plain one is stopped', shadow > plain, (shadow, plain))

print('FAILURES:', fails if fails else 'none')
