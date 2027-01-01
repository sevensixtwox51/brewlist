"""The card lightbox shared by the Browse cards view and the Legalizer: the card held in the hand (tilt, glare, foil, surge foil), the
printings you own with their value, and the price history chart with what you paid and when you added each copy.

Moved out of collection_page.py so both pages show the same thing. A page that uses it provides these before this runs: brEl, esc, fmt,
money, FLIPS, cardImg(id, face), smallImg(id), PRICE_INFO, hideZoom(), lbStart() (which printing the lightbox opens on), and BR
({data: {set_names, has_history}, surge: Set of surge-foil printing ids, rows: the list lbOpen steps through}). A card is
{name, id, layout, type_line, rank, qty, value, unpriced, pr: [{id, set, n, f, q, p, l}]}. A page may define lbExtra(card) to add its own
lines under the card's name (the Legalizer says what a card to buy costs there).
"""

# A long job's bar and the line above it (JOB_PROGRESS_JS in collection_page.py writes them).
JOB_PROGRESS_CSS = """
.ph-note { color: var(--text-dim); font-size: 0.8rem; margin: 10px 0 0; }
.ph-progress { height: 6px; background: var(--card-border); border-radius: 999px; overflow: hidden; margin: 10px 0 4px; }
.ph-progress i { display: block; height: 100%; background: var(--accent); width: 0; transition: width .3s; }
"""

