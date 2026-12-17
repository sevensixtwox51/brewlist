"""Kicked, evoked and teamwork versions of spells that answer their creatures or protect yours."""
import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())


def variants(name):
    deck, *_ = prep([(name, 1), ('Plains', 1)])
    return [v['variant'] for v in next(x for x in deck if x['name'] == name).get('variants') or ()]


for name, want in (('Into the Roil', 'kick'), ('Tear Asunder', 'kick'), ('Expel the Unworthy', 'kick'), ('Divine Resilience', 'kick'), ('Vicious Offering', 'kick'),
                   ('Rushing River', 'kick'), ('Chocobo Kick', 'kick'), ('Shriekmaw', 'evoke'), ('Grief', 'evoke'), ('Cruel Alliance', 'team'), ('Helicarrier Strike', 'team')):
    check(name, want in variants(name), variants(name))

ns['BLOCKS'] = t.BLOCKS = True
CMD = 'Arcanis the Omnipotent'


def total(extra, n=300):
    ns['MAX_TURN'] = 12
    deck, cmd, colors, combos, _ = prep([('Island', 20), ('Swamp', 10), ('Coral Merfolk', 20), (extra, 25)], CMD)
    return sum(ns['_play'](deck, cmd, colors, combos, random.Random(s))['damage'] for s in range(n))


idle = total('Mind Stone')
for name in ('Shriekmaw', 'Vicious Offering'):
    got = total(name)
    check(name + ' gets damage through', got > idle, (idle, got))
for name in ('Gatekeeper of Malakir', 'Grow from the Ashes'):
    check(name + ' has a kicked version', 'kick' in variants(name), variants(name))
plain = next(x for x in prep([('Gatekeeper of Malakir', 1), ('Swamp', 1)])[0] if x['name'] == 'Gatekeeper of Malakir')
check('the plain Gatekeeper does not make them sacrifice', not any(a.get('foe_hit') for a in plain['profile']['etb_special']), plain['profile']['etb_special'])
print('FAILURES:', fails if fails else 'none')
