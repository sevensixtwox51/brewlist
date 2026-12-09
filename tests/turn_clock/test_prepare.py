import os, sys
import sys, re
exec(open(os.path.dirname(os.path.abspath(sys.argv[0])) + '/harness.py').read())
ns = instrumented(', cast=cast_count, prepared=sum(1 for p in permanents if p.get("prepared")), library=len(table.library), temple=sum(1 for s in table.battlefield if s.get("temple"))')
def nc(name):
    deck, cmd, *_ = prep([('Island', 1)], name)
    return [x['card'] + ': ' + x['text'][:70] for x in cmd['not_counted']]
check('Codie fully read', nc('Codie, Ravenous Codex') == [], nc('Codie, Ravenous Codex'))
check('Ojer fully read', nc('Ojer Axonil, Deepest Might // Temple of Power') == [], nc('Ojer Axonil, Deepest Might // Temple of Power'))
deck, *_ = prep([(n, 1) for n in ('Studious First-Year // Rampant Growth', 'Konstrari Improviser // Soul Tether', 'Landscape Painter // Vibrant Idea',
                                  'Woodwork Prodigy // Soul Tether', 'Variable Chaser // Arc of Fortune', 'Stingerquill Voxmancer // Vicious Verse')], 'Codie, Ravenous Codex')
for x in deck:
    p = (x['profile'] or {}).get('prepare')
    print('   ', x['name'][:45], x['kind'], p and (p['name'], p['mv'], p['cards'], p['ramp'], p['wheel'], bool(p['profile'])), x['profile'] and x['profile']['prepare_when'])

def stats(commander, cards, turns=9):
    out = [peek(cards, commander, turns, s, n=ns) for s in range(100)]
    return {k: round(sum(r[k] for r in out) / 100, 2) for k in ('cast', 'library')}
cards = [('Command Tower', 60), ('Landscape Painter // Vibrant Idea', 39)]
a = stats('Codie, Ravenous Codex', cards, 11)
saved = t._COPY_PREPARED_RE; t._COPY_PREPARED_RE = re.compile('never'); b = stats('Codie, Ravenous Codex', cards, 11); t._COPY_PREPARED_RE = saved
check('prepared spells are cast and Codie copies them', a['library'] < b['library'] - 2, (a, b))
r = peek([('Command Tower', 60), ('Vicious Verse' if False else 'Stingerquill Voxmancer // Vicious Verse', 39)], 'Codie, Ravenous Codex', 8, n=ns)
check('Vicious Verse pings through, doubled by Codie', r['damage'] > 0, r['damage'])

# Temple of Power turns back after enough red noncombat damage
cards = [('Mountain', 70), ('Lava Spike', 29)]
def back(need):
    deck, cmd, colors, combos, _ = prep(cards, 'Ojer Axonil, Deepest Might // Temple of Power')
    cmd['profile']['back']['turns_back'] = need
    out = 0
    for s in range(60):
        ns['MAX_TURN'] = 12; ns['PEEK'].clear(); ns['_play'](deck, cmd, colors, combos, random.Random(s), {'cmd': 1})
        out += ns['PEEK']['temple'] == 0 and any('Ojer' in p[0] for p in ns['PEEK']['perms'])
    return out
check('Temple of Power turns back into Ojer when the damage is there', back(3) > 20 and back(99) == 0, (back(3), back(99)))
emeritus, *_ = prep([('Emeritus of Woe // Demonic Tutor', 1), ('Swamp', 1)])
emer = next(x for x in emeritus if x['name'].startswith('Emeritus'))
check('Emeritus of Woe is prepared on entering and again after two creatures died', set(emer['profile']['prepare_when']) == {'enters', 'deaths'}, emer['profile']['prepare_when'])
recoll, *_ = prep([('Bloodline Recollector // Ancestral Craving', 1), ('Swamp', 1)])
rec = next(x for x in recoll if x['name'].startswith('Bloodline'))
check('Bloodline Recollector is prepared after three creatures died', 'deaths3' in rec['profile']['prepare_when'], rec['profile']['prepare_when'])
print('FAILURES:', fails or 'none')