CARDBOX_CSS = """.br-lb { display: none; position: fixed; inset: 0; z-index: 350; background: rgba(8, 6, 4, 0.86); align-items: center; justify-content: center; padding: 3vh 16px; padding: 3dvh 16px; }
.br-lb.show { display: flex; }
.br-lb-panel { position: relative; display: flex; flex-wrap: nowrap; gap: 32px; align-items: flex-start; width: min(1240px, 100%); max-height: 94vh; max-height: 94dvh; overflow: auto; background: var(--bg-elevated); border: 1px solid var(--card-border); border-radius: 16px; padding: 28px 36px; box-shadow: var(--shadow); }
/* The card is as big as the window allows: its height fills the panel (94vh less padding), its width follows at 5:7. The panel has a fixed width, so it
   cannot shrink to fit its text and flip a card between side-by-side and stacked (A.I.M. Labs vs A.I.M. Synthoids did). */
.br-lb-art { position: relative; flex: 0 0 auto; width: min(calc((94vh - 64px) * 5 / 7), 52vw); }
@media (max-width: 760px) { .br-lb-panel { flex-wrap: wrap; width: auto; max-width: 100%; } .br-lb-art { width: min(380px, 70vw); } }
/* The card is held in the hand: it tilts toward the pointer in 3D, its shadow slides the other way, and a glare sweeps
   across it (a rainbow band too when the printing is a foil) as the angle changes. */
.br-lb-art { perspective: 1300px; }
.br-tilt { position: relative; border-radius: 4.8%; transform-style: preserve-3d; transform: rotateX(var(--rx, 0deg)) rotateY(var(--ry, 0deg)) scale(var(--sc, 1));
  box-shadow: var(--sh, 0 6px 26px rgba(0,0,0,0.6)); transition: transform 0.55s cubic-bezier(.2,.8,.2,1), box-shadow 0.55s cubic-bezier(.2,.8,.2,1); will-change: transform; }
.br-tilt.live { transition: transform 0.07s linear, box-shadow 0.07s linear; }
.br-tilt img { display: block; width: 100%; aspect-ratio: 5 / 7; border-radius: 4.8%; background: var(--bg); }
.br-glare { position: absolute; inset: 0; border-radius: 4.8%; overflow: hidden; pointer-events: none; opacity: var(--go, 0); transition: opacity 0.4s ease; }
.br-glare::before { content: ""; position: absolute; inset: 0; background: radial-gradient(farthest-corner circle at var(--gx, 50%) var(--gy, 50%), rgba(255,255,255,0.5) 0%, rgba(255,255,255,0.14) 30%, transparent 60%); mix-blend-mode: soft-light; }
.br-glare::after { content: ""; position: absolute; inset: 0; opacity: 0; mix-blend-mode: color-dodge;
  background: linear-gradient(115deg, transparent 18%, rgba(255,0,150,0.55) 32%, rgba(255,220,0,0.5) 42%, rgba(0,255,190,0.5) 52%, rgba(0,150,255,0.55) 62%, transparent 78%);
  background-size: 280% 280%; background-position: var(--gx, 50%) var(--gy, 50%); }
.br-tilt.holo .br-glare::after { opacity: 0.55; }
/* A foil shimmers on its own while no mouse is on it, so it always looks like a foil (on a touch screen that is always: a finger does not drive the
   card). With the mouse on the card (.live) the shine is where the mouse is. The card itself only moves for a mouse. */
.br-tilt.holo .br-glare { opacity: 1; }
.br-tilt.holo .br-glare::before { opacity: 0; transition: opacity 0.4s ease; }   /* the white spot of light belongs to the mouse */
.br-tilt.holo.live .br-glare::before { opacity: 1; }
.br-tilt.holo .br-glare::after { animation: br-sheen 4.5s ease-in-out infinite alternate; }
.br-tilt.holo.live .br-glare::after, .br-tilt.surge.holo .br-glare::after { animation: none; }
@keyframes br-sheen { from { background-position: 0% 0%; } to { background-position: 100% 100%; } }
@media (prefers-reduced-motion: reduce) { .br-tilt.holo .br-glare::after { animation: none; } }
@media (prefers-reduced-motion: reduce) { .br-tilt, .br-tilt.live { transition: none; } }
/* Surge foil: fine streaks slanting up to the right, painted through static/surge_strokes.png (made by
   scripts/make_surge_strokes.py). The streaks stay where they are and the colors stay where they are; what moves is
   which streaks are lit: three bands at different angles and speeds slide across the card, so a patch of streaks glows
   and fades as one passes. On a tile they slide by themselves; in the lightbox a script moves them (see sgDrive): on their
   own, or by the pointer while the card is being wiggled. */
@property --o { syntax: '<percentage>'; inherits: false; initial-value: 0%; }
.br-surge { position: absolute; inset: 0; border-radius: 4.8%; overflow: hidden; pointer-events: none; opacity: 0; transition: opacity 0.4s ease; }
.br-tilt.surge .br-surge, .pic .br-surge { opacity: 1; }
.br-surge > i { position: absolute; inset: 0; mix-blend-mode: screen; --o: 0%;
  background: linear-gradient(180deg, #ff4f9a, #ff9f1a, #ffe14d, #5dff7a, #26d9ff, #3d7bff, #9b5cff, #ff4f9a) 0 0 / 100% 100%;
  -webkit-mask-image: url(/static/surge_strokes.png), var(--band); mask-image: url(/static/surge_strokes.png), var(--band);
  -webkit-mask-size: 100% 100%; mask-size: 100% 100%; -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;
  -webkit-mask-composite: source-in; mask-composite: intersect; }
.br-surge > i:nth-child(1) { opacity: 0.85; animation: br-surge-1 8s linear infinite;
  --band: repeating-linear-gradient(115deg, transparent var(--o), #000 calc(var(--o) + 14%), transparent calc(var(--o) + 28%), transparent calc(var(--o) + 80%)); }
.br-surge > i:nth-child(2) { opacity: 0.6; background-position: 0 60%; animation: br-surge-2 13s linear infinite;
  --band: repeating-linear-gradient(62deg, transparent var(--o), #000 calc(var(--o) + 22%), transparent calc(var(--o) + 46%), transparent calc(var(--o) + 100%)); }
.br-surge > i:nth-child(3) { opacity: 0.5; background-position: 0 30%; animation: br-surge-3 19s linear infinite reverse;
  --band: repeating-linear-gradient(160deg, transparent var(--o), #000 calc(var(--o) + 18%), transparent calc(var(--o) + 36%), transparent calc(var(--o) + 70%)); }
@keyframes br-surge-1 { to { --o: 80%; } }
@keyframes br-surge-2 { to { --o: 100%; } }
@keyframes br-surge-3 { to { --o: 70%; } }
.br-tilt .br-surge > i { animation: none; }  /* the lightbox's bands are moved from script */
.br-tilt.surge.holo .br-glare::after { opacity: 0; }  /* a surge foil has its own colors instead of the rainbow band */
@media (prefers-reduced-motion: reduce) { .br-surge > i { animation: none; } }
.br-lb-art .flip { position: absolute; bottom: 8px; left: 50%; transform: translateX(-50%); z-index: 2; width: 36px; height: 36px; padding: 0; border-radius: 999px; border: 2px solid #241f00; background: var(--gold); color: #241f00; cursor: pointer; font-size: 1.35rem; font-weight: 700; line-height: 1; animation: br-flip-pulse 1.5s ease-in-out infinite; }
.br-lb-art .flip:hover { filter: brightness(1.12); }
@media (max-width: 760px) { .br-lb-art .flip { width: 30px; height: 30px; bottom: 4px; font-size: 1.15rem; } }   /* a small card: keep off its rules text */
/* the same gold pulse as the Compare button: on a busy or dark picture the circle alone is easy to miss */
@keyframes br-flip-pulse {
  0%, 100% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--gold) 65%, transparent), 0 0 10px -2px var(--gold); }
  50% { box-shadow: 0 0 0 8px color-mix(in srgb, var(--gold) 0%, transparent), 0 0 28px 2px var(--gold); }
}
@media (prefers-reduced-motion: reduce) { .br-lb-art .flip { animation: none; box-shadow: 0 0 0 3px var(--gold), 0 0 18px -2px var(--gold); } }
.br-lb-art .flip:hover { color: var(--accent); border-color: var(--accent); }
.br-lb-info { flex: 1 1 300px; min-width: 260px; }
.br-lb-info h3 { font-family: var(--serif); font-weight: 600; font-size: 1.6rem; color: var(--accent); margin: 0 0 2px; }
.br-lb-info .ty { color: var(--text-dim); font-size: 0.9rem; }
.br-lb-info .sum { margin: 10px 0 14px; font-size: 0.95rem; }
.br-lb-info .sum b { color: var(--owned); font-variant-numeric: tabular-nums; }
.br-lb-info h4 { margin: 0 0 8px; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-dim); font-weight: 600; }
.br-pr { display: grid; grid-template-columns: 46px 1fr auto; gap: 4px 12px; align-items: center; width: 100%; text-align: left; font: inherit; color: var(--text); background: var(--bg); border: 1px solid var(--card-border); border-radius: 10px; padding: 7px 10px; margin: 0 0 7px; cursor: pointer; }
.br-pr:hover { border-color: var(--accent); }
.br-pr.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 10%, var(--bg)); }
.br-pr img { width: 46px; aspect-ratio: 5 / 7; border-radius: 4px; background: var(--bg-elevated); display: block; grid-column: 1; grid-row: 1 / span 2; }
.br-pr .nm { grid-column: 2; grid-row: 1; align-self: end; font-weight: 600; font-size: 0.88rem; }
.br-pr .sub { grid-column: 2; grid-row: 2; align-self: start; color: var(--text-dim); font-size: 0.78rem; }
.br-pr .px { grid-column: 3; grid-row: 1 / span 2; text-align: right; font-variant-numeric: tabular-nums; font-weight: 600; color: var(--owned); font-size: 0.92rem; }
.br-pr .px small { display: block; color: var(--text-dim); font-weight: 400; font-size: 0.72rem; }
.br-pr .star { margin-left: 6px; color: var(--accent); font-size: 0.9em; }
.br-pr .tag { display: inline-block; margin-left: 6px; padding: 0 6px; border-radius: 999px; border: 1px solid var(--accent); color: var(--accent); font-size: 0.68rem; font-weight: 700; }
.br-other { margin: 16px 0 14px; }
.br-optoggle { display: block; width: 100%; text-align: left; font: inherit; font-size: 0.85rem; font-weight: 600; color: var(--text); background: none; border: 1px dashed var(--card-border); border-radius: 10px; padding: 8px 10px; margin: 0 0 8px; cursor: pointer; }
.br-optoggle:hover { color: var(--accent); border-color: var(--accent); }
.br-other .ph-note { margin: 0 0 8px; }
.br-po .px small { font-size: 0.76rem; }
.br-po a { color: var(--accent); }
@media (min-width: 761px) { .br-lb-art { position: sticky; top: 0; } }
.br-lb-close { position: absolute; top: 8px; right: 12px; background: none; border: none; color: var(--text-dim); font-size: 1.7rem; line-height: 1; cursor: pointer; z-index: 3; }
.br-lb-close:hover { color: var(--accent); }
/* On a phone, `vh` is the height with the address bar hidden, so a panel sized in vh is taller than what is showing and, centred, its top (where the
   X is) slid up under the address bar: the sizes above have a `dvh` version (the height actually showing) after the `vh` one for older browsers. And
   the X is a round button pinned to the top corner of the screen instead of the top of a panel that scrolls, so it is always there to tap. */
@media (max-width: 760px) {
  .br-lb-close { position: fixed; top: calc(env(safe-area-inset-top, 0px) + 10px); right: 12px; width: 42px; height: 42px; border-radius: 50%; z-index: 5;
    display: flex; align-items: center; justify-content: center; background: rgba(0,0,0,0.65); border: 1px solid var(--card-border); color: var(--text); font-size: 1.7rem; }
}
/* price history: the chart, the change chips, the Insights panel */
.ph { position: relative; }
.ph svg { display: block; width: 100%; height: auto; overflow: visible; }
.ph .ph-line { fill: none; stroke: var(--accent); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.ph .ph-area { fill: var(--accent); opacity: 0.1; }
.ph .ph-grid { stroke: var(--card-border); stroke-width: 1; }
.ph .ph-count { fill: none; stroke: var(--owned); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.ph .ph-countpt { fill: var(--owned); stroke: var(--bg-elevated); stroke-width: 1.5; }
.ph .ph-axr { fill: var(--owned); }
.ph-tip b.ph-countb { color: var(--owned); }
.ph-key { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 0.75rem; color: var(--text-dim); margin: 0 0 4px; }
.ph-key i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; vertical-align: middle; margin-right: 6px; background: var(--accent); }
.ph-key i.n { background: var(--owned); }
.ph .ph-ax { fill: var(--text-dim); font-size: 11px; }
.ph .ph-cur { stroke: var(--text-dim); stroke-width: 1; stroke-dasharray: 3 3; }
.ph .ph-dot { fill: var(--accent); stroke: var(--bg-elevated); stroke-width: 2; }
.ph .ph-paid { stroke: var(--owned); stroke-width: 1.5; stroke-dasharray: 5 4; opacity: 0.85; }
.ph .ph-paidtx { fill: var(--owned); font-size: 10px; }
.ph .ph-addln { stroke: var(--text-dim); stroke-width: 1; stroke-dasharray: 2 3; }
.ph .ph-addpt { fill: var(--owned); stroke: var(--bg-elevated); stroke-width: 2; }
.ph-lots { margin: 8px 0 0; padding: 0; list-style: none; font-size: 0.8rem; color: var(--text-dim); }
.ph-lots li { padding: 1px 0; } .ph-lots b { color: var(--text); font-weight: 600; }
.ph-tip { position: absolute; top: 0; pointer-events: none; color: #fff; background: rgba(0,0,0,0.85); border: 1px solid var(--card-border); border-radius: 8px; padding: 3px 8px; font-size: 0.78rem; white-space: nowrap; display: none; z-index: 2; }
.ph-tip b { color: var(--accent); font-variant-numeric: tabular-nums; }
.chg { font-variant-numeric: tabular-nums; font-weight: 600; }
.chg.up { color: var(--owned); } .chg.dn { color: #ff8a7a; } .chg.flat { color: var(--text-dim); }
.ph-info { cursor: help; color: var(--text-dim); font-size: 0.85em; margin-left: 4px; font-family: var(--sans, inherit); font-weight: 400; font-style: normal; text-transform: none; }
.ph-info:hover { color: var(--accent); }
.ph-chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 10px; }
.ph-chip { background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 10px; padding: 6px 12px; font-size: 0.85rem; }
.ph-chip small { display: block; color: var(--text-dim); font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.06em; }
.ph-movers { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 14px; }
.ph-movers h3 { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-dim); margin: 0 0 6px; font-weight: 600; }
.ph-movers a { display: flex; justify-content: space-between; gap: 10px; padding: 3px 0; font-size: 0.88rem; color: var(--text); text-decoration: none; cursor: pointer; }
.ph-movers a:hover span:first-child { color: var(--accent); }
""" + JOB_PROGRESS_CSS + """.br-hist { margin-top: 16px; }
@media (max-width: 700px) { .ph-movers { grid-template-columns: 1fr; } }
.br-lb-nav { position: fixed; top: 50%; transform: translateY(-50%); width: 44px; height: 64px; border-radius: 12px; border: 1px solid var(--card-border); background: rgba(0,0,0,0.55); color: #fff; font-size: 1.8rem; cursor: pointer; z-index: 351; }
.br-lb-nav:hover { color: var(--accent); border-color: var(--accent); }
.br-lb-nav.prev { left: 14px; } .br-lb-nav.next { right: 14px; }
"""

