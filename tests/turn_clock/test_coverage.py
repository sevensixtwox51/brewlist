import os, sys
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
from brewlist import coverage as cov

reader = cov.Reader(t.ensure_card_stats([]))
def audit(name):
    return cov.audit_card(reader, name, gp[c.normalize_name(name)])
def marks(name):
    return [x['mark'] for x in audit(name)['lines']]

# the gaps found by hand are found by the audit
def made_up(base, text):  # a card whose text nobody will ever model
    return cov.audit_card(reader, base, {**gp[c.normalize_name(base)], 'oracle_text': text})
a = made_up('Rain of Filth', 'Until end of turn, your lands sing sea shanties.')
check('a spell nobody reads: gaps, 1 unread', a['base'] == 'gaps' and [x['mark'] for x in a['lines']].count('unread') == 1, a['lines'])
a = made_up('Eye of Ugin', 'Colorless Eldrazi spells you cast cost {2} less to cast.\n{7}, {T}: Fold your library into a paper hat.')
check('a land with one ability nobody reads: gaps, 1 unread', a['base'] == 'gaps' and [x['mark'] for x in a['lines']].count('unread') == 1, a['lines'])
a = audit('Icetill Explorer')
check('Icetill: the extra land drop, the graveyard lands and the mill are all read',
      [x['mark'] for x in a['lines']] == ['read', 'read', 'read'], [x['mark'] for x in a['lines']])

# what is read, and what can't matter
check('Sol Ring is read', audit('Sol Ring')['base'] == 'read', marks('Sol Ring'))
a = made_up('Razortooth Rats', 'Banding')
check('a keyword the games do not play is unread, not set aside', a['base'] == 'gaps' and [x['mark'] for x in a['lines']] == ['unread'], a['lines'])
check('ward is read: the opponents who fight back pay it', [x['mark'] for x in made_up('Razortooth Rats', 'Ward {2}')['lines']] == ['read'], '')
check('fear is played against the blockers', marks('Razortooth Rats') == ['read'], marks('Razortooth Rats'))
check('flying and vigilance are read: the combat rules use them', marks('Serra Angel') == ['read', 'read'], marks('Serra Angel'))
check('Counterspell is read: the opponents who fight back cast something', marks('Counterspell') == ['read'], marks('Counterspell'))
check('Murder is read: removal is played against the blockers', marks('Murder') == ['read'], marks('Murder'))
check('a pain land: the mana and the damage to you are both read', marks('Battlefield Forge') == ['read', 'read'], marks('Battlefield Forge'))

# bulk classes: lines a goldfish table can never use
for line, why in (("Creature spells you control can't be countered.", 'protection'),
                  ("Tetsuko Umezawa-style: Creatures you control with power or toughness 1 or less can't be blocked.".split(': ')[1], 'evasion'),
                  ("Whenever an opponent casts a spell, you may put a +1/+1 counter on ~.", 'opponent trigger'),
                  ("Tap target creature an opponent controls. Put a stun counter on it.", 'opponent board')):
    check(f'{why} line is ignored: {line[:40]}', cov._kind_of_line(line) is not None, line)
for line, why in (("Whenever an opponent loses life, you gain that much life.", 'your own burn triggers it'),
                  ("~ deals 1 damage to each opponent.", 'damage to the player is read'),
                  ("Target player creates a 6/5 blue Leviathan creature token with hexproof.", 'a token is made'),
                  ("Whenever a player discards one or more cards, ~ deals 1 damage to each opponent.", 'your discards trigger it')):
    check(f'not ignored ({why}): {line[:40]}', cov._kind_of_line(line) is None, line)

# a card's own cost cut is read by the cost rules; one that needs the other side is ignored on purpose
check('Ghalta: the cost cut is read', 'read' in marks('Ghalta the Unstoppable') and 'unread' not in marks('Ghalta the Unstoppable')[:1], marks('Ghalta the Unstoppable'))
check('Static Snare: its cost cut is not set aside', 'ignored' not in marks('Static Snare'), marks('Static Snare'))

# the blind spot: a line that is read, but whose condition, count or later sentence changes nothing
# a made-up count, so the example can't be modelled away
hats = cov.audit_card(reader, 'Archway Angel', {**gp[c.normalize_name('Archway Angel')], 'oracle_text': 'Flying\nWhen this creature enters, you gain 2 life for each Hat you control.'})
check('"for each Hat" is ignored, so the line is partial',
      any((x['mark'], x.get('why')) == ('partial', 'its count') for x in hats['lines']), hats['lines'])
later = made_up('Extract from Darkness', 'Each player mills two cards. Then you fold the top card of your library into a paper hat.')
check('a later sentence nobody reads', any(x['mark'] == 'partial' and x['why'] == 'a sentence' for x in later['lines']), later['lines'])
check('Frantic Search: untapping lands is read as mana now', all(x['mark'] != 'partial' for x in audit('Frantic Search')['lines']), marks('Frantic Search'))
check('Growth Spiral: the extra land from hand is read now', all(x['mark'] == 'read' for x in audit('Growth Spiral')['lines']), marks('Growth Spiral'))
check('Tempest Hawk: searching for a second copy is nothing to a one-copy deck',
      any(x['mark'] == 'ignored' and 'second copy' in x.get('why', '') for x in audit('Tempest Hawk')['lines']), audit('Tempest Hawk')['lines'])
