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
print('FAILURES:', fails or 'none')
