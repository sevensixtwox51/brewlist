"""The Commander research page (/research): pick any commander, see how people build it, how much of that you own, and
what that build is weak to.

Pure presentation for research.py's numbers. app.py supplies the shared page shell (style, header, footer, scripts) and
the routes the page calls; the Matchups panel is drawn with the code shared with Analyze (matchups_ui.py).
"""
from .cardbox import CARDBOX_CSS, CARDBOX_HTML
from .cardpic import CARDPIC_CSS, CARDPIC_HTML, CARDPIC_JS
from .colorpips import COLOR_PIPS_JS, PIP_CLEAR_HTML
from .formatjs import FORMAT_JS
from .matchups_ui import MATCHUPS_CSS, MATCHUPS_JS
from .thumb_lightbox import THUMB_LIGHTBOX_JS
from .tokens_ui import TOKENS_CSS, TOKENS_JS

from .landscape import LANDSCAPE_CSS, LANDSCAPE_JS
from .clearable import CLEARABLE_CSS, CLEARABLE_JS
from .pricerange import price_range_html
from .searchsyntax import SEARCH_SYNTAX_CSS, SEARCH_SYNTAX_JS

RESEARCH_STYLE = LANDSCAPE_CSS + CLEARABLE_CSS + SEARCH_SYNTAX_CSS + CARDBOX_CSS + CARDPIC_CSS + """
.stat-tiles { display:grid; grid-template-columns:repeat(auto-fit, minmax(170px, 1fr)); gap:10px; margin:0 0 16px; }
.stat-tile { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:10px; padding:12px 14px 13px; min-width:0; }
.stat-value { font-family:var(--serif); font-size:1.9rem; font-weight:600; line-height:1.05; color:var(--accent); font-variant-numeric:tabular-nums; }
.stat-tile.good .stat-value { color:var(--owned); } .stat-tile.ok .stat-value { color:var(--gold); } .stat-tile.bad .stat-value { color:var(--missing); }
.stat-label { margin-top:5px; font-size:0.7rem; text-transform:uppercase; letter-spacing:0.07em; color:var(--text-dim); }
.stat-sub { margin-top:2px; font-size:0.74rem; color:var(--text-dim); line-height:1.3; }
.ins-back { margin: 8px 0 16px; display:flex; gap:8px; flex-wrap:wrap; }
.rs-pick { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px; padding:16px 18px 18px; margin-bottom:18px; }
.rs-pick h2, .rs-section h2 { font-family:var(--serif); font-weight:600; font-size:1.3rem; color:var(--accent); margin:0 0 4px; }
.rs-sub { color:var(--text-dim); font-size:0.85rem; margin:0 0 12px; max-width:75ch; }
.rs-controls { display:flex; gap:10px; flex-wrap:wrap; align-items:center; margin:0 0 14px; }
.rs-controls input[type=text] { flex:1 1 280px; min-width:0; margin:0; padding:9px 12px; border-radius:9px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.95rem; }
.rs-controls select { padding:9px 10px; border-radius:9px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); }
.rs-filters { margin-top:-4px; }
.rs-filters select, .rs-filters input[type=number] { height:38px; box-sizing:border-box; }
.rs-filters .color-pips { flex-wrap:wrap; }
.rs-tile .price-none { font-size:0.68rem; color:var(--text-dim); margin-top:3px; }
/* Eight across, and in narrower windows only counts that 24 fills exactly, so a page of results always ends on a full row. */
.rs-results { display:grid; grid-template-columns:repeat(8, minmax(0, 1fr)); gap:12px; }
@media (max-width: 1399px) { .rs-results { grid-template-columns:repeat(6, minmax(0, 1fr)); } }
@media (max-width: 999px) { .rs-results { grid-template-columns:repeat(4, minmax(0, 1fr)); } }
@media (max-width: 699px) { .rs-results { grid-template-columns:repeat(3, minmax(0, 1fr)); } }
@media (max-width: 479px) { .rs-results { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
.rs-tile { cursor:pointer; position:relative; min-width:0; border:2px solid transparent; border-radius:12px; padding:5px 5px 7px; }
.rs-tile:hover { border-color:var(--accent); }
.rs-tile .cp-pic img { box-shadow:0 2px 10px rgba(0,0,0,0.5); }
.rs-tile .nm { font-size:0.82rem; font-weight:600; margin-top:6px; line-height:1.2; }
.rs-tile .meta { font-size:0.72rem; color:var(--text-dim); display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.rs-tile .meta img { width:14px; height:14px; display:inline-block; }
.rs-badge { font-size:0.68rem; font-weight:700; padding:1px 7px; border-radius:999px; border:1px solid currentColor; }
.rs-badge.own { color:var(--owned); } .rs-badge.no { color:var(--text-dim); }
.rs-banner { display:flex; gap:20px; align-items:flex-start; flex-wrap:wrap; margin:0 0 18px; }
.rs-banner > .cp { width:220px; flex:0 0 auto; }
.rs-banner .cp-pic img { box-shadow:0 6px 22px rgba(0,0,0,0.6); }
.rs-banner .info { flex:1 1 320px; min-width:0; }
.rs-banner h1 { font-family:var(--serif); font-size:1.9rem; margin:0 0 4px; }
.rs-banner .meta { color:var(--text-dim); font-size:0.9rem; display:flex; gap:10px; flex-wrap:wrap; align-items:center; margin-bottom:10px; }
.rs-banner .meta img { width:18px; height:18px; }
.rs-archs { display:flex; flex-wrap:wrap; gap:8px; margin:6px 0 4px; }
.rs-arch { cursor:pointer; padding:7px 14px; border-radius:999px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.9rem; }
.rs-arch small { color:var(--text-dim); margin-left:5px; }
.rs-arch:hover { border-color:var(--accent); }
.rs-arch.on { border-color:var(--accent); background:color-mix(in srgb, var(--accent) 16%, var(--bg)); color:var(--accent); font-weight:600; }
.rs-section { margin:0 0 24px; }
.rs-tabs { display:inline-flex; border:1px solid var(--card-border); border-radius:9px; overflow:hidden; margin:0 0 12px; }
.rs-tabs button { background:var(--bg); color:var(--text-dim); border:0; padding:7px 14px; cursor:pointer; font-size:0.85rem; }
.rs-tabs button.on { background:color-mix(in srgb, var(--accent) 16%, var(--bg)); color:var(--accent); font-weight:600; }
.rs-cards { display:grid; grid-template-columns:repeat(auto-fill, minmax(128px, 1fr)); gap:12px; }
.rs-card { position:relative; min-width:0; }
.rs-card .cp-pic img { box-shadow:0 2px 8px rgba(0,0,0,0.5); }
.rs-card .nm { font-size:0.74rem; font-weight:600; margin-top:5px; line-height:1.2; }
.rs-card .sub { font-size:0.68rem; color:var(--text-dim); }
.rs-card .cp-star { position:absolute; right:6px; top:6px; margin:0; padding:0 6px; border-radius:999px; background:rgba(0,0,0,0.8); z-index:3; }
.rs-card .pill { position:absolute; left:6px; bottom:6px; background:rgba(0,0,0,0.78); color:#fff; font-weight:600; font-size:0.68rem; padding:1px 7px; border-radius:999px; }
.rs-card .price { display:inline-block; margin-top:2px; font-size:0.72rem; font-weight:600; color:var(--gold); }
.rs-by { grid-column:1 / -1; font-size:0.85rem; color:var(--text-dim); margin:6px 0 -4px; }
.rs-more { grid-column:1 / -1; text-align:center; padding:6px 0; font-size:0.85rem; color:var(--text-dim); }
.rs-tile .art-by { font-size:0.72rem; color:var(--text-dim); margin-top:2px; }
.rs-loading { color:var(--text-dim); padding:26px 0; text-align:center; grid-column:1 / -1; }   /* the search results are a grid: take the whole row */
"""