def ignored_why(name, start):  # not played: listed as unread, with what it was once sorted as
    return [x.get('why', '') for x in audit(name)['lines'] if x['mark'] == 'unread' and x['text'].startswith(start)]
check('Tidus: tapping their creature on attack is played against the blockers', not ignored_why('Tidus, Blitzball Star', 'Whenever ~ attacks'), audit('Tidus, Blitzball Star')['lines'])
check('Namazu Trader: sacrificing for a surveil is a trade the goldfish never makes', ignored_why('Namazu Trader', 'Whenever ~ attacks'), audit('Namazu Trader')['lines'])
check('Bazaar Krovod: a toughness-only boost changes nothing', ignored_why('Bazaar Krovod', 'Whenever ~ attacks'), audit('Bazaar Krovod')['lines'])
check('Predator Ooze: its attack counter on "it" is read', any(x['mark'] == 'read' and x['text'].startswith('Whenever ~ attacks') for x in audit('Predator Ooze')['lines']), audit('Predator Ooze')['lines'])
check('Boulderborn Dragon: surveil on attack is read', any(x['mark'] == 'read' and 'surveil' in x['text'] for x in audit('Boulderborn Dragon')['lines']), audit('Boulderborn Dragon')['lines'])
check('Nezumi Prowler: keywords handed out on entering are read', any(x['mark'] == 'read' and x['text'].startswith('When ~ enters') for x in audit('Nezumi Prowler')['lines']), audit('Nezumi Prowler')['lines'])
check('Mirkwood Spider: keywords handed out on attacking are read', any(x['mark'] == 'read' and x['text'].startswith('Whenever ~ attacks') for x in audit('Mirkwood Spider')['lines']), audit('Mirkwood Spider')['lines'])
check('a partial line makes the card a gap', hats['base'] == 'gaps', hats['base'])
check('a spell with "Activate only as a sorcery" is not a gap for that', 'partial' not in marks('Cauldron of Essence'), audit('Cauldron of Essence')['lines'])

# the play check: Dawnwing Marshal's pump shows in the probe games, and a line that changes nothing doesn't
a = audit('Dawnwing Marshal')
check('Dawnwing Marshal: its pump line changes the probe games', [x.get('seen') for x in a['lines'] if x['mark'] == 'read' and 'seen' in x] == [True], a['lines'])
a = audit('Prairie Stream')
check('the probe notices a line that changes no game: card is unseen, not verified', a['base'] in ('unseen', 'read'), a)
solo = reader.plays('Dawnwing Marshal', gp[c.normalize_name('Dawnwing Marshal')], gp[c.normalize_name('Dawnwing Marshal')]['oracle_text'])
none = reader.plays('Dawnwing Marshal', gp[c.normalize_name('Dawnwing Marshal')], 'Flying')
check('the probe deck plays 30 games and tells two readings apart', len(solo) == 30 and solo != none, len(solo))

# a new text is picked up: the same card with a line taken away is read differently
info = gp[c.normalize_name('Sol Ring')]
entry = cov._entry('Sol Ring', info)
check('the reading changes when the mana line goes', reader.card(entry, info, info['oracle_text']) != reader.card(entry, info, ''), '')
check('a basic land has nothing to audit', cov.audit_card(reader, 'Island', gp[c.normalize_name('Island')]) is None, '')

# lines no goldfish game can change are ignored with a reason, and an Equipment's cost is read when its bonus is
check('Banishing Light: exiling their permanent is played', 'read' in marks('Banishing Light') and 'ignored' not in marks('Banishing Light'), marks('Banishing Light'))
check('Basilisk Collar: deathtouch and lifelink on a wearer are never set aside', 'ignored' not in marks('Basilisk Collar'), marks('Basilisk Collar'))
check('Jousting Lance: +2/+0 and the equip cost are read', marks('Jousting Lance') == ['read', 'read', 'read'], marks('Jousting Lance'))
# an "ignored" keyword is checked against the card: flying, deathtouch and lifelink change what the games do, so they are read
check('Baleful Strix: flying and deathtouch are read, not skipped', marks('Baleful Strix')[0] == 'read', marks('Baleful Strix'))
check('Bilbo, Luckwearer: "can\'t be blocked" is read', marks('Bilbo, Luckwearer // Burglar\'s Plot')[0] == 'read', marks('Bilbo, Luckwearer // Burglar\'s Plot'))
check('Relic Runner: the historic condition is read', marks('Relic Runner') == ['read'], marks('Relic Runner'))
check('Shriekmaw: fear and its arrival are played; evoke is still unread', marks('Shriekmaw') == ['read', 'read', 'unread'], marks('Shriekmaw'))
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
    check('no skipped lines: the panel lists none', st['skipped'] == [] and st['skipped_cards'] == 0, st['skipped'])
    report['cards']['Sol Ring']['lines'] = [{'mark': 'ignored', 'text': 'Flying', 'why': 'a keyword the goldfish can\'t use'},
                                            {'mark': 'ignored', 'text': 'Ward {2}', 'why': 'a keyword the goldfish can\'t use'}]
    report['cards']['Omniscience']['lines'].append({'mark': 'ignored', 'text': 'Flash', 'why': 'a keyword the goldfish can\'t use'})
    json.dump(report, open(os.path.join(box, cov.DATA_FILE), 'w'))
    st = cov.status(box)
    check('skipped lines are grouped by reason with card and line counts',
          len(st['skipped']) == 1 and st['skipped'][0]['count'] == 2 and st['skipped'][0]['lines'] == 3 and st['skipped_cards'] == 2 and st['skipped_lines'] == 3, st['skipped'])
    report['code'] = 'other'
    json.dump(report, open(os.path.join(box, cov.DATA_FILE), 'w'))
    check('changed rules code is reported', cov.status(box)['code_changed'], '')
