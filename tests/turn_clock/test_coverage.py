import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import coverage as cov

reader = cov.Reader(t.ensure_card_stats([]))
def audit(name):
    return cov.audit_card(reader, name, gp[c.normalize_name(name)])
def marks(name):
    return [x['mark'] for x in audit(name)['lines']]

# the gaps found by hand are found by the audit
for name, unread in (('Omniscience', 1), ('Eye of Ugin', 1)):
    a = audit(name)
    check(f'{name}: gaps, {unread} unread', a['base'] == 'gaps' and marks(name).count('unread') == unread, marks(name))
a = audit('Icetill Explorer')
check('Icetill: the extra land drop, the graveyard lands and the mill are all read',
      [x['mark'] for x in a['lines']] == ['read', 'read', 'read'], [x['mark'] for x in a['lines']])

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

# lines no goldfish game can change are ignored with a reason, and an Equipment's cost is read when its bonus is
check('Banishing Light: exiling an opponent card is ignored', set(marks('Banishing Light')) == {'ignored'}, marks('Banishing Light'))
check('Basilisk Collar: deathtouch and lifelink on a wearer, and so its equip cost, are ignored', set(marks('Basilisk Collar')) == {'ignored'}, marks('Basilisk Collar'))
check('Jousting Lance: +2/+0 and the equip cost are read', marks('Jousting Lance') == ['read', 'ignored', 'read'], marks('Jousting Lance'))
check('Hare Apparent: the deck-building line is ignored', 'ignored' in marks('Hare Apparent'), marks('Hare Apparent'))

# the Collection Insights panel: nothing audited yet, then counts, a stale card and grouped wordings
import tempfile, json, hashlib
box = tempfile.mkdtemp()
check('no audit file: the panel says not audited', cov.status(box) == {'audited': False}, cov.status(box))
core_c = cov.core
orig = cov.owned_cards
fake = {'Sol Ring': gp[c.normalize_name('Sol Ring')], 'Omniscience': gp[c.normalize_name('Omniscience')]}
cov.owned_cards = lambda d: fake
try:
    report = {'code': cov.code_version(), 'cards': {
        'Sol Ring': {'status': 'verified', 'base': 'read', 'lines': [], 'hash': hashlib.sha1((fake['Sol Ring']['oracle_text'] or '').encode()).hexdigest()[:10]},
        'Omniscience': {'status': 'gaps', 'base': 'gaps', 'hash': 'old', 'lines': [{'mark': 'unread', 'text': 'You may cast spells from your hand without paying their mana costs.', 'why': ''}]}}}
    json.dump(report, open(os.path.join(box, cov.DATA_FILE), 'w'))
    st = cov.status(box)
    check('panel counts the cards', st['summary']['verified'] == 1 and st['summary']['gaps'] == 1, st['summary'])
    check('a card whose text changed is pending, a matching one is not', st['pending'] == 1 and st['pending_names'] == ['Omniscience'], st['pending_names'])
    check('same code: not marked as changed', not st['code_changed'], st['code_changed'])
    check('unread wording grouped with its card', st['wordings'] == 1 and st['families'][0]['cards'] == ['Omniscience'], st['families'])
    report['code'] = 'other'
    json.dump(report, open(os.path.join(box, cov.DATA_FILE), 'w'))
    check('changed rules code is reported', cov.status(box)['code_changed'], '')
finally:
    cov.owned_cards = orig
print('FAILURES:', fails or 'none')