CARDBOX_HTML = """  <div class="br-lb" id="br-lb" role="dialog" aria-modal="true" aria-label="Card">
    <button type="button" class="br-lb-nav prev" id="br-lb-prev" aria-label="Previous card">&lsaquo;</button>
    <button type="button" class="br-lb-nav next" id="br-lb-next" aria-label="Next card">&rsaquo;</button>
    <div class="br-lb-panel">
      <button type="button" class="br-lb-close" id="br-lb-close" aria-label="Close">&times;</button>
      <div class="br-lb-art"><div class="br-tilt" id="br-tilt"><img id="br-lb-img" alt=""><div class="br-glare"></div><div class="br-surge"><i></i><i></i><i></i></div></div><button type="button" class="flip" id="br-lb-flip" title="Show the other face" hidden>&#8635;</button></div>
      <div class="br-lb-info" id="br-lb-info"></div>
    </div>
  </div>
"""

CARDBOX_CHART_JS = r"""const chgTxt = (v) => (v > 0 ? '+' : (v < 0 ? '\u2212' : '')) + money(Math.abs(v));
const chgCls = (v) => v > 0.004 ? 'up' : (v < -0.004 ? 'dn' : 'flat');
const chgHtml = (v) => v == null ? '<span class="chg flat">\u2014</span>' : '<span class="chg ' + chgCls(v) + '">' + chgTxt(v) + '</span>';
// A line chart of dated values with a hover readout. phChart returns the markup; phWire(el, dates, vals, W, H, marks) makes it respond to the pointer.
// marks (optional): { paid: [prices you paid], added: [dates you added copies] } -- a dashed line per price paid, a flag where a copy was added.
// The collection's chart passes { counts: [cards by each day], added: [cards each day brought], onPick(i) } instead: a second line with
// its own axis on the right, a dot on each day that brought cards, and a click on such a day calls onPick.
function phGeom(dates, vals, W, H, marks) {
  W = W || 640; H = H || 180;
  const counts = (marks && marks.counts && marks.counts.length === vals.length) ? marks.counts : null;
  const n = vals.length, L = W < 400 ? 40 : 52, R = counts ? 46 : 10, T = 14, B = 22;
  const lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
  // every price you paid gets its line, even one far from the price range or from before the chart starts (the chart widens to hold it)
  const paid = (marks && marks.paid) || [];
  const all = vals.concat(paid), lo2 = Math.min.apply(null, all), hi2 = Math.max.apply(null, all);
  const span = (hi2 - lo2) || Math.max(hi2 * 0.1, 0.01), y0 = Math.max(0, lo2 - span * 0.1), y1 = hi2 + span * 0.1;
  const g = { W, H, n, L, R, T, B, y0, y1, paid, counts,
    X: (i) => L + (W - L - R) * i / (n - 1), Y: (v) => T + (H - T - B) * (1 - (v - y0) / (y1 - y0)) };
  if (counts) {
    const clo = Math.min.apply(null, counts), chi = Math.max.apply(null, counts), cs = (chi - clo) || Math.max(chi * 0.1, 1);
    g.c0 = Math.max(0, clo - cs * 0.1); g.c1 = chi + cs * 0.1;
    g.C = (v) => T + (H - T - B) * (1 - (v - g.c0) / (g.c1 - g.c0));
    // the day a pointer at x means: a day that brought cards if one is close by (a day is only a few pixels wide), else the nearest
    g.pick = (fx) => {
      const at = Math.max(0, Math.min(n - 1, Math.round((fx - L) / (W - L - R) * (n - 1))));
      let best = at, gap = 7;
      (marks.added || []).forEach((k, i) => { if (k > 0 && Math.abs(g.X(i) - fx) < gap) { best = i; gap = Math.abs(g.X(i) - fx); } });
      return best;
    };
  }
  return g;
}
function phChart(dates, vals, W, H, marks) {
  if (vals.length < 2) return '<div class="ins-empty" style="padding:14px;">Not enough days of history yet.</div>';
  const g = phGeom(dates, vals, W, H, marks), n = g.n;
  const pts = vals.map((v, i) => g.X(i).toFixed(1) + ',' + g.Y(v).toFixed(1));
  const lab = (v) => '$' + (v >= 100 ? Math.round(v).toLocaleString() : v.toFixed(2));
  let grid = '';
  for (let k = 0; k < 3; k++) { const v = g.y0 + (g.y1 - g.y0) * k / 2, y = g.Y(v).toFixed(1); grid += '<line class="ph-grid" x1="' + g.L + '" x2="' + (g.W - g.R) + '" y1="' + y + '" y2="' + y + '"/><text class="ph-ax" x="' + (g.L - 6) + '" y="' + (Number(y) + 4) + '" text-anchor="end">' + lab(v) + '</text>'; }
  const dl = (d) => new Date(d + 'T12:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  let extra = '';
  g.paid.forEach((v) => { const y = g.Y(v).toFixed(1); extra += '<line class="ph-paid" x1="' + g.L + '" x2="' + (g.W - g.R) + '" y1="' + y + '" y2="' + y + '"/><text class="ph-paidtx" x="' + (g.L + 4) + '" y="' + (Number(y) - 4) + '">paid ' + lab(v) + '</text>'; });
  // a flag where a copy was added: on its dashed price-paid line on that day (on the price line itself when there is no line to sit on)
  ((marks && marks.addedInfo) || []).forEach((a) => {
    const i = dates.indexOf(a.date); if (i < 0) return;
    const x = g.X(i).toFixed(1), y = (a.paid != null && g.paid.indexOf(a.paid) >= 0 ? g.Y(a.paid) : g.Y(vals[i])).toFixed(1);
    extra += '<line class="ph-addln" x1="' + x + '" x2="' + x + '" y1="' + y + '" y2="' + (g.H - g.B) + '"/><circle class="ph-addpt" cx="' + x + '" cy="' + y + '" r="4.5"/>';
  });
  let second = '';
  if (g.counts) {
    for (let k = 0; k < 3; k++) { const v = g.c0 + (g.c1 - g.c0) * k / 2; second += '<text class="ph-ax ph-axr" x="' + (g.W - g.R + 6) + '" y="' + (Number(g.C(v).toFixed(1)) + 4) + '">' + Math.round(v).toLocaleString() + '</text>'; }
    second += '<polyline class="ph-count" points="' + g.counts.map((v, i) => g.X(i).toFixed(1) + ',' + g.C(v).toFixed(1)).join(' ') + '"/>';
    (marks.added || []).forEach((k, i) => { if (k > 0) second += '<circle class="ph-countpt" cx="' + g.X(i).toFixed(1) + '" cy="' + g.C(g.counts[i]).toFixed(1) + '" r="2.5"/>'; });
  }
  return '<div class="ph"><svg viewBox="0 0 ' + g.W + ' ' + g.H + '" role="img" aria-label="Price history">' + grid
    + '<path class="ph-area" d="M' + pts[0] + ' L' + pts.join(' L') + ' L' + g.X(n - 1).toFixed(1) + ',' + (g.H - g.B) + ' L' + g.L + ',' + (g.H - g.B) + ' Z"/>'
    + extra + second + '<polyline class="ph-line" points="' + pts.join(' ') + '"/>'
    + '<text class="ph-ax" x="' + g.L + '" y="' + (g.H - 4) + '">' + dl(dates[0]) + '</text><text class="ph-ax" x="' + (g.W - g.R) + '" y="' + (g.H - 4) + '" text-anchor="end">' + dl(dates[n - 1]) + '</text>'
    + '<line class="ph-cur" y1="' + g.T + '" y2="' + (g.H - g.B) + '" style="display:none"/><circle class="ph-dot" r="4" style="display:none"/></svg><div class="ph-tip"></div></div>';
}
function phWire(el, dates, vals, W, H, marks) {
  const box = el.querySelector('.ph'); if (!box || vals.length < 2) return;
  const svg = box.querySelector('svg'), cur = svg.querySelector('.ph-cur'), dot = svg.querySelector('.ph-dot'), tip = box.querySelector('.ph-tip');
  const g = phGeom(dates, vals, W, H, marks);
  const added = {}; ((marks && marks.addedInfo) || []).forEach((a) => { (added[a.date] = added[a.date] || []).push(a); });
  const off = () => { cur.style.display = dot.style.display = tip.style.display = 'none'; };
  box.addEventListener('pointerleave', off);
  const dayAt = (e) => {
    const r = svg.getBoundingClientRect(), fx = (e.clientX - r.left) / r.width * g.W;
    return g.pick ? g.pick(fx) : Math.max(0, Math.min(g.n - 1, Math.round((fx - g.L) / (g.W - g.L - g.R) * (g.n - 1))));
  };
  const brought = (marks && marks.counts && marks.added) || [];
  if (marks && marks.onPick) svg.addEventListener('click', (e) => { const i = dayAt(e); if (brought[i] > 0) { off(); marks.onPick(i); } });
  box.addEventListener('pointermove', (e) => {
    const r = svg.getBoundingClientRect(), i = dayAt(e);
    if (marks && marks.onPick) svg.style.cursor = brought[i] > 0 ? 'pointer' : '';
    const x = g.X(i), y = g.Y(vals[i]);
    cur.setAttribute('x1', x); cur.setAttribute('x2', x); dot.setAttribute('cx', x); dot.setAttribute('cy', y);
    cur.style.display = dot.style.display = ''; tip.style.display = 'block';  // the tip is display:none in the stylesheet, so '' would leave it hidden
    const when = added[dates[i]];
    tip.innerHTML = new Date(dates[i] + 'T12:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' }) + ' · <b>' + money(vals[i]) + '</b>'
      + (when ? '<br>You added ' + when.map((a) => '×' + a.q + (a.paid != null ? ' (paid ' + money(a.paid) + ' each)' : '')).join(', ') : '')
      + (g.counts ? '<br><b class="ph-countb">' + g.counts[i].toLocaleString() + '</b> cards' + (brought[i] > 0 ? ' · ' + brought[i].toLocaleString() + ' added, click to see them' : '') : '');
    const px = x / g.W * r.width, tw = tip.offsetWidth;
    tip.style.left = Math.max(0, Math.min(r.width - tw, px - tw / 2)) + 'px';
  });
}
"""

