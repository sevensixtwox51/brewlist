"""Clicking a card picture on the compare report or the Deck Builder opens the Browse cards lightbox (cardbox.py): the card held in the
hand (tilt, glare, foil and surge foil), the arrow keys, the printings you own with what each is worth, and the price history.

Both pages are made of small card pictures (img.card-thumb) rather than card rows, so this is the glue between a picture and the
lightbox. THUMB_LIGHTBOX_JS goes into the page's own script, which must already have hoverPreview, cancelHoverLoad() and
scryfallImg(id, size, face), and which provides (function declarations, so their position doesn't matter):

  lbThumbInfo(img)   what the picture knows of its card: {name, id, layout, type_line, ownedQty, offer: {price, store, url} | null, reasons, face}
  lbScope(img)       the pictures the lightbox steps through (the section the picture is in), in the order shown
  lbClickable(img)   whether a click on this picture opens the lightbox (the guided wizard uses a click to select a card)

The card's own printings come from /collection/browse, fetched the first time a card is opened; a page opened from a saved file has no
app to ask, and the card then shows without the printings you own. Not run through str.format, so its braces are single.
"""

from .cardbox import CARDBOX_CHART_JS, CARDBOX_LIGHTBOX_END_JS, CARDBOX_LIGHTBOX_JS
from .formatjs import FORMAT_JS

_PROVIDES_JS = FORMAT_JS + r"""// ---- the card lightbox is the Browse one (cardbox.py); this is what it asks the page for ----
const brEl = (id) => document.getElementById(id);
const FLIPS = ['transform', 'modal_dfc'];     // cards with a back face to show
const cardImg = (id, face) => scryfallImg(id, 'large', face);
const smallImg = (id) => scryfallImg(id, 'small');
const PRICE_INFO = '<span class="ph-info" title="TCGplayer Market Price, from MTGJSON, refreshed with the card database. Not specific to a condition." aria-label="Where these prices come from">ⓘ</span>';
const BR = { data: { set_names: {}, has_history: false, cards: [] }, surge: new Set(), rows: [], byName: {}, loaded: false };
function hideZoom() { cancelHoverLoad(); hoverPreview.classList.remove('show'); }
// which printing the lightbox opens on: the one the picture shows, when you own it
function lbStart() {
  const c = (LB.list || [])[LB.i];
  if (!c || !c.want || !c.pr) return 0;
  const k = c.pr.findIndex((x) => x.id === c.want);
  return k < 0 ? 0 : k;
}
"""

_OPEN_JS = r"""
if (window.bwUpright) bwUpright(brEl('br-lb-img'));   // (a page that loads landscape.py later calls it itself)
// ---- opening a card: what the picture knows, joined with what you own (from /collection/browse, loaded the first time) ----
const SCRYFALL_ID = /\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.jpg/;
function thumbId(img) { const m = SCRYFALL_ID.exec(img.dataset.frontFull || img.dataset.full || img.currentSrc || img.src || ''); return m ? m[1] : ''; }
function rowFor(info) {
  const k = info.name.toLowerCase(), have = BR.byName[k] || BR.byName[k.split(' // ')[0]];
  if (have) return Object.assign({}, have, { layout: have.layout || info.layout, want: info.id, offer: info.offer, reasons: info.reasons });
  return { name: info.name, id: info.id, layout: info.layout, type_line: info.type_line, qty: info.ownedQty || 0, pr: [], value: null, rank: null, offer: info.offer, want: info.id, reasons: info.reasons };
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
  const here = lbThumbInfo(img);
  const seen = new Set();
  lbInfos = (lbScope(img) || [img]).map(lbThumbInfo).filter((x) => x.name && x.id && !seen.has(x.name) && seen.add(x.name));
  if (!lbInfos.some((x) => x.name === here.name)) lbInfos = [here];
  BR.rows = lbInfos.map(rowFor);
  const at = Math.max(0, lbInfos.findIndex((x) => x.name === here.name));
  lbOpen(at, BR.rows);
  if (here.face === 'back' && FLIPS.includes(BR.rows[at].layout)) { LB.face = 'back'; lbRender(); }   // open on the face the picture is showing
  loadBrowse().then(() => {       // your collection arrived while the lightbox is open: show what you own of this card
    if (brEl('br-lb').classList.contains('show') && LB.i >= 0) { const cur = lbInfos[LB.i]; BR.rows = lbInfos.map(rowFor); LB.list = BR.rows; if (cur) LB.i = Math.max(0, lbInfos.indexOf(cur)); LB.p = lbStart(); lbRender(); }
  });
}
// a card you don't own says what it costs at the cheapest store (a link when the page knows the listing); a page may add more with lbMore(card)
function lbExtra(c) {
  let h = '';
  if (c.qty === 0 && c.offer) {
    const store = c.offer.store ? esc(c.offer.store) : '', link = c.offer.url && c.offer.url.startsWith('https://');
    h += '<div class="sum" style="margin-top:-6px;">Cheapest: <b>' + money(c.offer.price) + '</b>' + (c.offer.store || link ? ' at ' + (link ? '<a href="' + esc(c.offer.url) + '" target="_blank" rel="noopener noreferrer" style="color:var(--accent)">' + (store || 'the store') + '</a>' : store) : '') + '</div>';
  }
  if (typeof lbMore === 'function') h += lbMore(c) || '';
  return h;
}
// Your collection is fetched the first time the pointer is over a card picture, so it is usually there by the time one is clicked.
document.addEventListener('mouseover', function warm(e) {
  if (e.target.closest && e.target.closest('img.card-thumb')) { document.removeEventListener('mouseover', warm); loadBrowse(); }
});
// Capture phase: the picture sits inside tiles and rows with click actions of their own. A click on a picture opens the lightbox.
document.addEventListener('click', (e) => {
  if (brEl('br-lb').classList.contains('show')) return;
  const img = e.target.closest('img.card-thumb');
  if (!img || !lbClickable(img)) return;
  e.preventDefault();
  e.stopPropagation();
  hideZoom();
  openCard(img);
}, true);
// While the lightbox is open it owns Escape and the clicks on it: a popup or modal under it (they close on Escape and on a click
// outside them) must not close as well.
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && brEl('br-lb').classList.contains('show')) { e.stopPropagation(); e.preventDefault(); lbClose(); }
}, true);
brEl('br-lb').addEventListener('click', (e) => e.stopPropagation());
"""

THUMB_LIGHTBOX_JS = _PROVIDES_JS + CARDBOX_CHART_JS + CARDBOX_LIGHTBOX_JS + CARDBOX_LIGHTBOX_END_JS + _OPEN_JS
