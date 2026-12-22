"""Where to center a piece of card art in a banner that shows only a strip of it (a wide, short box cropped with `cover`).

A card's art is about 4:3 and a banner is about 10:1, so only a thin horizontal band of the picture shows, and where that band
sits decides whether you see a face or a patch of sky.

Up and down: a fixed height, FACE_HEIGHT of the way down, which is where the face usually is. Scoring the picture for "where the
detail is" was tried first and did worse (face in view on 16 of 35 commander arts against 25 for the fixed height): armor,
weapons and hands are busier than faces. Art that keeps its face elsewhere can be fixed by hand: `bwFocal.adjust` shows the
whole picture, a click on it is saved in data/art_focus.json on that computer ({"<scryfall id>": [x, y]}, 0..1; a plain number
is a height alone), and the app serves and takes it at /art-focus. A hand-set point wins over both guesses.

Sideways (only matters for boxes narrower than the art): worked out from the picture. A small copy is drawn on a canvas, each
part is scored by how much stands out there, and the column profile is saved in localStorage so every box agrees.

    bwFocal.adjust(scryfallId, name)     // the click-the-face dialog
    bwFocal.apply(element, scryfallId)   // sets background-position (object-position for an <img>) on the element; the element's CSS keeps its own default
                                         // until the art has been looked at, and when the picture cannot be read (a report saved
                                         // as a file has no same-origin image) it just keeps the default

The picture is read from the app's own /img route (same origin, so the canvas is not blocked); `FOCAL_JS` is a plain string
that each page drops into its <script>.
"""