_COLOR_PIPS = "".join(
    f'<button type="button" class="color-pip" data-c="{c}" aria-label="{name}"><img src="/static/mana/{c}.svg" alt=""></button>'
    for c, name in (("W", "White"), ("U", "Blue"), ("B", "Black"), ("R", "Red"), ("G", "Green"), ("C", "Colorless")))

RESEARCH_BODY = """
  <div class="ins-back"><button type="button" class="btn ghost small" id="rs-change" style="display:none;">&#8634; Pick a different commander</button></div>
  <div id="rs-pick" class="rs-pick">
    <h2>Find a commander</h2>
    <p class="rs-sub">Any Commander-legal commander, owned or not, most popular first. Pick one to see how people build it, how much of that you own, and what that build is weak to.</p>
    <div class="rs-controls">
      <input type="text" id="rs-search" placeholder="Name or artist, or codes like t:elf" autocomplete="off">
      <select id="rs-window" aria-label="Popularity window" title="How popular each commander is, counted over this period (the same choice the builder offers)">
        <option value="2years">Popularity: past 2 years</option>
        <option value="month">Popularity: past month</option>
        <option value="week">Popularity: past week</option>
      </select>
      <select id="rs-scope" aria-label="Which commanders">
        <option value="all">All commanders</option>
        <option value="owned">Ones I own</option>
        <option value="unowned">Ones I don't own</option>
      </select>
    </div>
    <div class="rs-controls rs-filters">
      <span class="color-pips" id="rs-colors" title="Click a color to allow it, click again to require it (every commander shown has it), a third time to clear">""" + _COLOR_PIPS + PIP_CLEAR_HTML + """</span>
      <label class="exact-color-toggle" title="Only commanders whose color identity is exactly the selected colors, not also smaller ones that fit inside them"><input type="checkbox" id="rs-exact" checked> Exact colors</label>
      """ + price_range_html("rs", "Price to buy", "What a commander you don't own costs at your cheapest ticked store") + """
      <select id="rs-build" aria-label="Can build" title="How much of its EDHREC deck your collection can fill, as scored by the Deck Builder's Score completeness button. Only commanders you own are scored.">
        <option value="0">Can build: any</option>
        <option value="50">Can build: 50% or more</option>
        <option value="80">Can build: 80% or more</option>
      </select>
      <a href="#" id="rs-reset" style="font-size:0.85rem;">Reset filters</a>
    </div>
    <p class="rs-sub" id="rs-filter-note" style="display:none;">With a price filter on, commanders you own and ones with no price are left out.</p>
    <div id="rs-results" class="rs-results" data-cp-noclick></div>
  </div>
  <div id="rs-detail"></div>
""" + CARDBOX_HTML + CARDPIC_HTML