CARDBOX_LIGHTBOX_JS = r"""// A surge foil's bands in the lightbox. On their own they slide at their own speeds; wiggle the card and the pointer moves
// them instead: right or down plays them forward, left or up backward, and a moment after the pointer stops they carry on.
const SG = { phase: [0, 0.37, 0.71], auto: [1 / 8, 1 / 13, -1 / 19], gain: [1, 0.8, -1.2], range: [80, 100, 70], last: 0, moved: -1e9, raf: 0 };
function sgDraw() {
  brEl('br-tilt').querySelectorAll('.br-surge > i').forEach((el, k) => el.style.setProperty('--o', (((SG.phase[k] % 1) + 1) % 1 * SG.range[k]).toFixed(2) + '%'));
}
function sgTick(now) {
  SG.raf = 0;
  if (!brEl('br-lb').classList.contains('show') || !brEl('br-tilt').classList.contains('surge')) return;  // closed, or another printing
  const dt = Math.min(0.1, (now - SG.last) / 1000); SG.last = now;
  const hands = Math.min(1, Math.max(0, (now - SG.moved - 150) / 450));  // 0 while it is being moved, easing back to 1
  SG.phase = SG.phase.map((p, k) => p + SG.auto[k] * dt * hands);
  sgDraw(); SG.raf = requestAnimationFrame(sgTick);
}
function sgStart() { if (noMotion || SG.raf) { return; } SG.last = performance.now(); SG.raf = requestAnimationFrame(sgTick); }
function sgWiggle(travel) { SG.moved = performance.now(); SG.phase = SG.phase.map((p, k) => p + travel * 0.35 * SG.gain[k]); sgDraw(); }
// the card follows the pointer like it is held in a hand: tilt, a sliding shadow and a moving glare
const lbArt = brEl('br-lb').querySelector('.br-lb-art'), lbTilt = brEl('br-tilt');
const noMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
let sgPrev = null;  // where the pointer was last, to know which way it moved
lbArt.addEventListener('pointermove', (e) => {
  if (noMotion || e.pointerType === 'touch') return;  // a finger dragging across the card is not "holding it in the hand": it only made it tilt and stick
  const r = lbArt.getBoundingClientRect();
  const nx = Math.max(-1, Math.min(1, (e.clientX - r.left) / r.width * 2 - 1)), ny = Math.max(-1, Math.min(1, (e.clientY - r.top) / r.height * 2 - 1));
  lbTilt.classList.add('live');
  const st = lbTilt.style;
  if (lbTilt.classList.contains('surge')) { if (sgPrev) sgWiggle((nx - sgPrev[0]) + 0.7 * (ny - sgPrev[1])); sgPrev = [nx, ny]; }
  st.setProperty('--ry', (nx * 10).toFixed(2) + 'deg'); st.setProperty('--rx', (-ny * 10).toFixed(2) + 'deg'); st.setProperty('--sc', '1.02');
  st.setProperty('--sh', (-nx * 22).toFixed(1) + 'px ' + (-ny * 22 + 14).toFixed(1) + 'px 38px rgba(0,0,0,0.65)');
  st.setProperty('--gx', ((nx + 1) * 50).toFixed(1) + '%'); st.setProperty('--gy', ((ny + 1) * 50).toFixed(1) + '%'); st.setProperty('--go', '1');
});
lbArt.addEventListener('pointerleave', () => {
  sgPrev = null;
  lbTilt.classList.remove('live');
  ['--rx', '--ry', '--sc', '--sh', '--go'].forEach((k) => lbTilt.style.removeProperty(k));
});

// ---- printings you don't own, with what they cost: asked for when the section is opened, and it stays open until closed ----
const OP = { open: false, all: false, cache: {}, timer: 0, first: 20 };
try { OP.open = localStorage.getItem('brewlist-other-printings') === '1'; } catch (e) {}
const opServed = location.protocol.indexOf('http') === 0;   // a report opened from a file has no app to ask
const opLow = (left) => Math.min(...left.map(([, p]) => (p == null ? Infinity : p)));
// the printings (and finishes) of this card you don't have, cheapest first
function opRows(c, data) {
  const own = {};
  if (c.qty > 0) (c.pr || []).forEach((x) => { (own[x.id] || (own[x.id] = new Set())).add(String(x.f)); });
  return data.printings.map((x) => ({ x, left: Object.entries(x.prices).filter(([f]) => !(own[x.id] && own[x.id].has(f))).sort() }))
    .filter((r) => r.left.length).sort((a, b) => (opLow(a.left) - opLow(b.left)) || b.x.year.localeCompare(a.x.year));
}
function opRow(r) {
  const x = r.x, on = LB.alt && LB.alt.id === x.id;
  const price = ([f, p]) => (f === '0' ? '' : '&#10022; ') + (p == null ? '—' : money(p));
  return '<div class="br-pr br-po' + (on ? ' on' : '') + '" data-o="' + esc(x.id) + '" role="button" tabindex="0">'
    + '<img loading="lazy" alt="" src="' + smallImg(x.id) + '">'
    + '<span class="nm">' + esc(x.set_name || x.set) + (x.surge && r.left.some(([f]) => f === '1') ? '<span class="tag">&#10022; Surge foil</span>' : '') + '</span>'
    + '<span class="px">' + price(r.left[0]) + r.left.slice(1).map((l) => '<small>' + price(l) + '</small>').join('') + '</span>'
    + '<span class="sub">' + esc(x.set) + ' #' + esc(x.n) + ' · ' + esc(x.year) + (x.url ? ' · <a href="' + esc(x.url) + '" target="_blank" rel="noopener noreferrer">TCGplayer ↗</a>' : '') + '</span></div>';
}
function opHtml(c) {
  if (!opServed) return '';
  let h = '<button type="button" class="br-optoggle" aria-expanded="' + OP.open + '">' + (OP.open ? '&#9662;' : '&#9656;') + ' ' + (c.qty > 0 ? 'Printings you don’t own' : 'All printings') + ' and their prices</button>';
  if (OP.open) {
    const data = OP.cache[c.name];
    if (!data) h += '<p class="ph-note">Looking up the printings…</p><div class="load-bar ind"><i></i></div>';
    else if (data.error) h += '<p class="ph-note">' + esc(data.error) + '</p>';
    else {
      const rows = opRows(c, data), shown = OP.all ? rows : rows.slice(0, OP.first);
      h += '<p class="ph-note">' + (rows.length ? rows.length + ' printing' + (rows.length === 1 ? '' : 's') + ', cheapest first. TCGplayer market price, from Scryfall; &#10022; is foil.' : 'You own every printing of this card.')
        + (data.more ? ' The ' + data.more + ' oldest are not listed.' : '') + '</p>' + shown.map(opRow).join('')
        + (rows.length > shown.length ? '<button type="button" class="br-optoggle br-opall">Show all ' + rows.length + '</button>' : '');
    }
  }
  return '<div class="br-other">' + h + '</div>';
}
// a short wait first, so arrowing through cards does not ask about each one passed
function opLoad(c) {
  clearTimeout(OP.timer);
  if (!opServed || !OP.open || OP.cache[c.name]) return;
  OP.timer = setTimeout(() => {
    fetch('/cards/printings?name=' + encodeURIComponent(c.name)).then((r) => r.json()).catch(() => ({ error: 'Couldn’t reach the app.' })).then((d) => {
      OP.cache[c.name] = d.printings ? d : { error: d.error || 'Couldn’t look up the printings.' };
      const now = (LB.list || [])[LB.i];
      if (brEl('br-lb').classList.contains('show') && now && now.name === c.name) lbRender();
      if (OP.cache[c.name].error) setTimeout(() => { delete OP.cache[c.name]; }, 4000);      // ask again next time
    });
  }, 300);
}

// ---- click a card: a lightbox with every printing of it you own ----
const LB = { i: -1, p: 0, face: 'front', list: [], alt: null };  // alt: a printing you don't own, picked to look at  // list: the cards the lightbox steps through (Browse's listing, or a list of movers)
const finishName = (f) => f === 2 ? 'Etched' : (f === 1 ? 'Foil' : 'Nonfoil');
function lbRender() {
  const c = (LB.list || [])[LB.i]; if (!c) return;
  const pr = c.pr && c.pr.length ? c.pr : [{ id: c.id, set: (c.sets || [])[0] || '', n: '', f: c.foil ? 1 : 0, q: c.qty, p: c.each }];
  if (LB.p >= pr.length) LB.p = 0;
  const alt = LB.alt;
  const cur = alt ? { id: alt.id, f: alt.f } : pr[LB.p];
  const img = brEl('br-lb-img');
  img.src = cardImg(cur.id, LB.face); img.alt = c.name;
  brEl('br-tilt').classList.toggle('holo', cur.f > 0);
  const isSurge = cur.f > 0 && (BR.surge.has(cur.id) || !!(alt && alt.surge));
  brEl('br-tilt').classList.toggle('surge', isSurge);
  if (isSurge) { sgDraw(); sgStart(); }
  const canFlip = FLIPS.includes(c.layout);
  brEl('br-lb-flip').hidden = !canFlip;
  const names = (BR.data && BR.data.set_names) || {};
  const total = c.value != null ? '<b>' + money(c.value) + '</b>' : '<b>no price</b>';
  const have = c.qty > 0;   // a page can show a card the collection doesn't hold (the Legalizer's cards to buy)
  brEl('br-lb-info').innerHTML = '<h3>' + esc(c.name) + '</h3><div class="ty">' + esc(c.type_line || '') + '</div>'
    + (c.rank ? '<div class="ty">EDHREC popularity rank #' + fmt(c.rank) + '</div>' : '')
    + (have ? '<div class="sum">' + c.qty + (c.qty === 1 ? ' copy' : ' copies') + ' · ' + total + (c.unpriced ? ' <span class="ty">(' + c.unpriced + ' unpriced)</span>' : '') + '</div>' : '<div class="sum">Not in your collection</div>')
    + (typeof lbExtra === 'function' ? lbExtra(c) : '')
    + (have ? '<h4>' + (pr.length > 1 ? 'Your ' + pr.length + ' printings' : 'Your printing') + '</h4>' : '')
    + (have ? pr : []).map((x, k) => '<button type="button" class="br-pr' + (!alt && k === LB.p ? ' on' : '') + '" data-k="' + k + '">'
      + '<img loading="lazy" alt="" src="' + smallImg(x.id) + '">'
      + '<span class="nm">' + esc(names[x.set] || x.set || 'Unknown set') + (x.f ? (BR.surge.has(x.id) || x.f === 2 ? '<span class="tag">&#10022; ' + (BR.surge.has(x.id) ? 'Surge foil' : finishName(x.f)) + '</span>' : '<span class="star" title="Foil">&#10022;</span>') : '') + '</span>'
      + '<span class="px">' + (x.p != null ? money(x.p * x.q) + (x.q > 1 ? '<small>' + money(x.p) + ' each</small>' : '') : '—') + '</span>'
      + '<span class="sub">' + esc(x.set) + (x.n ? ' #' + esc(x.n) : '') + ' · ×' + x.q + '</span></button>').join('')
    // yours first, with their history; the printings you don't have come after (the history stays put while one of those is picked)
    + (have ? '<div class="br-hist"><h4>Price history' + (alt ? ' of your ' + esc(pr[LB.p].set) + ' copy ' : ' ') + PRICE_INFO + '</h4><div id="br-lb-hist"></div></div>' : '')
    + opHtml(c);
  opLoad(c);
  if (have) lbHist(pr[LB.p]);
  const many = (LB.list || []).length > 1;
  brEl('br-lb-prev').style.display = brEl('br-lb-next').style.display = many ? '' : 'none';
}
const histCache = {};
function lbHist(cur) {
  const box = brEl('br-lb-hist'); if (!box) return;
  if (!(BR.data && BR.data.has_history)) { box.innerHTML = '<p class="ph-note" style="margin:0;">No price history yet. Get it on the Insights tab (\u201cValue over time\u201d).</p>'; return; }
  const key = cur.id + ':' + cur.f;
  const show = (d) => {
    if (brEl('br-lb-hist') !== box) return;  // the lightbox moved on to another card
    if (!d.dates.length) { box.innerHTML = '<p class="ph-note" style="margin:0;">No history for this printing yet (it appears after the next database refresh).</p>'; return; }
    const first = d.prices[0], last = d.prices[d.prices.length - 1];
    const dl = (iso) => new Date(iso + 'T12:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
    // When you added copies and what you paid (the purchase price and date in your ManaBox export)
    const lots = (cur.l || []).map((l) => ({ q: l[0], paid: l[1], date: l[2] })).sort((x, y) => (x.date || '').localeCompare(y.date || ''));
    const paidVals = [...new Set(lots.filter((l) => l.paid != null).map((l) => l.paid))].slice(0, 3);
    const inRange = lots.filter((l) => l.date && d.dates.indexOf(l.date) >= 0);
    const marks = { paid: paidVals, added: inRange.map((l) => l.date), addedInfo: inRange };
    const priced = lots.filter((l) => l.paid != null);
    const gain = priced.reduce((t, l) => t + l.q * (last - l.paid), 0), cost = priced.reduce((t, l) => t + l.q * l.paid, 0);
    const lotLine = (l) => 'Added <b>' + (l.date ? new Date(l.date + 'T12:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' }) : 'on an unknown date') + '</b> · ×' + l.q
      + (l.paid != null ? ' · paid ' + money(l.paid) + (l.q > 1 ? ' each' : '') : ' · no price recorded')
      + (l.date && d.dates.indexOf(l.date) < 0 ? (l.date < d.dates[0] ? ' <span title="The chart starts at the set’s release or the first day of history">(before this chart starts)</span>' : '') : '');
    box.innerHTML = '<div class="ph-chips"><span class="ph-chip"><small>Latest, ' + dl(d.dates[d.dates.length - 1]) + '</small>' + money(last) + '</span><span class="ph-chip"><small>Over ' + d.dates.length + ' days</small>' + chgHtml(last - first) + '</span>'
      + (priced.length ? '<span class="ph-chip" title="Market value now against the purchase price in your export (' + money(cost) + ' for ' + priced.reduce((t, l) => t + l.q, 0) + ' copies)"><small>Vs. what you paid</small>' + chgHtml(gain) + '</span>' : '') + '</div>'
      + phChart(d.dates, d.prices, 260, 130, marks)
      + (lots.length ? '<ul class="ph-lots">' + lots.slice(0, 5).map((l) => '<li>' + lotLine(l) + '</li>').join('') + (lots.length > 5 ? '<li>+ ' + (lots.length - 5) + ' more</li>' : '') + '</ul>' : '');
    phWire(box, d.dates, d.prices, 260, 130, marks);
  };
  if (histCache[key]) { show(histCache[key]); return; }
  box.innerHTML = '<p class="ph-note" style="margin:0;">Loading\u2026</p><div class="load-bar ind"><i></i></div>';
  fetch('/collection/history/card?id=' + encodeURIComponent(cur.id) + '&f=' + cur.f + '&s=' + encodeURIComponent(cur.set || '')).then((r) => r.json()).then((d) => { histCache[key] = d; show(d); }).catch(() => { box.innerHTML = ''; });
}
function lbOpen(i, list) {
  LB.list = list || BR.rows || [];
  hideZoom(); LB.i = i; LB.p = lbStart(); LB.alt = null; OP.all = false; LB.face = 'front'; brEl('br-lb').classList.add('show'); document.body.style.overflow = 'hidden'; lbRender(); }
"""

