import os, sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
def triggers(name):
    return [(x['cond'], x['when'], x['surveil'], x['draw']) for x in profile_of(name)['end_if']]
check('Uurg surveils at every upkeep', triggers('Uurg, Spawn of Turg') == [(('always', 0), 'upkeep', 1, 0)], triggers('Uurg, Spawn of Turg'))
got = triggers('Haliya, Guided by Light')
check('Haliya draws at the end step when it gained three life ("draw a card if you gained ...")', got == [(('gained', 3), 'end', 0, 1)], got)
# the draw really happens: without the rule fewer cards are in hand
deck = [('Haliya, Guided by Light', 1), ('Grizzly Bears', 14), ('Plains', 8), ('Forest', 8), ('Raise the Alarm', 6)]
def hand(seeds=100):
    return sum(peek(deck, 'Kutzil, Malamet Exemplar', 8, s)['hand'] for s in range(seeds)) / seeds
on = hand(); saved = t._POST_COND_RE; t._POST_COND_RE = re.compile('never matches'); off = hand(); t._POST_COND_RE = saved
check('the lifegain draw adds cards to the hand', on > off, (on, off))
def spells(name):
    return [(x['spell'], x['draw']) for x in profile_of(name)['on_cast']]
check('Sram draws for an Aura, Equipment or Vehicle spell', spells('Sram, Senior Edificer') == [('kind:Aura|Equipment|Vehicle', 1)], spells('Sram, Senior Edificer'))
check('Picard makes an Officer for a creature or Spacecraft spell', spells('Captain Jean-Luc Picard')[0][0] == 'kind:Creature|Spacecraft', spells('Captain Jean-Luc Picard'))
check('a historic spell is not a card type', not profile_of('Diligent Excavator')['on_cast'], profile_of('Diligent Excavator')['on_cast'])
got = [x['spell'] for x in profile_of('Dancing from Dark to Dawn')['on_cast']]
check('Dancing from Dark to Dawn counts the creature spell\'s mana value', 'a creature spell' in got, got)
def hits(name):
    return [(sorted(x['types'] or []), x['kw'], x['per_creature'], x['when'], x['treasure'], x['hit_poison']) for x in profile_of(name)['team_hits']]
check('Prosperous Thief makes a Treasure when Ninjas or Rogues connect, once', hits('Prosperous Thief') == [(['Ninja', 'Rogue'], None, False, 'hit', 1, 0)], hits('Prosperous Thief'))
check('Fynn poisons for each deathtouch creature that connects', hits('Fynn, the Fangbearer') == [([], 'deathtouch', True, 'hit', 0, 2)], hits('Fynn, the Fangbearer'))
check('Meriadoc triggers when Halflings attack', hits('Meriadoc Brandybuck')[0][:4] == (['Halfling'], None, False, 'attack'), hits('Meriadoc Brandybuck'))
def switched(label, cards, commander, name):
    on = total(cards, commander); saved = getattr(t, name); setattr(t, name, re.compile('never matches')); off = total(cards, commander); setattr(t, name, saved)
    check(label, on < off, ('kill turn', round(off, 2), '->', round(on, 2)))
check('The Thing puts two counters on itself when a Hero connects', [(sorted(x['types']), x['counters']['self']) for x in profile_of('The Thing, Ben Grimm')['team_hits']] == [(['Hero'], 2)], profile_of('The Thing, Ben Grimm')['team_hits'])
switched('Fynn poisons the table with deathtouch creatures', [('Forest', 38), ('Typhoid Rats', 30)], 'Fynn, the Fangbearer', '_TEAM_HITS_RE')
def scaled(name):
    return [(a['token_scale']['power'], a['token_scale']['tough'], a['token_scale']['count'], sorted(a['token_scale']['types']), a['tap']) for a in profile_of(name)['activated'] if a.get('token_scale')]
check('Krenko makes as many Goblins as he controls', scaled('Krenko, Mob Boss') == [(1, 1, 'Goblin', ['Goblin'], True)], scaled('Krenko, Mob Boss'))
check('Horn of Gondor counts Humans', scaled('Horn of Gondor')[0][2] == 'Human', scaled('Horn of Gondor'))
def goblins(seeds=30):
    return sum(len(peek([('Mountain', 48)], 'Krenko, Mob Boss', 8, s_)['creatures']) for s_ in range(seeds)) / seeds
on = goblins(); saved = t._SCALED_TOKENS_RE; t._SCALED_TOKENS_RE = re.compile('never matches'); off = goblins(); t._SCALED_TOKENS_RE = saved
check('Krenko\'s army grows each turn', on > off + 2, (on, off))
print('FAILURES:', fails or 'none')
