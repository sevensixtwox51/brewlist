"""The Legalizer page (/legalizer): paste a Moxfield or Archidekt link, pick a bracket, read what isn't legal and why, and swap each card
for something you own or a popular card to buy. Picking another bracket checks the same deck again.

Pure presentation. app.py supplies the shared page shell (style, header, footer, scripts) and the routes the page calls
(/legalizer/load, /legalizer/check, /legalizer/options); legalizer.py does the checking.
"""

import json

from .cardbox import CARDBOX_CHART_JS, CARDBOX_CSS, CARDBOX_HTML, CARDBOX_LIGHTBOX_END_JS, CARDBOX_LIGHTBOX_JS
from .legalizer import BRACKET_COLUMNS, LIMITS, bracket_rules
from .landscape import LANDSCAPE_CSS, LANDSCAPE_JS

LEGALIZER_STYLE = LANDSCAPE_CSS + CARDBOX_CSS + """
.lg-panel { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px; padding:16px 18px 18px; margin-bottom:18px; }
.lg-panel h2 { font-family:var(--serif); font-weight:600; font-size:1.3rem; color:var(--accent); margin:0 0 6px; }
.lg-sub { color:var(--text-dim); font-size:0.85rem; margin:0 0 12px; }
.lg-load { display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
.lg-url-wrap { position:relative; display:flex; flex:1 1 320px; min-width:0; }
.lg-clear { position:absolute; right:6px; top:50%; transform:translateY(-50%); width:24px; height:24px; border:0; border-radius:50%; background:transparent; color:var(--text-dim); font-size:1.2rem; line-height:1; cursor:pointer; padding:0; }
.lg-clear:hover { background:var(--card-border); color:var(--text); }
.lg-load input[type=text] { flex:1 1 auto; width:100%; padding-right:34px; min-width:0; padding:9px 34px 9px 12px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.95rem; }
.lg-deck { margin:14px 0 4px; font-size:0.95rem; }
.lg-deck a { color:var(--accent); }
.lg-deck small { color:var(--text-dim); }
.lg-brackets { display:flex; flex-wrap:wrap; gap:8px; margin:8px 0 4px; }
.lg-brackets button { cursor:pointer; text-align:left; padding:9px 14px; border-radius:10px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font:inherit; flex:1 1 170px; max-width:260px; }
.lg-brackets button small { display:block; color:var(--text-dim); font-size:0.74rem; margin-top:2px; }
.lg-brackets button:hover { border-color:var(--accent); }
.lg-brackets button.on { border-color:var(--accent); background:color-mix(in srgb, var(--accent) 16%, var(--bg)); }
.lg-brackets button:disabled { opacity:0.6; cursor:default; }
.lg-info { display:inline-block; margin-left:8px; width:20px; height:20px; line-height:20px; text-align:center; border-radius:50%; border:1px solid var(--card-border); color:var(--text-dim); font-size:0.8rem; vertical-align:middle; }
.lg-info:hover, .lg-info:focus-visible { color:var(--accent); border-color:var(--accent); outline:none; }
#lg-rules { position:fixed; inset:0; z-index:700; background:rgba(0,0,0,0.78); display:flex; align-items:center; justify-content:center; padding:10px 20px; }
#lg-rules[hidden] { display:none; }
.lg-rules-box { position:relative; width:min(1180px, 100%); max-height:95vh; overflow:auto; background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:14px; padding:14px 24px 10px; line-height:1.35; }
.lg-rules-box h2 { margin:0 0 2px; font-family:var(--serif); font-size:1.3rem; }
.lg-rules-close { position:absolute; top:10px; right:12px; width:32px; height:32px; border-radius:50%; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:1.2rem; line-height:1; cursor:pointer; }
.lg-rules-close:hover { color:var(--accent); border-color:var(--accent); }
.lg-always { display:grid; grid-template-columns:repeat(4, minmax(0, 1fr)); gap:6px 18px; margin:6px 0 6px; padding:6px 14px; border:1px solid var(--card-border); border-radius:10px; }
.lg-always b { font-size:0.84rem; margin-right:6px; } .lg-always span { font-size:0.78rem; color:var(--text-dim); }
.lg-always h3 { grid-column:1 / -1; margin:0; font-size:0.74rem; font-weight:600; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.06em; }
table.lg-matrix { width:100%; border-collapse:separate; border-spacing:0; table-layout:fixed; }
.lg-matrix th, .lg-matrix td { padding:4px 12px; text-align:left; vertical-align:top; border-top:1px solid var(--card-border); }
.lg-matrix thead th { border-top:0; vertical-align:bottom; cursor:pointer; font-weight:600; }
.lg-matrix .num { color:var(--accent); margin-right:2px; }
.lg-matrix tr.soft td.exp { font-size:0.76rem; font-weight:400; color:var(--text-dim); }
.lg-matrix tr.soft th.rule { font-size:0.82rem; color:var(--text-dim); font-weight:600; }
.lg-matrix tr.unless th.rule { color:var(--accent); font-size:0.78rem; text-transform:uppercase; letter-spacing:0.05em; }
.lg-matrix tr.unless td { font-size:0.78rem; font-weight:400; color:var(--text-dim); }
.lg-matrix th.rule { width:30%; cursor:default; font-weight:600; }
.lg-matrix th.rule span { display:block; margin-top:2px; font-weight:400; font-size:0.78rem; color:var(--text-dim); }
.lg-matrix td { font-size:1rem; font-weight:600; }
.lg-matrix td small { display:block; margin-top:1px; font-size:0.72rem; font-weight:400; color:var(--text-dim); }
.lg-matrix tr.sub th.rule { padding-left:26px; }
.lg-matrix td.no { color:#ff8a7a; } .lg-matrix td.yes { color:var(--owned); } .lg-matrix td.mid { color:var(--accent); }
.lg-matrix .pick { background:color-mix(in srgb, var(--accent) 12%, transparent); }
.lg-matrix thead th.pick { border-radius:10px 10px 0 0; box-shadow:inset 0 2px 0 var(--accent); }
.lg-rules-notes { margin:6px 0 0; padding:0 0 0 18px; color:var(--text-dim); font-size:0.78rem; }
@media (max-width:820px) { .lg-always { grid-template-columns:1fr 1fr; } .lg-matrix th.rule { width:42%; } .lg-matrix th, .lg-matrix td { padding:7px 6px; } }
.lg-again { color:var(--text-dim); font-size:0.78rem; margin:4px 0 0; }
.lg-verdict { font-size:1.05rem; margin:0 0 6px; }
.lg-verdict.ok { color:var(--owned); }
.lg-verdict.bad { color:var(--missing); }
.lg-notes { color:var(--text-dim); font-size:0.82rem; margin:6px 0 0; }
.lg-limits { margin:10px 0 0; padding:0; list-style:none; }
.lg-limits li { font-size:0.85rem; padding:6px 10px; margin:0 0 6px; border-left:3px solid var(--accent); background:var(--bg); border-radius:0 8px 8px 0; }
.lg-limits li.covered { opacity:0.75; }
.lg-limits b { color:var(--accent); }
.lg-cards { margin:14px 0 0; display:flex; flex-direction:column; gap:10px; }
.lg-card { display:grid; grid-template-columns:64px minmax(0, 1fr) auto; gap:12px; align-items:start; padding:10px; border:1px solid var(--card-border); border-radius:12px; background:var(--bg); }
.lg-card > .lg-thumb { width:64px; }
.lg-card h3 { margin:0 0 2px; font-size:1rem; }
.lg-card h3 small { color:var(--text-dim); font-weight:400; margin-left:6px; }
.lg-reasons { margin:4px 0 0; padding-left:18px; font-size:0.84rem; }
.lg-reasons li { margin:2px 0; }
.lg-tag { display:inline-block; font-size:0.7rem; padding:1px 7px; border-radius:99px; margin-left:6px; vertical-align:middle; border:1px solid var(--card-border); }
.lg-tag.must { color:var(--missing); border-color:var(--missing); }
.lg-tag.cut { color:var(--accent); border-color:var(--accent); }
.lg-options { grid-column:1 / -1; display:grid; grid-template-columns:repeat(auto-fit, minmax(300px, 1fr)); gap:14px; padding-top:10px; border-top:1px solid var(--card-border); }
.lg-options h4 { margin:0 0 6px; font-size:0.85rem; color:var(--accent); }
.lg-opt { display:grid; grid-template-columns:44px minmax(0, 1fr) auto; gap:9px; align-items:center; padding:5px 0; font-size:0.84rem; }
.lg-opt > .lg-thumb { width:44px; }
.lg-opt .lg-flip { width:18px; height:18px; font-size:0.62rem; }
.lg-opt .why { color:var(--text-dim); font-size:0.75rem; }
.lg-opt .price { color:var(--text-dim); font-size:0.78rem; white-space:nowrap; }
.lg-opt a { color:var(--accent); }
.lg-empty { color:var(--text-dim); font-size:0.82rem; }
.lg-swaps { margin:14px 0 0; padding-top:10px; border-top:1px solid var(--card-border); font-size:0.85rem; }
.lg-swaps ul { margin:6px 0; padding-left:18px; }
.lg-link { background:none; border:none; padding:0 0 0 10px; color:var(--accent); cursor:pointer; font:inherit; font-size:0.8rem; text-decoration:underline; }
.lg-swaps li { margin:3px 0; }
.lg-actions { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-top:10px; }
.lg-thumb { position:relative; display:block; cursor:zoom-in; }
.lg-thumb img { width:100%; display:block; border-radius:6.5%; background:var(--card-bg); aspect-ratio:5/7; }
.lg-thumb img.land { aspect-ratio:7/5; }
.lg-flip { position:absolute; top:7%; right:7%; z-index:2; width:24px; height:24px; border-radius:999px; border:1px solid var(--card-border); background:rgba(0,0,0,0.78); color:var(--text); cursor:pointer; padding:0; font-size:0.8rem; line-height:1; }
.lg-flip:hover { color:var(--accent); border-color:var(--accent); }
#lg-zoom { position:fixed; z-index:500; display:none; pointer-events:none; width:300px; border-radius:14px; box-shadow:0 10px 34px rgba(0,0,0,0.75); background:#000; }
#lg-zoom.show { display:block; }
#lg-zoom img { display:block; width:100%; border-radius:14px; }
#lg-zoom:has(img.land) { width:430px; }
#lg-print { display:none; }
.lg-soft { margin:14px 0 0; padding:10px 14px; border:1px dashed var(--card-border); border-radius:10px; }
.lg-soft h3 { margin:0; font-size:1rem; }
.lg-soft-item { display:flex; gap:12px; align-items:center; margin:8px 0; }
.lg-soft-item p { margin:0; font-size:0.9rem; color:var(--text-dim); }
.lg-soft-pics { display:flex; gap:6px; flex:0 0 auto; }
.lg-soft-pics > .lg-thumb { width:56px; }
@media print {
  @page { margin:14mm; }
  html, body { background:#fff !important; color:#111 !important; }
  main.wide > *:not(#lg-print) { display:none !important; }
  main.wide { max-width:none !important; padding:0 !important; margin:0 !important; }
  #lg-print { display:block; font-family:-apple-system, "Segoe UI", Helvetica, Arial, sans-serif; font-size:10.5pt; line-height:1.4; color:#111; }
  #lg-print h1 { font-family:inherit; font-weight:700; color:#111; font-size:20pt; margin:0 0 2pt; }
  #lg-print h2 { font-size:13pt; margin:16pt 0 4pt; border-bottom:1px solid #999; padding-bottom:2pt; }
  #lg-print .pr-sub { color:#555; margin:0 0 10pt; }
  #lg-print table { width:100%; border-collapse:collapse; margin:4pt 0; }
  #lg-print th, #lg-print td { text-align:left; vertical-align:top; padding:4pt 6pt; border-bottom:1px solid #ccc; }
  #lg-print th { background:#eee; font-size:9.5pt; }
  #lg-print tr { page-break-inside:avoid; }
  #lg-print .meta td:first-child { width:28%; font-weight:600; color:#444; }
  #lg-print .own { color:#1b6e34; font-weight:600; }
  #lg-print .buy { color:#9a4b00; font-weight:600; }
  #lg-print .bad { color:#a3261a; }
  #lg-print .ok { color:#1b6e34; }
  #lg-print .total { text-align:right; font-weight:700; margin:4pt 0 0; }
  #lg-print ul { margin:2pt 0 2pt 16pt; padding:0; }
  #lg-print .deck { columns:3; column-gap:18pt; font-size:9.5pt; }
  #lg-print .deck div { break-inside:avoid; }
  #lg-print a { color:#111; text-decoration:none; }
  #lg-print .small { font-size:9pt; color:#555; }
}
@media (max-width:600px) { .lg-card { grid-template-columns:48px minmax(0, 1fr); } .lg-card > .lg-thumb { width:48px; } .lg-card .lg-go { grid-column:1 / -1; } }
"""