finally:
    cov.owned_cards = orig
# the two end piles: doesn't apply, and fully read and checked (by a test, by the card's reading, or by each line's reading)
rd = {'lines': {}, 'cards': {}}
only_ignored = {'base': 'read', 'lines': [{'mark': 'ignored', 'text': 'Ward {2}', 'why': 'x'}]}
check('every line skipped on purpose: the card does not apply to a goldfish game', cov.final_status('A', only_ignored, False, rd) == 'na', '')
check('no rules text: does not apply', cov.final_status('A', {'base': 'nothing', 'lines': []}, False, rd) == 'na', '')
one = {'base': 'read', 'reading': 'r1', 'lines': [{'mark': 'read', 'text': 'Draw 2 cards.', 'gives': 'draw: 0 -> 2'}, {'mark': 'ignored', 'text': 'Ward', 'why': 'x'}]}
check('read but never checked stays to do', cov.final_status('A', one, False, rd) == 'read', '')
check('named by a test: verified', cov.final_status('A', one, True, rd) == 'verified', '')
check('the card was reviewed with this reading: verified', cov.final_status('A', one, False, {'lines': {}, 'cards': {'A': 'r1'}}) == 'verified', '')
check('the card was reviewed, but the reading changed: changed', cov.final_status('A', one, False, {'lines': {}, 'cards': {'A': 'old'}}) == 'changed', '')
check('each line reviewed on other cards: verified, numbers do not matter',
      cov.final_status('B', {'base': 'read', 'reading': 'r9', 'lines': [{'mark': 'read', 'text': 'Draw 3 cards.', 'gives': 'draw: 0 -> 3'}]}, False,
                       {'lines': {cov.line_key(one['lines'][0]): 1}, 'cards': {}}) == 'verified', '')
check('a line read differently is not covered by the earlier review',
      cov.final_status('B', {'base': 'read', 'reading': 'r9', 'lines': [{'mark': 'read', 'text': 'Draw 2 cards.', 'gives': 'profile.draw: 0 -> 2'}]}, False,
                       {'lines': {cov.line_key(one['lines'][0]): 1}, 'cards': {}}) == 'read', '')
check('gaps cannot be reviewed away', cov.final_status('A', {'base': 'gaps', 'lines': [{'mark': 'unread', 'text': 'x'}]}, True, rd) == 'gaps', '')
judged = {'base': 'read', 'lines': [{'mark': 'ignored', 'text': 'Draw 2 cards.', 'why': 'judged in review: a reason'}]}
cov.lift_skipped(judged)
check('an old hand-written skip is put back as unread', judged['base'] == 'gaps' and judged['lines'][0]['mark'] == 'unread', judged)
check('what a line adds is the fields it changes', cov._diff({'a': {'b': 2}, 'c': 1}, {'a': {'b': 1}, 'c': 1}) == 'a.b: 1 -> 2', cov._diff({'a': {'b': 2}, 'c': 1}, {'a': {'b': 1}, 'c': 1}))
check('summary: to do adds up what is left', cov.summary({'cards': {'a': {'status': 'read'}, 'b': {'status': 'gaps'}, 'c': {'status': 'na'}, 'd': {'status': 'verified'}}})['todo'] == 2, '')
box2 = tempfile.mkdtemp()
rep = {'cards': {'A': {**one, 'status': 'read', 'tested': False}}}
orig_owned = cov.owned_cards
cov.owned_cards = lambda d: {}
try:
    moved = cov.accept(box2, rep, ['A'])
    check('accepting a card moves it and saves what was reviewed', moved == 1 and rep['cards']['A']['status'] == 'verified' and cov.load_reviewed(box2)['cards'] == {'A': 'r1'}, rep)
    check('the saved review is read back from disk', cov.line_key(one['lines'][0]) in cov.load_reviewed(box2)['lines'], '')
finally:
    cov.owned_cards = orig_owned
check('a real card shows what a line gives', any(x.get('gives') for x in audit('Serra Angel')['lines']) and bool(audit('Serra Angel')['reading']), '')
print('FAILURES:', fails or 'none')
