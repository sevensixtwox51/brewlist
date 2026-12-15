"""The card picture shared by the Legalizer, Fastest table kill and Commander research pages: one way to draw a card.

cardPic(id, {name, layout, size, cls, extra, info}) makes the picture, and the module gives it everything a card picture has in
the Deck Builder, the compare report and Browse:

  - hover to enlarge (one zoom box, #cp-zoom, for the pictures and for any element carrying data-cp-id / data-cp-face, like a chip)
  - a flip button for a card with two faces
  - the foil shimmer, a surge foil's moving bands and cpStar(id) (the foil mark for beside a name), from the printings you own as foils
    (/collection/finishes); they appear on their own once that answer is in, wherever the picture was drawn
  - a click opens the Browse lightbox (thumb_lightbox.py), stepping through the pictures in the nearest [data-lbgroup]
  - the address is /img/..., so the server hands every page the current picture of a printing

A page includes FORMAT_JS, then CARDPIC_JS, then THUMB_LIGHTBOX_JS, and CARDBOX_CSS + CARDPIC_CSS and CARDBOX_HTML + CARDPIC_HTML.
What the page may add: lbMore(card) (extra lines in the lightbox), data-cp-noclick on a container whose pictures should not open the
lightbox (a click there selects something instead). Not run through str.format, so its braces are single.
"""

CARDPIC_CSS = """
.cp { position:relative; display:block; }
.cp-pic { position:relative; display:block; cursor:zoom-in; --mx:50%; --my:50%; }
.cp-pic img { display:block; width:100%; aspect-ratio:5/7; border-radius:6.5%; background:var(--bg); }
.cp-flip { position:absolute; top:7%; right:7%; z-index:3; width:24px; height:24px; border-radius:999px; border:1px solid var(--card-border); background:rgba(0,0,0,0.78); color:var(--text); cursor:pointer; padding:0; font-size:0.8rem; line-height:1; }
.cp-flip:hover { color:var(--accent); border-color:var(--accent); }
.cp .br-surge { opacity:1; z-index:1; }
.cp.foil .cp-pic::before { content:""; position:absolute; inset:0; z-index:2; pointer-events:none; border-radius:6.5%; opacity:0; transition:opacity 0.5s ease; mix-blend-mode:soft-light;
  background:radial-gradient(circle at var(--mx) var(--my), rgba(255,255,255,0.22) 0%, rgba(120,200,255,0.14) 25%, rgba(255,80,220,0.12) 45%, transparent 70%); }
.cp.foil .cp-pic:hover::before { opacity:1; }
.cp-star { color:var(--accent); margin-left:4px; font-size:0.9em; font-weight:400; }
.cp-star:empty { display:none; }
#cp-zoom { position:fixed; z-index:500; display:none; pointer-events:none; width:300px; border-radius:14px; box-shadow:0 10px 34px rgba(0,0,0,0.75); background:#000; }
#cp-zoom.show { display:block; }
#cp-zoom img { display:block; width:100%; border-radius:14px; }
#cp-zoom:has(img.land) { width:430px; }
"""

CARDPIC_HTML = """<div id="cp-zoom"><img alt=""></div>
"""