RESEARCH_SCRIPT = LANDSCAPE_JS + CLEARABLE_JS + SEARCH_SYNTAX_JS + CARDPIC_JS + THUMB_LIGHTBOX_JS + COLOR_PIPS_JS + r"""
bwClearable(document.getElementById('rs-search'));
bwSearch.help(document.getElementById('rs-search'));

const escapeHtml = esc;
const muImg = (id) => cpUrl(id, 'normal');
const icons = (ci) => (ci || []).map((c) => '<img src="/static/mana/' + c + '.svg" alt="' + c + '">').join('');

__MATCHUPS_JS__

const pickEl = document.getElementById('rs-pick'), resultsEl = document.getElementById('rs-results');
const detailEl = document.getElementById('rs-detail'), changeBtn = document.getElementById('rs-change');
const searchEl = document.getElementById('rs-search'), scopeEl = document.getElementById('rs-scope'), windowEl = document.getElementById('rs-window');
const WINDOW_LABEL = { '2years': 'past 2 years', month: 'past month', week: 'past week' };
let searchSeq = 0, selected = null, archetype = null, deckSeq = 0;
const deckCache = {};

// ---------- finding a commander ----------
function tileHtml(c, showBuild) {
  // the price is of the commander's usual printing, which an artist or set search does not picture
  const buy = c.owned ? '' : (c.price != null ? buyPills(c, c.artist || c.picked ? 'its usual printing' : 'the printing shown') || '<div class="price-none">' + money(c.price) + '</div>' : '<div class="price-none">no price found</div>');
  return '<div class="rs-tile" data-name="' + esc(c.name) + '"' + (c.artist || c.picked ? ' data-art="' + esc(c.id) + '"' : '') + '>'
    + cardPic(c.id, { name: c.name, layout: c.layout })
    + '<div class="nm">' + esc(c.name) + cpStar(c.id) + '</div>'
    + '<div class="meta">' + icons(c.color_identity) + (c.rank ? '<span title="Rank as a commander, ' + WINDOW_LABEL[windowEl.value] + '">#' + fmt(c.rank) + '</span>' : '<span title="Not played as a commander in this period">unranked</span>')
    + '<span class="rs-badge ' + (c.owned ? 'own' : 'no') + '">' + (c.owned ? '&#10003; Owned' : 'Not owned') + '</span>'
    + (showBuild === true && c.build != null ? '<span title="How much of its EDHREC deck your collection can fill">Can build ' + c.build + '%</span>' : '') + '</div>'
    + buy + (c.artist ? '<div class="art-by">Art by ' + esc(c.artist) + '</div>' : '') + '</div>';
}
const loadingHtml = (text) => '<div class="rs-loading">' + loaderImg(96) + text + '</div>';
const noteHtml = (text) => '<div class="rs-loading">' + esc(text) + '</div>';
// The rest of a long list, a page at a time. The button sits right after the tiles it continues; more(from) answers with the next ones.
function addMore(shown, total, step, more) {
  if (!(shown < total)) return;
  const mine = searchSeq, row = document.createElement('div');
  const label = () => 'Show ' + Math.min(step, total - shown) + ' more (' + fmt(total - shown) + ' not shown)';
  row.className = 'rs-more';
  row.innerHTML = '<button type="button" class="btn ghost">' + label() + '</button>';
  const btn = row.firstChild;
  resultsEl.appendChild(row);
  btn.addEventListener('click', () => {
    btn.disabled = true; btn.textContent = 'Loading\u2026';
    more(shown).then((cards) => {
      if (mine !== searchSeq || !cards.length) { row.remove(); return; }
      const have = new Set([...resultsEl.querySelectorAll('.rs-tile')].map((t) => t.dataset.name));   // a name may already show under its artist
      row.insertAdjacentHTML('beforebegin', cards.filter((c) => !have.has(c.name)).map((c) => tileHtml(c, !!filtersNow().build)).join(''));
      shown += cards.length;
      if (shown >= total) row.remove(); else { btn.disabled = false; btn.textContent = label(); }
    }).catch(() => { btn.disabled = false; btn.textContent = 'Could not reach the server. Try again'; });
  });
}
// A search with codes (t: o: c: mv: s: a: -word, or) is matched here, with the same code as the builder's search box.
const SHOWN = 48;
const plainText = (t) => String(t).normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const asked = {};                                  // address -> its answer, so each is fetched once
function getOnce(url) {
  if (!asked[url]) asked[url] = fetch(url).then((r) => r.json()).then((d) => { if (d.error) throw new Error(d.error); return d; })
    .catch((e) => { delete asked[url]; throw e; });
  return asked[url];
}
// The searches that ask Scryfall (artists, sets) wait until typing has paused, so each letter doesn't send its own.
const SETTLE = 700;
function lookup(url, mine) {
  if (asked[url]) return asked[url];
  return new Promise((ok, stale) => setTimeout(() => (mine === searchSeq ? ok() : stale(new Error(''))), SETTLE)).then(() => getOnce(url));
}
// Colors, price and "can build": what a commander must pass. f = {pips, colorless, exact, min, max, build}
function passesFilters(c, f) {
  if (!bwColorMatch((c.color_identity || []).filter((x) => 'WUBRG'.includes(x)), f, f.exact)) return false;
  if (f.min != null || f.max != null) {   // a price to buy: one you own has none
    if (c.owned || c.price == null) return false;
    if (f.min != null && c.price < f.min) return false;
    if (f.max != null && c.price > f.max) return false;
  }
  if (f.build && !(c.owned && c.build != null && c.build >= f.build)) return false;
  return true;
}
const colorsEl = document.getElementById('rs-colors'), colorEls = [...colorsEl.querySelectorAll('.color-pip')];
const exactEl = document.getElementById('rs-exact'), buildEl = document.getElementById('rs-build');
const pminEl = document.getElementById('rs-pmin'), pmaxEl = document.getElementById('rs-pmax');
const gems = { pips: { W: 0, U: 0, B: 0, R: 0, G: 0 }, colorless: false };
const numOrNull = (v) => (v === '' || isNaN(Number(v))) ? null : Number(v);
const colorsOn = () => gems.colorless || Object.values(gems.pips).some(Boolean);
function filtersNow() {
  return { pips: gems.pips, colorless: gems.colorless, exact: exactEl.checked, min: numOrNull(pminEl.value), max: numOrNull(pmaxEl.value), build: +buildEl.value };
}
const filtering = (f) => !!(colorsOn() || f.min != null || f.max != null || f.build);
function codedSearch(text, mine) {
  const toks = bwSearch.tokens(text).filter((t) => !t.or);
  const artists = toks.filter((t) => bwSearch.kind(t) === 'artist').map((t) => ['artist=' + encodeURIComponent(t.val), t]);
  const words = toks.filter((t) => !t.key && t.val.length >= 3).map((t) => ['plain=1&artist=' + encodeURIComponent(t.val), t]);
  const sets = toks.filter((t) => bwSearch.kind(t) === 'set').map((t) => ['set=' + encodeURIComponent(t.val), t]);
  const lookups = artists.concat(words, sets);
  const all = getOnce('/research/all?window=' + windowEl.value);
  // a plain word still matches names when Scryfall can't be asked about artists; a code that needs it can't be answered
  const found = lookups.map(([q, t]) => lookup('/research/printed?' + q, mine).then((d) => d.by).catch((e) => { if (t.key) throw e; return {}; }));
  return Promise.all([all, ...found]).then(([d, ...maps]) => {
    if (mine !== searchSeq) return;
    const byArtist = maps.slice(0, artists.length + words.length), bySet = maps.slice(artists.length + words.length);
    const namesOf = (c) => [...new Set(byArtist.map((m) => (m[c.key] || {}).artist).filter(Boolean))];
    const res = bwSearch.compile(text, {
      name: (c) => c.name, type: (c) => c.type_line, oracle: (c) => c.oracle, cost: (c) => c.cost, cmc: (c) => c.cmc,
      identity: (c) => (c.color_identity || []).filter((x) => 'WUBRG'.includes(x)), commander: () => true,
      sets: (c) => sets.filter((s, i) => bySet[i][c.key]).map((s) => s[1].val),
      artist: (c) => { const n = namesOf(c).join('; '); return n + ' ' + plainText(n); },
      bare: (c) => { const n = namesOf(c).join('; '); return (c.name + ' ' + n + ' ' + plainText(n)).toLowerCase(); },
    });
    bwSearch.hint(searchEl, res);
    const scope = scopeEl.value;
    const f = filtersNow();
    const hits = d.commanders.filter((c) => (scope === 'all' || c.owned === (scope === 'owned')) && passesFilters(c, f) && (res.empty || res.match(c)));
    if (d.scoring) delete asked['/research/all?window=' + windowEl.value];   // ask again once the scoring is done
    // show the printing the search asked about: the artist's, else the set's
    const picked = (c) => {
      const who = res.painter(c, namesOf(c));
      const by = who ? byArtist.map((m) => m[c.key]).find((x) => x && x.artist === who) : bySet.map((m) => m[c.key]).find(Boolean);
      return by ? Object.assign({}, c, { id: by.id, artist: who || '', picked: true }) : c;
    };
    const page = (from) => hits.slice(from, from + SHOWN).map(picked);
    // "can build" can come up empty for reasons the filters don't show
    const none = !f.build ? 'No commanders match.' : d.scoring ? 'The Deck Builder is still scoring your commanders. Try again when it has finished.'
      : !d.commanders.some((c) => c.build != null) ? 'None of your commanders are scored yet. Use \u201cScore completeness\u201d in the Deck Builder.'
      : scope === 'unowned' ? '\u201cCan build\u201d only covers commanders you own.' : 'No commanders match.';
    resultsEl.innerHTML = hits.length ? page(0).map((c) => tileHtml(c, !!f.build)).join('') : noteHtml(none);
    addMore(Math.min(SHOWN, hits.length), hits.length, SHOWN, (from) => Promise.resolve(page(from)));
  });
}
function runSearch() {
  const mine = ++searchSeq;
  const text = searchEl.value.trim();
  const failed = (e) => { if (mine === searchSeq) resultsEl.innerHTML = noteHtml(e && e.message && e.name === 'Error' ? e.message : 'Could not reach the server.'); };
  resultsEl.innerHTML = loadingHtml('Searching&hellip;');
  document.getElementById('rs-filter-note').style.display = filtersNow().min != null || filtersNow().max != null ? '' : 'none';
  if (bwSearch.coded(text) || filtering(filtersNow())) { codedSearch(text, mine).catch(failed); return; }
  bwSearch.hint(searchEl, null);
  const url = '/research/search?q=' + encodeURIComponent(text) + '&scope=' + scopeEl.value + '&window=' + windowEl.value;
  fetch(url).then((r) => r.json()).then((d) => {
    if (mine !== searchSeq) return;
    if (d.error) { resultsEl.innerHTML = noteHtml(d.error); return; }
    const named = d.results;
    const next = (address, from) => getOnce(address + '&offset=' + from).then((x) => x.results || []);
    if (named.length || !d.artist) resultsEl.innerHTML = named.length ? named.map(tileHtml).join('') : noteHtml('No commanders match.');
    if (named.length) addMore(named.length, d.total, 24, (from) => next(url, from));
    if (!d.artist) return;
    // then the ones painted by an artist of that name, under the ones called it (Scryfall knows the artists, so this takes a moment)
    return lookup(url + '&by=artist', mine).catch((e) => ({ error: e.message })).then((a) => {
      if (mine !== searchSeq) return;
      const painted = (a.results || []).filter((x) => !named.some((n) => n.name === x.name));
      const rest = () => addMore((a.results || []).length, a.total, 48, (from) => next(url + '&by=artist', from));
      if (named.length) { if (painted.length) { resultsEl.insertAdjacentHTML('beforeend', '<div class="rs-by">Painted by a matching artist</div>' + painted.map(tileHtml).join('')); rest(); } return; }
      resultsEl.innerHTML = painted.length ? painted.map(tileHtml).join('') : noteHtml(a.error || 'No commanders match.');
      if (painted.length) rest();
    });
  }).catch(failed);
}
let searchTimer = null;
searchEl.addEventListener('input', () => { clearTimeout(searchTimer); searchTimer = setTimeout(runSearch, 200); });
scopeEl.addEventListener('change', runSearch);
windowEl.addEventListener('change', runSearch);
colorEls.forEach((b) => b.addEventListener('click', () => { if (bwPipClick(gems, b.dataset.c)) { bwPipShow(colorEls, exactEl, gems); runSearch(); } }));
colorsEl.querySelector('.pip-clear').addEventListener('click', () => { bwPipClear(gems); bwPipShow(colorEls, exactEl, gems); runSearch(); });
exactEl.addEventListener('change', () => { if (colorsOn()) runSearch(); });
[pminEl, pmaxEl].forEach((el) => el.addEventListener('input', () => { clearTimeout(searchTimer); searchTimer = setTimeout(runSearch, 200); }));
buildEl.addEventListener('change', runSearch);
document.getElementById('rs-reset').addEventListener('click', (e) => {
  e.preventDefault();
  Object.keys(gems.pips).forEach((c) => { gems.pips[c] = 0; }); gems.colorless = false; bwPipShow(colorEls, exactEl, gems);
  exactEl.checked = true; pminEl.value = pmaxEl.value = searchEl.value = ''; buildEl.value = '0'; scopeEl.value = 'all';
  searchEl.dispatchEvent(new Event('input'));   // the search box's × goes too, and the list is drawn again
});
resultsEl.addEventListener('click', (e) => { if (e.target.closest('.cp-flip') || e.target.closest('a')) return; const t = e.target.closest('.rs-tile'); if (t) chooseCommander(t.dataset.name, t.dataset.art); });
changeBtn.addEventListener('click', () => { selected = null; deckSeq++; detailEl.innerHTML = ''; pickEl.style.display = ''; changeBtn.style.display = 'none'; cpHide(); window.scrollTo({ top: 0, behavior: 'smooth' }); });

// ---------- one commander ----------
function chooseCommander(name, art) {
  const mine = ++deckSeq;
  pickEl.style.display = 'none'; changeBtn.style.display = ''; cpHide();
  detailEl.innerHTML = loadingHtml('Looking up ' + esc(name) + '&hellip; (the first look at a commander that isn’t saved yet needs the internet)');
  window.scrollTo({ top: 0 });
  fetch('/research/commander?name=' + encodeURIComponent(name) + '&window=' + windowEl.value).then((r) => r.json()).then((d) => {
    if (mine !== deckSeq) return;
    if (d.error) { detailEl.innerHTML = '<div class="rs-pick"><p>' + esc(d.error) + '</p></div>'; return; }
    if (art) d.commander.id = art;
    selected = d; archetype = null; selected.art = art;
    renderCommander(d);
    if (d.archetypes.length) chooseArchetype(d.archetypes[0].slug);
  }).catch(() => { if (mine === deckSeq) detailEl.innerHTML = '<div class="rs-pick"><p>Could not reach the server.</p></div>'; });
}
function renderCommander(d) {
  const c = d.commander;
  const own = c.owned ? '<span class="rs-badge own">&#10003; You own this commander</span>' : '<span class="rs-badge no">You don’t own this commander</span>';
  const archs = d.archetypes.length
    ? '<div class="rs-archs">' + d.archetypes.map((a) => '<button type="button" class="rs-arch" data-slug="' + esc(a.slug) + '" title="' + esc(a.share_title) + '">' + esc(a.value) + '<small>' + esc(a.share_label) + '</small></button>').join('') + '</div>'
    : '<p class="rs-sub">' + esc(d.problem || 'EDHREC has no deck types for this commander.') + '</p>';
  detailEl.innerHTML =
    '<div class="rs-banner">' + cardPic(c.id, { name: c.name, layout: c.layout, size: 'normal', info: { type_line: c.type_line } })
    + '<div class="info"><h1>' + esc(c.name) + cpStar(c.id) + '</h1>'
    + '<div class="meta">' + icons(c.color_identity) + '<span>' + esc(c.type_line || '') + '</span>' + (c.rank ? '<span>#' + fmt(c.rank) + ' commander on EDHREC (' + WINDOW_LABEL[windowEl.value] + ')</span>' : '<span>Not ranked as a commander in this period</span>') + own + '</div>'
    + '<div class="rs-section" style="margin:6px 0 0;"><h2>How people build it</h2><p class="rs-sub">EDHREC’s deck types for this commander, most played first, with each one’s share of all its tags (many decks have none). Pick one.</p>' + archs + '</div></div></div>'
    + '<div id="rs-deck"></div>';
  detailEl.querySelectorAll('.rs-arch').forEach((b) => b.addEventListener('click', () => chooseArchetype(b.dataset.slug)));
}
// "Could you build a version from what you own?" for the chosen deck type: the builder's commander score. Different
// from the owned-% of the typical list: this fills a whole deck, so good substitutes count.
const buildCache = {};
function showBuildable(el, s) {
  if (!el) return;
  if (!s || s.status === 'no-data' || s.pct == null) { el.innerHTML = '<div class="stat-value">&mdash;</div><div class="stat-label">Could be built from what you own</div><div class="stat-sub">Not enough EDHREC data to work it out.</div>'; return; }
  el.className = 'stat-tile ' + (s.pct >= 80 ? 'good' : s.pct >= 50 ? 'ok' : 'bad');
  el.innerHTML = '<div class="stat-value">' + s.pct + '%</div><div class="stat-label">Could be built from what you own</div>'
    + '<div class="stat-sub">Even if some popular cards are missing, you own good stand-ins. You could fill ' + s.backed + ' of the ' + s.nonland + ' non-land spots today.</div>';
}
function loadBuildable(name, slug) {
  const el = document.getElementById('rs-buildable-tile'), key = name + '|' + slug;
  if (buildCache[key]) { showBuildable(el, buildCache[key]); return; }
  fetch('/research/buildable?name=' + encodeURIComponent(name) + '&theme=' + encodeURIComponent(slug)).then((r) => r.json()).then((d) => {
    buildCache[key] = d.score;
    if (archetype === slug && selected && selected.commander.name === name) showBuildable(document.getElementById('rs-buildable-tile'), d.score);
  }).catch(() => { const e = document.getElementById('rs-buildable-tile'); if (e) e.innerHTML = '<div class="stat-value">&mdash;</div><div class="stat-label">Could be built from what you own</div>'; });
}

// ---------- one archetype ----------
function chooseArchetype(slug) {
  archetype = slug;
  detailEl.querySelectorAll('.rs-arch').forEach((b) => b.classList.toggle('on', b.dataset.slug === slug));
  const deckEl = document.getElementById('rs-deck');
  const key = selected.commander.name + '|' + slug;
  if (deckCache[key]) { renderDeck(deckCache[key]); return; }
  const mine = ++deckSeq;
  deckEl.innerHTML = loadingHtml('Building the typical list and checking it against your collection&hellip;');
  fetch('/research/deck?name=' + encodeURIComponent(selected.commander.name) + '&theme=' + encodeURIComponent(slug)).then((r) => r.json()).then((d) => {
    if (mine !== deckSeq || archetype !== slug) return;
    if (d.error) { deckEl.innerHTML = '<div class="rs-pick"><p>' + esc(d.error) + '</p></div>'; return; }
    deckCache[key] = d; renderDeck(d);
  }).catch(() => { if (mine === deckSeq) deckEl.innerHTML = '<div class="rs-pick"><p>Could not reach the server.</p></div>'; });
}
// Where to buy a card you don't own: the report's store pills, one per ticked store that lists the printing, cheapest highlighted.
function buyOffers(c) {
  return (c.offers || []).filter((o) => o.url && o.url.startsWith('https://'));
}
function buyPills(c, which) {
  return tokenPills(buyOffers(c).map((o) => Object.assign({ exact: true, tip: o.label + ': ' + (typeof which === 'string' ? which : 'the printing shown') }, o)));
}
function cardTile(c, missing) {
  return '<div class="rs-card' + (missing ? ' miss' : '') + '">'
    + cardPic(c.id, { name: c.name, layout: c.layout, cls: 'pic', info: { type_line: c.type_line, ownedQty: missing ? 0 : 1, offer: missing && c.price != null ? { price: c.price, store: (buyOffers(c)[0] || {}).label, url: (buyOffers(c)[0] || {}).url } : null }, extra: '<span class="pill">' + c.inclusion + '% of decks</span>' + cpStar(c.id) })
    + '<div class="nm">' + esc(c.name) + '</div>'
    + (missing ? (c.price != null ? buyPills(c) || '<span class="price">' + money(c.price) + '</span>' : '<span class="sub">no price found</span>') : '<span class="sub">&#10003; you own it</span>') + '</div>';
}
function renderDeck(d) {
  const deckEl = document.getElementById('rs-deck');
  const c = d.commander;
  const miss = d.cards.filter((x) => !x.owned), have = d.cards.filter((x) => x.owned);
  const pctCls = d.owned_pct >= 80 ? 'good' : d.owned_pct >= 50 ? 'ok' : 'bad';
  // The banner already says whether you own the commander, so this tile only appears when there is something to add:
  // what it costs to get one.
  const cmdTile = c.owned ? '' : '<div class="stat-tile"><div class="stat-value">' + (c.price != null ? money(c.price) : '&mdash;') + '</div>'
    + '<div class="stat-label">To buy the commander</div><div class="stat-sub">' + (c.price != null ? (selected.art ? 'Price of its usual printing.' : 'Price of the copy shown.') + buyPills(c) : 'No price found.') + '</div></div>';
  deckEl.innerHTML =
    '<div class="rs-section"><h2>What you own of it</h2><p class="rs-sub">' + esc(d.note) + '</p>'
    + '<div class="stat-tiles">'
    + '<div class="stat-tile ' + pctCls + '"><div class="stat-value">' + d.owned_pct + '%</div><div class="stat-label">of the popular cards you own</div><div class="stat-sub">You have ' + d.owned_count + ' of the ' + d.total_count + ' cards most people play in this deck.</div></div>'
    + '<div class="stat-tile"><div class="stat-value">' + money(d.missing_cost) + '</div><div class="stat-label">to complete it</div><div class="stat-sub">' + miss.length + ' cards, the copies shown' + (d.missing_unpriced ? ' (' + d.missing_unpriced + ' have no price)' : '') + '</div></div>'
    + '<div class="stat-tile" id="rs-buildable-tile"><div class="stat-value">&hellip;</div><div class="stat-label">Could be built from what you own</div><div class="stat-sub">Working it out&hellip;</div></div>'
    + cmdTile + '</div>'
    + '<p class="rs-sub" style="margin:-6px 0 14px;"><b>Why two percentages?</b> The first is &ldquo;do I own the famous recipe?&rdquo; The last is &ldquo;can I still make a good deck with what I own?&rdquo; You can miss a lot of the famous cards and still build a good version, so the last one is usually higher.</p>'
    + '<div class="rs-tabs"><button type="button" class="on" data-tab="miss">Missing (' + miss.length + ')</button><button type="button" data-tab="have">You own (' + have.length + ')</button></div>'
    + '<div class="rs-cards" id="rs-cardlist" data-lbgroup="1">' + (miss.length ? miss.map((x) => cardTile(x, true)).join('') : '<p class="rs-sub">You own every card in the typical list.</p>') + '</div></div>'
    + '<div class="rs-section"><h2>Weaknesses and strengths of this build</h2><p class="rs-sub">Worked out from the typical list above. Handy if someone keeps beating you with this commander: the pills marked &#10003; are cards you already own that you could add to a deck of yours. Hover any pill to see the card.</p>'
    + '<div id="rs-matchups">' + muRender(d.matchups, { deckWord: 'this build', intro: 'Cards that punish this build.' }) + '</div></div>';
  loadBuildable(selected.commander.name, archetype);
  deckEl.querySelectorAll('.rs-tabs button').forEach((b) => b.addEventListener('click', () => {
    deckEl.querySelectorAll('.rs-tabs button').forEach((x) => x.classList.toggle('on', x === b));
    const showMiss = b.dataset.tab === 'miss';
    const list = showMiss ? miss : have;
    document.getElementById('rs-cardlist').innerHTML = list.length ? list.map((x) => cardTile(x, showMiss)).join('') : '<p class="rs-sub">' + (showMiss ? 'You own every card in the typical list.' : 'You own none of them yet.') + '</p>';
  }));
}

// An opposing-commander pill (here or in Analyze) opens that commander; here it switches in place.
detailEl.addEventListener('click', (e) => {
  const a = e.target.closest ? e.target.closest('a.mu-card.cmdr') : null;
  if (!a) return;
  e.preventDefault();
  chooseCommander(decodeURIComponent((a.getAttribute('href') || '').split('commander=')[1] || ''));
});
runSearch();
const wanted = new URLSearchParams(location.search).get('commander');
if (wanted) chooseCommander(wanted);
""".replace("__MATCHUPS_JS__", MATCHUPS_JS + TOKENS_JS)


def render_research_page(page_style: str, header_html: str, footer_html: str, shared_scripts: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>Brewlist -- Commander research</title>
<style>{page_style}</style>
<style>{RESEARCH_STYLE}{MATCHUPS_CSS}{TOKENS_CSS}</style>
</head>
<body>
<main class="wide">
  {header_html}
  {RESEARCH_BODY}
  {footer_html}
</main>
<script>
{RESEARCH_SCRIPT}
{shared_scripts}
</script>
</body>
</html>
"""
