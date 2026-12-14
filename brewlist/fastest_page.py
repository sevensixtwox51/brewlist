"""The Fastest table kill page (/fastest): pick a bracket, run the search (fastest.py), read the ranked decks, open one in the
builder.

Pure presentation. app.py supplies the shared page shell (style, header, footer, scripts) and the routes the page calls.
"""
from .landscape import LANDSCAPE_CSS, LANDSCAPE_JS

FASTEST_STYLE = LANDSCAPE_CSS + """
.fk-back { margin: 8px 0 16px; }
.fk-panel { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px; padding:16px 18px 18px; margin-bottom:18px; }
.fk-panel h2 { font-family:var(--serif); font-weight:600; font-size:1.3rem; color:var(--accent); margin:0 0 6px; }
.fk-sub { color:var(--text-dim); font-size:0.85rem; margin:0 0 12px; }
.fk-blocks { display:block; margin:10px 0 2px; cursor:pointer; }
.fk-blocks small { display:block; color:var(--text-dim); font-size:0.76rem; margin:2px 0 0 24px; max-width:640px; }
.fk-brackets { display:flex; flex-wrap:wrap; gap:8px; margin:0 0 6px; }
.fk-brackets button { cursor:pointer; text-align:left; padding:9px 14px; border-radius:10px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.95rem; }
.fk-brackets button small { display:block; color:var(--text-dim); font-size:0.74rem; margin-top:2px; }
.fk-brackets button:hover { border-color:var(--accent); }
.fk-brackets button.on { border-color:var(--accent); background:color-mix(in srgb, var(--accent) 16%, var(--bg)); }
@media (max-width:600px) { .fk-brackets button { flex:1 1 100%; } }
.fk-run { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-top:10px; }
.fk-progress { margin-top:12px; }
.fk-progress .progress-track { height:8px; border-radius:99px; background:var(--bg); border:1px solid var(--card-border); overflow:hidden; }
.fk-progress .progress-fill { height:100%; }
.fk-progress p { margin:6px 0 0; font-size:0.82rem; color:var(--text-dim); }
#fk-decks { list-style:none; margin:10px 0 0; padding:0; }
#fk-decks li { display:grid; grid-template-columns:minmax(0, 1fr) minmax(0, 1.4fr) 90px; gap:10px; align-items:center; padding:4px 0; font-size:0.82rem; }
#fk-decks .step { color:var(--text-dim); }
/* a deck that is being worked on right now: a pulsing dot, and a bar with stripes that keep moving */
#fk-decks .dot { display:inline-block; width:7px; height:7px; margin-right:7px; border-radius:50%; background:var(--accent); vertical-align:middle; animation:fk-pulse 1.2s ease-in-out infinite; }
#fk-decks .live .progress-fill { background-image:linear-gradient(115deg, rgba(255,255,255,0.28) 25%, transparent 25% 50%, rgba(255,255,255,0.28) 50% 75%, transparent 75%); background-size:14px 14px; animation:fk-stripes 0.7s linear infinite; }
@keyframes fk-pulse { 50% { opacity:0.25; transform:scale(0.7); } }
@keyframes fk-stripes { to { background-position:14px 0; } }
@media (prefers-reduced-motion: reduce) { #fk-decks .dot, #fk-decks .live .progress-fill { animation:none; } }
#fk-decks .progress-track { margin:0; }
@media (max-width:600px) { #fk-decks li { grid-template-columns:minmax(0, 1fr) 70px; gap:2px 10px; } #fk-decks .step { grid-column:1 / -1; grid-row:2; } }
.fk-about { margin-top:14px; padding-top:10px; border-top:1px solid var(--card-border); }
.fk-about summary { cursor:pointer; font-size:0.85rem; color:var(--text-dim); }
.fk-about summary:hover { color:var(--accent); }
.fk-about p { margin:8px 0 0; }
.fk-note { font-size:0.85rem; color:var(--gold); margin:0 0 12px; }
.fk-deck { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px; padding:16px; margin-bottom:14px; display:flex; gap:18px; flex-wrap:wrap; }
.fk-deck:first-of-type { border-color:var(--accent); }
.fk-art { position:relative; width:170px; flex:0 0 170px; align-self:flex-start; }
.fk-pop { display:block; margin-top:8px; text-align:center; font-size:0.78rem; color:var(--text-dim); text-decoration:none; }
a.fk-pop:hover { color:var(--accent); }
.fk-art img { width:100%; aspect-ratio:5/7; display:block; border-radius:6.5%; background:var(--bg); box-shadow:0 4px 14px rgba(0,0,0,0.55); }
.fk-body { flex:1 1 360px; min-width:0; }
.fk-body h3 { font-family:var(--serif); font-size:1.35rem; margin:0 0 4px; }
.fk-body h3 .fk-rank { color:var(--accent); margin-right:8px; }
.fk-tags { display:flex; flex-wrap:wrap; gap:6px; margin:0 0 10px; }
.fk-tag { font-size:0.72rem; font-weight:700; padding:2px 9px; border-radius:999px; border:1px solid var(--card-border); color:var(--text-dim); }
.fk-stats { display:grid; grid-template-columns:repeat(auto-fit, minmax(135px, 1fr)); gap:8px; margin:0 0 10px; }
.fk-stat { border:1px solid var(--card-border); border-radius:9px; padding:8px 10px; background:var(--bg); }
.fk-stat b { display:block; font-family:var(--serif); font-size:1.45rem; line-height:1.1; color:var(--accent); font-variant-numeric:tabular-nums; }
.fk-stat span { display:block; font-size:0.72rem; color:var(--text-dim); line-height:1.3; margin-top:2px; }
.fk-line { font-size:0.84rem; margin:0 0 6px; line-height:1.55; }
.fk-line .lbl { color:var(--text-dim); margin-right:4px; }
.fk-chip { display:inline-block; padding:0 8px; margin:0 4px 4px 0; border-radius:999px; border:1px solid var(--card-border); background:var(--bg); cursor:default; }
.fk-chip:hover { border-color:var(--accent); color:var(--accent); }
.fk-actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:10px; }
.fk-cards { flex:1 1 100%; display:grid; grid-template-columns:repeat(auto-fill, minmax(118px, 1fr)); gap:10px; }
.fk-card { position:relative; min-width:0; }
.fk-card img { width:100%; aspect-ratio:5/7; display:block; border-radius:6.5%; background:var(--bg); }
.fk-card .qty { position:absolute; left:6px; bottom:6px; background:rgba(0,0,0,0.8); font-size:0.72rem; font-weight:700; padding:1px 7px; border-radius:999px; }
.fk-flip { position:absolute; top:7%; right:7%; z-index:2; width:28px; height:28px; border-radius:999px; border:1px solid var(--card-border); background:rgba(0,0,0,0.78); color:var(--text); cursor:pointer; padding:0; font-size:0.95rem; line-height:1; }
.fk-flip:hover { color:var(--accent); border-color:var(--accent); }
#fk-zoom { position:fixed; z-index:500; display:none; pointer-events:none; width:300px; border-radius:14px; box-shadow:0 10px 34px rgba(0,0,0,0.75); background:#000; }
#fk-zoom.show { display:block; }
#fk-zoom img { display:block; width:100%; border-radius:14px; }
#fk-zoom:has(img.land) { width:430px; }
@media (max-width: 560px) { .fk-art { margin:0 auto; } }
"""

