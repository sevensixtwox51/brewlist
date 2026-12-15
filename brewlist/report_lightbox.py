"""The compare report's card lightbox: the Browse cards one (cardbox.py), so a card clicked in a report is held in the hand
(tilt, glare, foil and surge foil), steps with the arrow keys, shows the printings you own with what each is worth, and the
price history, exactly as in Browse and the Legalizer.

Pure presentation. The report page is a static page, so what the lightbox needs to know about a card comes from its tile
(data-display-name, data-type-line, the price attributes) and from /collection/browse, fetched the first time a card is opened
(a report opened from a saved file has no app to ask: the card then shows without the printings you own).

REPORT_LIGHTBOX_JS is dropped into the report's own script, which has hoverPreview, cancelHoverLoad() and scryfallImg() before it.
It is not run through str.format, so its braces are single.
"""

import json

from .brewlist_core import STORE_DISPLAY_NAMES
from .cardbox import CARDBOX_CHART_JS, CARDBOX_CSS, CARDBOX_HTML, CARDBOX_LIGHTBOX_END_JS, CARDBOX_LIGHTBOX_JS

REPORT_LIGHTBOX_CSS = CARDBOX_CSS
REPORT_LIGHTBOX_HTML = CARDBOX_HTML

_PROVIDES_JS = r"""// ---- the card lightbox is the Browse one (cardbox.py); this is what it asks the page for ----
const brEl = (id) => document.getElementById(id);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (n) => Number(n || 0).toLocaleString();
const money = (n) => '$' + Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const FLIPS = ['transform', 'modal_dfc'];     // cards with a back face to show
const cardImg = (id, face) => scryfallImg(id, 'large', face);
const smallImg = (id) => scryfallImg(id, 'small');
const PRICE_INFO = '<span class="ph-info" title="TCGplayer Market Price, from MTGJSON, refreshed with the card database. Not specific to a condition." aria-label="Where these prices come from">ⓘ</span>';
const BR = { data: { set_names: {}, has_history: false, cards: [] }, surge: new Set(), rows: [], byName: {}, loaded: false };
function hideZoom() { cancelHoverLoad(); hoverPreview.classList.remove('show'); }
// which printing the lightbox opens on: the one the tile shows, when you own it
function lbStart() {
  const c = (LB.list || [])[LB.i];
  if (!c || !c.want || !c.pr) return 0;
  const k = c.pr.findIndex((x) => x.id === c.want);
  return k < 0 ? 0 : k;
}
"""

_OPEN_JS = r"""
bwUpright(brEl('br-lb-img'));
// ---- opening a card: what the tile knows, joined with what you own (from /collection/browse, loaded the first time) ----
const SCRYFALL_ID = /\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.jpg/;
function thumbId(img) { const m = SCRYFALL_ID.exec(img.dataset.frontFull || img.dataset.full || img.currentSrc || img.src || ''); return m ? m[1] : ''; }
function thumbInfo(img) {
  const tile = img.closest('.card'), id = thumbId(img);
  let name = tile ? tile.dataset.displayName : (img.alt || '');
  if (!name && id) {      // the commander strip in the header: find the same picture on a tile
    for (const t of document.querySelectorAll('.card')) { const i2 = t.querySelector('img.card-thumb'); if (i2 && thumbId(i2) === id) { name = t.dataset.displayName; break; } }
  }
  const info = { name: name || '', id, layout: img.dataset.backFull ? 'transform' : '', type_line: tile ? (tile.dataset.typeLine || '') : '', ownedQty: 0, offer: null, face: img.dataset.showingBack === '1' ? 'back' : 'front' };
  if (tile && tile.classList.contains('owned')) info.ownedQty = Number(tile.dataset.deckQty || tile.dataset.qty) || 0;
  if (tile && tile.classList.contains('missing')) {
    const foil = tile.classList.contains('foil'), p = Number(foil ? tile.dataset.priceFoil : tile.dataset.priceNonfoil);
    if (p > 0) info.offer = { price: p, store: foil ? tile.dataset.storeFoil : tile.dataset.storeNonfoil };
  }
  return info;
}
function rowFor(info) {
  const k = info.name.toLowerCase(), have = BR.byName[k] || BR.byName[k.split(' // ')[0]];
  if (have) return Object.assign({}, have, { layout: have.layout || info.layout, want: info.id, offer: info.offer });
  return { name: info.name, id: info.id, layout: info.layout, type_line: info.type_line, qty: info.ownedQty, pr: [], value: null, rank: null, offer: info.offer, want: info.id };
}
let lbInfos = [], brLoad = null;
function loadBrowse() {
  if (!brLoad) brLoad = location.protocol.indexOf('http') !== 0 ? Promise.resolve() : fetch('/collection/browse').then((r) => r.json()).then((d) => {
    if (d.error || !d.cards) return;
    BR.data = d; BR.surge = new Set(d.surge || []); BR.byName = {}; BR.loaded = true;
    d.cards.forEach((c) => { BR.byName[c.name.toLowerCase()] = c; const f = c.name.split(' // ')[0].toLowerCase(); if (!BR.byName[f]) BR.byName[f] = c; });
  }).catch(() => {});
  return brLoad;
}
function openCard(img) {
  const here = thumbInfo(img);
  const scope = img.closest('details.bucket') || img.closest('#sample-hand-cards');
  const imgs = scope ? [...scope.querySelectorAll('.card:not(.hidden) img.card-thumb, img.sample-hand-thumb')] : [img];   // the cards of this section, in the order shown
  const seen = new Set();
  lbInfos = imgs.map(thumbInfo).filter((x) => x.name && x.id && !seen.has(x.name) && seen.add(x.name));
  if (!lbInfos.some((x) => x.name === here.name)) lbInfos = [here];
  BR.rows = lbInfos.map(rowFor);
  const at = Math.max(0, lbInfos.findIndex((x) => x.name === here.name));
  lbOpen(at, BR.rows);
  if (here.face === 'back' && FLIPS.includes(BR.rows[at].layout)) { LB.face = 'back'; lbRender(); }   // open on the face the tile is showing
  loadBrowse().then(() => {       // your collection arrived while the lightbox is open: show what you own of this card
    if (brEl('br-lb').classList.contains('show') && LB.i >= 0) { const cur = lbInfos[LB.i]; BR.rows = lbInfos.map(rowFor); LB.list = BR.rows; if (cur) LB.i = Math.max(0, lbInfos.indexOf(cur)); LB.p = lbStart(); lbRender(); }
  });
}
// a card you don't own says what it costs at the cheapest store
const STORE_NAMES = __STORE_NAMES__;
function lbExtra(c) {
  if (c.qty > 0 || !c.offer) return '';
  return '<div class="sum" style="margin-top:-6px;">Cheapest: <b>' + money(c.offer.price) + '</b>' + (c.offer.store ? ' at ' + esc(STORE_NAMES[c.offer.store] || c.offer.store) : '') + '</div>';
}
// Capture phase: the picture sits inside tiles with click actions of their own. A click on a card picture opens the lightbox.
document.addEventListener('click', (e) => {
  if (brEl('br-lb').classList.contains('show')) return;
  const img = e.target.closest('img.card-thumb');
  if (!img) return;
  e.preventDefault();
  e.stopPropagation();
  hideZoom();
  openCard(img);
}, true);
"""

REPORT_LIGHTBOX_JS = (_PROVIDES_JS + CARDBOX_CHART_JS + CARDBOX_LIGHTBOX_JS + CARDBOX_LIGHTBOX_END_JS + _OPEN_JS).replace("__STORE_NAMES__", json.dumps(STORE_DISPLAY_NAMES))
