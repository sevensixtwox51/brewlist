"""Finding the best part of a piece of card art, so a banner that shows only a strip of it (a wide, short box cropped with
`cover`) is centered on the interesting part instead of a fixed spot.

A card's art is about 4:3 and a banner is about 10:1, so only a thin horizontal band of the picture shows, and where that band
sits decides whether you see a face or a patch of sky. Nothing says where the subject is, so it is worked out from the picture:
a small copy is drawn on a canvas, and each part of it is scored by how much is going on there (edges, strong color, bright
against dark), with a slight pull toward the middle. The score is kept as a row profile and a column profile (a few dozen
numbers per picture, saved in localStorage), and every banner and tile then centers on the best spot of a banner-sized strip of
that profile, so the same card is framed around the same part everywhere it shows.

    bwFocal.apply(element, scryfallId)   // sets background-position on the element; the element's CSS keeps its own default
                                         // until the art has been looked at, and when the picture cannot be read (a report saved
                                         // as a file has no same-origin image) it just keeps the default

The picture is read from the app's own /img route (same origin, so the canvas is not blocked); `FOCAL_JS` is a plain string
that each page drops into its <script>.
"""

FOCAL_JS = r"""
window.bwFocal = (function () {
  const KEY = 'bw-focal-v2', N = 48;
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

  function load(id) {
    if (store[id]) return Promise.resolve(store[id]);
    if (pending.has(id)) return pending.get(id);
    const p = new Promise((resolve) => {
      const img = new Image();
      img.onload = () => { try { const pr = profileOf(img); store[id] = pr; save(); resolve(pr); } catch (e) { resolve(null); } };
      img.onerror = () => resolve(null);
      img.src = '/img/art_crop/front/' + id[0] + '/' + id[1] + '/' + id + '.jpg';
    });
    pending.set(id, p);
    return p;
  }

  function place(el, pr) {
    const w = el.clientWidth, h = el.clientHeight;
    if (!pr || !w || !h) return;
    const imgRatio = pr.c.length / pr.r.length;            // width / height of the art
    // `cover` fills the box (the picture's height in px is then the larger of the two fits); a box drawn at a set zoom
    // ("auto 310%": the picture is 3.1 box-heights tall) shows a fixed share of the height instead, and sits on the right.
    const zoom = /auto\s+([\d.]+)%/.exec(getComputedStyle(el).backgroundSize || '');
    const artH = zoom ? h * Number(zoom[1]) / 100 : Math.max(w / imgRatio, h);
    const artW = artH * imgRatio;
    const shownH = Math.min(1, h / artH), shownW = Math.min(1, w / artW);
    // Every box, whatever its shape, centers on the same point of the art: the middle of the best banner-sized strip. (Picking the
    // best window of each box's own size would frame the same card differently in the builder and in Analyze.)
    const pick = (profile, shown) => {
      if (shown >= 0.999) return zoom ? 1 : 0.5;
      const ref = Math.min(shown, 0.2);
      const center = bestStart(profile, ref) + ref / 2;
      return Math.min(1 - shown, Math.max(0, center - shown / 2)) / (1 - shown);
    };
    const y = pick(pr.r, shownH), x = pick(pr.c, shownW);
    el.style.backgroundPosition = (Math.min(1, Math.max(0, x)) * 100).toFixed(1) + '% ' + (Math.min(1, Math.max(0, y)) * 100).toFixed(1) + '%';
  }

  function apply(el, id) {
    if (!el || !id || id.length < 3) return Promise.resolve();
    return load(id).then((pr) => {
      if (!pr) return;
      place(el, pr);
      if (window.ResizeObserver && !el._bwFocal) {
        el._bwFocal = new ResizeObserver(() => place(el, el._bwProfile));
        el._bwFocal.observe(el);
      }
      el._bwProfile = pr;
    });
  }
  // The art's id is read from the element's own inline style (the same url the CSS draws), so a page need not pass it along.
  function auto(selector, root) {
    (root || document).querySelectorAll(selector).forEach((el) => {
      const m = /art_crop\/front\/\w\/\w\/([0-9a-f-]{36})/.exec(el.getAttribute('style') || '');
      if (m) apply(el, m[1]);
    });
  }
  return { apply, auto, load, place };
})();
"""