FASTEST_BODY = """
  <div class="fk-panel">
    <h2>Fastest table kill</h2>
    <p class="fk-sub">Which deck you can build from your own cards finishes all three opponents soonest. It tries every commander you own, takes a second look at the best ones with your combos, then ranks the top ten as Suggest builds them. That takes minutes. To tune one, press <b>Make this one faster</b> on it: that swaps in other cards you own and takes longer. You can leave the page and come back.</p>
    <p class="fk-sub">Pick a bracket:</p>
    <div class="fk-brackets" id="fk-brackets">
      <button type="button" data-b="1-2">Bracket 1-2<small>No Game Changers, no two-card combos that loop, lock or win, at most one extra turn</small></button>
      <button type="button" data-b="3">Bracket 3<small>Up to 3 Game Changers, none Permanent Fast Mana, no two-card combos that loop, lock or win, at most one extra turn, no mass land denial</small></button>
      <button type="button" data-b="4+">Bracket 5<small>No limits</small></button>
    </div>
    <label class="fk-blocks"><input type="checkbox" id="fk-blocks" checked> Opponents block
      <small>From turn 4 the player you attack has a few plain creatures that block your biggest attackers; ones that would only die stay home. Untick for the older search where every attacker connects (results are kept separately).</small></label>
    <label class="fk-blocks"><input type="checkbox" id="fk-pairs" checked> Allow two-card combos
      <small>Brackets 1&ndash;3 never have the ones that loop, lock or win, so there is nothing to tick there. In bracket 5 they start ticked; unticked, only decks without them are searched. Results are kept separately.</small></label>
    <div class="fk-run">
      <button type="button" class="btn" id="fk-go">Find my fastest deck</button>
      <button type="button" class="btn ghost small" id="fk-stop" hidden>Stop</button>
    </div>
    <div class="fk-progress" id="fk-progress" hidden>
      <div class="progress-track"><div class="progress-fill" id="fk-fill"></div></div>
      <p id="fk-stage"></p>
      <ul id="fk-decks"></ul>
      <p id="fk-elapsed"></p>
    </div>
    <details class="fk-about">
      <summary>What &ldquo;strongest&rdquo; means here</summary>
      <p class="fk-sub">Fastest in the Turn Clock, where opponents start at 40 life. A deck is scored half in games where they remove nothing and half where, from turn 3, they have a 40% chance each turn of removing a creature (a combo piece first if the deck has one out), so a deck that rests on one unprotected piece ranks lower. They block unless you untick &ldquo;Opponents block&rdquo;: from turn 4 the player you attack has a few plain creatures, blockers kill the creatures they stop, and creatures that would only die stay home (flyers and unblockable ones mostly get past). The deck keeps the shape Suggest builds (lands, ramp, card draw, interaction and the rest): a card is only swapped for one that plays the same part, so the search picks the fastest removal and ramp rather than dropping them. The simulator can&rsquo;t value removal itself, so it keeps what Suggest chose unless a swap adds damage; check the &ldquo;against interaction&rdquo; figure.</p>
      <p class="fk-sub">It is a search among the decks it tried, not proof that nothing faster exists, and the simulator does not follow every card&rsquo;s text (Analyze in the builder lists what it skips for the commander).</p>
      <p class="fk-sub">__COMBO_SOURCE__</p>
    </details>
  </div>
  <div id="fk-results"></div>
  <div id="fk-zoom"><img alt=""></div>
"""

