import os, sys
import sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
ns = instrumented(', cast=cast_count, emblems=len(emblem_deaths), artifacts=sum(1 for s in table.battlefield if s.get("artifact")), library=len(table.library)')
def nc(name):
    deck, cmd, *_ = prep([('Island', 1)], name)
    return [x['card'] + ': ' + x['text'][:70] for x in cmd['not_counted']]
for n in ('Sephiroth, Fabled SOLDIER // Sephiroth, One-Winged Angel', 'Aerid Konstrari', 'Kefka, Court Mage // Kefka, Ruler of Ruin',
          'The Ur-Sphinx', 'Sauron, the Dark Lord', 'Zhulodok, Void Gorger'):
    print('   ', n, nc(n))

# Sephiroth: sacrificing small creatures drains, and the fourth death in a turn turns him over
cards = [('Swamp', 40), ('Typhoid Rats', 59)]
seen = [peek(cards, 'Sephiroth, Fabled SOLDIER // Sephiroth, One-Winged Angel', 9, s, n=ns) for s in range(40)]
check('Sephiroth sacrifices rats', any('Typhoid Rats' in r['yard'] for r in seen))
def flipped(need):
    deck, cmd, colors, combos, _ = prep(cards, 'Sephiroth, Fabled SOLDIER // Sephiroth, One-Winged Angel')
    cmd['profile']['transform'] = {'deaths': need}
    out = 0
    for s in range(40):
        ns['MAX_TURN'] = 9; ns['PEEK'].clear(); ns['_play'](deck, cmd, colors, combos, random.Random(s)); out += ns['PEEK']['emblems']
    return out
check('enough deaths in a turn turn him over and give the emblem', flipped(1) > 0 and flipped(4) == 0, (flipped(1), flipped(4)))

# Aerid: Heartwood tokens, extra activations add power
r = peek([('Forest', 40), ('Mountain', 40), ('Grizzly Bears', 19)], 'Aerid Konstrari', 11, n=ns)
check('Aerid makes Heartwoods', r['artifacts'] >= 3, r['artifacts'])

# Kefka: draws on entering and attacking
cards = [('Island', 25), ('Swamp', 25), ('Mountain', 25), ('Walking Corpse', 24)]
a = average(cards, 'Kefka, Court Mage // Kefka, Ruler of Ruin', 7, lambda r: r['library'], n=ns) if False else None
def lib(n_, turns):
    return sum(peek(cards, 'Kefka, Court Mage // Kefka, Ruler of Ruin', turns, s, n=n_)['library'] for s in range(100)) / 100
saved = t._RUMMAGE_ALL_RE; t._RUMMAGE_ALL_RE = re.compile('never'); without = lib(ns, 8); t._RUMMAGE_ALL_RE = saved
check('Kefka draws more cards', lib(ns, 8) < without - 1, (lib(ns, 8), without))

# Ur-Sphinx: attacking Sphinxes mill and cast
cards = [('Command Tower', 60), ('Goliath Sphinx', 39)]
r = peek(cards, 'The Ur-Sphinx', 12, n=ns)
check('Ur-Sphinx mills and casts from it', r['cast'] > 0 and len(r['creatures']) > 2, (r['cast'], len(r['creatures']), len(r['yard'])))

# Sauron: an army from opponents' spells
cards = [('Island', 33), ('Swamp', 33), ('Mountain', 33)]
r = peek(cards, 'Sauron, the Dark Lord', 11, n=ns)
army = [c for c in r['creatures'] if 'Army' in c[1]]
check('Sauron amasses on their turns', army and army[0][0] >= 3, army)

# Zhulodok: a seven-mana colorless spell brings two free ones
cards = [('Wastes', 55), ("Ulamog's Crusher", 22), ('Ornithopter', 22)]
def casts():
    return sum(peek(cards, 'Zhulodok, Void Gorger', 12, s, n=ns)['cast'] for s in range(100)) / 100
a = casts(); saved = t._CASCADE_RE; t._CASCADE_RE = re.compile('never'); b = casts(); t._CASCADE_RE = saved
check('cascade casts extra spells', a > b + 1, (a, b))
print('FAILURES:', fails or 'none')
