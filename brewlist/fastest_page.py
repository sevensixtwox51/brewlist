"""The Fastest table kill page (/fastest): pick a bracket, run the search (fastest.py), read the ranked decks, open one in the
builder.

Pure presentation. app.py supplies the shared page shell (style, header, footer, scripts) and the routes the page calls.
"""
from .cardbox import CARDBOX_CSS, CARDBOX_HTML
from .cardpic import CARDPIC_CSS, CARDPIC_HTML, CARDPIC_JS
from .formatjs import loader_img
from .landscape import LANDSCAPE_CSS, LANDSCAPE_JS
from .pricerange import price_max_html
from .thumb_lightbox import THUMB_LIGHTBOX_JS

FASTEST_STYLE = LANDSCAPE_CSS + CARDBOX_CSS + CARDPIC_CSS + """
.fk-back { margin: 8px 0 16px; }
.fk-panel { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px; padding:16px 18px 18px; margin-bottom:18px; }
.fk-panel h2 { font-family:var(--serif); font-weight:600; font-size:1.3rem; color:var(--accent); margin:0 0 6px; }
.fk-sub { color:var(--text-dim); font-size:0.85rem; margin:0 0 12px; }
.fk-blocks { display:block; margin:10px 0 2px; cursor:pointer; }
.fk-blocks[hidden] { display:none; }   /* (the rule above would otherwise show it anyway) */
.fk-blocks small { display:block; font-weight:400; line-height:1.45; color:var(--text-dim); font-size:0.76rem; margin:2px 0 0 24px; max-width:640px; }
/* four in a row, all one size; two by two, then one under another, as the window narrows */
.fk-brackets { display:grid; grid-template-columns:repeat(4, minmax(0, 1fr)); gap:8px; margin:0 0 6px; }
@media (max-width:1100px) { .fk-brackets { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
.fk-brackets button { display:flex; flex-direction:column; align-items:flex-start; justify-content:flex-start; cursor:pointer; text-align:left; padding:9px 14px; border-radius:10px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.95rem; }
.fk-brackets button small { display:block; color:var(--text-dim); font-size:0.74rem; margin-top:2px; }
.fk-brackets button:hover { border-color:var(--accent); }
.fk-brackets button.on { border-color:var(--accent); background:color-mix(in srgb, var(--accent) 16%, var(--bg)); }
@media (max-width:600px) { .fk-brackets { grid-template-columns:minmax(0, 1fr); } }
.fk-run { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-top:10px; }
.fk-all { display:flex; flex-wrap:wrap; align-items:center; gap:8px 14px; margin-top:12px; padding-top:12px; border-top:1px solid var(--card-border); }
.fk-all label { display:flex; align-items:center; gap:6px; margin:0; cursor:pointer; font-weight:400; font-size:0.85rem; }
.fk-all small { flex:1 1 100%; color:var(--text-dim); font-size:0.76rem; line-height:1.45; max-width:640px; }
.fk-progress { margin-top:12px; }
/* a search for some other choice than the one being looked at: one line and a bar, so these results stay in view */
.fk-progress.elsewhere img, .fk-progress.elsewhere #fk-decks, .fk-progress.elsewhere #fk-elapsed { display:none !important; }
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
.fk-card .qty { position:absolute; left:6px; bottom:6px; color:#fff; background:rgba(0,0,0,0.8); font-size:0.72rem; font-weight:700; padding:1px 7px; border-radius:999px; }
.fk-card .cp-star, .fk-art .cp-star { position:absolute; left:6px; top:6px; margin:0; padding:0 6px; border-radius:999px; background:rgba(0,0,0,0.8); z-index:3; }
@media (max-width: 560px) { .fk-art { margin:0 auto; } }
/* budget on the left, unrestricted on the right; one under the other when there isn't room for both */
/* each side is a heading panel over its decks; the two panels share a row, so both lists start level */
.fk-sides { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); column-gap:18px; }
.fk-side { display:grid; grid-template-rows:subgrid; grid-row:span 2; grid-template-columns:minmax(0, 1fr); min-width:0; }
.fk-results { container-type:inline-size; align-self:start; min-width:0; }
.fk-side .fk-panel .fk-sub:last-child, .fk-said:empty + .fk-sub { margin-bottom:0; }
/* themes draw along the foot of a panel: these are short, so their words are kept clear of it */
:root[data-look] .fk-side > .fk-panel { padding-bottom:44px; }
.fk-side-head { display:flex; flex-wrap:wrap; align-items:center; gap:8px 14px; min-height:38px; margin:0 0 4px; }
.fk-side-head h2 { margin:0; }
.fk-jump { display:none; margin-left:auto; font-size:0.8rem; color:var(--text-dim); }
.fk-jump:hover { color:var(--accent); }
@media (max-width:1100px) { .fk-sides { grid-template-columns:minmax(0, 1fr); } .fk-jump { display:inline; } }
@container (max-width:760px) { .fk-stats { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
@container (max-width:600px) { .fk-art { width:130px; flex-basis:130px; } .fk-body { flex-basis:230px; } }
@container (max-width:410px) { .fk-art { width:170px; flex-basis:170px; margin:0 auto; } }
"""

