"""Scryfall-style search for the card search boxes (builder and Browse).

    elf                       the name has "elf" in it (several words: all of them)
    t:creature  t:"legendary elf"    the type line has it (so a creature type works too: t:elf, t:zombie)
    o:"draw a card"  o:flying        the rules text has it
    mv<=2  mv:3  cmc>=6              mana value, with = < > <= >= !=
    c:rg  c:green  c>=u              the card's colors (from its mana cost); id:wub / ci:  its color identity
    s:2x2  set:mh3                   printed in that set
    a:avon  artist:"john avon"       painted by (any printing you own)
    is:commander                     can lead a Commander deck
    -t:land  -o:"enters tapped"      a leading - means NOT
    t:elf or t:goblin                OR between terms

Anything it does not understand (r:rare, pow>3, ...) is left out of the match and reported, so the box can say so.
bwSearch.compile(text, adapter) -> {empty, match(card), painter(card, names), unsupported[]} (painter: which of these artists
the search is asking for, or null when the card matched without them), where adapter says how to read a card:
{name(c), type(c), oracle(c), cost(c), cmc(c), identity(c) [letters], sets(c) [codes], commander(c), artist(c) (optional), bare(c) [text a plain word looks in]}.
bwSearch.tokens(text) -> the terms; bwSearch.kind(term) -> what its code means ('artist', 'set', 'type', ... or null for a plain word or a code
it does not know); bwSearch.coded(text) -> whether the text uses any code or a leading -, for a page that does plain searches itself otherwise.
"""

