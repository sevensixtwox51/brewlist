import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import coverage as cov

reader = cov.Reader(t.ensure_card_stats([]))
def audit(name):
    return cov.audit_card(reader, name, gp[c.normalize_name(name)])
def marks(name):
    return [x['mark'] for x in audit(name)['lines']]

# the gaps found by hand are found by the audit
for name, unread in (('Cloud Key', 2), ('Land Tax', 1), ('Omniscience', 1), ('Eye of Ugin', 2)):
    a = audit(name)
    check(f'{name}: gaps, {unread} unread', a['base'] == 'gaps' and marks(name).count('unread') == unread, marks(name))
a = audit('Icetill Explorer')
check('Icetill: the extra land drop is unread, the graveyard lands and the mill are read',
      [x['mark'] for x in a['lines']] == ['unread', 'read', 'read'], [x['mark'] for x in a['lines']])

# what is read, and what can't matter
check('Sol Ring is read', audit('Sol Ring')['base'] == 'read', marks('Sol Ring'))
check('a keyword line is ignored, not a gap', audit('Serra Angel')['base'] == 'read' and 'ignored' in marks('Serra Angel'), marks('Serra Angel'))
check('Counterspell is ignored: the opponents cast nothing', marks('Counterspell') == ['ignored'], marks('Counterspell'))
check('two mana lines on a land are both read', set(marks('Battlefield Forge')) <= {'read', 'ignored'}, marks('Battlefield Forge'))

# a new text is picked up: the same card with a line taken away is read differently
info = gp[c.normalize_name('Sol Ring')]
entry = cov._entry('Sol Ring', info)
check('the reading changes when the mana line goes', reader.card(entry, info, info['oracle_text']) != reader.card(entry, info, ''), '')
check('a basic land has nothing to audit', cov.audit_card(reader, 'Island', gp[c.normalize_name('Island')]) is None, '')
print('FAILURES:', fails or 'none')