FASTEST_BODY = """
  <div class="fk-panel">
    <h2>Fastest table kill</h2>
    <p class="fk-sub">Which deck you can build from your own cards finishes all three opponents soonest. It tries every commander you own, takes a second look at the best ones with your combos, then ranks the top ten as Suggest builds them. It does that twice: held to a budget (on the left), then with any card you own (on the right). With several hundred commanders on an 8-core Mac, the budget side takes about half an hour and the other about twenty minutes. To tune one, press <b>Make this one faster</b> on it: that swaps in other cards you own and takes longer. You can leave the page and come back.</p>
    <p class="fk-sub">Pick a bracket:</p>
    <div class="fk-brackets" id="fk-brackets">
      <button type="button" data-b="1-2">Bracket 1-2<small>No Game Changers, no two-card combos that loop, lock or win, at most one extra turn</small></button>
      <button type="button" data-b="3">Bracket 3<small>Up to 3 Game Changers, none Permanent Fast Mana, no two-card combos that loop, lock or win, at most one extra turn, no mass land denial</small></button>
      <button type="button" data-b="4">Bracket 4<small>Up to 6 Game Changers, at most 3 of them Permanent Fast Mana, no mass land denial</small></button>
      <button type="button" data-b="4+">Bracket 5<small>No limits</small></button>
    </div>
    <label class="fk-blocks"><input type="checkbox" id="fk-blocks" checked> Opponents block
      <small>From turn 4 the player you attack has a few plain creatures that block your biggest attackers; ones that would only die stay home. Untick for the older search where every attacker connects (results are kept separately).</small></label>
    <label class="fk-blocks"><input type="checkbox" id="fk-pairs" checked> Allow two-card combos
      <small>Unticked, only decks without them are searched. Results are kept separately.</small></label>
    <div class="fk-run">
      <button type="button" class="btn" id="fk-go">Find my fastest deck</button>
      <button type="button" class="btn ghost small" id="fk-stop" hidden>Stop</button>
    </div>
    <div class="fk-all">
      <button type="button" class="btn ghost small" id="fk-all">Run all brackets</button>
      <label><input type="checkbox" id="fk-swap" checked> Also swap cards to make all ten decks faster</label>
      <small>Searches 1-2, 3, 4 and 5 one after another, budget and unrestricted, with the choices above. Three to four hours as it stands; with the swapping, one of those eight searches took just under three hours on an 8-core Mac, so all of them can take a day. The swapping is time-limited: press “Make this one faster” on a deck to take it further. You can close this page, but leave the app running. A Mac is kept awake while it searches (leave a laptop open and plugged in).</small>
    </div>
    <div class="fk-progress" id="fk-progress" hidden>
      """ + loader_img(96) + """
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
  <div class="fk-sides" id="fk-sides">
    <section class="fk-side" id="fk-budget">
      <div class="fk-panel">
        <div class="fk-side-head"><h2>Budget</h2>""" + price_max_html("fk-max", "Max deck total", "The most each deck on this side may cost, commander included.") + """<a class="fk-jump" href="#fk-any">Unrestricted decks &darr;</a></div>
        <p class="fk-sub">Built from your cheapest copy of each card, at today&rsquo;s prices, commander included.</p>
        <div class="fk-said"></div>
      </div>
      <div class="fk-results"></div>
    </section>
    <section class="fk-side" id="fk-any">
      <div class="fk-panel">
        <div class="fk-side-head"><h2>Unrestricted</h2></div>
        <p class="fk-sub">Any card you own, whatever it costs.</p>
        <div class="fk-said"></div>
      </div>
      <div class="fk-results"></div>
    </section>
  </div>
""" + CARDBOX_HTML + CARDPIC_HTML