LEGALIZER_BODY = """
  <div class="lg-panel">
    <h2>Legalizer</h2>
    <p class="lg-sub">Paste a Moxfield or Archidekt deck link and pick a bracket. It lists what in the deck isn't legal for that bracket and says why, and for each card
    offers replacements from your own collection or popular ones to buy.</p>
    <div class="lg-load">
      <span class="lg-url-wrap">
        <input type="text" id="lg-url" placeholder="https://moxfield.com/decks/... or https://archidekt.com/decks/..." autocomplete="off" spellcheck="false">
        <button type="button" class="lg-clear" id="lg-clear" title="Clear the link" aria-label="Clear the link" hidden>&times;</button>
      </span>
      <button type="button" class="btn" id="lg-go">Load deck</button>
    </div>
    <div id="lg-deck" class="lg-deck" hidden></div>
    <div id="lg-bracket-box" hidden>
      <p class="lg-sub" style="margin:12px 0 4px;">Bracket:</p>
      <div class="lg-brackets" id="lg-brackets">
        <button type="button" data-b="1-2">Bracket 1-2<span class="lg-info" role="button" tabindex="0" data-rules="1-2" title="Show every rule for Bracket 1-2" aria-label="Show every rule for Bracket 1-2">&#9432;</span><small>No Game Changers, one extra turn at most, no two-card combos that loop, lock or win, no mass land denial</small></button>
        <button type="button" data-b="3">Bracket 3<span class="lg-info" role="button" tabindex="0" data-rules="3" title="Show every rule for Bracket 3" aria-label="Show every rule for Bracket 3">&#9432;</span><small>Up to 3 Game Changers (none Permanent Fast Mana), same extra-turn, combo and land rules</small></button>
        <button type="button" data-b="4">Bracket 4<span class="lg-info" role="button" tabindex="0" data-rules="4" title="Show every rule for Bracket 4" aria-label="Show every rule for Bracket 4">&#9432;</span><small>Up to 6 Game Changers, up to 3 of them Permanent Fast Mana, no mass land denial</small></button>
        <button type="button" data-b="5">Bracket 5<span class="lg-info" role="button" tabindex="0" data-rules="5" title="Show every rule for Bracket 5" aria-label="Show every rule for Bracket 5">&#9432;</span><small>No limits: only what the format itself bans</small></button>
      </div>
      <p class="lg-again" id="lg-measured" hidden></p>
      <p class="lg-again">Picking another bracket checks the same deck again from the original list (swaps you made are cleared).</p>
    </div>
  </div>
  <div id="lg-result"></div>
  <div id="lg-rules" hidden role="dialog" aria-modal="true" aria-label="Bracket rules"><div class="lg-rules-box"><button type="button" class="lg-rules-close" id="lg-rules-close" aria-label="Close">&times;</button><div id="lg-rules-body"></div></div></div>
  <div id="lg-print"></div>
  <div id="lg-zoom"><img alt=""></div>
""" + CARDBOX_HTML + """"""