CARDPIC_JS = r"""// ---- the shared card picture (cardpic.py) ----
const cpUrl = (id, size, face) => id ? '/img/' + (size || 'small') + '/' + (face || 'front') + '/' + id[0] + '/' + id[1] + '/' + id + '.jpg' : '';
function scryfallImg(id, size, face) { return cpUrl(id, size, face); }      // what thumb_lightbox.py asks the page for
const CP_FLIPS = ['transform', 'modal_dfc'];                                  // cards with a back face to show
const CP_SEEN = {};                                                           // what the page knows of each card it drew (by name), for the lightbox
let cpFoil = new Set(), cpSurge = new Set();                                  // printings you own as a foil / as a surge foil
const hoverPreview = document.getElementById('cp-zoom');                      // (the name thumb_lightbox.py expects for the zoom box)
const cpZoomImg = hoverPreview.querySelector('img');
if (window.bwUpright) bwUpright(cpZoomImg);
let cpZoomSrc = null;
function cancelHoverLoad() { cpZoomSrc = null; }
function cpHide() { cpZoomSrc = null; hoverPreview.classList.remove('show'); }

// One card picture. o: name, layout (a two-faced card gets a flip button), size ('small' default, or 'normal'), cls (added to the
// outer element), extra (HTML drawn after the picture), info (what the lightbox shows of it: type_line, offer {price, store, url},
// reasons), tag ('span' default).
function cardPic(id, o) {
  o = o || {};
  const name = o.name || '', size = o.size || 'small', layout = o.layout || '', tag = o.tag || 'span';
  if (name) CP_SEEN[name] = Object.assign(CP_SEEN[name] || {}, o.info || {}, { id, layout, name });
  const flip = id && CP_FLIPS.includes(layout) ? '<button type="button" class="cp-flip" title="Show the other face">&#8635;</button>' : '';
  const pic = id ? '<span class="cp-pic"><img class="card-thumb" loading="lazy" alt="' + esc(name) + '" src="' + cpUrl(id, size) + '" data-full="' + cpUrl(id, 'normal') + '">' + flip + '</span>' : '';
  return '<' + tag + ' class="cp' + (o.cls ? ' ' + o.cls : '') + (cpFoil.has(id) ? ' foil' : '') + '" data-cp-id="' + esc(id || '') + '" data-cp-face="front" data-cp-name="' + esc(name) + '" data-cp-layout="' + esc(layout) + '" data-cp-size="' + esc(size) + '">'
    + pic + (o.extra || '') + '</' + tag + '>';
}
// The foil mark to put beside a card's name (empty until /collection/finishes says the printing shown is one you own as a foil).
function cpStar(id) { return id ? '<span class="cp-star" data-cp-star="' + esc(id) + '" title="Foil"></span>' : ''; }
let cpDecorateQueued = false;
function cpDecorate() {
  cpDecorateQueued = false;
  document.querySelectorAll('.cp[data-cp-id]').forEach((p) => {
    const id = p.dataset.cpId, foil = cpFoil.has(id), surge = foil && cpSurge.has(id), box = p.querySelector('.cp-pic');
    p.classList.toggle('foil', foil);
    const layer = box && box.querySelector(':scope > .br-surge');
    if (surge && box && !layer) box.insertAdjacentHTML('beforeend', '<span class="br-surge"><i></i><i></i><i></i></span>');
    else if (!surge && layer) layer.remove();
  });
  document.querySelectorAll('.cp-star[data-cp-star]').forEach((s) => { const want = cpFoil.has(s.dataset.cpStar) ? '✦' : ''; if (s.textContent !== want) s.textContent = want; });
}
new MutationObserver(() => { if (!cpDecorateQueued) { cpDecorateQueued = true; requestAnimationFrame(cpDecorate); } }).observe(document.body, { childList: true, subtree: true });
if (location.protocol.indexOf('http') === 0) {
  fetch('/collection/finishes').then((r) => r.json()).then((d) => { cpFoil = new Set(d.foil || []); cpSurge = new Set(d.surge || []); cpDecorate(); }).catch(() => {});
}

// flip: the other face of a two-faced card
document.addEventListener('click', (e) => {
  const b = e.target.closest && e.target.closest('.cp-flip');
  if (!b) return;
  e.preventDefault(); e.stopImmediatePropagation();
  const p = b.closest('.cp'), face = p.dataset.cpFace === 'back' ? 'front' : 'back', im = p.querySelector('img.card-thumb');
  p.dataset.cpFace = face;
  im.src = cpUrl(p.dataset.cpId, p.dataset.cpSize, face);
  im.dataset.full = cpUrl(p.dataset.cpId, 'normal', face);
  if (cpZoomSrc) { cpZoomSrc = cpUrl(p.dataset.cpId, 'normal', face); cpZoomImg.src = cpZoomSrc; }
}, true);

// hover: enlarge the card under the pointer (a picture, or any element carrying data-cp-id and data-cp-face, such as a chip, or data-full)
document.addEventListener('mousemove', (e) => {
  const t = e.target.closest && !e.target.closest('.cp-flip') ? (e.target.closest('[data-cp-id]') || e.target.closest('[data-full]')) : null;
  const lb = document.getElementById('br-lb');
  if (!t || !(t.dataset.cpId || t.dataset.full) || (lb && lb.classList.contains('show'))) { if (cpZoomSrc) cpHide(); return; }
  const pic = t.querySelector ? t.querySelector('.cp-pic') : null;
  if (pic && t.classList.contains('foil')) { const r = pic.getBoundingClientRect(); pic.style.setProperty('--mx', (100 * (e.clientX - r.left) / r.width).toFixed(1) + '%'); pic.style.setProperty('--my', (100 * (e.clientY - r.top) / r.height).toFixed(1) + '%'); }
  const src = t.dataset.cpId ? cpUrl(t.dataset.cpId, 'normal', t.dataset.cpFace) : t.dataset.full;   // a pill (Matchups) carries the picture's address itself
  if (src !== cpZoomSrc) { cpZoomSrc = src; cpZoomImg.src = src; hoverPreview.classList.add('show'); }
  const pad = 22, w = hoverPreview.offsetWidth || 300, h = hoverPreview.offsetHeight || 420;
  let x = e.clientX + pad, y = e.clientY - h / 2;
  if (x + w > window.innerWidth - 8) x = e.clientX - w - pad;
  y = Math.max(8, Math.min(y, window.innerHeight - h - 8));
  hoverPreview.style.left = Math.max(8, x) + 'px'; hoverPreview.style.top = y + 'px';
});
document.addEventListener('scroll', cpHide, true);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') cpHide(); });

// what thumb_lightbox.py asks the page: what a picture knows of its card, which pictures to step through, whether a click opens it
function lbThumbInfo(img) {
  const p = img.closest('.cp') || img.parentElement, d = p.dataset || {}, name = d.cpName || '', s = CP_SEEN[name] || {};
  return { name, id: d.cpId || '', layout: d.cpLayout || s.layout || '', type_line: s.type_line || '', ownedQty: s.ownedQty || 0, offer: s.offer || null, reasons: s.reasons, face: d.cpFace || 'front' };
}
function lbScope(img) { const g = img.closest('[data-lbgroup]') || img.parentElement; return [...g.querySelectorAll('.cp img.card-thumb')]; }
function lbClickable(img) { const p = img.closest('.cp'); return !!(p && p.dataset.cpId && !p.closest('[data-cp-noclick]')); }
"""
