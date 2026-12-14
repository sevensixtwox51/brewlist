"""The Legalizer page (/legalizer): paste a Moxfield or Archidekt link, pick a bracket, read what isn't legal and why, and swap each card
for something you own or a popular card to buy. Picking another bracket checks the same deck again.

Pure presentation. app.py supplies the shared page shell (style, header, footer, scripts) and the routes the page calls
(/legalizer/load, /legalizer/check, /legalizer/options); legalizer.py does the checking.
"""

LEGALIZER_STYLE = """
.lg-panel { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px; padding:16px 18px 18px; margin-bottom:18px; }
.lg-panel h2 { font-family:var(--serif); font-weight:600; font-size:1.3rem; color:var(--accent); margin:0 0 6px; }
.lg-sub { color:var(--text-dim); font-size:0.85rem; margin:0 0 12px; }
.lg-load { display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
.lg-load input[type=text] { flex:1 1 320px; min-width:0; padding:9px 12px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.95rem; }
.lg-deck { margin:14px 0 4px; font-size:0.95rem; }
.lg-deck a { color:var(--accent); }
.lg-deck small { color:var(--text-dim); }
.lg-brackets { display:flex; flex-wrap:wrap; gap:8px; margin:8px 0 4px; }
.lg-brackets button { cursor:pointer; text-align:left; padding:9px 14px; border-radius:10px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font:inherit; flex:1 1 170px; max-width:260px; }
.lg-brackets button small { display:block; color:var(--text-dim); font-size:0.74rem; margin-top:2px; }
.lg-brackets button:hover { border-color:var(--accent); }
.lg-brackets button.on { border-color:var(--accent); background:color-mix(in srgb, var(--accent) 16%, var(--bg)); }
.lg-brackets button:disabled { opacity:0.6; cursor:default; }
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
.lg-card img { width:64px; border-radius:5px; display:block; background:var(--card-bg); }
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
.lg-opt img { width:44px; border-radius:4px; display:block; }
.lg-opt .why { color:var(--text-dim); font-size:0.75rem; }
.lg-opt .price { color:var(--text-dim); font-size:0.78rem; white-space:nowrap; }
.lg-opt a { color:var(--accent); }
.lg-empty { color:var(--text-dim); font-size:0.82rem; }
.lg-swaps { margin:14px 0 0; padding-top:10px; border-top:1px solid var(--card-border); font-size:0.85rem; }
.lg-swaps ul { margin:6px 0; padding-left:18px; }
.lg-actions { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-top:10px; }
@media (max-width:600px) { .lg-card { grid-template-columns:48px minmax(0, 1fr); } .lg-card img { width:48px; } .lg-card .lg-go { grid-column:1 / -1; } }
"""

LEGALIZER_BODY = """
  <div class="lg-panel">
    <h2>Legalizer</h2>
    <p class="lg-sub">Paste a Moxfield or Archidekt deck link and pick a bracket. It lists what in the deck isn't legal for that bracket and says why, and for each card
    offers replacements from your own collection or popular ones to buy.</p>
    <div class="lg-load">
      <input type="text" id="lg-url" placeholder="https://moxfield.com/decks/... or https://archidekt.com/decks/..." autocomplete="off" spellcheck="false">
      <button type="button" class="btn" id="lg-go">Load deck</button>
    </div>
    <div id="lg-deck" class="lg-deck" hidden></div>
    <div id="lg-bracket-box" hidden>
      <p class="lg-sub" style="margin:12px 0 4px;">Bracket:</p>
      <div class="lg-brackets" id="lg-brackets">
        <button type="button" data-b="1-2">Bracket 1-2<small>No Game Changers, one extra turn at most, no two-card combos that loop, lock or win, no mass land denial</small></button>
        <button type="button" data-b="3">Bracket 3<small>Up to 3 Game Changers (none Permanent Fast Mana), same extra-turn, combo and land rules</small></button>
        <button type="button" data-b="4">Bracket 4<small>Up to 6 Game Changers, up to 3 of them Permanent Fast Mana, no mass land denial</small></button>
        <button type="button" data-b="5">Bracket 5<small>No limits: only what the format itself bans</small></button>
      </div>
      <p class="lg-again">Picking another bracket checks the same deck again from the original list (swaps you made are cleared).</p>
    </div>
  </div>
  <div id="lg-result"></div>
"""