LEGALIZER_SCRIPT = LANDSCAPE_JS + r"""
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const img = (id, size, face) => id ? '/img/' + (size || 'small') + '/' + (face || 'front') + '/' + id[0] + '/' + id[1] + '/' + id + '.jpg' : '';
const FLIPS = ['transform', 'modal_dfc'];     // cards with a back face to show
// A card picture: hover to enlarge, click for the lightbox, and a Flip button when it has two faces.
const seen = {};                               // what the page knows of each card it shows (for the lightbox)
const brEl = (id) => document.getElementById(id);
const fmt = (n) => Number(n || 0).toLocaleString();
const money = (n) => '$' + Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const cardImg = (id, face) => img(id, 'large', face);
const smallImg = (id) => img(id, 'small');
const PRICE_INFO = '<span class="ph-info" title="TCGplayer Market Price, from MTGJSON, refreshed with the card database. Not specific to a condition." aria-label="Where these prices come from">\u24d8</span>';
const BR = { data: { set_names: {}, has_history: false, cards: [] }, surge: new Set(), rows: [], byName: {}, loaded: false };
function lbStart() { return 0; }
const thumb = (id, layout, name, info) => (seen[name] = Object.assign(seen[name] || {}, info || {}, { id, layout, name }), '') + '<span class="lg-thumb" data-id="' + esc(id || '') + '" data-face="front" data-name="' + esc(name || '') + '"><img loading="lazy" alt="' + esc(name || '') + '" src="' + img(id) + '">'
  + (id && FLIPS.includes(layout) ? '<button type="button" class="lg-flip" title="Show the other face">&#8635;</button>' : '') + '</span>';
""" + CARDBOX_CHART_JS + CARDBOX_LIGHTBOX_JS + CARDBOX_LIGHTBOX_END_JS + r"""
bwUpright(brEl('br-lb-img'));
const KIND = { banned: 'Banned', not_legal: 'Not legal', colors: 'Colors', copies: 'Copies', commander: 'Commander' };
let deck = null;                       // what was loaded: { name, url, cards }
let work = [];                         // the deck as it stands now, with any swaps
let swaps = [];                        // [{ out, inn }]
let bracket = localStorage.getItem('brewlist-legalizer-bracket') || '3';
let last = null;                       // the last check
const opened = new Set();              // cards whose replacements are showing
let busy = false;
let note = '';                         // what undoing a swap also undid

function say(message) { const box = document.getElementById('error-box'); if (box) { box.textContent = message || ''; box.style.display = message ? 'block' : 'none'; } }
async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || ('Something went wrong (' + r.status + ').'));
  return data;
}
const copyOf = (cards) => cards.map((c) => ({ name: c.name, quantity: c.quantity, section: c.section }));

function renderDeckLine() {
  const n = work.reduce((t, c) => t + c.quantity, 0);
  const cmd = work.filter((c) => c.section === 'commander').map((c) => c.name).join(' / ');
  $('lg-deck').hidden = false;
  $('lg-deck').innerHTML = '<b>' + (deck.url ? '<a href="' + esc(deck.url) + '" target="_blank" rel="noopener noreferrer">' + esc(deck.name) + '</a>' : esc(deck.name)) + '</b> <small>' + n + ' cards' + (cmd ? ', commander ' + esc(cmd) : ', no commander found') + '</small>';
  $('lg-bracket-box').hidden = false;
  const m = $('lg-measured');
  m.hidden = !deck.measured;
  if (deck.measured) m.textContent = 'Measured: this deck fits ' + deck.measured.name + ', the lowest bracket whose limits it stays inside' + (deck.measured.key === '1-2' ? ' (Brackets 1 and 2 can\u2019t be told apart from a list)' : '') + (deck.measured.key === '1-2' ? '.' : (deck.measured.why && deck.measured.why.length ? '. ' + deck.measured.lower + ' doesn\u2019t fit: ' + deck.measured.why.join('; ') + '. Pick it to see what it would take.' : '. Pick a lower one to see what it would take to get there.'));
  document.querySelectorAll('#lg-brackets button').forEach((b) => { b.classList.toggle('on', b.dataset.b === bracket); b.disabled = busy; });
}

function reasonHtml(p) {
  return '<ul class="lg-reasons">' + p.reasons.map((r) => '<li>' + esc(r.text) + '</li>').join('') + '</ul>';
}

function cardHtml(p) {
  const tag = p.must ? '<span class="lg-tag must">has to go</span>' : (p.suggested_cut ? '<span class="lg-tag cut">suggested cut</span>' : '<span class="lg-tag">over a limit</span>');
  const open = opened.has(p.name);
  return '<div class="lg-card" data-name="' + esc(p.name) + '">' + thumb(p.scryfall_id, p.layout, p.name, { type_line: p.type_line, reasons: p.reasons.map((r) => r.text) })
    + '<div><h3>' + esc(p.name) + (p.quantity > 1 ? ' <small>x' + p.quantity + '</small>' : '') + tag + '</h3>' + reasonHtml(p) + '</div>'
    + '<div class="lg-go"><button type="button" class="btn small ghost lg-find">' + (open ? 'Hide replacements' : 'Find replacements') + '</button></div>'
    + (open ? '<div class="lg-options" data-for="' + esc(p.name) + '"><p class="lg-empty">Looking…</p></div>' : '') + '</div>';
}

function render() {
  renderDeckLine();
  if (!last) { $('lg-result').innerHTML = ''; return; }
  const c = last, n = c.problems.length;
  const must = c.problems.filter((p) => p.must), rest = c.problems.filter((p) => !p.must);
  let html = '<div class="lg-panel">';
  html += n ? '<p class="lg-verdict bad">' + n + ' card' + (n === 1 ? '' : 's') + ' not legal for ' + esc(c.bracket_name) + '</p>'
            : '<p class="lg-verdict ok">&#10003; Nothing in this deck breaks the rules for ' + esc(c.bracket_name) + '.</p>';
  html += '<div class="lg-actions"><button type="button" class="btn small" id="lg-pdf" title="Opens your browser\u2019s print window: choose Save as PDF">Save as PDF</button><span class="lg-empty">A one-page plan of the deck, the bracket and your swaps.</span></div>';
  if (c.notes.length) html += '<p class="lg-notes">' + c.notes.map(esc).join(' ') + '</p>';
  if ((c.warnings || []).length) html += '<div class="lg-soft"><h3>Worth a look</h3><p class="lg-empty" style="margin:2px 0 8px;">Not counted as illegal, and nothing here has to be cut.</p>' + c.warnings.map((w) => '<div class="lg-soft-item" data-lbgroup="1"><span class="lg-soft-pics">' + w.cards.map((x) => thumb(x.scryfall_id, x.layout, x.name, { type_line: x.type_line })).join('') + '</span><p>' + esc(w.text) + '</p></div>').join('') + '</div>';
  if (c.groups.length) html += '<ul class="lg-limits">' + c.groups.map((g) => '<li class="' + (g.covered ? 'covered' : '') + '"><b>' + esc(g.title) + '.</b> ' + esc(g.text) + '</li>').join('') + '</ul>';
  if (must.length) html += '<h3 style="margin:16px 0 0;font-size:1rem;">Has to go</h3><p class="lg-sub" style="margin:2px 0 0;">Not allowed at all, or not allowed in this bracket (a limit of none), so there is nothing to choose.</p><div class="lg-cards" data-lbgroup="1">' + must.map(cardHtml).join('') + '</div>';
  if (rest.length) html += '<h3 style="margin:16px 0 0;font-size:1rem;">Over ' + esc(c.bracket_name.split(' (')[0]) + '&rsquo;s limits</h3><p class="lg-sub" style="margin:2px 0 0;">Pick which cards go. The ones marked are the suggestion: the cards that turn up least in decks of this commander.</p><div class="lg-cards" data-lbgroup="1">' + rest.map(cardHtml).join('') + '</div>';
  if (swaps.length) {
    html += '<div class="lg-swaps"><b>Swaps so far</b><ul>' + swaps.map((s, i) => '<li>' + esc(s.out) + ' &rarr; ' + esc(s.inn) + ' <span class="lg-empty">(' + (s.src === 'buy' ? 'to buy' + (s.price != null ? ', $' + s.price.toFixed(2) : '') : 'you own it') + ')</span> <button type="button" class="lg-link lg-change" data-i="' + i + '" title="Take this swap back and pick another card for ' + esc(s.out) + '">Change</button><button type="button" class="lg-link lg-undo" data-i="' + i + '" title="Take this swap back: ' + esc(s.out) + ' stays in the deck">Undo</button></li>').join('') + '</ul>' + (note ? '<p class="lg-notes">' + esc(note) + '</p>' : '')
      + '<div class="lg-actions"><button type="button" class="btn small" id="lg-copy">Copy updated decklist</button><button type="button" class="btn small ghost" id="lg-reset">Undo all swaps</button><span class="lg-empty" id="lg-copied"></span></div></div>';
  }
  if (!swaps.length && note) html += '<div class="lg-swaps"><p class="lg-notes">' + esc(note) + '</p></div>';
  html += '</div>';
  $('lg-result').innerHTML = html;
  c.problems.filter((p) => opened.has(p.name)).forEach(loadOptions);
}

async function check() {
  busy = true; say(''); renderDeckLine();
  try { last = await post('/legalizer/check', { cards: work, bracket }); }
  catch (e) { say(e.message); last = null; }
  busy = false; render();
}

async function loadOptions(p) {
  const box = document.querySelector('.lg-options[data-for="' + CSS.escape(p.name) + '"]');
  if (!box) return;
  try {
    const o = await post('/legalizer/options', { cards: work, bracket, name: p.name });
    const row = (c, buy) => '<div class="lg-opt">' + thumb(c.scryfall_id, c.layout, c.name, { type_line: c.type_line, offer: buy && c.price != null ? { price: c.price, store: c.store_name || c.store, url: c.url } : null }) + '<div><b>' + esc(c.name) + '</b> <span class="why">' + esc(c.mana_cost || '') + '</span><div class="why">' + esc(c.reason || '') + '</div></div>'
      + '<div style="text-align:right">' + (buy ? '<div class="price">' + (c.price != null ? '$' + c.price.toFixed(2) : 'no price') + (c.url && c.url.startsWith('https://') ? ' &middot; <a href="' + esc(c.url) + '" target="_blank" rel="noopener noreferrer">' + esc(c.store_name || c.store || 'buy') + '</a>' : '') + '</div>' : '')
      + '<button type="button" class="btn small lg-swap" data-out="' + esc(p.name) + '" data-in="' + esc(c.name) + '" data-src="' + (buy ? 'buy' : 'owned') + '" data-price="' + (c.price != null ? c.price : '') + '" data-store="' + esc(c.store_name || c.store || '') + '" data-url="' + esc(c.url && c.url.startsWith('https://') ? c.url : '') + '">Swap in</button></div></div>';
    box.innerHTML = '<div data-lbgroup="1"><h4>From your collection</h4>' + (o.owned.length ? o.owned.map((c) => row(c, false)).join('') : '<p class="lg-empty">' + (o.have_collection ? 'Nothing you own fits here.' : 'No collection loaded yet: upload one on the gear page.') + '</p>') + '</div>'
      + '<div data-lbgroup="1"><h4>Popular, to buy</h4>' + (o.buy.length ? o.buy.map((c) => row(c, true)).join('') : '<p class="lg-empty">No suggestions found.</p>') + '</div>';
  } catch (e) { box.innerHTML = '<p class="lg-empty">' + esc(e.message) + '</p>'; }
}

// One swap on a list of cards: one copy of what comes out is replaced by one of what goes in. False when what comes out isn't there.
function applySwap(list, s) {
  const at = list.findIndex((c) => c.name === s.out && c.section !== 'commander');
  if (at < 0) return false;
  list[at].quantity -= 1;
  if (list[at].quantity <= 0) list.splice(at, 1);
  const have = list.find((c) => c.name === s.inn && c.section !== 'commander');
  if (have) have.quantity += 1; else list.push({ name: s.inn, quantity: 1, section: 'mainboard' });
  return true;
}

// The deck is always the loaded list with the swaps made on top of it, so any one swap can be taken back and the rest stay.
// A swap that took out a card an undone swap had put in has nothing left to act on: it goes too (returned).
function rebuild() {
  work = copyOf(deck.cards);
  const dropped = [];
  swaps = swaps.filter((s) => applySwap(work, s) || (dropped.push(s), false));
  return dropped;
}

function swap(d) {
  const s = { out: d.out, inn: d.in, src: d.src, price: d.price === '' || d.price == null ? null : Number(d.price), store: d.store || '', url: d.url || '',
              why: (last && last.problems.find((p) => p.name === d.out) || { reasons: [] }).reasons.map((r) => r.text) };
  if (!applySwap(work, s)) return;
  swaps.push(s);
  note = '';
  opened.clear();
  check();
}

function undoSwap(i, change) {
  const gone = swaps.splice(i, 1)[0];
  if (!gone) return;
  const dropped = rebuild();
  note = dropped.length ? 'Also undone, because it started from ' + gone.inn + ': ' + dropped.map((x) => x.out + ' \u2192 ' + x.inn).join(', ') + '.' : '';
  opened.clear();
  if (change) opened.add(gone.out);     // the card is back in the list: its replacements open so another can be picked
  check();
}

function planHtml() {
  const c = last;
  const today = new Date().toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' });
  const buys = swaps.filter((s) => s.src === 'buy');
  const total = buys.reduce((t, s) => t + (s.price || 0), 0), unpriced = buys.filter((s) => s.price == null).length;
  const n = c.problems.length;
  const link = (u, text) => u ? '<a href="' + esc(u) + '">' + esc(text) + '</a>' : esc(text);
  let h = '<h1>Legalizer plan</h1><p class="pr-sub">' + esc(deck.name) + ' &middot; ' + esc(c.bracket_name) + ' &middot; ' + esc(today) + '</p>';
  h += '<table class="meta">'
    + '<tr><td>Deck</td><td>' + esc(deck.name) + (deck.url ? '<br><span class="small">' + esc(deck.url) + '</span>' : '') + '</td></tr>'
    + '<tr><td>Commander</td><td>' + (c.deck.commanders.length ? esc(c.deck.commanders.join(' / ')) : 'none found') + (c.deck.colors ? ' <span class="small">(' + esc(c.deck.colors.join('') || 'colorless') + ')</span>' : '') + '</td></tr>'
    + '<tr><td>Target bracket</td><td>' + esc(c.bracket_name) + '</td></tr>'
    + '<tr><td>Cards</td><td>' + c.deck.cards + '</td></tr>'
    + '<tr><td>Game Changers</td><td>' + c.deck.game_changers + '</td></tr>'
    + '<tr><td>Status</td><td>' + (n ? '<span class="bad">' + n + ' card' + (n === 1 ? '' : 's') + ' still not legal</span>' : '<span class="ok">Legal for this bracket</span>') + '</td></tr></table>';
  h += '<h2>Swaps (' + swaps.length + ')</h2>';
  if (swaps.length) {
    h += '<table><tr><th>Take out</th><th>Why</th><th>Put in</th><th>Where from</th></tr>' + swaps.map((s) => '<tr><td><b>' + esc(s.out) + '</b></td><td>' + (s.why.length ? '<ul>' + s.why.map((w) => '<li>' + esc(w) + '</li>').join('') + '</ul>' : '') + '</td><td><b>' + esc(s.inn) + '</b></td><td>'
      + (s.src === 'buy' ? '<span class="buy">Buy</span>' + (s.price != null ? ' $' + s.price.toFixed(2) : '') + (s.store ? '<br>' + link(s.url, s.store) : '') : '<span class="own">Own it</span><br><span class="small">from your collection</span>') + '</td></tr>').join('') + '</table>';
  } else { h += '<p class="small">No swaps made yet.</p>'; }
  if (buys.length) {
    h += '<h2>Shopping list</h2><table><tr><th>Card</th><th>Store</th><th>Price</th></tr>' + buys.map((s) => '<tr><td>' + esc(s.inn) + '</td><td>' + (s.store ? link(s.url, s.store) : '') + '</td><td>' + (s.price != null ? '$' + s.price.toFixed(2) : 'no price') + '</td></tr>').join('') + '</table>'
      + '<p class="total">About $' + total.toFixed(2) + (unpriced ? ' (+ ' + unpriced + ' without a price)' : '') + '</p><p class="small">Prices come from the card database on this computer and move; check the store before you buy.</p>';
  }
  if ((c.warnings || []).length) h += '<h2>Worth a look (not counted as illegal)</h2><ul>' + c.warnings.map((w) => '<li>' + esc(w.text) + '</li>').join('') + '</ul>';
  if (n) {
    h += '<h2>Still not legal</h2>' + (c.groups.length ? '<ul>' + c.groups.map((g) => '<li><b>' + esc(g.title) + '.</b> ' + esc(g.text) + '</li>').join('') + '</ul><p class="small">The cards involved:</p>' : '') + '<ul>' + c.problems.map((p) => '<li><b>' + esc(p.name) + '</b>: ' + p.reasons.map((r) => esc(r.text)).join(' ') + '</li>').join('') + '</ul>';
  }
  const line = (x) => '<div>' + x.quantity + ' ' + esc(x.name) + '</div>';
  h += '<h2>Updated decklist</h2><div class="deck">' + work.filter((x) => x.section === 'commander').map(line).join('') + work.filter((x) => x.section !== 'commander').slice().sort((a, b) => a.name.localeCompare(b.name)).map(line).join('') + '</div>';
  return h;
}

function printPlan() {
  if (!deck || !last) return;
  const title = document.title;
  $('lg-print').innerHTML = planHtml();
  document.title = deck.name + ' - ' + last.bracket_name + ' plan';
  window.addEventListener('afterprint', () => { document.title = title; $('lg-print').innerHTML = ''; }, { once: true });
  window.print();
}

function listText() {
  const line = (c) => c.quantity + ' ' + c.name;
  return work.filter((c) => c.section === 'commander').map(line).concat(work.filter((c) => c.section !== 'commander').map(line)).join('\n');
}

$('lg-go').addEventListener('click', async () => {
  const url = $('lg-url').value.trim();
  if (!url) { say('Paste a Moxfield or Archidekt deck link.'); return; }
  $('lg-go').disabled = true; $('lg-go').textContent = 'Loading…'; say('');
  try {
    deck = await post('/legalizer/load', { url });
    work = copyOf(deck.cards); swaps = []; opened.clear(); last = null;
    if (deck.measured) bracket = deck.measured.key;   // start from the lowest bracket the deck fits (a pick of your own still sticks)
    await check();
    loadBrowse();
  } catch (e) { say(e.message); }
  $('lg-go').disabled = false; $('lg-go').textContent = 'Load deck';
});
$('lg-url').addEventListener('keydown', (e) => { if (e.key === 'Enter') $('lg-go').click(); });
$('lg-url').addEventListener('input', () => { $('lg-clear').hidden = !$('lg-url').value; });
$('lg-clear').addEventListener('click', () => { $('lg-url').value = ''; $('lg-clear').hidden = true; $('lg-url').focus(); });
// ---------- the rules of a bracket, in a popup ----------
const limitClass = (v) => (v === 'none' ? 'no' : (v === 'allowed' || v === 'no limit' ? 'yes' : 'mid'));
const cap = (v) => v.charAt(0).toUpperCase() + v.slice(1);
// All five brackets side by side, like Wizards' one-page graphic; the bracket you opened it from is highlighted.
function showRules(key) {
  const first = BRACKET_RULES['3'].rules;
  const fixed = first.filter((x) => x.limit === 'always'), rows = first.filter((x) => x.limit !== 'always');
  const pick = (c) => (c.key === key ? ' pick' : '');
  const notes = [...new Set(Object.keys(BRACKET_RULES).flatMap((k) => BRACKET_RULES[k].notes))];
  const cols = (fn) => BRACKET_COLUMNS.map(fn).join('');
  $('lg-rules-body').innerHTML = '<h2>Commander bracket rules</h2><p class="lg-empty" style="margin:0;">Everything the Legalizer checks, for every bracket. ' + esc(BRACKET_RULES[key].name) + ' is highlighted; click a heading to highlight another.</p>'
    + '<div class="lg-always"><h3>In every bracket</h3>' + fixed.map((x) => '<div><b>' + esc(x.label) + '</b><span>' + esc(x.about) + '</span></div>').join('') + '</div>'
    + '<table class="lg-matrix"><thead><tr><th class="rule"></th>' + cols((c) => '<th data-rules="' + esc(c.key) + '" class="' + pick(c).trim() + '"><span class="num">' + c.number + '</span> ' + esc(c.name) + '</th>') + '</tr></thead><tbody>'
    + '<tr class="soft"><th class="rule" scope="row">Players expect<span>and the turns of setup before losing</span></th>' + cols((c) => '<td class="exp' + pick(c) + '">' + esc(c.expect) + '<br><b>' + esc(c.turns) + (c.turns === 'any turn' ? '' : ' turns') + '</b></td>') + '</tr>'
    + '<tr class="unless"><th class="rule" scope="row" colspan="1">Unless agreed upon</th><td colspan="5">The deck rules below are baseline expectations the table can change by agreement.</td></tr>'
    + rows.map((x) => {
      const fm = x.label === 'Permanent Fast Mana', gcRow = x.label === 'Game Changers';
      return '<tr' + (fm ? ' class="sub"' : '') + '><th class="rule" scope="row">' + (fm ? '&#8627; Of those, ' : '') + esc(fm ? 'Permanent Fast Mana' : x.label) + '<span>' + esc(x.about) + '</span></th>'
        + cols((c) => {
          const lim = (label) => BRACKET_RULES[c.key].rules.find((y) => y.label === label).limit;
          const v = lim(x.label); let text = cap(v), extra = '';
          if (fm && v === 'none') text = 'None of them';
          if (fm && v.startsWith('up to')) text = cap(v) + ' of them';
          if (gcRow && v.startsWith('up to')) { const f = lim('Permanent Fast Mana'); extra = '<small>' + (f === 'none' ? 'none of them Permanent Fast Mana' : esc(f) + ' of them Permanent Fast Mana') + '</small>'; }
          return '<td class="' + limitClass(v) + pick(c) + '">' + esc(text) + extra + '</td>';
        }) + '</tr>';
    }).join('')
    + '</tbody></table><ul class="lg-rules-notes">' + notes.map((n) => '<li>' + esc(n) + '</li>').join('') + '</ul>';
  $('lg-rules').hidden = false; hideZoom();
}
const closeRules = () => { $('lg-rules').hidden = true; };
$('lg-rules').addEventListener('click', (e) => {
  if (e.target.id === 'lg-rules' || e.target.id === 'lg-rules-close') { closeRules(); return; }
  const t = e.target.closest('.lg-matrix thead th[data-rules]'); if (t) showRules(t.dataset.rules);   // click a column heading to highlight that bracket
});
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('lg-rules').hidden) closeRules(); });
$('lg-brackets').addEventListener('keydown', (e) => {
  const i = e.target.closest && e.target.closest('.lg-info');
  if (i && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); e.stopPropagation(); showRules(i.dataset.rules); }
});
$('lg-brackets').addEventListener('click', (e) => {
  const info = e.target.closest('.lg-info');
  if (info) { e.preventDefault(); e.stopPropagation(); showRules(info.dataset.rules); return; }   // the mark opens the rules; it doesn't pick the bracket
  const b = e.target.closest('button'); if (!b || !deck || busy) return;
  bracket = b.dataset.b; localStorage.setItem('brewlist-legalizer-bracket', bracket);
  work = copyOf(deck.cards); swaps = []; note = ''; opened.clear();
  check();
});
// ---------- hover: enlarge any card; click: the lightbox; Flip: the other face ----------
const zoomEl = $('lg-zoom'), zoomImg = zoomEl.querySelector('img');
bwUpright(zoomImg);
let zoomSrc = null;
function hideZoom() { zoomSrc = null; zoomEl.classList.remove('show'); }
document.addEventListener('mousemove', (e) => {
  const t = e.target.closest && !e.target.closest('.lg-flip') ? e.target.closest('.lg-thumb') : null;
  if (!t || !t.dataset.id || brEl('br-lb').classList.contains('show')) { if (zoomSrc) hideZoom(); return; }
  const src = img(t.dataset.id, 'normal', t.dataset.face);
  if (src !== zoomSrc) { zoomSrc = src; zoomImg.src = src; zoomEl.classList.add('show'); }
  const pad = 22, w = zoomEl.offsetWidth || 300, h = zoomEl.offsetHeight || 420;
  let x = e.clientX + pad, y = e.clientY - h / 2;
  if (x + w > window.innerWidth - 8) x = e.clientX - w - pad;
  y = Math.max(8, Math.min(y, window.innerHeight - h - 8));
  zoomEl.style.left = Math.max(8, x) + 'px'; zoomEl.style.top = y + 'px';
});
document.addEventListener('scroll', hideZoom, true);
// The card lightbox is the Browse one (card.py's shared code): the card held in the hand, foil effects, the printings you own and
// what each is worth, and the price history. Your collection comes from /collection/browse, loaded in the background.
let brLoad = null;
function loadBrowse() {
  if (!brLoad) brLoad = fetch('/collection/browse').then((r) => r.json()).then((d) => {
    if (d.error || !d.cards) return;
    BR.data = d; BR.surge = new Set(d.surge || []); BR.byName = {}; BR.loaded = true;
    d.cards.forEach((c) => { BR.byName[c.name.toLowerCase()] = c; const f = c.name.split(' // ')[0].toLowerCase(); if (!BR.byName[f]) BR.byName[f] = c; });
  }).catch(() => {});
  return brLoad;
}
function rowFor(name) {
  const k = name.toLowerCase(), have = BR.byName[k] || BR.byName[k.split(' // ')[0]], s = seen[name] || {};
  return have ? Object.assign({}, have, { reasons: s.reasons, layout: have.layout || s.layout })
              : { name, id: s.id, layout: s.layout, type_line: s.type_line || '', qty: 0, pr: [], value: null, rank: null, offer: s.offer, reasons: s.reasons };
}
let lbNames = [];
function openCard(t) {
  const group = t.closest('[data-lbgroup]') || t.parentElement;
  lbNames = [...new Set([...group.querySelectorAll('.lg-thumb')].map((x) => x.dataset.name))];
  BR.rows = lbNames.map(rowFor);
  lbOpen(lbNames.indexOf(t.dataset.name), BR.rows);
  loadBrowse().then(() => {       // the collection arrived while the lightbox is open: show what you own of this card
    if (brEl('br-lb').classList.contains('show') && LB.i >= 0) { BR.rows = lbNames.map(rowFor); LB.list = BR.rows; lbRender(); }
  });
}
function lbExtra(c) {
  let h = '';
  if (c.qty === 0 && c.offer) h += '<div class="sum" style="margin-top:-6px;">Cheapest: <b>' + money(c.offer.price) + '</b>' + (c.offer.url && c.offer.url.startsWith('https://') ? ' at <a href="' + esc(c.offer.url) + '" target="_blank" rel="noopener noreferrer" style="color:var(--accent)">' + esc(c.offer.store || 'the store') + '</a>' : '') + '</div>';
  if (c.reasons && c.reasons.length) h += '<h4>Why it is flagged</h4><ul class="lg-reasons" style="margin:0 0 12px;">' + c.reasons.map((r) => '<li>' + esc(r) + '</li>').join('') + '</ul>';
  return h;
}
function flipThumb(t) {
  t.dataset.face = t.dataset.face === 'back' ? 'front' : 'back';
  t.querySelector('img').src = img(t.dataset.id, 'small', t.dataset.face);
  if (zoomSrc) { zoomSrc = img(t.dataset.id, 'normal', t.dataset.face); zoomImg.src = zoomSrc; }
}
document.addEventListener('click', (e) => {
  const flip = e.target.closest('.lg-flip');
  if (flip) { e.preventDefault(); e.stopPropagation(); flipThumb(flip.closest('.lg-thumb')); return; }
  const t = e.target.closest('.lg-thumb');
  if (t && t.dataset.id) { openCard(t); return; }
}, true);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hideZoom(); });

$('lg-result').addEventListener('click', (e) => {
  const find = e.target.closest('.lg-find');
  if (find) { const name = find.closest('.lg-card').dataset.name; if (opened.has(name)) opened.delete(name); else opened.add(name); render(); return; }
  const sw = e.target.closest('.lg-swap');
  if (sw) { swap(sw.dataset); return; }
  if (e.target.id === 'lg-pdf') { printPlan(); return; }
  const undo = e.target.closest('.lg-undo, .lg-change');
  if (undo) { undoSwap(Number(undo.dataset.i), undo.classList.contains('lg-change')); return; }
  if (e.target.id === 'lg-reset') { work = copyOf(deck.cards); swaps = []; note = ''; opened.clear(); check(); return; }
  if (e.target.id === 'lg-copy') {
    navigator.clipboard.writeText(listText()).then(() => { $('lg-copied').textContent = 'Copied. Paste it into Moxfield or Archidekt’s import.'; }, () => { $('lg-copied').textContent = 'Couldn’t copy; select the list yourself.'; });
  }
});
document.querySelectorAll('#lg-brackets button').forEach((b) => b.classList.toggle('on', b.dataset.b === bracket));
"""


def render_legalizer_page(page_style: str, header_html: str, footer_html: str, shared_scripts: str) -> str:
    rules_json = json.dumps({b: bracket_rules(b) for b in LIMITS}).replace("</", "<\\/")
    columns_json = json.dumps(BRACKET_COLUMNS).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>Brewlist -- Legalizer</title>
<style>{page_style}</style>
<style>{LEGALIZER_STYLE}</style>
</head>
<body>
<main class="wide">
  {header_html}
  {LEGALIZER_BODY}
  {footer_html}
</main>
<script>
const BRACKET_RULES = {rules_json};
const BRACKET_COLUMNS = {columns_json};
{LEGALIZER_SCRIPT}
{shared_scripts}
</script>
</body>
</html>
"""