FOCAL_JS = r"""
window.bwFocal = (function () {
  const KEY = 'bw-focal-v2', N = 48, FACE_HEIGHT = 0.25;
  // the points set by hand for particular pictures (data/art_focus.json); none when the page isn't served by the app
  let marks = {};
  const ready = fetch('/art-focus').then((r) => r.ok ? r.json() : {}).then((m) => { marks = m || {}; }).catch(() => {});
  let store = {};
  try { store = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { store = {}; }
  const pending = new Map();      // id -> Promise of the profile, so a screen of tiles asks once per picture
  let saveTimer = 0;
  function save() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (e) { /* full or blocked: it is only a cache */ } }, 400);
  }

  // How much each cell of a small copy stands out from its surroundings: color difference from the neighborhood (a figure
  // against sky or ground, light against dark) plus some edge detail, blurred, with a pull toward where a subject's head
  // usually sits (the upper third) and toward the middle sideways. Flat backdrops and busy-but-uniform scenery score low.
  function profileOf(img) {
    const w = N, h = Math.max(8, Math.round(N * img.naturalHeight / img.naturalWidth));
    const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    const cx = cv.getContext('2d', { willReadFrequently: true });
    cx.drawImage(img, 0, 0, w, h);
    const d = cx.getImageData(0, 0, w, h).data;
    const R = new Float32Array(w * h), G = new Float32Array(w * h), B = new Float32Array(w * h), L = new Float32Array(w * h);
    for (let i = 0; i < w * h; i++) { R[i] = d[i * 4]; G[i] = d[i * 4 + 1]; B[i] = d[i * 4 + 2]; L[i] = 0.299 * R[i] + 0.587 * G[i] + 0.114 * B[i]; }
    const blur = (a, rad) => {            // box blur, separable
      const tmp = new Float32Array(w * h), out = new Float32Array(w * h);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let s = 0, c = 0; for (let k = Math.max(0, x - rad); k <= Math.min(w - 1, x + rad); k++) { s += a[y * w + k]; c++; } tmp[y * w + x] = s / c; }
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let s = 0, c = 0; for (let k = Math.max(0, y - rad); k <= Math.min(h - 1, y + rad); k++) { s += tmp[k * w + x]; c++; } out[y * w + x] = s / c; }
      return out;
    };
    const R2 = blur(R, 9), G2 = blur(G, 9), B2 = blur(B, 9), L1 = blur(L, 1);
    let sal = new Float32Array(w * h);
    for (let i = 0; i < w * h; i++) {
      const dr = R[i] - R2[i], dg = G[i] - G2[i], db = B[i] - B2[i];
      sal[i] = Math.sqrt(dr * dr + dg * dg + db * db);
    }
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
      const i = y * w + x, gx = L1[i + 1] - L1[i - 1], gy = L1[i + w] - L1[i - w];
      sal[i] += 0.5 * Math.sqrt(gx * gx + gy * gy);
    }
    sal = blur(sal, 2);
    const rows = new Array(h).fill(0), cols = new Array(w).fill(0);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const dx = (x + 0.5) / w - 0.5, dy = (y + 0.5) / h - 0.32;
      const v = sal[y * w + x] * (0.45 + 0.55 * Math.exp(-(dy * dy) / 0.07)) * (0.6 + 0.4 * Math.exp(-(dx * dx) / 0.15));
      rows[y] += v; cols[x] += v;
    }
    const norm = (a) => { const t = a.reduce((p, q) => p + q, 0) || 1; return a.map((q) => Math.round(q / t * 10000) / 10000); };
    return { r: norm(rows), c: norm(cols) };
  }

  // Start (0..1-v) of the window of length v (a fraction of the picture) that holds the most of the profile.
  function bestStart(profile, v) {
    const n = profile.length, win = Math.max(1, Math.round(v * n));
    if (win >= n) return 0;
    let cur = 0;
    for (let i = 0; i < win; i++) cur += profile[i];
    let best = cur, at = 0;
    for (let i = 1; i + win <= n; i++) {
      cur += profile[i + win - 1] - profile[i - 1];
      if (cur > best) { best = cur; at = i; }
    }
    return at / n;
  }

  const artUrl = (id) => '/img/art_crop/front/' + id[0] + '/' + id[1] + '/' + id + '.jpg';

  function load(id) {
    if (store[id]) return Promise.resolve(store[id]);
    if (pending.has(id)) return pending.get(id);
    const p = new Promise((resolve) => {
      const img = new Image();
      img.onload = () => { try { const pr = profileOf(img); store[id] = pr; save(); resolve(pr); } catch (e) { resolve(null); } };
      img.onerror = () => resolve(null);
      img.src = artUrl(id);
    });
    pending.set(id, p);
    return p;
  }

  function place(el, pr, id) {
    const w = el.clientWidth, h = el.clientHeight;
    if (!pr || !w || !h) return;
    const imgRatio = pr.c.length / pr.r.length;            // width / height of the art
    // `cover` fills the box (the picture's height in px is then the larger of the two fits); a box drawn at a set zoom
    // ("auto 310%": the picture is 3.1 box-heights tall) shows a fixed share of the height instead, and sits on the right.
    const zoom = /auto\s+([\d.]+)%/.exec(getComputedStyle(el).backgroundSize || '');
    const artH = zoom ? h * Number(zoom[1]) / 100 : Math.max(w / imgRatio, h);
    const artW = artH * imgRatio;
    const shownH = Math.min(1, h / artH), shownW = Math.min(1, w / artW);
    // Every box, whatever its shape, centers on the same point of the art, so the same card is framed alike everywhere.
    const pick = (center, shown) => {
      if (shown >= 0.999) return zoom ? 1 : 0.5;
      return Math.min(1 - shown, Math.max(0, center - shown / 2)) / (1 - shown);
    };
    const across = Math.min(shownW, 0.2);
    const set = marks[id], point = Array.isArray(set) ? set : [null, set];
    const y = pick(point[1] != null ? point[1] : FACE_HEIGHT, shownH);
    const x = pick(point[0] != null ? point[0] : bestStart(pr.c, across) + across / 2, shownW);
    // a box drawn with a background gets backgroundPosition; an <img> with object-fit: cover (the launch tiles) gets objectPosition
    const at = (Math.min(1, Math.max(0, x)) * 100).toFixed(1) + '% ' + (Math.min(1, Math.max(0, y)) * 100).toFixed(1) + '%';
    if (el.tagName === 'IMG') el.style.objectPosition = at; else el.style.backgroundPosition = at;
  }

  function apply(el, id) {
    if (!el || !id || id.length < 3) return Promise.resolve();
    el.dataset.bwArt = id;
    return Promise.all([load(id), ready]).then(([pr]) => {
      if (!pr || el.dataset.bwArt !== id) return;       // no picture, or the box has been given another one meanwhile
      place(el, pr, id);
      if (window.ResizeObserver && !el._bwFocal) {
        el._bwFocal = new ResizeObserver(() => place(el, el._bwProfile, el._bwId));
        el._bwFocal.observe(el);
      }
      el._bwProfile = pr;
      el._bwId = id;
    });
  }
  // The art's id is read from the element's own inline style (the same url the CSS draws), so a page need not pass it along.
  function auto(selector, root) {
    (root || document).querySelectorAll(selector).forEach((el) => {
      const m = /art_crop\/front\/\w\/\w\/([0-9a-f-]{36})/.exec(el.getAttribute('style') || '');
      if (m) apply(el, m[1]);
    });
  }
  // Save the point [x, y] (null: back to automatic) and reframe every box on the page that shows this picture.
  function mark(id, point) {
    return fetch('/art-focus', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, point }) })
      .then((r) => { if (!r.ok) throw new Error('error ' + r.status); })
      .then(() => {
        if (point) marks[id] = point; else delete marks[id];
        document.querySelectorAll('[data-bw-art="' + id + '"]').forEach((el) => place(el, el._bwProfile, id));
      });
  }

  const CSS = '.bw-art-overlay{position:fixed;inset:0;z-index:450;background:rgba(0,0,0,.72);display:flex;align-items:center;justify-content:center;padding:16px}'
    + '.bw-art-box{background:var(--bg-elevated,#222);color:var(--text,#eee);border:1px solid var(--card-border,#444);border-radius:12px;padding:14px 16px;width:min(660px,100%);max-height:100%;overflow-y:auto}'
    + '.bw-art-title{font-family:var(--serif,serif);font-size:1.1rem;font-weight:600}'
    + '.bw-art-help,.bw-art-status{color:var(--text-dim,#aaa);font-size:.84rem;margin:4px 0 8px}'
    + '.bw-art-pick{position:relative;width:fit-content;max-width:100%;margin:0 auto;cursor:crosshair}'
    + '.bw-art-pick img{display:block;max-width:100%;max-height:50vh;border-radius:8px;user-select:none}'
    + '.bw-art-dot{position:absolute;width:22px;height:22px;box-sizing:border-box;margin:-11px 0 0 -11px;border:2px solid #fff;border-radius:50%;box-shadow:0 0 0 2px #000,inset 0 0 0 2px #000;pointer-events:none}'
    + '.bw-art-dot[hidden]{display:none}'
    + '.bw-art-strip{aspect-ratio:5/1;margin-top:12px;border-radius:8px;border:1px solid var(--card-border,#444);background:center 24%/cover}'
    + '.bw-art-actions{display:flex;justify-content:flex-end;gap:8px}'
    + '.bw-art-actions .btn{margin:0}';

  function adjust(id, name) {
    if (!id || document.querySelector('.bw-art-overlay')) return;
    if (!document.getElementById('bw-art-css')) {
      document.head.appendChild(Object.assign(document.createElement('style'), { id: 'bw-art-css', textContent: CSS }));
    }
    const wrap = document.createElement('div');
    wrap.className = 'bw-art-overlay';
    wrap.innerHTML = '<div class="bw-art-box" role="dialog" aria-modal="true" aria-label="Adjust art"><div class="bw-art-title"></div>'
      + '<div class="bw-art-help">Click the face, or whatever banners should center on. Saved on this computer.</div>'
      + '<div class="bw-art-pick"><img alt="" draggable="false"><span class="bw-art-dot" hidden></span></div>'
      + '<div class="bw-art-strip"></div><div class="bw-art-status" aria-live="polite"></div>'
      + '<div class="bw-art-actions"><button type="button" class="btn ghost small" data-a="auto">Use automatic</button>'
      + '<button type="button" class="btn small" data-a="done">Done</button></div></div>';
    const get = (s) => wrap.querySelector(s);
    const img = get('img'), dot = get('.bw-art-dot'), strip = get('.bw-art-strip'), status = get('.bw-art-status');
    get('.bw-art-title').textContent = name || 'Adjust art';
    img.src = artUrl(id);
    strip.style.backgroundImage = "url('" + artUrl(id) + "')";
    function show() {
      const set = marks[id];
      dot.hidden = !Array.isArray(set);
      if (!dot.hidden) { dot.style.left = set[0] * 100 + '%'; dot.style.top = set[1] * 100 + '%'; }
      status.textContent = set != null ? 'Banner preview, using your point.' : 'Banner preview, framed automatically.';
    }
    function save(point) {
      mark(id, point).then(show).catch((e) => { status.textContent = "Couldn't save (" + e.message + '). Is the app still running? Restart it if it was just updated.'; });
    }
    function close() { wrap.remove(); document.removeEventListener('keydown', onKey, true); }
    function onKey(e) { if (e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); close(); } }
    img.addEventListener('click', (e) => {
      const r = img.getBoundingClientRect(), part = (v) => Math.round(Math.min(1, Math.max(0, v)) * 1000) / 1000;
      save([part((e.clientX - r.left) / r.width), part((e.clientY - r.top) / r.height)]);
    });
    wrap.addEventListener('click', (e) => {
      const a = e.target.dataset && e.target.dataset.a;
      if (a === 'auto') save(null);
      else if (a === 'done' || e.target === wrap) close();
    });
    document.addEventListener('keydown', onKey, true);
    document.body.appendChild(wrap);
    ready.then(show);
    apply(strip, id);
    get('[data-a="done"]').focus();
  }

  return { apply, auto, load, place, adjust };
})();
"""