SEARCH_SYNTAX_JS = r"""
(function () {
  const KEYS = { t: 'type', type: 'type', o: 'oracle', oracle: 'oracle', c: 'color', color: 'color', id: 'id', ci: 'id', identity: 'id',
    mv: 'mv', cmc: 'mv', manavalue: 'mv', s: 'set', set: 'set', e: 'set', is: 'is', name: 'name', n: 'name', a: 'artist', art: 'artist',
    artist: 'artist' };
  const LETTER = { white: 'W', blue: 'U', black: 'B', red: 'R', green: 'G' };
  const GROUPS = { azorius: 'WU', dimir: 'UB', rakdos: 'BR', gruul: 'RG', selesnya: 'GW', orzhov: 'WB', izzet: 'UR', golgari: 'BG', boros: 'RW', simic: 'GU',
    bant: 'GWU', esper: 'WUB', grixis: 'UBR', jund: 'BRG', naya: 'RGW', abzan: 'WBG', jeskai: 'URW', sultai: 'BGU', mardu: 'RWB', temur: 'GUR',
    chaos: 'UBRG', aggression: 'BRGW', altruism: 'RGWU', growth: 'GWUB', artifice: 'WUBR', rainbow: 'WUBRG' };

  function tokens(text) {
    const out = [], re = /(-?)(?:([a-z]+)(<=|>=|!=|<|>|=|:))?(?:"([^"]*)"?|(\S+))/gi;
    let m;
    while ((m = re.exec(text))) {
      const val = m[4] !== undefined ? m[4] : m[5];
      if (m[2] === undefined && m[1] === '' && m[4] === undefined && /^or$/i.test(val)) { out.push({ or: true }); continue; }
      out.push({ neg: m[1] === '-', key: m[2] ? m[2].toLowerCase() : null, op: m[3] || null, val: val.toLowerCase(), quoted: m[4] !== undefined, raw: m[0] });
    }
    return out;
  }
  function kind(t) { return t.key ? KEYS[t.key] || null : null; }
  function coded(text) { return tokens(text).some((t) => !t.or && (t.neg || t.key)); }
  function colorSet(v) {
    if (v === 'c' || v === 'colorless') return { set: [], colorless: true };
    if (v === 'm' || v === 'multicolor') return { multi: true, set: [] };
    if (LETTER[v]) return { set: [LETTER[v]] };
    if (GROUPS[v]) return { set: GROUPS[v].split('') };
    if (/^[wubrgc]+$/.test(v)) return { set: [...new Set(v.toUpperCase().replace(/C/g, '').split(''))] };
    return null;
  }
  function cmp(op, a, b) {
    return op === '<' ? a < b : op === '>' ? a > b : op === '<=' ? a <= b : op === '>=' ? a >= b : op === '!=' ? a !== b : a === b;
  }
  function setCompare(op, have, want) {   // have, want: arrays of letters
    const h = new Set(have), w = new Set(want);
    const sub = [...h].every((x) => w.has(x)), sup = [...w].every((x) => h.has(x));
    if (op === '=') return sub && sup;
    if (op === '!=') return !(sub && sup);
    if (op === '<=') return sub;
    if (op === '>=') return sup;
    if (op === '<') return sub && h.size < w.size;
    return sup && h.size > w.size;
  }
  function costColors(cost) {
    const out = new Set();
    String(cost || '').replace(/\{([^}]*)\}/g, (_, s) => { s.split('/').forEach((p) => { if ('WUBRG'.includes(p) && p.length === 1) out.add(p); }); return ''; });
    return [...out];
  }
  function term(t, ad, unsupported) {
    const key = t.key ? KEYS[t.key] : null;
    if (t.key && !key) { unsupported.push(t.key + t.op); return null; }
    const v = t.val;
    if (!key) return (c) => ad.bare(c).includes(v);
    if (key === 'name') return (c) => ad.name(c).toLowerCase().includes(v);
    if (key === 'artist') return (c) => String((ad.artist && ad.artist(c)) || '').toLowerCase().includes(v);
    if (key === 'type') return (c) => String(ad.type(c) || '').toLowerCase().includes(v);
    if (key === 'oracle') return (c) => String(ad.oracle(c) || '').toLowerCase().includes(v);
    if (key === 'set') return (c) => ad.sets(c).some((s) => String(s).toLowerCase() === v);
    if (key === 'is') {
      if (v === 'commander') return (c) => !!ad.commander(c);
      unsupported.push('is:' + v); return null;
    }
    if (key === 'mv') {
      const n = Number(v);
      if (!isFinite(n)) { unsupported.push(t.key + t.op + v); return null; }
      const op = t.op === ':' ? '=' : t.op;
      return (c) => cmp(op, Number(ad.cmc(c) || 0), n);
    }
    // color and color identity
    const cs = colorSet(v);
    if (!cs) { unsupported.push(t.key + t.op + v); return null; }
    const isId = key === 'id', op = t.op === ':' ? (isId ? '<=' : '>=') : t.op;
    const have = (c) => (isId ? ad.identity(c) : costColors(ad.cost(c)));
    if (cs.multi) return (c) => have(c).length >= 2;
    if (cs.colorless) return (c) => setCompare(op === '>=' ? '=' : op, have(c), []);
    return (c) => setCompare(op, have(c), cs.set);
  }
  function compile(text, ad) {
    const toks = tokens(String(text || '').trim());
    const unsupported = [], groups = [[]];
    toks.forEach((t) => {
      if (t.or) { groups.push([]); return; }
      const p = term(t, ad, unsupported);
      if (!p) return;
      groups[groups.length - 1].push(t.neg ? (c) => !p(c) : p);
    });
    const live = groups.filter((g) => g.length);
    // What an artist could have answered: a: terms and plain words. A plain word found elsewhere on the card is not about the artist.
    const asks = toks.filter((t) => !t.or && !t.neg && (!t.key || kind(t) === 'artist'));
    function painter(c, names) {
      if (!asks.length || !names.length) return null;
      const rest = Object.assign({}, c, { artist: '' });
      const want = asks.filter((t) => t.key || !ad.bare(rest).includes(t.val)).map((t) => t.val);
      let best = null, hits = 0;
      names.forEach((n) => { const k = want.filter((v) => n.toLowerCase().includes(v)).length; if (k > hits) { best = n; hits = k; } });
      return best;
    }
    return { empty: !live.length, unsupported, painter, match: (c) => live.some((g) => g.every((p) => p(c))) };
  }
  // The box gets an amber outline and a note when part of what was typed is not understood.
  function hint(input, res) {
    if (!input) return;
    const bad = res && res.unsupported.length;
    input.classList.toggle('srch-warn', !!bad);
    if (bad) input.title = 'Not supported here, so left out: ' + res.unsupported.join(', ');
    else if (input.dataset.title) input.title = input.dataset.title;
  }
  const EXAMPLES = [
    ['t:elf', 'a creature type (or any type)'], ['t:legendary t:creature', 'several types at once'],
    ['o:"draw a card"', 'words in the rules text'], ['mv<=2', 'mana value: = < > <= >= !='],
    ['c:rg', 'colors (c:green, c:azorius also work)'], ['id:wub', 'color identity, as in Commander'],
    ['s:mh3', 'printed in a set'], ['is:commander', 'can lead a Commander deck'],
    ['a:"john avon"', 'painted by (a name alone finds it too)'],
    ['-t:land', 'a leading - means NOT'], ['t:elf or t:goblin', 'either one'],
    ['t:creature o:flying mv<=3 c:w', 'put them together'],
  ];
  // A "?" in the box that opens a list of examples; clicking one types it in. Call after bwClearable (it needs that wrapper).
  function help(input) {
    const wrap = input && input.parentNode;
    if (!wrap || !wrap.classList.contains('clr-wrap') || wrap.querySelector('.srch-q')) return;
    const btn = document.createElement('button'), pop = document.createElement('div');
    btn.type = 'button'; btn.className = 'srch-q'; btn.textContent = '?'; btn.title = 'Search tips'; btn.setAttribute('aria-label', 'Search tips');
    pop.className = 'srch-pop'; pop.hidden = true;
    pop.innerHTML = '<div class="srch-h">Search like Scryfall. Click one to try it.</div>' + EXAMPLES.map((e, i) =>
      '<button type="button" class="srch-ex" data-i="' + i + '"><code></code><span></span></button>').join('');
    pop.querySelectorAll('.srch-ex').forEach((b) => {
      const e = EXAMPLES[Number(b.dataset.i)];
      b.querySelector('code').textContent = e[0]; b.querySelector('span').textContent = e[1];
      b.addEventListener('mousedown', (ev) => ev.preventDefault());
      b.addEventListener('click', () => {
        input.value = (input.value.trim() && !EXAMPLES.some((x) => x[0] === input.value.trim()) ? input.value.trim() + ' ' : '') + e[0];
        input.dispatchEvent(new Event('input', { bubbles: true })); input.focus();
      });
    });
    const close = () => { pop.hidden = true; };
    btn.addEventListener('mousedown', (ev) => ev.preventDefault());
    btn.addEventListener('click', () => { pop.hidden = !pop.hidden; });
    document.addEventListener('mousedown', (ev) => { if (!wrap.contains(ev.target)) close(); });
    input.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') close(); });
    wrap.classList.add('has-help'); wrap.appendChild(btn); wrap.appendChild(pop);
  }
  window.bwSearch = { compile, hint, help, tokens, kind, coded };
})();
"""