CARDBOX_LIGHTBOX_END_JS = r"""function lbClose() { brEl('br-lb').classList.remove('show'); document.body.style.overflow = ''; LB.i = -1; }
function lbStep(d) { const n = (LB.list || []).length; if (!n) return; LB.i = (LB.i + d + n) % n; LB.p = lbStart(); LB.alt = null; OP.all = false; LB.face = 'front'; lbRender(); }
brEl('br-lb').addEventListener('click', (e) => { if (e.target === brEl('br-lb')) lbClose(); });
brEl('br-lb-close').addEventListener('click', lbClose);
brEl('br-lb-prev').addEventListener('click', () => lbStep(-1));
brEl('br-lb-next').addEventListener('click', () => lbStep(1));
brEl('br-lb-flip').addEventListener('click', () => { LB.face = LB.face === 'back' ? 'front' : 'back'; lbRender(); });
function opPick(row) {
  const c = LB.list[LB.i], data = OP.cache[c.name], found = data && opRows(c, data).find((r) => r.x.id === row.dataset.o);
  if (!found) return;
  LB.alt = { id: found.x.id, surge: found.x.surge, f: Number(found.left[0][0]) }; LB.face = 'front'; lbRender();
  if (window.matchMedia('(max-width: 760px)').matches) brEl('br-lb').querySelector('.br-lb-panel').scrollTo({ top: 0, behavior: 'smooth' });   // the picture is above the list on a phone
}
brEl('br-lb-info').addEventListener('click', (e) => {
  if (e.target.closest('a')) return;
  if (e.target.closest('.br-opall')) { OP.all = true; lbRender(); return; }
  if (e.target.closest('.br-optoggle')) {
    OP.open = !OP.open; LB.alt = null;
    try { localStorage.setItem('brewlist-other-printings', OP.open ? '1' : '0'); } catch (err) {}
    lbRender(); return;
  }
  const other = e.target.closest('[data-o]'); if (other) { opPick(other); return; }
  const b = e.target.closest('.br-pr'); if (b) { LB.p = Number(b.dataset.k); LB.alt = null; LB.face = 'front'; lbRender(); }
});
brEl('br-lb-info').addEventListener('keydown', (e) => { const other = e.target.closest('[data-o]'); if (other && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); opPick(other); } });
document.addEventListener('keydown', (e) => {
  if (!brEl('br-lb').classList.contains('show')) return;
  if (e.key === 'Escape') lbClose(); else if (e.key === 'ArrowLeft') lbStep(-1); else if (e.key === 'ArrowRight') lbStep(1);
});
"""
