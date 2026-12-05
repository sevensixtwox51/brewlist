import os, sys
import sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
ns = instrumented(', cast=cast_count, tempted=tempted, loot=len(yard), treasure=sum(1 for s in table.battlefield if s.get("once")), library=len(table.library)')
deck, *_ = prep([(n, 1) for n in ('Big Score', 'Deadly Dispute', "An Offer You Can't Refuse", 'Captain Lannery Storm', 'Call of the Ring', 'Nazgûl', 'Fiery Inscription',
                                  'Bloodbraid Elf', 'Shardless Agent', 'Trumpeting Carnosaur', 'Pitiless Plunderer', 'Professional Face-Breaker', 'Currency Converter')], 'Sauron, the Dark Lord')
for x in deck:
    p = x['profile'] or {}
    keys = {k: p[k] for k in ('each_turn_treasure', 'each_turn_tempt', 'connect_treasure', 'on_tempt', 'has_cascade') if p.get(k)}
    keys.update({k: sum(e.get(k, 0) for e in p.get(src, [])) for src in ('etb_special', 'on_attack', 'death', 'activated') for k in ('treasure', 'tempt', 'discover') if sum(e.get(k, 0) for e in p.get(src, []))})
    print(f"    {x['name'][:28]:28} {x['kind']:6} profile={bool(x['profile'])} draw={bool(x.get('draw'))} T={x.get('treasure')} {({k: (len(v) if isinstance(v, list) else v) for k, v in keys.items()})}")

def run(cards, cmd, turns=9, key=None, n=40):
    return sum(key(peek(cards, cmd, turns, s, n=ns)) for s in range(n)) / n
cards = [('Swamp', 30), ('Mountain', 30), ('Island', 20), ('Big Score', 19)]
check('draw spells leave Treasures behind', run(cards, 'Krenko, Mob Boss', key=lambda r: r['treasure']) > 0.2, run(cards, 'Krenko, Mob Boss', key=lambda r: r['treasure']))
cards = [('Swamp', 45), ('Mountain', 30), ('Call of the Ring', 14), ('Walking Corpse', 10)]
r = [peek(cards, 'Krenko, Mob Boss', 12, s, n=ns) for s in range(60)]
check('the Ring tempts each upkeep', max(x['tempted'] for x in r) >= 4, max(x['tempted'] for x in r))
a = total(cards, 'Krenko, Mob Boss'); saved = t.RING_LIFE; t.RING_LIFE = 0
ns2 = instrumented()
deck, cmd, colors, combos, _ = prep(cards, 'Krenko, Mob Boss')
def dmg(): 
    rng = random.Random(1); return sum(t._play(deck, cmd, colors, combos, rng)['kill_turn'] or 13 for _ in range(400)) / 400
t.RING_LIFE = 0; none = dmg(); t.RING_LIFE = 3; three = dmg()
check('a four-times-tempted ring-bearer costs each opponent 3', three < none, (three, none))

cards = [('Forest', 30), ('Mountain', 30), ('Bloodbraid Elf', 20), ('Grizzly Bears', 19)]
a = run(cards, 'Krenko, Mob Boss', 10, key=lambda r: r['cast']); saved = t._profile
def no_cascade(*args):
    p = saved(*args)
    if p: p['has_cascade'] = 0
    return p
t._profile = no_cascade; b = run(cards, 'Krenko, Mob Boss', 10, key=lambda r: r['cast']); t._profile = saved
check('printed cascade casts more spells', a > b + 0.5, (a, b))
d = t._effects_in('discover 4')
check('discover is read', d['discover'] == 4 and t._has_effect(d))
check("an opponent's Treasure is not yours", t._effects_in('its controller creates two treasure tokens')['treasure'] == 0)
check('a conditional Treasure is not free', t._effects_in("if it's a land card, create a treasure token")['treasure'] == 0)
print('FAILURES:', fails or 'none')