SEARCH_SYNTAX_CSS = """
input.srch-warn { outline: 2px solid #d9a441; outline-offset: -1px; }
.clr-wrap.has-help > input { padding-right: 56px !important; }   /* !important: a page's own #id rule for its box would otherwise let the text run under the ? */
.clr-wrap.has-help > .clr-x { right: 5px; }
.srch-q { position: absolute; right: 29px; top: 50%; transform: translateY(-50%); width: 20px; height: 20px; padding: 0; margin: 0; border-radius: 50%;
  border: 1px solid var(--card-border, #555); background: transparent; color: var(--muted, #9aa0a6); font-size: 12px; font-weight: 700; line-height: 18px; cursor: pointer; }
.srch-q:hover { color: var(--text, #fff); border-color: var(--text, #fff); }
.srch-pop { position: absolute; z-index: 300; left: 0; top: calc(100% + 6px); width: max(100%, 330px); box-sizing: border-box; padding: 8px; border-radius: 10px;
  background: var(--card, var(--bg, #1b1b1b)); border: 1px solid var(--card-border, #555); box-shadow: 0 10px 30px rgba(0,0,0,0.5); text-align: left; }
.srch-pop[hidden] { display: none; }
.srch-h { font-size: 0.78rem; color: var(--muted, #9aa0a6); padding: 2px 6px 6px; }
.srch-ex { display: flex; gap: 10px; align-items: baseline; width: 100%; padding: 5px 6px; margin: 0; border: 0; border-radius: 6px; background: transparent; color: var(--text, #eee); text-align: left; cursor: pointer; font: inherit; }
.srch-ex:hover { background: rgba(128,128,128,0.2); }
.srch-ex code { flex: 0 0 auto; font-family: ui-monospace, Menlo, monospace; font-size: 0.82rem; color: #e9c46a; }
.srch-ex span { font-size: 0.78rem; color: var(--muted, #9aa0a6); }
"""

SEARCH_SYNTAX_HELP = ('Plain words match the name. Also: t:elf (type), o:"draw a card" (rules text), mv<=2 (mana value), c:rg (color), id:wub (color identity), '
                      's:mh3 (set), is:commander, -t:land (not), t:elf or t:goblin.')