FASTEST_SCRIPT = LANDSCAPE_JS + r"""
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const imgUrl = (id, face) => id ? 'https://cards.scryfall.io/normal/' + (face || 'front') + '/' + id[0] + '/' + id[1] + '/' + id + '.jpg' : '';
const FLIPS = ['transform', 'modal_dfc'];
const $ = (id) => document.getElementById(id);
let bracket = localStorage.getItem('brewlist-fastest-bracket') || '3';
let blocks = localStorage.getItem('brewlist-fastest-blocks') !== '0';
const bracketName = (b) => b === '4+' ? '5' : b;    // the search with no limits is saved as "4+"; it is Bracket 5
const pairsKey = () => 'brewlist-fastest-pairs-' + bracket;    // each bracket remembers its own tick: only 4+ starts with one
const pairsOn = () => { const said = localStorage.getItem(pairsKey()); return said === null ? bracket === '4+' : said === '1'; };
const noPairs = () => bracket === '1-2' || bracket === '3';    // brackets 1 to 3 bar two-card combos that loop, lock or win
const twoCard = () => noPairs() || pairsOn();    // what the server files the search under
let data = null, timer = null, shownKey = '';
const open = new Set();    // decks whose card list is expanded

function pic(card, cls, extra) {
  const flip = card.scryfall_id && FLIPS.includes(card.layout) ? '<button type="button" class="fk-flip" title="Show the other face">&#8635;</button>' : '';
  return '<div class="' + cls + '" data-id="' + esc(card.scryfall_id || '') + '" data-face="front"><img loading="lazy" alt="' + esc(card.name) + '" src="' + imgUrl(card.scryfall_id) + '">' + flip + (extra || '') + '</div>';
}
function chips(names, cards) {
  return names.map((n) => '<span class="fk-chip" data-id="' + esc((cards[n] || {}).scryfall_id || '') + '" data-face="front">' + esc(n) + '</span>').join('');
}
const turn = (t) => t == null ? 'after 12' : 'turn ' + t;
function stat(value, label) { return '<div class="fk-stat"><b>' + esc(value) + '</b><span>' + esc(label) + '</span></div>'; }

function deckHtml(r, i) {
  const c = r.clock, b = r.base, lookup = r.lookup;
  const tags = ['<span class="fk-tag">' + (r.bracket ? 'Estimated bracket ' + esc(r.bracket) : 'Bracket not checked (Commander Spellbook unreachable)') + '</span>'];
  const pop = r.popularity, ranks = pop ? pop.rank || {} : {}, rank = ranks['2years'] || ranks.month || ranks.week;
  const under = rank
    ? '<a class="fk-pop" target="_blank" rel="noopener" href="' + esc(pop.url || '#') + '" title="' + esc('EDHREC commander ranking, over two years' + (ranks.month ? '; #' + ranks.month + ' this month' : '') + (ranks.week ? ', #' + ranks.week + ' this week' : '') + (pop.num_decks ? '; ' + pop.num_decks.toLocaleString() + ' decks. Click to open it on EDHREC.' : '. Click to open it on EDHREC.')) + '">EDHREC commander #' + rank.toLocaleString() + '</a>'
    : '<span class="fk-pop" title="Not in the EDHREC commander rankings, or the rankings have not been downloaded yet.">No EDHREC commander ranking</span>';
  if (r.game_changers.length) tags.push('<span class="fk-tag" title="' + esc(r.game_changers.join(', ')) + '">' + r.game_changers.length + ' Game Changer' + (r.game_changers.length > 1 ? 's' : '') + '</span>');
  if (!r.combos_checked) tags.push('<span class="fk-tag">Combos not checked</span>');
  else if (r.combos.length) tags.push('<span class="fk-tag" title="' + esc(r.combos.map((u) => u.join(' + ')).join('\n')) + '">' + r.combos.length + ' combo' + (r.combos.length > 1 ? 's' : '') + ' in the deck</span>');
  const kinds = {combo: 'a combo that ends the whole table', combo_one: 'a combo on one opponent, the rest by other damage', combat: 'attacking', drain: 'damage and life loss without attacking', commander: 'commander damage', poison: 'poison'};
  const won = Object.entries(c.how_won || {}).filter((e) => e[1] >= 0.5).sort((x, y) => y[1] - x[1]);
  const how = won.length ? '<p class="fk-line"><span class="lbl">How it wins:</span>' + won.map((e) => esc(e[1] + '% by ' + kinds[e[0]])).join(', ') + ' (of all games, whole table dead by turn 12).</p>' : '';
  const combos = (c.combo_wins || []).length ? '<p class="fk-line"><span class="lbl">The combo:</span>' + c.combo_wins.map((w) => w.pieces.map((n) => chips([n], lookup)).join(' + ') + ' <span class="fk-sub">' + w.pct + '% of games' + (w.whole ? '' : ', takes out one opponent') + '</span>').join('<br>') + '</p>' : '';
  const removal = c.removal_by_10 != null ? '<p class="fk-line"><span class="lbl">Against removal:</span>whole table dead by turn 8 in ' + c.removal_by_8 + '% of games and by turn 10 in ' + c.removal_by_10 + '% when opponents remove a creature 40% of turns (' + c.table_by_8 + '% and ' + c.table_by_10 + '% with none).</p>' : '';
  const tough = r.interaction ? '<p class="fk-line"><span class="lbl">Against interaction:</span>one opponent is dead by turn 10 in ' + r.interaction.both.by_10 + '% of games with a board wipe and removal, ' + r.interaction.baseline.by_10 + '% without.</p>' : '';
  const swaps = r.added.length
    ? '<p class="fk-line"><span class="lbl">Swapped in:</span>' + chips(r.added, lookup) + '</p><p class="fk-line"><span class="lbl">Swapped out:</span>' + chips(r.removed, lookup) + '</p>'
      + '<p class="fk-line"><span class="lbl">Before swapping:</span>table dead by turn 10 in ' + b.table_by_10 + '% of games (now ' + c.table_by_10 + '%).</p>'
    : '<p class="fk-line"><span class="lbl">' + (r.swapped || r.swapped === undefined ? 'No swap made it faster:' : 'Not swapped yet:') + '</span>this is the deck Suggest builds.</p>';
  const faster = r.stuck ? '' : '<button type="button" class="btn small" data-act="faster"' + (data.job.running ? ' disabled title="Wait for the one running"' : '') + '>' + (r.swapped ? 'Try for more swaps' : 'Make this one faster') + '</button>';
  const done = r.stuck && r.added.length ? '<p class="fk-line fk-sub">The last round found no faster swap.</p>' : '';
  const isOpen = open.has(r.key);
  const list = isOpen ? '<div class="fk-cards">' + r.cards.map((card) => pic(card, 'fk-card', card.quantity > 1 ? '<span class="qty">&times;' + card.quantity + '</span>' : '')).join('') + '</div>' : '';
  return '<div class="fk-deck" data-key="' + esc(r.key) + '">' + pic(r.commander, 'fk-art', under)
    + '<div class="fk-body"><h3><span class="fk-rank">#' + (i + 1) + '</span>' + esc(r.commander.name) + '</h3><div class="fk-tags">' + tags.join('') + '</div>'
    + '<div class="fk-stats">' + stat(c.table_by_8 + '%', 'whole table dead by turn 8') + stat(c.table_by_10 + '%', 'whole table dead by turn 10')
    + stat(turn(c.table_median), 'typical game: table dead') + stat(turn(c.first_median), 'typical game: first opponent dead') + '</div>'
    + how + combos + removal + tough + swaps + done
    + '<div class="fk-actions">' + faster + '<button type="button" class="btn small" data-act="save">Save as a deck and open it</button>'
    + '<button type="button" class="btn ghost small" data-act="cards">' + (isOpen ? 'Hide the cards' : 'Show all 99 cards') + '</button></div></div>' + list + '</div>';
}

function renderResults() {
  const box = $('fk-results'), res = data && data.result;
  if (!res) { box.innerHTML = ''; return; }
  const running = data.job.running && data.job.bracket === bracket && data.job.blocks === blocks && data.job.two_card === twoCard();
  let notes = '';
  if (data.stale && !running) notes += '<p class="fk-note">Your collection or the card database has changed since this was worked out. Search again for an up-to-date answer.</p>';
  if (res.unchecked) notes += '<p class="fk-note">Commander Spellbook could not be asked about the combos in ' + res.unchecked + ' of the decks, so a combo deck may be ranked too low. Search again later for a complete answer.</p>';
  if (!res.finished && !running) notes += '<p class="fk-note">This search was stopped before it finished.</p>';
  const when = res.finished && res.when ? '<p class="fk-sub">Bracket ' + esc(bracketName(res.bracket)) + (res.blocks === false ? ', opponents never block' : ', opponents block') + (res.two_card === false ? ', no two-card combos' : '') + ', worked out ' + new Date(res.when).toLocaleString() + ': ' + res.buildable + ' of your ' + res.commanders + ' commanders could be built to 100 cards.</p>' : '';
  box.innerHTML = notes + when + (res.results.length ? res.results.map(deckHtml).join('') : '<div class="fk-panel"><p class="fk-sub">' + (running ? 'The first decks appear here as they finish.' : 'No deck made it through. Your collection may not fill 100 cards for any commander in this bracket.') + '</p></div>');
}

function render() {
  document.querySelectorAll('#fk-brackets button').forEach((b) => b.classList.toggle('on', b.dataset.b === bracket));
  $('fk-pairs').disabled = noPairs();
  $('fk-pairs').checked = !noPairs() && pairsOn();
  $('fk-pairs').closest('label').hidden = noPairs();
  if (!data) return;
  const job = data.job, mine = job.running && job.bracket === bracket && job.blocks === blocks && job.two_card === twoCard(), other = job.running && !mine;
  $('fk-go').disabled = job.running || !data.has_collection;
  $('fk-go').textContent = !data.has_collection ? 'Upload your collection first' : mine ? (job.improving ? 'Swapping one deck…' : 'Searching…') : other ? 'Searching bracket ' + bracketName(job.bracket) + (job.blocks ? '' : ' (open board)') + (job.two_card ? '' : ' (no combos)') + '…' : data.result ? 'Search again' : 'Find my fastest deck';
  $('fk-stop').hidden = !job.running;
  $('fk-progress').hidden = !job.running && !job.error;
  // while the last decks are being worked on, the bar follows how far along each one is, not just how many are done
  const decks = job.running ? job.decks || [] : [];
  const done = decks.length ? decks.reduce((sum, d) => sum + d.share, 0) : job.done;
  $('fk-fill').style.width = job.total ? (100 * done / job.total).toFixed(1) + '%' : '0%';
  $('fk-stage').textContent = job.running ? job.stage + (job.total > 1 ? ' (' + job.done + ' of ' + job.total + (decks.length ? ' finished' : '') + ')' : '') : job.error ? 'The search failed: ' + job.error : '';
  $('fk-decks').innerHTML = decks.map((d) => '<li><span>' + esc(d.name) + '</span><span class="step">' + (d.share > 0 && d.share < 1 ? '<span class="dot"></span>' : '') + esc(d.step) + '</span><span class="progress-track' + (d.share > 0 && d.share < 1 ? ' live' : '') + '"><span class="progress-fill" style="display:block;width:' + (100 * d.share).toFixed(0) + '%"></span></span></li>').join('');
  $('fk-elapsed').textContent = job.running ? 'Running for ' + (job.elapsed >= 60 ? Math.floor(job.elapsed / 60) + ' min ' : '') + (job.elapsed % 60) + ' s' : '';
  const key = JSON.stringify([bracket, blocks, twoCard(), data.stale, job.running, data.result && data.result.results.map((r) => r.key + r.score), data.result && data.result.when]);
  if (key !== shownKey) { shownKey = key; renderResults(); }
}

async function refresh() {
  clearTimeout(timer);
  const asked = bracket, askedBlocks = blocks, askedPairs = twoCard();
  try {
    const d = await (await fetch('/fastest/data?bracket=' + encodeURIComponent(asked) + '&blocks=' + (askedBlocks ? 1 : 0) + '&two_card=' + (askedPairs ? 1 : 0))).json();
    if (asked !== bracket || askedBlocks !== blocks || askedPairs !== twoCard()) return;
    data = d; render();
    if (d.job.running) timer = setTimeout(refresh, 1500);
  } catch (e) { timer = setTimeout(refresh, 4000); }
}

async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || 'The server could not do that.');
  return d;
}

$('fk-brackets').addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  bracket = b.dataset.b; localStorage.setItem('brewlist-fastest-bracket', bracket); data = null; shownKey = ''; open.clear();
  $('fk-results').innerHTML = ''; render(); refresh();
});
$('fk-blocks').checked = blocks;
$('fk-blocks').addEventListener('change', () => {
  blocks = $('fk-blocks').checked; localStorage.setItem('brewlist-fastest-blocks', blocks ? '1' : '0'); data = null; shownKey = ''; open.clear();
  $('fk-results').innerHTML = ''; render(); refresh();
});
$('fk-pairs').addEventListener('change', () => {
  localStorage.setItem(pairsKey(), $('fk-pairs').checked ? '1' : '0'); data = null; shownKey = ''; open.clear();
  $('fk-results').innerHTML = ''; render(); refresh();
});
$('fk-go').addEventListener('click', async () => {
  $('fk-go').disabled = true;
  try { await post('/fastest/start', { bracket, blocks, two_card: twoCard() }); } catch (e) { alert(e.message); }
  shownKey = ''; refresh();
});
$('fk-stop').addEventListener('click', async () => { try { await post('/fastest/stop'); } catch (e) { alert(e.message); } shownKey = ''; refresh(); });

$('fk-results').addEventListener('click', async (e) => {
  const flip = e.target.closest('.fk-flip');
  if (flip) {
    const box = flip.parentElement, face = box.dataset.face === 'back' ? 'front' : 'back';
    box.dataset.face = face; box.querySelector('img').src = imgUrl(box.dataset.id, face); hideZoom();
    return;
  }
  const btn = e.target.closest('[data-act]');
  if (!btn) return;
  const key = btn.closest('.fk-deck').dataset.key;
  if (btn.dataset.act === 'cards') { open.has(key) ? open.delete(key) : open.add(key); renderResults(); return; }
  if (btn.dataset.act === 'faster') {
    btn.disabled = true;
    try { await post('/fastest/improve', { bracket, key, blocks, two_card: twoCard() }); } catch (err) { alert(err.message); }
    shownKey = ''; refresh(); window.scrollTo({ top: 0, behavior: 'smooth' }); return;
  }
  btn.disabled = true;
  try { location.href = '/builder?id=' + encodeURIComponent((await post('/fastest/save', { bracket, key, blocks, two_card: twoCard() })).deck_id); }
  catch (err) { alert(err.message); btn.disabled = false; }
});

// ---------- hover: enlarge any card ----------
const zoomEl = $('fk-zoom'), zoomImg = zoomEl.querySelector('img');
bwUpright(zoomImg);
let zoomSrc = null;
function hideZoom() { zoomSrc = null; zoomEl.classList.remove('show'); }
document.addEventListener('mousemove', (e) => {
  const t = e.target.closest && !e.target.closest('.fk-flip') ? e.target.closest('[data-id]') : null;
  if (!t || !t.dataset.id) { if (zoomSrc) hideZoom(); return; }
  const src = imgUrl(t.dataset.id, t.dataset.face);
  if (src !== zoomSrc) { zoomSrc = src; zoomImg.src = src; zoomEl.classList.add('show'); }
  const pad = 22, w = zoomEl.offsetWidth || 300, h = zoomEl.offsetHeight || 420;
  let x = e.clientX + pad, y = e.clientY - h / 2;
  if (x + w > window.innerWidth - 8) x = e.clientX - w - pad;
  y = Math.max(8, Math.min(y, window.innerHeight - h - 8));
  zoomEl.style.left = Math.max(8, x) + 'px'; zoomEl.style.top = y + 'px';
});
document.addEventListener('scroll', hideZoom, true);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hideZoom(); });
render();
refresh();
"""


def render_fastest_page(page_style: str, header_html: str, footer_html: str, shared_scripts: str, saved_combos: bool) -> str:
    source = ("Combos and the bracket are checked on this computer, from the combo list downloaded on Setup." if saved_combos else
              "Card names are sent to Commander Spellbook to find combos and check the bracket. Download the combo list and "
              "refresh the card database on Setup to check them on this computer instead.")
    body = FASTEST_BODY.replace("__COMBO_SOURCE__", source)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>Brewlist -- Fastest table kill</title>
<style>{page_style}</style>
<style>{FASTEST_STYLE}</style>
</head>
<body>
<main class="wide">
  {header_html}
  {body}
  {footer_html}
</main>
<script>
{FASTEST_SCRIPT}
{shared_scripts}
</script>
</body>
</html>
"""