FASTEST_SCRIPT = LANDSCAPE_JS + CARDPIC_JS + THUMB_LIGHTBOX_JS + r"""
const $ = (id) => document.getElementById(id);
let bracket = localStorage.getItem('brewlist-fastest-bracket') || '3';
let blocks = localStorage.getItem('brewlist-fastest-blocks') !== '0';
const bracketName = (b) => b === '4+' ? '5' : b;    // the search with no limits is saved as "4+"; it is Bracket 5
const pairsKey = () => 'brewlist-fastest-pairs-' + bracket;    // each bracket remembers its own tick: 4 and 5 start with one
const pairsOn = () => { const said = localStorage.getItem(pairsKey()); return said === null ? !noPairs() : said === '1'; };
const noPairs = () => bracket === '1-2' || bracket === '3';    // brackets 1 to 3 bar two-card combos that loop, lock or win
const twoCard = () => noPairs() || pairsOn();    // what the server files the search under
const SIDES = ['budget', 'any'];    // left and right
let amount = Number(localStorage.getItem('brewlist-fastest-budget')) || 100;    // the left side's budget
if (!(amount > 0)) amount = 100;
const budgetOf = (side) => side === 'budget' ? amount : null;
let data = null, timer = null, shownKey = '';    // data: what the server says, for each side
const open = new Set();    // decks whose card list is expanded

// A card picture is cardPic (cardpic.py): hover to enlarge, click for the Browse lightbox (it steps through the deck), a Flip button when
// it has two faces, and the foil effects of a printing you own as a foil.
function pic(card, cls, extra) {
  return cardPic(card.scryfall_id, { name: card.name, layout: card.layout, size: 'normal', cls, tag: 'div', info: { type_line: card.type_line }, extra: (extra || '') + cpStar(card.scryfall_id) });
}
function chips(names, cards) {
  return names.map((n) => '<span class="fk-chip" data-cp-id="' + esc((cards[n] || {}).scryfall_id || '') + '" data-cp-face="front">' + esc(n) + '</span>').join('');
}
const turn = (t) => t == null ? 'after 12' : 'turn ' + t;
function stat(value, label) { return '<div class="fk-stat"><b>' + esc(value) + '</b><span>' + esc(label) + '</span></div>'; }

function deckHtml(r, i, side, busy) {
  const c = r.clock, b = r.base, lookup = r.lookup;
  const tags = ['<span class="fk-tag">' + (r.bracket ? 'Estimated bracket ' + esc(r.bracket) : 'Bracket not checked (Commander Spellbook unreachable)') + '</span>'];
  const pop = r.popularity, ranks = pop ? pop.rank || {} : {}, rank = ranks['2years'] || ranks.month || ranks.week;
  const under = rank
    ? '<a class="fk-pop" target="_blank" rel="noopener" href="' + esc(pop.url || '#') + '" title="' + esc('EDHREC commander ranking, over two years' + (ranks.month ? '; #' + ranks.month + ' this month' : '') + (ranks.week ? ', #' + ranks.week + ' this week' : '') + (pop.num_decks ? '; ' + pop.num_decks.toLocaleString() + ' decks. Click to open it on EDHREC.' : '. Click to open it on EDHREC.')) + '">EDHREC commander #' + rank.toLocaleString() + '</a>'
    : '<span class="fk-pop" title="Not in the EDHREC commander rankings, or the rankings have not been downloaded yet.">No EDHREC commander ranking</span>';
  if (r.price != null) tags.push('<span class="fk-tag" title="What all 100 cards cost at today’s prices">' + money(r.price) + ' today</span>');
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
  const faster = r.stuck ? '' : '<button type="button" class="btn small" data-act="faster"' + (busy ? ' disabled title="Wait for the one running"' : '') + '>' + (r.swapped ? 'Try for more swaps' : 'Make this one faster') + '</button>';
  const done = r.stuck && r.added.length ? '<p class="fk-line fk-sub">The last round found no faster swap.</p>' : '';
  const isOpen = open.has(side + ':' + r.key);
  const list = isOpen ? '<div class="fk-cards">' + r.cards.map((card) => pic(card, 'fk-card', card.quantity > 1 ? '<span class="qty">&times;' + card.quantity + '</span>' : '')).join('') + '</div>' : '';
  return '<div class="fk-deck" data-lbgroup="1" data-key="' + esc(r.key) + '">' + pic(r.commander, 'fk-art', under)
    + '<div class="fk-body"><h3><span class="fk-rank">#' + (i + 1) + '</span>' + esc(r.commander.name) + '</h3><div class="fk-tags">' + tags.join('') + '</div>'
    + '<div class="fk-stats">' + stat(c.table_by_8 + '%', 'whole table dead by turn 8') + stat(c.table_by_10 + '%', 'whole table dead by turn 10')
    + stat(turn(c.table_median), 'typical game: table dead') + stat(turn(c.first_median), 'typical game: first opponent dead') + '</div>'
    + how + combos + removal + tough + swaps + done
    + '<div class="fk-actions">' + faster + '<button type="button" class="btn small" data-act="save">Save as a deck and open it</button>'
    + '<button type="button" class="btn ghost small" data-act="cards">' + (isOpen ? 'Hide the cards' : 'Show all 99 cards') + '</button></div></div>' + list + '</div>';
}

// does the search the server is running have these brackets and choices (whichever its budget)?
const sameChoices = (job) => job.running && job.bracket === bracket && job.blocks === blocks && job.two_card === twoCard();
// a side that is searched and still up to date
const current = (side) => !!(data[side].result && data[side].result.finished && !data[side].stale);
// what the button searches: the sides that need it, or both when both are up to date
const toSearch = () => { const behind = SIDES.filter((s) => !current(s)); return behind.length ? behind : SIDES; };
const what = (budget) => budget == null ? 'unrestricted' : money(budget) + ' budget';

function renderSide(side) {
  const box = $('fk-' + side).querySelector('.fk-results'), said = $('fk-' + side).querySelector('.fk-said'), d = data[side], res = d.result, job = data.any.job, budget = budgetOf(side);
  const running = sameChoices(job) && job.budget === budget;
  const queued = job.running && job.blocks === blocks && (job.queue || []).some((q) => q[0] === bracket && q[1] === twoCard() && q[3] === budget);
  if (!res) {
    const next = running ? 'The first decks appear here as they finish.' : queued ? 'Searched next: the decks appear here as they finish.'
      : 'Nothing saved yet for bracket ' + esc(bracketName(bracket)) + ' with these choices. ' + (job.running ? 'It can be searched when the running search is done.' : 'Search it to see its decks here.');
    said.innerHTML = '<p class="fk-note">' + next + '</p>';
    box.innerHTML = '';
    return;
  }
  let notes = '';
  if (d.stale && !running && !queued) notes += '<p class="fk-note">Your collection or the card database has changed since this was worked out. Search again for an up-to-date answer.</p>';
  if (res.unchecked) notes += '<p class="fk-note">Commander Spellbook could not be asked about the combos in ' + res.unchecked + ' of the decks, so a combo deck may be ranked too low. Search again later for a complete answer.</p>';
  if (!res.finished && !running) notes += '<p class="fk-note">This search was stopped before it finished.</p>';
  const when = res.finished && res.when ? '<p class="fk-sub">Worked out ' + new Date(res.when).toLocaleString() + ': ' + res.buildable + ' of your ' + res.commanders + ' commanders could be built to 100 cards' + (budget == null ? '' : ' for ' + money(budget) + ' or less') + '.</p>' : '';
  const none = running ? 'The first decks appear here as they finish.' : 'No deck made it through. Your collection may not fill 100 cards for any commander in this bracket' + (budget == null ? '' : ' at this budget') + '.';
  said.innerHTML = notes + when + (res.results.length ? '' : '<p class="fk-note">' + none + '</p>');
  box.innerHTML = res.results.map((r, i) => deckHtml(r, i, side, job.running)).join('');
}

function render() {
  document.querySelectorAll('#fk-brackets button').forEach((b) => b.classList.toggle('on', b.dataset.b === bracket));
  $('fk-pairs').disabled = noPairs();
  $('fk-pairs').checked = !noPairs() && pairsOn();
  $('fk-pairs').closest('label').hidden = noPairs();
  if (!data) return;
  const job = data.any.job, has = data.any.has_collection;
  const mine = sameChoices(job) && (job.budget == null || job.budget === amount), other = job.running && !mine;
  const behind = SIDES.filter((s) => !current(s)), any = SIDES.some((s) => data[s].result);
  $('fk-go').disabled = job.running || !has;
  $('fk-go').textContent = !has ? 'Upload your collection first' : mine ? (job.improving ? 'Swapping one deck…' : 'Searching…') : other ? 'Searching bracket ' + bracketName(job.bracket) + (job.blocks ? '' : ' (open board)') + (job.two_card ? '' : ' (no combos)') + '…'
    : behind.length === 1 ? (behind[0] === 'budget' ? 'Search the budget side' : 'Search the unrestricted side') : any ? 'Search both again' : 'Find my fastest decks';
  $('fk-stop').hidden = !job.running;
  $('fk-stop').textContent = job.queue_total ? 'Stop all' : 'Stop';
  $('fk-all').disabled = job.running || !has;
  $('fk-progress').hidden = !job.running && !job.error;
  $('fk-progress').classList.toggle('elsewhere', other);
  // while the last decks are being worked on, the bar follows how far along each one is, not just how many are done
  const decks = job.running ? job.decks || [] : [];
  const done = decks.length ? decks.reduce((sum, d) => sum + d.share, 0) : job.done;
  $('fk-fill').style.width = job.total ? (100 * done / job.total).toFixed(1) + '%' : '0%';
  const place = job.queue_total ? ' (search ' + (job.queue_total - job.queue.length) + ' of ' + job.queue_total + ')' : '';
  const which = !job.running ? '' : (other ? 'Still searching ' : '') + 'bracket ' + bracketName(job.bracket) + (job.blocks ? '' : ', open board') + (job.two_card ? '' : ', no combos') + ', ' + what(job.budget) + place + ': ';
  $('fk-stage').textContent = job.running ? which.charAt(0).toUpperCase() + which.slice(1) + job.stage + (job.total > 1 ? ' (' + job.done + ' of ' + job.total + (decks.length ? ' finished' : '') + ')' : '') : job.error ? 'The search failed: ' + job.error : '';
  $('fk-decks').innerHTML = decks.map((d) => '<li><span>' + esc(d.name) + '</span><span class="step">' + (d.share > 0 && d.share < 1 ? '<span class="dot"></span>' : '') + esc(d.step) + '</span><span class="progress-track' + (d.share > 0 && d.share < 1 ? ' live' : '') + '"><span class="progress-fill" style="display:block;width:' + (100 * d.share).toFixed(0) + '%"></span></span></li>').join('');
  $('fk-elapsed').textContent = job.running ? 'Running for ' + (job.elapsed >= 60 ? Math.floor(job.elapsed / 60) + ' min ' : '') + (job.elapsed % 60) + ' s' : '';
  const key = JSON.stringify([bracket, blocks, twoCard(), amount, job.running, job.budget, (job.queue || []).length, SIDES.map((s) => [data[s].stale, data[s].result && data[s].result.results.map((r) => r.key + r.score), data[s].result && data[s].result.when])]);
  if (key !== shownKey) { shownKey = key; SIDES.forEach(renderSide); }
}

async function refresh() {
  clearTimeout(timer);
  const asked = bracket, askedBlocks = blocks, askedPairs = twoCard(), askedAmount = amount;
  try {
    const url = '/fastest/data?bracket=' + encodeURIComponent(asked) + '&blocks=' + (askedBlocks ? 1 : 0) + '&two_card=' + (askedPairs ? 1 : 0);
    const [held, free] = await Promise.all([url + '&budget=' + askedAmount, url].map(async (u) => (await fetch(u)).json()));
    if (asked !== bracket || askedBlocks !== blocks || askedPairs !== twoCard() || askedAmount !== amount) return;
    data = { budget: held, any: free }; render();
    if (free.job.running) timer = setTimeout(refresh, 1500);
  } catch (e) { timer = setTimeout(refresh, 4000); }
}

// other choices: forget what is shown and ask again
function again() {
  data = null; shownKey = ''; open.clear();
  document.querySelectorAll('.fk-results, .fk-said').forEach((box) => { box.innerHTML = ''; });
  render(); refresh();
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
  bracket = b.dataset.b; localStorage.setItem('brewlist-fastest-bracket', bracket); again();
});
$('fk-blocks').checked = blocks;
$('fk-blocks').addEventListener('change', () => {
  blocks = $('fk-blocks').checked; localStorage.setItem('brewlist-fastest-blocks', blocks ? '1' : '0'); again();
});
$('fk-pairs').addEventListener('change', () => {
  localStorage.setItem(pairsKey(), $('fk-pairs').checked ? '1' : '0'); again();
});
$('fk-max').value = amount;
$('fk-max').addEventListener('change', () => {
  const typed = Number($('fk-max').value);
  if (!(typed > 0)) { $('fk-max').value = amount; return; }    // the left side always has a budget
  amount = typed; localStorage.setItem('brewlist-fastest-budget', String(amount)); again();
});
$('fk-go').addEventListener('click', async () => {
  if (!data) return;
  const sides = toSearch();
  const swapped = sides.reduce((n, s) => n + ((data[s].result || {}).results || []).filter((r) => r.added.length).length, 0);
  if (swapped && !await bwConfirm({ title: 'Replace the swapped decks?', text: (swapped === 1 ? '1 saved deck here has' : swapped + ' saved decks here have') + ' cards swapped to make ' + (swapped === 1 ? 'it' : 'them') + ' faster. Searching again lists decks as Suggest builds them, without those swaps.', ok: 'Search again' })) return;
  $('fk-go').disabled = true;
  try { await post('/fastest/start', { bracket, blocks, two_card: twoCard(), budgets: sides.map(budgetOf) }); } catch (e) { bwAlert({ title: 'Could not start the search', text: e.message }); }
  shownKey = ''; refresh();
});
$('fk-all').addEventListener('click', async () => {
  const swap = $('fk-swap').checked;
  if (!await bwConfirm({ title: 'Search all four brackets?', text: 'Each one twice, ' + what(amount) + ' and unrestricted, one search after another' + (swap ? ', swapping cards in every deck. This runs for many hours.' : '.') + '\n\nThe new results replace the saved ones for these settings.', ok: 'Search all four', safe: true })) return;
  const pairs = {};     // brackets 4 and 5 each remember their own two-card combo tick
  ['4', '4+'].forEach((b) => { pairs[b] = localStorage.getItem('brewlist-fastest-pairs-' + b) !== '0'; });
  $('fk-all').disabled = true;
  try { await post('/fastest/run-all', { blocks, swap, pairs, budget: amount }); } catch (e) { bwAlert({ title: 'Could not start the search', text: e.message }); }
  shownKey = ''; refresh();
});
$('fk-stop').addEventListener('click', async () => { try { await post('/fastest/stop'); } catch (e) { bwAlert({ title: 'Could not stop the search', text: e.message }); } shownKey = ''; refresh(); });

$('fk-sides').addEventListener('click', async (e) => {
  const btn = e.target.closest('[data-act]');
  if (!btn) return;
  const key = btn.closest('.fk-deck').dataset.key, side = btn.closest('.fk-side').id.slice(3), budget = budgetOf(side);
  if (btn.dataset.act === 'cards') { const id = side + ':' + key; open.has(id) ? open.delete(id) : open.add(id); renderSide(side); return; }
  if (btn.dataset.act === 'faster') {
    btn.disabled = true;
    try { await post('/fastest/improve', { bracket, key, blocks, two_card: twoCard(), budget }); } catch (err) { bwAlert({ title: 'Could not start the search', text: err.message }); }
    shownKey = ''; refresh(); window.scrollTo({ top: 0, behavior: 'smooth' }); return;
  }
  btn.disabled = true;
  try { location.href = '/builder?id=' + encodeURIComponent((await post('/fastest/save', { bracket, key, blocks, two_card: twoCard(), budget })).deck_id); }
  catch (err) { bwAlert({ title: 'Could not save the deck', text: err.message }); btn.disabled = false; }
});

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