LEGALIZER_SCRIPT = r"""
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const img = (id, size) => id ? '/img/' + (size || 'small') + '/front/' + id[0] + '/' + id[1] + '/' + id + '.jpg' : '';
const KIND = { banned: 'Banned', not_legal: 'Not legal', colors: 'Colors', copies: 'Copies', commander: 'Commander' };
let deck = null;                       // what was loaded: { name, url, cards }
let work = [];                         // the deck as it stands now, with any swaps
let swaps = [];                        // [{ out, inn }]
let bracket = localStorage.getItem('brewlist-legalizer-bracket') || '3';
let last = null;                       // the last check
const opened = new Set();              // cards whose replacements are showing
let busy = false;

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
  document.querySelectorAll('#lg-brackets button').forEach((b) => { b.classList.toggle('on', b.dataset.b === bracket); b.disabled = busy; });
}

function reasonHtml(p) {
  return '<ul class="lg-reasons">' + p.reasons.map((r) => '<li>' + esc(r.text) + '</li>').join('') + '</ul>';
}

function cardHtml(p) {
  const tag = p.must ? '<span class="lg-tag must">has to go</span>' : (p.suggested_cut ? '<span class="lg-tag cut">suggested cut</span>' : '<span class="lg-tag">over a limit</span>');
  const open = opened.has(p.name);
  return '<div class="lg-card" data-name="' + esc(p.name) + '"><img loading="lazy" alt="" src="' + img(p.scryfall_id) + '">'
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
  if (c.notes.length) html += '<p class="lg-notes">' + c.notes.map(esc).join(' ') + '</p>';
  if (c.groups.length) html += '<ul class="lg-limits">' + c.groups.map((g) => '<li class="' + (g.covered ? 'covered' : '') + '"><b>' + esc(g.title) + '.</b> ' + esc(g.text) + '</li>').join('') + '</ul>';
  if (must.length) html += '<h3 style="margin:16px 0 0;font-size:1rem;">Has to go</h3><p class="lg-sub" style="margin:2px 0 0;">Not allowed at all, or not allowed in this bracket (a limit of none), so there is nothing to choose.</p><div class="lg-cards">' + must.map(cardHtml).join('') + '</div>';
  if (rest.length) html += '<h3 style="margin:16px 0 0;font-size:1rem;">Over ' + esc(c.bracket_name.split(' (')[0]) + '&rsquo;s limits</h3><p class="lg-sub" style="margin:2px 0 0;">Pick which cards go. The ones marked are the suggestion: the cards that turn up least in decks of this commander.</p><div class="lg-cards">' + rest.map(cardHtml).join('') + '</div>';
  if (swaps.length) {
    html += '<div class="lg-swaps"><b>Swaps so far</b><ul>' + swaps.map((s) => '<li>' + esc(s.out) + ' &rarr; ' + esc(s.inn) + '</li>').join('') + '</ul>'
      + '<div class="lg-actions"><button type="button" class="btn small" id="lg-copy">Copy updated decklist</button><button type="button" class="btn small ghost" id="lg-reset">Undo all swaps</button><span class="lg-empty" id="lg-copied"></span></div></div>';
  }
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
    const row = (c, buy) => '<div class="lg-opt"><img loading="lazy" alt="" src="' + img(c.scryfall_id) + '"><div><b>' + esc(c.name) + '</b> <span class="why">' + esc(c.mana_cost || '') + '</span><div class="why">' + esc(c.reason || '') + '</div></div>'
      + '<div style="text-align:right">' + (buy ? '<div class="price">' + (c.price != null ? '$' + c.price.toFixed(2) : 'no price') + (c.url && c.url.startsWith('https://') ? ' &middot; <a href="' + esc(c.url) + '" target="_blank" rel="noopener noreferrer">' + esc(c.store || 'buy') + '</a>' : '') + '</div>' : '')
      + '<button type="button" class="btn small lg-swap" data-out="' + esc(p.name) + '" data-in="' + esc(c.name) + '">Swap in</button></div></div>';
    box.innerHTML = '<div><h4>From your collection</h4>' + (o.owned.length ? o.owned.map((c) => row(c, false)).join('') : '<p class="lg-empty">' + (o.have_collection ? 'Nothing you own fits here.' : 'No collection loaded yet: upload one on the gear page.') + '</p>') + '</div>'
      + '<div><h4>Popular, to buy</h4>' + (o.buy.length ? o.buy.map((c) => row(c, true)).join('') : '<p class="lg-empty">No suggestions found.</p>') + '</div>';
  } catch (e) { box.innerHTML = '<p class="lg-empty">' + esc(e.message) + '</p>'; }
}

function swap(out, inn) {
  const at = work.findIndex((c) => c.name === out && c.section !== 'commander');
  if (at < 0) return;
  work[at].quantity -= 1;
  if (work[at].quantity <= 0) work.splice(at, 1);
  const have = work.find((c) => c.name === inn && c.section !== 'commander');
  if (have) have.quantity += 1; else work.push({ name: inn, quantity: 1, section: 'mainboard' });
  swaps.push({ out, inn });
  opened.clear();
  check();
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
    await check();
  } catch (e) { say(e.message); }
  $('lg-go').disabled = false; $('lg-go').textContent = 'Load deck';
});
$('lg-url').addEventListener('keydown', (e) => { if (e.key === 'Enter') $('lg-go').click(); });
$('lg-brackets').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b || !deck || busy) return;
  bracket = b.dataset.b; localStorage.setItem('brewlist-legalizer-bracket', bracket);
  work = copyOf(deck.cards); swaps = []; opened.clear();
  check();
});
$('lg-result').addEventListener('click', (e) => {
  const find = e.target.closest('.lg-find');
  if (find) { const name = find.closest('.lg-card').dataset.name; if (opened.has(name)) opened.delete(name); else opened.add(name); render(); return; }
  const sw = e.target.closest('.lg-swap');
  if (sw) { swap(sw.dataset.out, sw.dataset.in); return; }
  if (e.target.id === 'lg-reset') { work = copyOf(deck.cards); swaps = []; opened.clear(); check(); return; }
  if (e.target.id === 'lg-copy') {
    navigator.clipboard.writeText(listText()).then(() => { $('lg-copied').textContent = 'Copied. Paste it into Moxfield or Archidekt’s import.'; }, () => { $('lg-copied').textContent = 'Couldn’t copy; select the list yourself.'; });
  }
});
document.querySelectorAll('#lg-brackets button').forEach((b) => b.classList.toggle('on', b.dataset.b === bracket));
"""


def render_legalizer_page(page_style: str, header_html: str, footer_html: str, shared_scripts: str) -> str:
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
{LEGALIZER_SCRIPT}
{shared_scripts}
</script>
</body>
</html>
"""
