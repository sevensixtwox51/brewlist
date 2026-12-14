"""The Collection Insights page (/collection): where your collection is deep and where it's thin.

Pure presentation for collection_insights.py's numbers. app.py supplies the shared page shell (style, header, footer,
scripts) so this module doesn't import it; the page fetches /collection/data once it has loaded.
"""

from .landscape import LANDSCAPE_CSS, LANDSCAPE_JS
from .clearable import CLEARABLE_CSS, CLEARABLE_JS
from .searchsyntax import SEARCH_SYNTAX_CSS, SEARCH_SYNTAX_JS

COLLECTION_STYLE = LANDSCAPE_CSS + CLEARABLE_CSS + SEARCH_SYNTAX_CSS + """
.stat-tiles { display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:10px; margin:0 0 18px; }
.stat-tile { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:10px; padding:12px 14px 13px; min-width:0; }
.stat-value { font-family:var(--serif); font-size:2rem; font-weight:600; line-height:1.05; color:var(--accent); font-variant-numeric:tabular-nums; }
.stat-label { margin-top:5px; font-size:0.7rem; text-transform:uppercase; letter-spacing:0.07em; color:var(--text-dim); }
.stat-sub { margin-top:2px; font-size:0.74rem; color:var(--text-dim); line-height:1.3; }
.ins-back { margin: 8px 0 16px; }
.ins-loading { color: var(--text-dim); padding: 40px 0; text-align: center; }
.ins-section { margin-bottom: 22px; }
.cov-fam { border-top: 1px solid var(--card-border); padding: 6px 0; font-size: 0.85rem; }
.cov-fam summary { cursor: pointer; }
.cov-fam .ins-tribes { margin: 8px 0 4px; }
.ins-section h2 { font-family: var(--serif); font-weight: 600; font-size: 1.35rem; color: var(--accent); margin: 0 0 4px; }
.ins-section .ins-sub { color: var(--text-dim); font-size: 0.85rem; margin: 0 0 12px; max-width: 70ch; }
.ins-colorbar { display: flex; height: 34px; border-radius: 9px; overflow: hidden; border: 1px solid var(--card-border); }
.ins-colorbar > div { display: flex; align-items: center; justify-content: center; min-width: 2px; font-size: 0.78rem; font-weight: 700; color: #1b1712; }
.ins-legend { display: flex; flex-wrap: wrap; gap: 8px 18px; margin-top: 10px; font-size: 0.85rem; color: var(--text-dim); }
.ins-legend span { display: inline-flex; align-items: center; gap: 6px; }
.ins-legend img { width: 18px; height: 18px; }
.ins-legend b { color: var(--text); font-variant-numeric: tabular-nums; }
.ins-chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 12px; align-items: center; }
.ins-chips .lbl { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-dim); margin-right: 4px; }
.ins-chip { padding: 3px 10px; border-radius: 999px; border: 1px solid var(--card-border); font-size: 0.82rem; background: var(--bg); }
.ins-chip.bad { border-color: color-mix(in srgb, var(--missing) 60%, var(--card-border)); color: var(--missing); }
.ins-chip.good { border-color: color-mix(in srgb, var(--owned) 55%, var(--card-border)); color: var(--owned); }
.ins-table-wrap { overflow-x: auto; }
table.ins-grid { border-collapse: separate; border-spacing: 4px; width: 100%; min-width: 640px; table-layout: fixed; }
.ins-grid th.role { width: 225px; }
.ins-grid th { font-weight: 600; font-size: 0.8rem; color: var(--text-dim); text-align: center; padding: 2px 4px 6px; }
.ins-grid th img { width: 20px; height: 20px; display: block; margin: 0 auto 2px; }
.ins-grid th.role { text-align: left; color: var(--text); font-size: 0.9rem; white-space: nowrap; padding-right: 10px; }
.ins-grid th.role small { color: var(--text-dim); font-weight: 400; margin-left: 4px; }
.ins-grid td { text-align: center; padding: 9px 4px; border-radius: 7px; background: var(--bg); border: 1px solid var(--card-border);
  font-variant-numeric: tabular-nums; font-weight: 600; font-size: 0.95rem; cursor: default; }
.ins-grid td .pc { font-weight: 400; font-size: 0.68rem; color: var(--text-dim); margin-top: 1px; }
.ins-grid td[style*="color"] .pc { color: inherit; opacity: 0.8; }
.ins-mode { display: inline-flex; align-items: center; gap: 0; margin: 0 0 12px; font-size: 0.82rem; color: var(--text-dim); }
.ins-mode span { margin-right: 10px; }
.ins-mode button { background: var(--bg); color: var(--text-dim); border: 1px solid var(--card-border); padding: 5px 12px; cursor: pointer; font: inherit; }
.ins-mode button:first-of-type { border-radius: 8px 0 0 8px; }
.ins-mode button:last-of-type { border-radius: 0 8px 8px 0; border-left: none; }
.ins-mode button.on { color: var(--accent); border-color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, var(--bg)); }
.ins-key .ins-scale i { display: inline-block; width: 110px; height: 10px; border-radius: 5px; vertical-align: -1px; border: none; margin: 0; background: linear-gradient(90deg, hsl(2 52% 36%), hsl(48 52% 36%), hsl(132 52% 36%)); }
.ins-key { display: flex; gap: 14px; flex-wrap: wrap; margin-top: 10px; font-size: 0.78rem; color: var(--text-dim); }
.ins-key i { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; border: 1px solid var(--card-border); }
.ins-theme { display: grid; grid-template-columns: minmax(150px, 230px) 1fr 150px; gap: 12px; align-items: center; padding: 7px 0; border-bottom: 1px solid var(--card-border); }
.ins-theme:last-child { border-bottom: none; }
.ins-theme .nm { font-weight: 600; }
.ins-theme .nm small { display: block; color: var(--text-dim); font-weight: 400; font-size: 0.75rem; }
.ins-meter { position: relative; height: 12px; border-radius: 6px; background: var(--bg); border: 1px solid var(--card-border); overflow: visible; }
.ins-meter .fill { height: 100%; border-radius: 6px; background: var(--accent); }
.ins-meter .mid { position: absolute; top: -3px; bottom: -3px; width: 2px; background: var(--text-dim); opacity: 0.7; }
.ins-theme.deep .fill { background: var(--owned); }
.ins-theme.thin .fill { background: var(--missing); }
.ins-pill { justify-self: end; font-size: 0.72rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; padding: 3px 10px; border-radius: 999px; border: 1px solid var(--card-border); color: var(--text-dim); }
.ins-theme.deep .ins-pill { color: var(--owned); border-color: color-mix(in srgb, var(--owned) 55%, var(--card-border)); }
.ins-theme.thin .ins-pill { color: var(--missing); border-color: color-mix(in srgb, var(--missing) 55%, var(--card-border)); }
.ins-two { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
.ins-bars .row { display: grid; grid-template-columns: 110px 1fr 80px; gap: 10px; align-items: center; margin: 5px 0; font-size: 0.88rem; }
.ins-bars .bar { height: 12px; border-radius: 6px; background: var(--accent); min-width: 2px; }
.ins-bars .num { text-align: right; color: var(--text-dim); font-variant-numeric: tabular-nums; }
.ins-curve { display: flex; align-items: flex-end; gap: 8px; min-height: 140px; flex: 1; margin-top: 6px; }
.ins-curve-card { display: flex; flex-direction: column; }
.ins-curve .col { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; font-size: 0.78rem; color: var(--text-dim); }
.ins-curve .col .bar { width: 100%; background: var(--accent); border-radius: 5px 5px 0 0; min-height: 2px; display: flex; flex-direction: column-reverse; overflow: hidden; }
.ins-curve .col .bar .seg { min-height: 1px; }
.ins-curve .col b { color: var(--text); font-weight: 600; font-variant-numeric: tabular-nums; margin-bottom: 3px; }
.ins-tribes { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
.ins-note { color: var(--text-dim); font-size: 0.78rem; margin-top: 18px; max-width: 80ch; }
[data-key] { cursor: pointer; }
.ins-grid td[data-key]:hover, .ins-chip[data-key]:hover { border-color: var(--accent); filter: brightness(1.25); }
.ins-theme[data-key]:hover .nm { color: var(--accent); }
.ins-bars .row[data-key]:hover > span:first-child, .ins-curve .col[data-key]:hover { color: var(--accent); }
.ins-colorbar > div[data-key]:hover, .ins-legend span[data-key]:hover { filter: brightness(1.15); }
.ins-legend span[data-key]:hover { color: var(--accent); }
.ins-modal { display: none; position: fixed; inset: 0; z-index: 300; background: rgba(8, 6, 4, 0.78); align-items: flex-start; justify-content: center; padding: 0 16px 4vh; overflow-y: auto; }
.ins-modal.show { display: flex; }
.ins-modal-panel { background: var(--bg-elevated); border: 1px solid var(--card-border); border-radius: 14px; width: min(1100px, 100%); box-shadow: var(--shadow); margin-top: 4vh; }  /* the gap is the panel's margin, not the scroller's padding, so the sticky header sits flush at the top and nothing scrolls past above it */
.ins-modal-head { display: flex; align-items: center; gap: 12px; padding: 14px 18px; border-bottom: 1px solid var(--card-border); position: sticky; top: 0; background: var(--bg-elevated); border-radius: 14px 14px 0 0; z-index: 2; }
.ins-modal-head h3 { font-family: var(--serif); font-weight: 600; font-size: 1.3rem; color: var(--accent); margin: 0; flex: 1; }
.ins-modal-head .count { color: var(--text-dim); font-size: 0.85rem; white-space: nowrap; }
.ins-modal-head input { width: 190px; margin: 0; padding: 6px 10px; }
.ins-modal-close { background: none; border: none; color: var(--text-dim); font-size: 1.6rem; line-height: 1; cursor: pointer; }
.ins-modal-close:hover { color: var(--accent); }
.ins-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 14px; padding: 16px 18px 20px; }
.ins-card { position: relative; min-width: 0; }
.ins-card img { width: 100%; aspect-ratio: 5 / 7; border-radius: 6.5%; background: var(--bg); display: block; box-shadow: 0 2px 10px rgba(0,0,0,0.5); }
.ins-card .nm { font-size: 0.8rem; font-weight: 600; margin-top: 6px; line-height: 1.2; }
.ins-card.own { cursor: pointer; }
.ins-card.own:hover .nm { color: var(--accent); }
.ins-card .ty { font-size: 0.7rem; color: var(--text-dim); line-height: 1.25; }
.ins-card .pic { position: relative; }
.ins-card .qty { position: absolute; bottom: 6px; left: 50%; transform: translateX(-50%); background: rgba(0,0,0,0.78); color: var(--accent); font-weight: 700; font-size: 0.75rem; padding: 1px 7px; border-radius: 999px; }
#ins-tip { position: fixed; z-index: 400; display: none; pointer-events: none; max-width: 470px; padding: 10px 12px 11px; background: var(--bg-elevated); border: 1px solid var(--accent);
  border-radius: 10px; box-shadow: 0 8px 28px rgba(0,0,0,0.6); font-size: 0.82rem; line-height: 1.35; }
#ins-tip.show { display: block; }
#ins-tip b { color: var(--accent); }
#ins-tip .tt { font-family: var(--serif); font-size: 1.05rem; color: var(--accent); margin-bottom: 2px; }
#ins-tip .foot { color: var(--text-dim); font-size: 0.74rem; margin-top: 7px; }
#ins-tip .thumbs { display: flex; gap: 6px; margin-top: 8px; }
#ins-tip .thumbs img { width: 84px; aspect-ratio: 5 / 7; border-radius: 5px; background: var(--bg); display: block; }
#ins-zoom { position: fixed; z-index: 500; display: none; pointer-events: none; width: 300px; border-radius: 14px; box-shadow: 0 10px 34px rgba(0,0,0,0.75); background: #000; }
#ins-zoom.show { display: block; }
#ins-zoom img { display: block; width: 100%; border-radius: 14px; }
.ins-card[data-id] .img-hover { cursor: zoom-in; }
.ins-empty { padding: 30px 18px; color: var(--text-dim); text-align: center; }
.ins-tabs { display: inline-flex; }
.ins-tabs button { background: var(--bg); color: var(--text-dim); border: 1px solid var(--card-border); padding: 5px 12px; cursor: pointer; font: inherit; font-size: 0.82rem; }
.ins-tabs button:first-child { border-radius: 8px 0 0 8px; }
.ins-tabs button:last-child { border-radius: 0 8px 8px 0; border-left: none; }
.ins-tabs button.on { color: var(--accent); border-color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, var(--bg)); }
.ins-modal-hint { padding: 12px 18px 0; color: var(--text-dim); font-size: 0.8rem; }
.ins-card a.img { display: block; }
.ins-card .flip { position: absolute; top: 6px; right: 6px; z-index: 2; width: 26px; height: 26px; border-radius: 999px; border: 1px solid var(--card-border); background: rgba(0,0,0,0.78); color: var(--text); font-size: 0.95rem; line-height: 1; cursor: pointer; padding: 0; }
.ins-card .flip:hover { color: var(--accent); border-color: var(--accent); }
.ins-card .rank { position: absolute; bottom: 6px; left: 6px; background: rgba(0,0,0,0.78); color: var(--text); font-weight: 600; font-size: 0.7rem; padding: 1px 7px; border-radius: 999px; }
.ins-card .price { display: inline-block; white-space: nowrap; margin-top: 4px; font-size: 0.74rem; font-weight: 600; color: var(--owned); text-decoration: none; border: 1px solid color-mix(in srgb, var(--owned) 50%, var(--card-border)); border-radius: 999px; padding: 1px 8px; }
.ins-card .price:hover { background: color-mix(in srgb, var(--owned) 16%, transparent); }
.ins-view-tabs { display: inline-flex; margin: 0 0 16px 12px; vertical-align: middle; }
.ins-view-tabs button { background: var(--bg); color: var(--text-dim); border: 1px solid var(--card-border); padding: 7px 16px; cursor: pointer; font: inherit; font-size: 0.9rem; }
.ins-view-tabs button:first-child { border-radius: 9px 0 0 9px; }
.ins-view-tabs button:last-child { border-radius: 0 9px 9px 0; border-left: none; }
.ins-view-tabs button.on { color: var(--accent); border-color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, var(--bg)); }
.br-filters { display: flex; flex-wrap: wrap; gap: 8px 10px; align-items: center; margin: 0 0 10px; }
.br-filters input[type=text], .br-filters input[type=number], .br-filters select { margin: 0; padding: 7px 10px; width: auto; }
.br-filters input[type=text] { width: 220px; }
.br-filters input[type=number] { width: 86px; }
.br-filters .br-sep { color: var(--text-dim); font-size: 0.82rem; }
.br-pips { display: inline-flex; align-items: center; gap: 3px; }
.br-pip { width: 30px; height: 30px; padding: 0; border-radius: 50%; border: 2px solid transparent; background: none; cursor: pointer; opacity: 0.45; transition: opacity .12s ease, border-color .12s ease; display: flex; align-items: center; justify-content: center; position: relative; }
.br-pip img { width: 24px; height: 24px; display: block; }
.br-pip:hover { opacity: 0.85; }
.br-pip.on { opacity: 1; border-color: var(--accent); border-style: dashed; }
.br-pip.must { opacity: 1; border-style: solid; border-width: 3px; box-shadow: 0 0 12px 0 var(--accent); }
.br-pip.must::after { content: "\u2713"; position: absolute; top: -6px; right: -6px; width: 15px; height: 15px; border-radius: 50%; background: var(--accent); color: var(--bg); font-size: 0.62rem; font-weight: 700; line-height: 15px; text-align: center; }
.br-check { display: inline-flex; align-items: center; gap: 6px; font-size: 0.85rem; color: var(--text-dim); cursor: pointer; }
.br-check input { margin: 0; }
.br-setwrap { position: relative; }
.br-setpop { display: none; position: absolute; z-index: 60; top: calc(100% + 6px); left: 0; width: 330px; max-width: calc(100vw - 24px); max-height: 380px; background: var(--bg-elevated); border: 1px solid var(--card-border); border-radius: 10px; box-shadow: var(--shadow); padding: 10px; }
.br-setpop.show { display: block; }
.br-setpop input[type=text] { width: 100%; margin: 0 0 8px; box-sizing: border-box; }
.br-setlist { overflow-y: auto; max-height: 280px; }
.br-setlist label { display: flex; align-items: center; gap: 8px; padding: 3px 2px; font-size: 0.84rem; cursor: pointer; }
.br-setlist label small { margin-left: auto; color: var(--text-dim); white-space: nowrap; }
.br-setlist input { margin: 0; }
.br-setactions { display: flex; gap: 8px; margin-top: 8px; }
.br-setactions .btn { flex: 1; margin: 0; text-align: center; justify-content: center; }
.br-summary { margin: 4px 0 14px; }
.br-note { color: var(--text-dim); font-size: 0.78rem; margin: 0 0 14px; max-width: 90ch; }
.br-more { text-align: center; padding: 6px 0 24px; }
table.br-list { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
.br-list th { text-align: left; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--text-dim); padding: 6px 8px; border-bottom: 1px solid var(--card-border); }
.br-list td { padding: 6px 8px; border-bottom: 1px solid var(--card-border); vertical-align: top; }
.br-list .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.br-list tr:hover td { background: color-mix(in srgb, var(--accent) 7%, transparent); }
.br-list .ty { color: var(--text-dim); }
.ins-card .worth { display: block; margin-top: 3px; font-size: 0.74rem; color: var(--owned); font-weight: 600; font-variant-numeric: tabular-nums; }
.ins-card .worth small { color: var(--text-dim); font-weight: 400; }
.br-lb { display: none; position: fixed; inset: 0; z-index: 350; background: rgba(8, 6, 4, 0.86); align-items: center; justify-content: center; padding: 3vh 16px; }
.br-lb.show { display: flex; }
.br-lb-panel { position: relative; display: flex; flex-wrap: nowrap; gap: 32px; align-items: flex-start; width: min(1240px, 100%); max-height: 94vh; overflow: auto; background: var(--bg-elevated); border: 1px solid var(--card-border); border-radius: 16px; padding: 28px 36px; box-shadow: var(--shadow); }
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
.br-lb-art .flip { position: absolute; top: 10px; right: 10px; z-index: 2; width: 32px; height: 32px; border-radius: 999px; border: 1px solid var(--card-border); background: rgba(0,0,0,0.7); color: var(--text); cursor: pointer; font-size: 1rem; }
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
.br-pr .tag { display: inline-block; margin-left: 6px; padding: 0 6px; border-radius: 999px; border: 1px solid var(--accent); color: var(--accent); font-size: 0.68rem; font-weight: 700; }
.br-lb-close { position: absolute; top: 8px; right: 12px; background: none; border: none; color: var(--text-dim); font-size: 1.7rem; line-height: 1; cursor: pointer; z-index: 3; }
.br-lb-close:hover { color: var(--accent); }
/* price history: the chart, the change chips, the Insights panel */
.ph { position: relative; }
.ph svg { display: block; width: 100%; height: auto; overflow: visible; }
.ph .ph-line { fill: none; stroke: var(--accent); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.ph .ph-area { fill: var(--accent); opacity: 0.1; }
.ph .ph-grid { stroke: var(--card-border); stroke-width: 1; }
.ph .ph-ax { fill: var(--text-dim); font-size: 11px; }
.ph .ph-cur { stroke: var(--text-dim); stroke-width: 1; stroke-dasharray: 3 3; }
.ph .ph-dot { fill: var(--accent); stroke: var(--bg-elevated); stroke-width: 2; }
.ph .ph-paid { stroke: var(--owned); stroke-width: 1.5; stroke-dasharray: 5 4; opacity: 0.85; }
.ph .ph-paidtx { fill: var(--owned); font-size: 10px; }
.ph .ph-addln { stroke: var(--text-dim); stroke-width: 1; stroke-dasharray: 2 3; }
.ph .ph-addpt { fill: var(--owned); stroke: var(--bg-elevated); stroke-width: 2; }
.ph-lots { margin: 8px 0 0; padding: 0; list-style: none; font-size: 0.8rem; color: var(--text-dim); }
.ph-lots li { padding: 1px 0; } .ph-lots b { color: var(--text); font-weight: 600; }
.ph-tip { position: absolute; top: 0; pointer-events: none; background: rgba(0,0,0,0.85); border: 1px solid var(--card-border); border-radius: 8px; padding: 3px 8px; font-size: 0.78rem; white-space: nowrap; display: none; z-index: 2; }
.ph-tip b { color: var(--accent); font-variant-numeric: tabular-nums; }
.chg { font-variant-numeric: tabular-nums; font-weight: 600; }
.chg.up { color: var(--owned); } .chg.dn { color: #ff8a7a; } .chg.flat { color: var(--text-dim); }
.ph-info { cursor: help; color: var(--text-dim); font-size: 0.85em; margin-left: 4px; font-family: var(--sans, inherit); font-weight: 400; }
.ph-info:hover { color: var(--accent); }
.ph-chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 10px; }
.ph-chip { background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 10px; padding: 6px 12px; font-size: 0.85rem; }
.ph-chip small { display: block; color: var(--text-dim); font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.06em; }
.ph-movers { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 14px; }
.ph-movers h3 { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-dim); margin: 0 0 6px; font-weight: 600; }
.ph-movers a { display: flex; justify-content: space-between; gap: 10px; padding: 3px 0; font-size: 0.88rem; color: var(--text); text-decoration: none; cursor: pointer; }
.ph-movers a:hover span:first-child { color: var(--accent); }
.ph-note { color: var(--text-dim); font-size: 0.8rem; margin: 10px 0 0; }
.ph-progress { height: 6px; background: var(--card-border); border-radius: 999px; overflow: hidden; margin: 10px 0 4px; }
.ph-progress i { display: block; height: 100%; background: var(--accent); width: 0; transition: width .3s; }
.br-hist { margin-top: 16px; }
@media (max-width: 700px) { .ph-movers { grid-template-columns: 1fr; } }
.br-lb-nav { position: fixed; top: 50%; transform: translateY(-50%); width: 44px; height: 64px; border-radius: 12px; border: 1px solid var(--card-border); background: rgba(0,0,0,0.55); color: var(--text); font-size: 1.8rem; cursor: pointer; z-index: 351; }
.br-lb-nav:hover { color: var(--accent); border-color: var(--accent); }
.br-lb-nav.prev { left: 14px; } .br-lb-nav.next { right: 14px; }
#br-results .ins-card[data-i], #br-results tr[data-i] { cursor: pointer; }
/* Foil printings get the same hover shimmer as the compare report's tiles: a soft rainbow glow that follows the pointer. */
.pic.foil { --mx: 50%; --my: 50%; isolation: isolate; }
.pic.foil::before { content: ""; position: absolute; inset: 0; z-index: 1; pointer-events: none; border-radius: 6.5%; background: radial-gradient(circle at var(--mx) var(--my), rgba(255,255,255,0.22) 0%, rgba(120,200,255,0.14) 25%, rgba(255,80,220,0.12) 45%, transparent 70%); mix-blend-mode: soft-light; opacity: 0; transition: opacity 0.7s ease; }
.pic.foil:hover::before { opacity: 1; }
.pic.foil .qty, .pic.foil .rank, .pic.foil .flip { z-index: 2; }
@media (max-width: 800px) { .ins-two { grid-template-columns: 1fr; } .ins-theme { grid-template-columns: 1fr; gap: 4px; } .ins-pill { justify-self: start; } }

.hl-top { display: flex; align-items: center; gap: 20px; margin: 2px 0 18px; flex-wrap: wrap; }
.hl-score { font-family: var(--serif); font-size: 3.6rem; font-weight: 600; line-height: 1; color: var(--accent); font-variant-numeric: tabular-nums; }
.hl-score small { font-size: 1.1rem; color: var(--text-dim); font-weight: 400; margin-left: 3px; }
.hl-grade { display: inline-block; font-size: 0.72rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; padding: 3px 11px; border-radius: 999px; border: 1px solid var(--card-border); color: var(--text-dim); }
.hl-grade.deep { color: var(--owned); border-color: color-mix(in srgb, var(--owned) 55%, var(--card-border)); }
.hl-grade.thin { color: var(--missing); border-color: color-mix(in srgb, var(--missing) 55%, var(--card-border)); }
.hl-sum { color: var(--text-dim); font-size: 0.9rem; max-width: 64ch; margin-top: 7px; line-height: 1.45; }
.hl-sum b { color: var(--text); font-weight: 600; }
.hl-part { cursor: help; }
.hl-h3 { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-dim); margin: 20px 0 8px; font-weight: 600; }
.hl-group { display: grid; grid-template-columns: 92px 1fr; gap: 10px; align-items: start; padding: 9px 0; border-top: 1px solid var(--card-border); }
.hl-group .lbl { font-size: 0.78rem; color: var(--text-dim); padding-top: 9px; }
.hl-cells { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; }
.hl-cell { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; min-height: 66px; padding: 7px 4px; border-radius: 9px; border: 1px solid var(--card-border); background: var(--bg); font-variant-numeric: tabular-nums; cursor: help; text-align: center; }
.hl-cell .pips { display: flex; gap: 2px; justify-content: center; }
.hl-cell .pips img { width: 15px; height: 15px; display: block; }
.hl-cell b { font-size: 1.1rem; line-height: 1; font-weight: 700; }
.hl-cell .nm { font-size: 0.66rem; color: var(--text-dim); line-height: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
.hl-cell.v { background: color-mix(in srgb, var(--owned) 14%, var(--bg)); border-color: color-mix(in srgb, var(--owned) 50%, var(--card-border)); }
.hl-cell.v b { color: var(--owned); }
.hl-cell.o { border-color: color-mix(in srgb, var(--accent) 55%, var(--card-border)); }
.hl-cell.o b { color: var(--accent); }
.hl-cell.n { background: transparent; border-style: dashed; opacity: 0.5; }
.hl-cell.n b { color: var(--text-dim); font-weight: 400; }
.hl-key { display: flex; gap: 14px; flex-wrap: wrap; margin-top: 8px; font-size: 0.76rem; color: var(--text-dim); }
.hl-key i { display: inline-block; width: 11px; height: 11px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; border: 1px solid var(--card-border); }
.hl-key i.v { background: color-mix(in srgb, var(--owned) 30%, var(--bg)); border-color: var(--owned); }
.hl-key i.o { border-color: var(--accent); }
.hl-key i.n { border-style: dashed; opacity: 0.6; }
@media (max-width: 640px) { .hl-group { grid-template-columns: 1fr; gap: 4px; } .hl-group .lbl { padding-top: 0; } .hl-cells { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
.hl-pack { margin-top: 16px; padding: 12px 14px; border: 1px solid var(--card-border); border-radius: 10px; background: var(--bg); }
.hl-pack .big { font-size: 1rem; }
.hl-pack .big b { color: var(--accent); font-family: var(--serif); font-size: 1.6rem; font-weight: 600; margin: 0 2px; }
.hl-pack .ph-note { margin: 6px 0 0; }
.hl-pack details { margin-top: 10px; }
.hl-pack summary { cursor: pointer; font-size: 0.82rem; color: var(--text-dim); }
.hl-pack summary:hover { color: var(--accent); }
.hl-pack .ins-tribes { margin-top: 8px; }
.ins-staples { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
@media (max-width: 800px) { .ins-staples { grid-template-columns: 1fr; } }
.ins-staple { border: 1px solid var(--card-border); border-radius: 10px; background: var(--bg); padding: 12px 14px 13px; min-width: 0; }
.ins-staple:hover { border-color: var(--accent); }
.ins-staple .n { font-family: var(--serif); font-size: 2rem; font-weight: 600; line-height: 1; color: var(--accent); font-variant-numeric: tabular-nums; }
.ins-staple .n small { font-size: 0.95rem; color: var(--text-dim); font-weight: 400; margin-left: 4px; }
.ins-staple .lb { margin-top: 5px; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-dim); }
.ins-staple p { margin: 8px 0 0; font-size: 0.8rem; color: var(--text-dim); line-height: 1.4; }
.ins-staple .ins-tribes { margin-top: 10px; }
.hl-fix { margin: 4px 0 14px; }
.hl-fix .hd { font-size: 0.9rem; margin-bottom: 7px; }
.hl-fix .hd span { color: var(--text-dim); font-size: 0.82rem; margin-left: 6px; }
.hl-fixcards { display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 10px; }
.hl-fc { display: block; min-width: 0; color: var(--text); text-decoration: none; }
.hl-fc img { width: 100%; aspect-ratio: 5 / 7; border-radius: 6.5%; background: var(--bg); display: block; box-shadow: 0 2px 8px rgba(0,0,0,0.5); }
.hl-fc:hover .nm { color: var(--accent); }
.hl-fc .nm { font-size: 0.78rem; font-weight: 600; margin-top: 5px; line-height: 1.2; }
.hl-fc .pr { font-size: 0.74rem; color: var(--owned); font-variant-numeric: tabular-nums; }
.hl-fc .any { font-size: 0.66rem; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.05em; }
.hl-cell { cursor: pointer; }
.hl-cell:hover { border-color: var(--accent); }
.hl-ideas { padding: 16px 18px 20px; }
.hl-fc .rk { font-size: 0.7rem; color: var(--text-dim); }
.hl-fc .rd { font-size: 0.74rem; color: var(--text-dim); line-height: 1.3; margin-top: 3px; }
.hl-fc .rd.good { color: var(--owned); }
.hl-fc .rd.near { color: var(--accent); }
.hl-fc .own { display: inline-block; font-size: 0.64rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--owned); border: 1px solid color-mix(in srgb, var(--owned) 50%, var(--card-border)); border-radius: 999px; padding: 0 6px; margin-top: 3px; }
.hl-tips { margin: 0; padding-left: 18px; font-size: 0.88rem; line-height: 1.55; }
.hl-job { margin-top: 12px; }
.hl-job .ph-note { margin: 4px 0 8px; }
"""

COLLECTION_BODY = """
  <div class="ins-view-tabs" id="ins-view-tabs" role="tablist"><button type="button" data-view="insights" class="on">Insights</button><button type="button" data-view="browse" title="See, filter and add up the cards you own">Browse cards</button></div>
  <div id="insights"><div class="ins-loading"><div id="ins-prog-label">Reading your collection&hellip;</div><div class="ph-progress" style="max-width:340px;margin:12px auto 0;"><i id="ins-prog-bar" style="width:4%"></i></div></div></div>
  <div id="browse" hidden>
    <div class="card ins-section">
      <h2>Browse your cards</h2>
      <p class="ins-sub">Every card you own. Filter it any way you like and the totals follow.</p>
      <div class="br-filters">
        <input type="text" id="br-q" placeholder="Search name, t:elf, o:&quot;draw a card&quot;&hellip;" autocomplete="off">
        <select id="br-cat"><option value="">All types</option></select>
        <span class="br-pips" id="br-pips" title="Click a color to allow it, click again to require it (every card shown has it), a third time to clear"></span>
        <label class="br-check" title="Only cards whose color identity is exactly the selected colors, not also smaller ones that fit inside them"><input type="checkbox" id="br-exact" checked> Exact colors</label>
        <div class="br-setwrap"><button type="button" class="btn ghost small" id="br-setbtn">Sets</button>
          <div class="br-setpop" id="br-setpop"><input type="text" id="br-setq" placeholder="Find a set&hellip;" autocomplete="off"><div class="br-setlist" id="br-setlist"></div>
            <div class="br-setactions"><button type="button" class="btn ghost small" id="br-setclear">Clear</button><button type="button" class="btn small" id="br-setdone">Done</button></div></div></div>
      </div>
      <div class="br-filters">
        <select id="br-role"><option value="">Any role</option></select>
        <select id="br-theme"><option value="">Any theme</option></select>
        <span class="br-sep" title="Judged by the priciest copy you own of each card">Price of a copy $</span><input type="number" id="br-pmin" min="0" step="0.01" placeholder="min"><span class="br-sep">to</span><input type="number" id="br-pmax" min="0" step="0.01" placeholder="max">
        <label class="br-check" title="Only cards that can lead a Commander deck: legendary creatures, legendary Vehicles and cards that say they can be your commander"><input type="checkbox" id="br-cmdr"> Can be a commander</label>
        <label class="br-check"><input type="checkbox" id="br-foil"> Has a foil</label>
        <select id="br-sort" title="How to order the cards">
          <option value="name">Sort: name</option><option value="added">Sort: date added</option><option value="each" selected>Sort: priciest copy</option><option value="value">Sort: total value</option>
          <option value="gain">Sort: gain vs. what you paid</option><option value="cmc">Sort: mana value</option><option value="rank">Sort: popularity</option><option value="qty">Sort: copies owned</option>
        </select>
        <button type="button" class="btn ghost small" id="br-dir" title="Reverse the order">&#8595;</button>
        <div class="ins-tabs" id="br-viewmode"><button type="button" data-v="cards" class="on">Cards</button><button type="button" data-v="list">List</button></div>
        <a href="#" id="br-reset" style="font-size:0.85rem;">Reset filters</a>
      </div>
      <div class="stat-tiles br-summary" id="br-summary"></div>
      <p class="br-note" id="br-note"></p>
      <div id="br-results"><div class="ins-loading"><div id="br-prog-label">Loading your cards&hellip;</div><div class="ph-progress" style="max-width:340px;margin:12px auto 0;"><i id="br-prog-bar" style="width:4%"></i></div></div></div>
    </div>
  </div>
  <div id="ins-tip" role="tooltip"></div>
  <div id="ins-zoom"><img alt=""></div>
  <div class="br-lb" id="br-lb" role="dialog" aria-modal="true" aria-label="Card">
    <button type="button" class="br-lb-nav prev" id="br-lb-prev" aria-label="Previous card">&lsaquo;</button>
    <button type="button" class="br-lb-nav next" id="br-lb-next" aria-label="Next card">&rsaquo;</button>
    <div class="br-lb-panel">
      <button type="button" class="br-lb-close" id="br-lb-close" aria-label="Close">&times;</button>
      <div class="br-lb-art"><div class="br-tilt" id="br-tilt"><img id="br-lb-img" alt=""><div class="br-glare"></div><div class="br-surge"><i></i><i></i><i></i></div></div><button type="button" class="flip" id="br-lb-flip" title="Show the other face" hidden>&#8635;</button></div>
      <div class="br-lb-info" id="br-lb-info"></div>
    </div>
  </div>
  <div class="ins-modal" id="ins-modal" role="dialog" aria-modal="true" aria-label="Cards">
    <div class="ins-modal-panel">
      <div class="ins-modal-head">
        <h3 id="ins-modal-title"></h3>
        <div class="ins-tabs"><button type="button" data-mode="owned">Your cards</button><button type="button" data-mode="missing" title="The most popular cards like these that you don't own yet">Popular to add</button></div>
        <span class="count" id="ins-modal-count"></span>
        <input type="text" id="ins-modal-filter" placeholder="Filter these cards&hellip;" autocomplete="off">
        <button type="button" class="ins-modal-close" id="ins-modal-close" aria-label="Close">&times;</button>
      </div>
      <div id="ins-modal-body"></div>
    </div>
  </div>
  <div class="ins-modal" id="hl-modal" role="dialog" aria-modal="true" aria-label="Popular commanders">
    <div class="ins-modal-panel">
      <div class="ins-modal-head">
        <h3 id="hl-modal-title"></h3>
        <span class="count" id="hl-modal-sub"></span>
        <button type="button" class="ins-modal-close" id="hl-modal-close" aria-label="Close">&times;</button>
      </div>
      <div id="hl-modal-body"></div>
    </div>
  </div>
"""

COLLECTION_SCRIPT = LANDSCAPE_JS + CLEARABLE_JS + SEARCH_SYNTAX_JS + r"""
['br-q', 'ins-modal-filter'].forEach(id => bwClearable(document.getElementById(id)));
bwSearch.help(document.getElementById('br-q'));

const MANA_HEX = { W: '#e8dfb8', U: '#4a90c8', B: '#8d7aa0', R: '#d1553a', G: '#4f9a5a', M: '#e9c46a', C: '#9b9689' };
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (n) => Number(n || 0).toLocaleString();
const icon = (k) => (k === 'M' || k === 'C') ? '' : '<img src="/static/mana/' + k + '.svg" alt="' + k + '">';
const smallImg = (id) => 'https://cards.scryfall.io/small/front/' + id[0] + '/' + id[1] + '/' + id + '.jpg';
// The hover card used by every clickable element: one instant tooltip (the browser's own title tooltips are slow and unreliable here).
function tipHtml(title, lines, top, foot, namesLabel) {
  top = (top || []).slice(0, 5);  // the hover card has room for five thumbnails in a row
  const thumbs = (top || []).filter((t) => t.id).map((t) => '<img src="' + smallImg(t.id) + '" alt="' + esc(t.name) + '">').join('');
  const names = (top || []).length && namesLabel !== false ? '<div style="margin-top:6px;">' + (namesLabel || 'Most played') + ': ' + (top || []).map((t) => esc(t.name)).join(', ') + '</div>' : '';
  return '<div class="tt">' + esc(title) + '</div>' + lines.map((l) => '<div>' + l + '</div>').join('') + names + (thumbs ? '<div class="thumbs">' + thumbs + '</div>' : '') + (foot ? '<div class="foot">' + esc(foot) + '</div>' : '');
}
const tipAttr = (html) => ' data-tip="' + esc(html) + '"';
// Where every price on this page comes from (kept in one place so the wording is the same everywhere).
const PRICE_SRC = tipAttr(tipHtml('Where these prices come from', [
  'TCGplayer <b>Market Price</b>: worked out from recent sales completed on TCGplayer.com, for each card and finish (nonfoil, foil or etched).',
  'It is not specific to a condition. TCGplayer publishes it for the card as a whole, not for Near Mint alone. Most singles sell as Near Mint, so it usually tracks Near Mint closely, but it can sit a little lower for older cards that also sell lightly played.'
], null, 'Data from MTGJSON, refreshed with the card database.'));
const HIST_INFO = '<span class="ph-info"' + tipAttr(tipHtml('About this chart', [
  'What the cards you own <b>today</b> were worth on each past day.',
  'Prices from before a set\u2019s release date are left out (they are preorder prices), so a card counts from the day its set came out.',
  'It does not know when you got each card, so it is a price history, not a record of past collections.',
  'Prices are TCGplayer Market Price: worked out from recent sales on TCGplayer.com, for each card and finish. It is not specific to a condition: most singles sell as Near Mint, so it usually tracks Near Mint closely, but it can sit a little lower for older cards that also sell lightly played.'
], null, 'Data from MTGJSON, refreshed with the card database.')) + ' aria-label="About this chart">\u24d8</span>';
const PRICE_INFO = '<span class="ph-info"' + PRICE_SRC + ' aria-label="Where these prices come from">\u24d8</span>';
const showError = (m) => { const b = document.getElementById('error-box'); if (b) { b.textContent = m; b.style.display = 'block'; } };

function snapshotHtml(s) {
  const tile = (value, label, sub, tip) => '<div class="stat-tile"' + (tip || '') + '><div class="stat-value">' + value + '</div><div class="stat-label">' + label + '</div>' + (sub ? '<div class="stat-sub">' + sub + '</div>' : '') + '</div>';
  return '<div class="stat-tiles">'
    + tile(fmt(s.unique), 'Unique cards', fmt(s.lands) + ' lands')
    + tile(fmt(s.copies), 'Copies', '')
    + tile('$' + fmt(Math.round(s.value)), 'Market value', 'at today’s market price', PRICE_SRC)
    + tile(s.foil_pct + '%', 'Foils', 'of your copies')
    + tile(fmt(s.sets), 'Sets', 'you own cards from')
    + '</div>';
}

function colorsHtml(c) {
  const total = c.nonland_total || 1;
  const segs = c.columns.filter((x) => x.unique > 0).map((x) =>
    '<div data-key="color:' + x.key + '" data-title="' + x.label + ' cards" style="flex:' + x.unique + ';background:' + MANA_HEX[x.key] + ';" ' + tipAttr(tipHtml(x.label + ' cards', ['<b>' + fmt(x.unique) + '</b> unique nonland cards (' + Math.round(100 * x.unique / total) + '% of your collection)'], null, 'Click to see them, or for popular cards to add')) + '>' + (x.unique / total >= 0.06 ? Math.round(100 * x.unique / total) + '%' : '') + '</div>').join('');
  const legend = c.columns.map((x) => '<span data-key="color:' + x.key + '" data-title="' + x.label + ' cards"' + tipAttr(tipHtml(x.label + ' cards', ['<b>' + fmt(x.unique) + '</b> unique nonland cards'], null, 'Click to see them, or for popular cards to add')) + '>' + (icon(x.key) || '<i style="display:inline-block;width:14px;height:14px;border-radius:50%;background:' + MANA_HEX[x.key] + ';"></i>') + x.label + ' <b>' + fmt(x.unique) + '</b></span>').join('');
  return '<div class="card ins-section"><h2>Colors</h2><p class="ins-sub">Unique nonland cards by color identity.</p><div class="ins-colorbar">' + segs + '</div><div class="ins-legend">' + legend + '</div></div>';
}

// ---- Roles by color: each row is shaded on its own scale across the five colors, red (lowest) to green (highest) ----
let heatMode = 'n';  // 'n' = how many cards you own, 'pct' = the share of all such cards that exist
const heatColor = (t) => {  // t in [0,1] -> a dark-theme cell: red, through amber, to green
  const hue = t < 0.5 ? 2 + t * 2 * 46 : 48 + (t - 0.5) * 2 * 84;
  return { bg: 'hsl(' + hue + ' 48% 19%)', border: 'hsl(' + hue + ' 52% 36%)', fg: 'hsl(' + hue + ' 72% 68%)' };
};
function paintHeat() {
  const chips = { low: [], high: [] };
  document.querySelectorAll('.ins-grid tr[data-role]').forEach((tr) => {
    const cells = [...tr.querySelectorAll('td')].map((td) => ({ td, v: Number(td.dataset[heatMode]), ok: td.dataset.ok === '1', n: Number(td.dataset.n), color: td.dataset.color, real: Number(td.dataset.pool) >= 30 }));
    const valid = cells.filter((c) => c.ok);
    const vals = valid.map((c) => c.v);
    const lo = Math.min(...vals), hi = Math.max(...vals), mean = vals.reduce((a, b) => a + b, 0) / (vals.length || 1);
    cells.forEach((c) => { c.td.style.background = ''; c.td.style.borderColor = ''; c.td.style.color = ''; });
    if (hi === lo) return;  // every color the same: nothing to compare across this row
    valid.forEach((c) => {
      // Each row on its own scale across the five colors: its lowest cell is red and its highest is green.
      const col = heatColor((c.v - lo) / (hi - lo));
      c.td.style.background = col.bg; c.td.style.borderColor = col.border; c.td.style.color = col.fg;
    });
    // The chips skip colors where the job barely exists (black counterspells, blue lifegain): that isn't a weakness.
    const real = valid.filter((c) => c.real);
    if (real.length < 3) return;
    const rlo = Math.min(...real.map((c) => c.v)), rhi = Math.max(...real.map((c) => c.v));
    const rmean = real.reduce((a, c) => a + c.v, 0) / real.length;
    const lowest = real.find((c) => c.v === rlo), highest = real.find((c) => c.v === rhi);
    if (rmean && rlo <= rmean * 0.5) chips.low.push({ role: tr.dataset.role, color: lowest.color, n: lowest.n, ratio: rlo / rmean });
    if (rmean && rhi >= rmean * 1.5 && highest.n >= 6) chips.high.push({ role: tr.dataset.role, color: highest.color, n: highest.n, ratio: rhi / rmean });
  });
  const colName = { W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green' };
  const chip = (f, cls) => '<span class="ins-chip ' + cls + '" data-key="role:' + esc(f.role) + ':' + f.color + '" data-title="' + esc(colName[f.color] + ' ' + f.role.toLowerCase()) + '"' + tipAttr(tipHtml(colName[f.color] + ' ' + f.role.toLowerCase(), ['You own <b>' + f.n + '</b>; click to see them or popular cards to add'], null, '')) + '>' + colName[f.color] + ' ' + esc(f.role.toLowerCase()) + ' (' + f.n + ')</span>';
  chips.low.sort((a, b) => a.ratio - b.ratio); chips.high.sort((a, b) => b.ratio - a.ratio);
  document.getElementById('ins-chips-low').innerHTML = chips.low.length ? '<span class="lbl">Weakest in their row</span>' + chips.low.slice(0, 6).map((f) => chip(f, 'bad')).join('') : '';
  document.getElementById('ins-chips-high').innerHTML = chips.high.length ? '<span class="lbl">Strongest in their row</span>' + chips.high.slice(0, 6).map((f) => chip(f, 'good')).join('') : '';
  document.querySelectorAll('.ins-mode button').forEach((b) => b.classList.toggle('on', b.dataset.mode === heatMode));
}

function rolesHtml(r) {
  const cols = r.columns;
  const colName = Object.fromEntries(cols.map((c) => [c.key, c.label]));
  const head = '<tr><th class="role"></th>' + cols.map((c) => '<th>' + icon(c.key) + (c.key === 'M' || c.key === 'C' ? c.label : '') + '<div style="font-weight:400;">' + fmt(c.total) + '</div></th>').join('') + '</tr>';
  const body = r.rows.map((row) => '<tr data-role="' + esc(row.role) + '"><th class="role">' + esc(row.role) + '<small>' + fmt(row.total) + '</small></th>' + cols.map((c) => {
    const cell = row.cells[c.key];
    const ok = 'WUBRG'.includes(c.key);
    const tip = tipHtml(colName[c.key] + ' ' + row.role.toLowerCase(),
      ['You own <b>' + cell.n + '</b> of the ' + fmt(cell.pool) + ' Commander-legal cards that exist' + (cell.pct != null ? ' (' + cell.pct + '%)' : '')],
      cell.top, cell.n ? 'Click to see all ' + cell.n + ', or for popular cards to add' : 'None owned yet. Click for popular cards to add');
    const key = ' data-key="role:' + esc(row.role) + ':' + c.key + '" data-title="' + esc(colName[c.key] + ' ' + row.role.toLowerCase()) + '"';
    const pc = cell.pct == null ? '' : '<div class="pc">' + (cell.pct >= 10 ? Math.round(cell.pct) : cell.pct.toFixed(1)) + '%</div>';
    return '<td' + key + ' data-ok="' + (ok ? 1 : 0) + '" data-pool="' + cell.pool + '" data-n="' + cell.n + '" data-pct="' + (cell.pct == null ? 0 : cell.pct) + '" data-color="' + c.key + '"' + tipAttr(tip) + '>' + cell.n + pc + '</td>';
  }).join('') + '</tr>').join('');
  return '<div class="card ins-section"><h2>Roles by color</h2>'
    + '<p class="ins-sub">How many cards you own for each job, by color. Every row is shaded on its own scale across the five colors: the lowest color in each row is red and the highest is green. The small percentage is how much of everything that exists for that job and color you own. Click a cell to see the cards.</p>'
    + '<div class="ins-mode"><span>Shade by</span><button type="button" data-mode="n">Cards owned</button><button type="button" data-mode="pct">Share of all such cards</button></div>'
    + '<div class="ins-chips" id="ins-chips-low"></div><div class="ins-chips" id="ins-chips-high"></div>'
    + '<div class="ins-table-wrap"><table class="ins-grid">' + head + body + '</table></div>'
    + '<div class="ins-key"><span class="ins-scale"><i></i></span><span>Lowest in its row &rarr; highest</span><span>Counts are unique cards. Multicolor and Colorless are shown but not shaded.</span></div></div>';
}

function themesHtml(themes) {
  const rows = themes.map((t) => {
    const pct = Math.min(100, (t.index / 2) * 100);
    const label = t.level === 'deep' ? 'Deep' : (t.level === 'thin' ? 'Thin' : 'Typical');
    return '<div class="ins-theme ' + t.level + '" data-key="theme:' + esc(t.name) + '" data-title="' + esc(t.name) + '"' + tipAttr(tipHtml(t.name, ['You own <b>' + fmt(t.owned) + '</b> of the ' + fmt(t.pool) + ' cards in this theme (' + t.share + '%), ' + t.index.toFixed(1) + '\u00d7 a typical theme for you'], t.top, 'Click to see them, or for popular cards to add')) + '>'
      + '<div class="nm">' + esc(t.name) + '<small>' + fmt(t.owned) + ' of ' + fmt(t.pool) + ' (' + t.share + '%)</small></div>'
      + '<div class="ins-meter"><div class="fill" style="width:' + pct + '%;"></div><div class="mid" style="left:50%;"></div></div>'
      + '<div class="ins-pill">' + label + ' &middot; ' + t.index.toFixed(1) + '×</div></div>';
  }).join('');
  return '<div class="card ins-section"><h2>Themes</h2>'
    + '<p class="ins-sub">How much of each plan’s cards you own, next to your other plans. The tick marks a typical theme for you; bars past it are where you’re deepest. Hover a theme to see your most-played cards for it. Oracle Tags are crowd-made, so read this as “roughly how deep”.</p>'
    + rows + '</div>';
}

function typesHtml(t) {
  const maxU = Math.max(...t.by_category.map((x) => x.unique), 1);
  const cats = t.by_category.map((x) => '<div class="row" data-key="type:' + esc(x.type) + '" data-title="' + esc(x.type) + '"' + tipAttr(tipHtml(x.type, ['<b>' + fmt(x.unique) + '</b> unique cards, ' + fmt(x.copies) + ' copies'], null, 'Click to see them, or for popular cards to add')) + '><span>' + esc(x.type) + '</span><div><div class="bar" style="width:' + (100 * x.unique / maxU) + '%;"></div></div><span class="num">' + fmt(x.unique) + '</span></div>').join('');
  const maxC = Math.max(...t.curve, 1);
  // each bar is stacked by color identity, the same buckets as the Colors bar above (bottom to top: W U B R G, then multicolor, then colorless)
  const keys = t.curve_color_keys || [], names = { W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green', M: 'Multicolor', C: 'Colorless' };
  const curve = t.curve.map((n, i) => {
    const parts = keys.map((k, j) => ({ k, n: (t.curve_colors[i] || [])[j] || 0 })).filter((x) => x.n > 0);
    const segs = parts.map((x) => '<div class="seg" style="flex:' + x.n + ';background:' + MANA_HEX[x.k] + ';"></div>').join('');
    const lines = parts.length ? parts.slice().reverse().map((x) => '<span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:' + MANA_HEX[x.k] + ';margin-right:6px;"></span>' + names[x.k] + ' <b>' + x.n + '</b>') : ['<b>' + n + '</b> nonland cards'];
    return '<div class="col" data-key="cmc:' + i + '" data-title="Mana value ' + (i === 7 ? '7+' : i) + '"' + tipAttr(tipHtml('Mana value ' + (i === 7 ? '7+' : i), ['<b>' + n + '</b> nonland cards'].concat(parts.length ? lines : []), null, 'Click to see them, or for popular cards to add')) + '><b>' + n + '</b><div class="bar" style="height:' + Math.max(2, 100 * n / maxC * 0.78) + '%;">' + segs + '</div>' + (i === 7 ? '7+' : i) + '</div>';
  }).join('');
  const tribes = t.tribes.map((x) => '<span class="ins-chip" data-key="tribe:' + esc(x.type) + '" data-title="' + esc(x.type) + ' creatures"' + tipAttr(tipHtml(x.type + ' creatures', ['<b>' + x.n + '</b> unique creatures'], null, 'Click to see them, or for popular cards to add')) + '>' + esc(x.type) + ' <b>' + x.n + '</b></span>').join('');
  return '<div class="ins-two"><div class="card ins-section"><h2>Card types</h2><p class="ins-sub">Unique cards of each type.</p><div class="ins-bars">' + cats + '</div></div>'
    + '<div class="card ins-section ins-curve-card"><h2>Mana curve</h2><p class="ins-sub">Nonland cards by mana value (average ' + t.avg_cmc + ').</p><div class="ins-curve">' + curve + '</div></div></div>'
    + '<div class="card ins-section"><h2>Creature types</h2><p class="ins-sub">Your deepest tribes, by unique creatures.</p><div class="ins-tribes">' + tribes + '</div></div>';
}

// ---- the cards behind a number ----
const modal = document.getElementById('ins-modal');
const modalBody = document.getElementById('ins-modal-body');
const modalFilter = document.getElementById('ins-modal-filter');
let priceStores = 'your chosen stores';
let modalCards = [], modalShown = [], modalSeq = 0, modalKey = '', modalMode = 'owned', modalCache = {};
const cardImg = (id, face) => id ? 'https://cards.scryfall.io/normal/' + (face || 'front') + '/' + id[0] + '/' + id[1] + '/' + id + '.jpg' : '';
// only these layouts have a second image on Scryfall (adventure/split cards 404 on /back/)
const FLIPS = ['transform', 'modal_dfc'];
const flipBtn = (c) => (c.scryfall_id && FLIPS.includes(c.layout)) ? '<button type="button" class="flip" title="Show the other face">\u21bb</button>' : '';
const STORES = { MP: 'ManaPool', TCGP: 'TCGplayer', CK: 'Card Kingdom' };
const scryUrl = (name) => 'https://scryfall.com/search?q=' + encodeURIComponent('!"' + name + '"');
function renderModalCards() {
  const q = modalFilter.value.trim().toLowerCase();
  const shown = q ? modalCards.filter((c) => (c.name + ' ' + (c.type_line || '')).toLowerCase().includes(q)) : modalCards;
  const missing = modalMode === 'missing';
  modalShown = shown;
  const copies = shown.reduce((n, c) => n + (c.quantity || 1), 0);
  document.getElementById('ins-modal-count').textContent = shown.length + (shown.length === 1 ? ' card' : ' cards') + (!missing && copies !== shown.length ? ' · ' + copies + ' copies' : '');
  const noneOwned = modalCache.owned && modalCache.owned.length === 0;
  const hint = missing ? '<div class="ins-modal-hint">' + (noneOwned ? 'You don\u2019t own any of these yet. ' : '') + 'The most popular Commander-legal cards like this that aren’t in your collection, most popular first (EDHREC rank). Prices are for the printing shown, the cheapest nonfoil from ' + esc(priceStores) + ' (change the stores on the Decks page); click a price to open that listing, or a card for its Scryfall page.</div>' : '';
  const tile = (c) => {
    const img = c.scryfall_id ? '<img loading="lazy" alt="' + esc(c.name) + '" src="' + cardImg(c.scryfall_id) + '">' : '<div style="aspect-ratio:5/7;border-radius:6%;background:var(--bg);"></div>';
    if (!missing) {
      return '<div class="ins-card own" data-name="' + esc(c.name) + '" data-id="' + esc(c.scryfall_id || '') + '" title="Click for your printings, price and price history"><div class="pic' + (c.foil ? ' foil' : '') + '">' + img + flipBtn(c) + ((c.quantity || 1) > 1 ? '<span class="qty">×' + c.quantity + '</span>' : '') + (c.rank ? '<span class="rank" title="EDHREC popularity rank (lower is more popular)">#' + fmt(c.rank) + '</span>' : '') + '</div>'
        + '<div class="nm">' + esc(c.name) + (c.foil ? ' ✦' : '') + '</div><div class="ty">' + esc(c.type_line || '') + '</div></div>';
    }
    const price = c.price != null ? '<a class="price" target="_blank" rel="noopener noreferrer" href="' + esc(c.url || scryUrl(c.name)) + '" title="Cheapest nonfoil listing on ' + esc(STORES[c.store] || c.store || 'your stores') + (c.set ? ' (' + esc(c.set) + ' printing)' : '') + '">$' + Number(c.price).toFixed(2) + ' · ' + esc(c.store || '') + (c.set ? ' · ' + esc(c.set) : '') + '</a>' : '';
    return '<div class="ins-card" data-id="' + esc(c.scryfall_id || '') + '"><div class="pic"><a class="img" target="_blank" rel="noopener noreferrer" href="' + scryUrl(c.name) + '">' + img + '</a>' + flipBtn(c)
      + (c.rank ? '<span class="rank">#' + fmt(c.rank) + '</span>' : '') + '</div>'
      + '<div class="nm">' + esc(c.name) + '</div><div class="ty">' + esc(c.type_line || '') + '</div>' + price + '</div>';
  };
  modalBody.innerHTML = hint + (shown.length ? '<div class="ins-cards">' + shown.map(tile).join('') + '</div>' : '<div class="ins-empty">' + (missing && !modalCards.length ? 'Nothing popular left to add here.' : 'No cards match.') + '</div>');
}
function loadModalMode() {
  const mine = ++modalSeq;
  document.querySelectorAll('.ins-modal-head .ins-tabs button').forEach((b) => b.classList.toggle('on', b.dataset.mode === modalMode));
  modalFilter.value = '';
  if (modalCache[modalMode]) { modalCards = modalCache[modalMode]; renderModalCards(); return; }
  document.getElementById('ins-modal-count').textContent = '';
  modalBody.innerHTML = '<div class="ins-empty">Loading…<div class="load-bar ind"><i></i></div></div>';
  fetch('/collection/cards?key=' + encodeURIComponent(modalKey) + (modalMode === 'missing' ? '&missing=1' : '')).then((r) => r.json()).then((d) => {
    if (mine !== modalSeq) return;
    if (d.error) { modalBody.innerHTML = '<div class="ins-empty">' + esc(d.error) + '</div>'; return; }
    modalCache[modalMode] = d.cards;
    modalCards = d.cards;
    if (modalMode === 'owned' && !d.cards.length) { modalMode = 'missing'; loadModalMode(); return; }  // nothing owned: show what to add
    renderModalCards();
  }).catch(() => { if (mine === modalSeq) modalBody.innerHTML = '<div class="ins-empty">Could not reach the server.</div>'; });
}
function openList(key, title) {
  modalKey = key; modalMode = 'owned'; modalCache = {};
  document.getElementById('ins-modal-title').textContent = title;
  modal.classList.add('show');
  document.body.style.overflow = 'hidden';
  loadModalMode();
}
function closeList() { modalSeq++; modal.classList.remove('show'); document.body.style.overflow = ''; }
document.getElementById('ins-modal-close').addEventListener('click', closeList);
modal.addEventListener('click', (e) => { if (e.target === modal) closeList(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && modal.classList.contains('show') && !brEl('br-lb').classList.contains('show')) closeList(); });
// Click a card you own in the list: the same window Browse opens (your printings, what each is worth, its price history). The arrows
// step through the cards in this list (as filtered).
modalBody.addEventListener('click', (e) => {
  if (modalMode !== 'owned' || e.target.closest('.flip, a')) return;
  const t = e.target.closest('.ins-card.own'); if (!t) return;
  const wasLoaded = BR.loaded;
  if (!wasLoaded) {  // the first click loads the Browse data (a few seconds on a big collection)
    document.body.style.cursor = 'progress';
    let n = 0; const w = setInterval(() => { if (BR.loaded || ++n > 300) { document.body.style.cursor = ''; clearInterval(w); } }, 200);
  }
  brShowCard(t.dataset.name, modalShown.map((c) => c.name));
});
modalFilter.addEventListener('input', renderModalCards);
document.querySelector('.ins-modal-head .ins-tabs').addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (b && b.dataset.mode !== modalMode) { modalMode = b.dataset.mode; loadModalMode(); }
});
document.getElementById('insights').addEventListener('click', (e) => {
  const mode = e.target.closest('.ins-mode button');
  if (mode) { heatMode = mode.dataset.mode; paintHeat(); return; }
  const el = e.target.closest('[data-key]');
  if (el) openList(el.dataset.key, el.dataset.title || 'Cards');
});

// ---- zoom a card in the card view on hover ----
const zoomEl = document.getElementById('ins-zoom');
const zoomImg = zoomEl.querySelector('img');
bwUpright(zoomImg); bwUpright(document.getElementById('br-lb-img'));
let zoomId = null;
const faceOf = (card) => card.dataset.face === 'back' ? 'back' : 'front';
const hideZoom = () => { zoomId = null; zoomEl.classList.remove('show'); };
// hover-enlarge and the flip button, for any grid of .ins-card tiles (the modal and the Browse view); the risers and
// fallers lists get the hover too
function attachZoom(box) {
  box.addEventListener('mousemove', (e) => {
    const card = e.target.closest ? e.target.closest('.ins-card[data-id], .ph-movers a[data-id]') : null;
    const id = card && card.dataset.id;
    if (!id) { if (zoomId) hideZoom(); return; }
    const key = id + faceOf(card);
    if (key !== zoomId) {
      zoomId = key;
      zoomImg.src = cardImg(id, faceOf(card));
      zoomEl.classList.add('show');
    }
    const pad = 22, w = zoomEl.offsetWidth, h = zoomEl.offsetHeight || 420;
    let x = e.clientX + pad, y = e.clientY - h / 2;
    if (x + w > window.innerWidth - 8) x = e.clientX - w - pad;
    y = Math.max(8, Math.min(y, window.innerHeight - h - 8));
    zoomEl.style.left = Math.max(8, x) + 'px'; zoomEl.style.top = y + 'px';
  });
  // the flip button turns a double-faced card (tile and zoom) to its other face
  box.addEventListener('click', (e) => {
    const btn = e.target.closest ? e.target.closest('.flip') : null;
    if (!btn) return;
    e.preventDefault(); e.stopPropagation();
    const card = btn.closest('.ins-card');
    const face = faceOf(card) === 'back' ? 'front' : 'back';
    card.dataset.face = face;
    card.querySelector('img').src = cardImg(card.dataset.id, face);
    if (zoomId) { zoomId = card.dataset.id + face; zoomImg.src = cardImg(card.dataset.id, face); }
  }, true);
  box.addEventListener('mouseleave', hideZoom);
  box.addEventListener('scroll', hideZoom, true);
}
attachZoom(modalBody);
// the foil shimmer follows the pointer across a foil card's picture
function attachFoil(box) {
  box.addEventListener('mousemove', (e) => {
    const t = e.target.closest ? e.target.closest('.pic.foil') : null;
    if (!t) return;
    const r = t.getBoundingClientRect();
    t.style.setProperty('--mx', ((e.clientX - r.left) / r.width * 100) + '%');
    t.style.setProperty('--my', ((e.clientY - r.top) / r.height * 100) + '%');
  });
}
attachFoil(modalBody);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hideZoom(); });
document.getElementById('ins-modal-close').addEventListener('click', hideZoom);

// ---- hover cards ----
const tipEl = document.getElementById('ins-tip');
let tipOwner = null;
const hideTip = () => { tipOwner = null; tipEl.classList.remove('show'); };
document.addEventListener('mousemove', (e) => {
  const el = modal.classList.contains('show') ? null : (e.target.closest ? e.target.closest('[data-tip]') : null);
  if (!el) { if (tipOwner) hideTip(); return; }
  if (el !== tipOwner) { tipOwner = el; tipEl.innerHTML = el.dataset.tip; tipEl.classList.add('show'); }
  const pad = 16, w = tipEl.offsetWidth, h = tipEl.offsetHeight;
  let x = e.clientX + pad, y = e.clientY + pad;
  if (x + w > window.innerWidth - 8) x = e.clientX - w - pad;
  if (y + h > window.innerHeight - 8) y = e.clientY - h - pad;
  tipEl.style.left = Math.max(8, x) + 'px'; tipEl.style.top = Math.max(8, y) + 'px';
});
document.addEventListener('mouseleave', hideTip);
document.addEventListener('scroll', hideTip, true);
document.addEventListener('click', hideTip, true);

// ---- Browse cards: every card you own, filtered and added up ----
const brEl = (id) => document.getElementById(id);
const BR = { data: null, loaded: false, loading: false, q: '', cat: '', role: '', theme: '', pips: { W: 0, U: 0, B: 0, R: 0, G: 0 }, colorless: false, exact: true,
  sets: new Set(), surge: new Set(), pmin: null, pmax: null, foil: false, cmdr: false, sort: 'each', desc: true, view: 'cards', shown: 96 };
const money = (n) => '$' + Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const PAGE = 96;

// what one copy is worth: a single figure, or the range when the printings you hold differ (a foil and a regular copy)
const chgTxt = (v) => (v > 0 ? '+' : (v < 0 ? '\u2212' : '')) + money(Math.abs(v));
const chgCls = (v) => v > 0.004 ? 'up' : (v < -0.004 ? 'dn' : 'flat');
const chgHtml = (v) => v == null ? '<span class="chg flat">\u2014</span>' : '<span class="chg ' + chgCls(v) + '">' + chgTxt(v) + '</span>';
// A line chart of dated values with a hover readout. phChart returns the markup; phWire(el, dates, vals, W, H, marks) makes it respond to the pointer.
// marks (optional): { paid: [prices you paid], added: [dates you added copies] } -- a dashed line per price paid, a flag where a copy was added.
function phGeom(dates, vals, W, H, marks) {
  W = W || 640; H = H || 180;
  const n = vals.length, L = W < 400 ? 40 : 52, R = 10, T = 14, B = 22;
  const lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
  // every price you paid gets its line, even one far from the price range or from before the chart starts (the chart widens to hold it)
  const paid = (marks && marks.paid) || [];
  const all = vals.concat(paid), lo2 = Math.min.apply(null, all), hi2 = Math.max.apply(null, all);
  const span = (hi2 - lo2) || Math.max(hi2 * 0.1, 0.01), y0 = Math.max(0, lo2 - span * 0.1), y1 = hi2 + span * 0.1;
  return { W, H, n, L, R, T, B, y0, y1, paid,
    X: (i) => L + (W - L - R) * i / (n - 1), Y: (v) => T + (H - T - B) * (1 - (v - y0) / (y1 - y0)) };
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
  return '<div class="ph"><svg viewBox="0 0 ' + g.W + ' ' + g.H + '" role="img" aria-label="Price history">' + grid
    + '<path class="ph-area" d="M' + pts[0] + ' L' + pts.join(' L') + ' L' + g.X(n - 1).toFixed(1) + ',' + (g.H - g.B) + ' L' + g.L + ',' + (g.H - g.B) + ' Z"/>'
    + extra + '<polyline class="ph-line" points="' + pts.join(' ') + '"/>'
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
  box.addEventListener('pointermove', (e) => {
    const r = svg.getBoundingClientRect(), fx = (e.clientX - r.left) / r.width * g.W;
    const i = Math.max(0, Math.min(g.n - 1, Math.round((fx - g.L) / (g.W - g.L - g.R) * (g.n - 1))));
    const x = g.X(i), y = g.Y(vals[i]);
    cur.setAttribute('x1', x); cur.setAttribute('x2', x); dot.setAttribute('cx', x); dot.setAttribute('cy', y);
    cur.style.display = dot.style.display = ''; tip.style.display = 'block';  // the tip is display:none in the stylesheet, so '' would leave it hidden
    const when = added[dates[i]];
    tip.innerHTML = new Date(dates[i] + 'T12:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' }) + ' · <b>' + money(vals[i]) + '</b>'
      + (when ? '<br>You added ' + when.map((a) => '×' + a.q + (a.paid != null ? ' (paid ' + money(a.paid) + ' each)' : '')).join(', ') : '');
    const px = x / g.W * r.width, tw = tip.offsetWidth;
    tip.style.left = Math.max(0, Math.min(r.width - tw, px - tw / 2)) + 'px';
  });
}
const eachTxt = (c) => c.top == null ? '—' : (c.top === c.low ? money(c.top) : money(c.low) + '–' + money(c.top));
// the tile shows one printing (the best one you own); it shimmers when that printing is a foil
const shownIsFoil = (c) => { const x = (c.pr || []).find((p) => p.id === c.id); return x ? x.f > 0 : c.foil > 0; };
// Sorted by date added, a card is shown as the printing you added last (not your best one): that is the one the date is about.
const shownPr = (c) => (BR.sort === 'added' && c.newest) || null;
const shownId = (c) => { const x = shownPr(c); return x ? x.id : c.id; };
function brMatchesColor(ci) {
  const must = 'WUBRG'.split('').filter((c) => BR.pips[c] === 2), allowed = 'WUBRG'.split('').filter((c) => BR.pips[c] >= 1);
  if (must.length) return must.every((c) => ci.includes(c)) && ci.every((c) => allowed.includes(c));
  if (allowed.length) {
    if (BR.exact) return (ci.length === allowed.length && allowed.every((c) => ci.includes(c))) || (BR.colorless && ci.length === 0);
    if (allowed.length === 1) return ci.includes(allowed[0]) || (BR.colorless && ci.length === 0);
    return (ci.length > 0 && ci.every((c) => allowed.includes(c))) || (BR.colorless && ci.length === 0);
  }
  return BR.colorless ? ci.length === 0 : true;
}
const BR_SEARCH = { name: (c) => c.name, type: (c) => c.type_line, oracle: (c) => c.o, cost: (c) => c.mana_cost, cmc: (c) => c.cmc, identity: (c) => c.ci || [],
  sets: (c) => c.sets || [], commander: (c) => c.cmdr, bare: (c) => (c.name + ' ' + (c.type_line || '')).toLowerCase() };
function brFiltered() {
  const sq = bwSearch.compile(BR.q, BR_SEARCH);
  bwSearch.hint(brEl('br-q'), sq);
  const role = BR.role === '' ? -1 : Number(BR.role), theme = BR.theme === '' ? -1 : Number(BR.theme);
  const priceOn = BR.pmin != null || BR.pmax != null;
  const rows = BR.data.cards.filter((c) => {
    if (!sq.empty && !sq.match(c)) return false;
    if (BR.cat && c.category !== BR.cat) return false;
    if (!brMatchesColor(c.ci || [])) return false;
    if (role >= 0 && !c.roles.includes(role)) return false;
    if (theme >= 0 && !c.themes.includes(theme)) return false;
    if (BR.sets.size && !c.sets.some((s) => BR.sets.has(s))) return false;
    if (BR.foil && !(c.foil > 0)) return false;
    if (BR.cmdr && !c.cmdr) return false;
    if (priceOn) {
      if (c.top == null) return false;
      if (BR.pmin != null && c.top < BR.pmin) return false;
      if (BR.pmax != null && c.top > BR.pmax) return false;
    }
    return true;
  });
  // Ascending is the natural order of what is sorted; cards with nothing to sort on (no price, unranked) always go last.
  const dir = BR.desc ? -1 : 1, key = BR.sort;
  const val = { name: (c) => c.name.toLowerCase(), each: (c) => c.top, value: (c) => c.value, cmc: (c) => c.cmc, rank: (c) => c.rank, qty: (c) => c.qty, added: (c) => c.added, chg7: (c) => c.chg7, chg30: (c) => c.chg30, gain: (c) => c.gain }[key];
  rows.sort((a, b) => {
    const x = val(a), y = val(b);
    if (x == null && y == null) return a.name.localeCompare(b.name);
    if (x == null) return 1;
    if (y == null) return -1;
    return (x < y ? -1 : x > y ? 1 : 0) * dir || a.name.localeCompare(b.name);
  });
  return rows;
}
function brRender() {
  if (!BR.data) return;
  const rows = brFiltered();
  BR.rows = rows;  // the lightbox steps through exactly what is listed
  const copies = rows.reduce((n, c) => n + c.qty, 0);
  const worth = rows.reduce((n, c) => n + (c.value || 0), 0);
  const unpriced = rows.reduce((n, c) => n + c.unpriced, 0);
  const best = rows.reduce((m, c) => (c.top != null && (!m || c.top > m.top) ? c : m), null);
  const tile = (value, label, sub, tip) => '<div class="stat-tile"' + (tip || '') + '><div class="stat-value">' + value + '</div><div class="stat-label">' + label + '</div>' + (sub ? '<div class="stat-sub">' + sub + '</div>' : '') + '</div>';
  const filtering = rows.length !== BR.data.cards.length;
  brEl('br-summary').innerHTML = tile(fmt(rows.length), 'Unique cards', filtering ? 'of ' + fmt(BR.data.cards.length) + ' you own' : 'you own')
    + tile(fmt(copies), 'Copies', '')
    + tile(money(worth), 'Total value', filtering ? 'of ' + money(BR.data.total_value) + ' overall' : 'at today’s market price', PRICE_SRC)
    + tile(rows.length ? money(worth / rows.length) : '—', 'Average per card', rows.length ? 'per unique card' : '')
    + tile(best ? money(best.top) : '—', 'Priciest copy', best ? esc(best.name) : '')
    + (rows.some((c) => c.gain != null) ? tile(chgHtml(rows.reduce((t, c) => t + (c.gain || 0), 0)), 'Vs. what you paid', 'on ' + fmt(rows.filter((c) => c.gain != null).length) + ' cards with a recorded price') : '');
  brEl('br-note').textContent = 'Value is today’s market price of the exact printing you own (the same prices as the Market value tile; not your store setting, which only applies to cards you’d buy).'
    + (unpriced ? ' ' + fmt(unpriced) + ' ' + (unpriced === 1 ? 'copy has' : 'copies have') + ' no price on file and count as $0.' : '')
    + ((BR.pmin != null || BR.pmax != null) ? ' With a price filter on, cards with no price are left out.' : '');
  const shownRows = rows.slice(0, BR.shown);
  const chgSort = BR.sort === 'chg7' || BR.sort === 'chg30' || BR.sort === 'gain';
  const chgWhen = { chg7: '7 days', chg30: '30 days', gain: 'Vs. paid' }[BR.sort];
  const byAdded = BR.sort === 'added';
  const addedTxt = (c) => c.added ? new Date(c.added.slice(0, 10) + 'T12:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' }) : '—';
  let html;
  if (!rows.length) html = '<div class="ins-empty">No cards match these filters.</div>';
  else if (BR.view === 'list') {
    html = '<table class="br-list"><thead><tr><th>Card</th><th>Type</th><th>Sets</th><th class="num" title="EDHREC popularity rank (lower is more popular)">Popularity</th><th class="num">Copies</th><th class="num">Each copy</th><th class="num">Value</th>' + (chgSort ? '<th class="num">' + chgWhen + '</th>' : '') + (byAdded ? '<th class="num" title="The last time you added a copy">Added</th>' : '') + '</tr></thead><tbody>'
      + shownRows.map((c, i) => '<tr class="ins-card" data-i="' + i + '" data-id="' + esc(shownId(c) || '') + '"><td>' + esc(c.name) + (c.foil ? ' ✦' : '') + '</td><td class="ty">' + esc(c.type_line || '') + '</td><td>' + esc(c.sets.join(', ')) + '</td><td class="num">' + (c.rank ? '#' + fmt(c.rank) : '—') + '</td><td class="num">' + c.qty + '</td><td class="num">' + eachTxt(c) + '</td><td class="num">' + (c.value != null ? money(c.value) : '—') + '</td>' + (chgSort ? '<td class="num">' + chgHtml(c[BR.sort]) + '</td>' : '') + (byAdded ? '<td class="num">' + addedTxt(c) + '</td>' : '') + '</tr>').join('')
      + '</tbody></table>';
  } else {
    html = '<div class="ins-cards" style="padding:0;">' + shownRows.map((c, i) => {
      const id = shownId(c), shownFoil = shownPr(c) ? shownPr(c).f > 0 : shownIsFoil(c);
      const img = id ? '<img loading="lazy" alt="' + esc(c.name) + '" src="' + cardImg(id) + '">' : '<div style="aspect-ratio:5/7;border-radius:6%;background:var(--bg);"></div>';
      const worthTxt = c.value != null ? '<span class="worth">' + money(c.value) + (c.qty > 1 ? ' <small>(' + eachTxt(c) + (c.top === c.low ? ' each' : '') + ')</small>' : '') + '</span>' : '<span class="worth"><small>no price</small></span>';
      const chgLine = chgSort ? '<span class="worth">' + chgHtml(c[BR.sort]) + ' <small>' + (BR.sort === 'gain' ? 'vs. paid' : (BR.sort === 'chg7' ? 'in 7 days' : 'in 30 days')) + '</small></span>' : '';
      return '<div class="ins-card" data-i="' + i + '" data-id="' + esc(id || '') + '"><div class="pic' + (shownFoil ? ' foil' : '') + (shownFoil && id && BR.surge.has(id) ? ' surge' : '') + '">' + img + (shownFoil && id && BR.surge.has(id) ? '<span class="br-surge"><i></i><i></i><i></i></span>' : '') + flipBtn({ scryfall_id: id, layout: c.layout }) + (c.qty > 1 ? '<span class="qty">×' + c.qty + '</span>' : '') + (c.rank ? '<span class="rank" title="EDHREC popularity rank (lower is more popular)">#' + fmt(c.rank) + '</span>' : '') + '</div>'
        + '<div class="nm">' + esc(c.name) + (c.foil ? ' ✦' : '') + '</div><div class="ty">' + esc(c.type_line || '') + '</div>' + worthTxt + chgLine + (byAdded ? '<span class="worth"><small>' + (c.added ? 'added ' + addedTxt(c) : 'no date on file') + '</small></span>' : '') + '</div>';
    }).join('') + '</div>';
  }
  const left = rows.length - shownRows.length;
  if (left > 0) html += '<div class="br-more"><button type="button" class="btn ghost" id="br-more">Show ' + Math.min(PAGE, left) + ' more (' + fmt(left) + ' not shown)</button></div>';
  brEl('br-results').innerHTML = html;
  hideZoom();
}
function brChanged() { BR.shown = PAGE; brRender(); }

function brSyncPips() {
  brEl('br-pips').querySelectorAll('.br-pip').forEach((b) => {
    const c = b.dataset.c;
    const st = c === 'C' ? (BR.colorless ? 1 : 0) : BR.pips[c];
    b.classList.toggle('on', st === 1); b.classList.toggle('must', st === 2);
  });
  const anyMust = 'WUBRG'.split('').some((c) => BR.pips[c] === 2);
  brEl('br-exact').disabled = anyMust;
  brEl('br-exact').closest('label').style.opacity = anyMust ? '0.45' : '';
}
function brRenderSets() {
  const q = brEl('br-setq').value.trim().toLowerCase();
  brEl('br-setlist').innerHTML = BR.data.sets.filter((s) => !q || (s.name + ' ' + s.code).toLowerCase().includes(q)).map((s) =>
    '<label><input type="checkbox" value="' + esc(s.code) + '"' + (BR.sets.has(s.code) ? ' checked' : '') + '>' + esc(s.name) + '<small>' + esc(s.code) + ' · ' + s.n + '</small></label>').join('')
    || '<div class="ins-empty" style="padding:10px;">No sets match.</div>';
  brEl('br-setbtn').textContent = BR.sets.size ? 'Sets (' + BR.sets.size + ')' : 'Sets';
}
function brInit(d) {
  BR.data = d; BR.loaded = true; BR.surge = new Set(d.surge || []);
  // gain: what a card's copies are worth now minus what you paid (only copies with a recorded purchase price and a current price)
  d.cards.forEach((c) => {
    let gain = 0, cost = 0, copies = 0;
    (c.pr || []).forEach((x) => { if (x.p == null) return; (x.l || []).forEach((l) => { if (l[1] != null) { gain += l[0] * (x.p - l[1]); cost += l[0] * l[1]; copies += l[0]; } }); });
    c.newest = (c.pr || []).reduce((m, x) => (x.at && (!m || x.at > m.at) ? x : m), null);  // the printing you added a copy of last
    c.added = c.newest ? c.newest.at : null;
    c.gain = copies ? Math.round(gain * 100) / 100 : null; c.cost = copies ? Math.round(cost * 100) / 100 : null; c.paidCopies = copies;
  });
  if (d.has_history) brEl('br-sort').insertAdjacentHTML('beforeend', '<option value="chg7">Sort: 7-day price change</option><option value="chg30">Sort: 30-day price change</option>');
  brEl('br-cat').innerHTML += d.categories.map((c) => '<option value="' + esc(c) + '">' + esc(c) + '</option>').join('');
  brEl('br-role').innerHTML += d.roles.map((r, i) => '<option value="' + i + '">' + esc(r) + '</option>').join('');
  brEl('br-theme').innerHTML += d.themes.map((t, i) => '<option value="' + i + '">' + esc(t) + '</option>').join('');
  const names = { W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green', C: 'Colorless' };
  brEl('br-pips').innerHTML = 'WUBRGC'.split('').map((c) => '<button type="button" class="br-pip" data-c="' + c + '" aria-label="' + names[c] + '"><img src="/static/mana/' + c + '.svg" alt=""></button>').join('');
  brSyncPips(); brRenderSets(); brRender();
}
function brLoad() {
  if (BR.loaded || BR.loading) return;
  BR.loading = true;
  watchProgress('br-prog-label', 'br-prog-bar', () => BR.loading);
  fetch('/collection/browse').then((r) => r.json()).then((d) => {
    BR.loading = false;
    if (d.error) { brEl('br-results').innerHTML = '<div class="ins-empty">' + esc(d.error) + '</div>'; return; }
    brInit(d);
  }).catch(() => { BR.loading = false; brEl('br-results').innerHTML = '<div class="ins-empty">Could not reach the server.</div>'; });
}
function setView(v) {
  document.querySelectorAll('#ins-view-tabs button').forEach((b) => b.classList.toggle('on', b.dataset.view === v));
  brEl('insights').hidden = v !== 'insights'; brEl('browse').hidden = v !== 'browse';
  try { history.replaceState(null, '', v === 'browse' ? '#browse' : location.pathname); } catch (e) {}
  if (v === 'browse') brLoad();
}
brEl('ins-view-tabs').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setView(b.dataset.view); });
brEl('br-q').addEventListener('input', (e) => { BR.q = e.target.value; brChanged(); });
brEl('br-cat').addEventListener('change', (e) => { BR.cat = e.target.value; brChanged(); });
brEl('br-role').addEventListener('change', (e) => { BR.role = e.target.value; brChanged(); });
brEl('br-theme').addEventListener('change', (e) => { BR.theme = e.target.value; brChanged(); });
brEl('br-exact').addEventListener('change', (e) => { BR.exact = e.target.checked; brChanged(); });
brEl('br-foil').addEventListener('change', (e) => { BR.foil = e.target.checked; brChanged(); });
brEl('br-cmdr').addEventListener('change', (e) => { BR.cmdr = e.target.checked; brChanged(); });
const numOrNull = (v) => (v === '' || isNaN(Number(v))) ? null : Number(v);
brEl('br-pmin').addEventListener('input', (e) => { BR.pmin = numOrNull(e.target.value); brChanged(); });
brEl('br-pmax').addEventListener('input', (e) => { BR.pmax = numOrNull(e.target.value); brChanged(); });
brEl('br-sort').addEventListener('change', (e) => {
  BR.sort = e.target.value;
  BR.desc = ['added', 'each', 'value', 'qty', 'chg7', 'chg30', 'gain'].includes(BR.sort);  // newest, money and copies read best biggest first; the rest start at the small end
  brEl('br-dir').innerHTML = BR.desc ? '&#8595;' : '&#8593;'; brChanged();
});
brEl('br-dir').addEventListener('click', () => { BR.desc = !BR.desc; brEl('br-dir').innerHTML = BR.desc ? '&#8595;' : '&#8593;'; brChanged(); });
brEl('br-viewmode').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  BR.view = b.dataset.v; brEl('br-viewmode').querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b)); brChanged();
});
brEl('br-pips').addEventListener('click', (e) => {
  const b = e.target.closest('.br-pip'); if (!b) return;
  const c = b.dataset.c;
  if (c === 'C') { if ('WUBRG'.split('').some((x) => BR.pips[x] === 2)) return; BR.colorless = !BR.colorless; }
  else { BR.pips[c] = (BR.pips[c] + 1) % 3; if (BR.pips[c] === 2) BR.colorless = false; }
  brSyncPips(); brChanged();
});
brEl('br-setbtn').addEventListener('click', (e) => {
  e.stopPropagation(); const pop = brEl('br-setpop'); pop.classList.toggle('show');
  if (pop.classList.contains('show')) {
    pop.style.left = '0'; pop.style.right = 'auto';   // open to the left of the button instead when it would run off the right edge of the window
    if (pop.getBoundingClientRect().right > window.innerWidth - 8) { pop.style.left = 'auto'; pop.style.right = '0'; }
    brEl('br-setq').focus();
  }
});
brEl('br-setpop').addEventListener('click', (e) => e.stopPropagation());
document.addEventListener('click', () => brEl('br-setpop').classList.remove('show'));
brEl('br-setq').addEventListener('input', brRenderSets);
brEl('br-setlist').addEventListener('change', (e) => {
  const cb = e.target; if (!cb.value) return;
  if (cb.checked) BR.sets.add(cb.value); else BR.sets.delete(cb.value);
  brEl('br-setbtn').textContent = BR.sets.size ? 'Sets (' + BR.sets.size + ')' : 'Sets'; brChanged();
});
brEl('br-setclear').addEventListener('click', (e) => { e.preventDefault(); BR.sets.clear(); brRenderSets(); brChanged(); });
brEl('br-setdone').addEventListener('click', (e) => { e.preventDefault(); brEl('br-setpop').classList.remove('show'); });
brEl('br-reset').addEventListener('click', (e) => {
  e.preventDefault();
  Object.assign(BR, { q: '', cat: '', role: '', theme: '', colorless: false, exact: true, pmin: null, pmax: null, foil: false, cmdr: false, sort: 'each', desc: true });
  BR.sets.clear(); 'WUBRG'.split('').forEach((c) => { BR.pips[c] = 0; });
  ['br-q', 'br-pmin', 'br-pmax'].forEach((id) => { brEl(id).value = ''; });
  ['br-cat', 'br-role', 'br-theme'].forEach((id) => { brEl(id).value = ''; });
  brEl('br-sort').value = 'each'; brEl('br-exact').checked = true; brEl('br-foil').checked = false; brEl('br-cmdr').checked = false; brEl('br-dir').innerHTML = '&#8595;';
  brSyncPips(); brRenderSets(); brChanged();
});
brEl('br-results').addEventListener('click', (e) => { if (e.target.closest('#br-more')) { BR.shown += PAGE; brRender(); } });
attachZoom(brEl('br-results'));
attachFoil(brEl('br-results'));
// A surge foil's bands in the lightbox. On their own they slide at their own speeds; wiggle the card and the pointer moves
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
  if (noMotion) return;
  const r = lbArt.getBoundingClientRect();
  const nx = Math.max(-1, Math.min(1, (e.clientX - r.left) / r.width * 2 - 1)), ny = Math.max(-1, Math.min(1, (e.clientY - r.top) / r.height * 2 - 1));
  lbTilt.classList.add('live');
  const st = lbTilt.style;
  if (lbTilt.classList.contains('surge')) { if (sgPrev) sgWiggle((nx - sgPrev[0]) + 0.7 * (ny - sgPrev[1])); sgPrev = [nx, ny]; }
  st.setProperty('--ry', (nx * 14).toFixed(2) + 'deg'); st.setProperty('--rx', (-ny * 14).toFixed(2) + 'deg'); st.setProperty('--sc', '1.02');
  st.setProperty('--sh', (-nx * 22).toFixed(1) + 'px ' + (-ny * 22 + 14).toFixed(1) + 'px 38px rgba(0,0,0,0.65)');
  st.setProperty('--gx', ((nx + 1) * 50).toFixed(1) + '%'); st.setProperty('--gy', ((ny + 1) * 50).toFixed(1) + '%'); st.setProperty('--go', '1');
});
lbArt.addEventListener('pointerleave', () => {
  sgPrev = null;
  lbTilt.classList.remove('live');
  ['--rx', '--ry', '--sc', '--sh', '--go'].forEach((k) => lbTilt.style.removeProperty(k));
});

// ---- click a card: a lightbox with every printing of it you own ----
const LB = { i: -1, p: 0, face: 'front', list: [] };  // list: the cards the lightbox steps through (Browse's listing, or a list of movers)
const finishName = (f) => f === 2 ? 'Etched' : (f === 1 ? 'Foil' : 'Nonfoil');
function lbRender() {
  const c = (LB.list || [])[LB.i]; if (!c) return;
  const pr = c.pr && c.pr.length ? c.pr : [{ id: c.id, set: (c.sets || [])[0] || '', n: '', f: c.foil ? 1 : 0, q: c.qty, p: c.each }];
  if (LB.p >= pr.length) LB.p = 0;
  const cur = pr[LB.p];
  const img = brEl('br-lb-img');
  img.src = cardImg(cur.id, LB.face); img.alt = c.name;
  brEl('br-tilt').classList.toggle('holo', cur.f > 0);
  const isSurge = cur.f > 0 && BR.surge.has(cur.id);
  brEl('br-tilt').classList.toggle('surge', isSurge);
  if (isSurge) { sgDraw(); sgStart(); }
  const canFlip = FLIPS.includes(c.layout);
  brEl('br-lb-flip').hidden = !canFlip;
  const names = (BR.data && BR.data.set_names) || {};
  const total = c.value != null ? '<b>' + money(c.value) + '</b>' : '<b>no price</b>';
  brEl('br-lb-info').innerHTML = '<h3>' + esc(c.name) + '</h3><div class="ty">' + esc(c.type_line || '') + '</div>'
    + (c.rank ? '<div class="ty">EDHREC popularity rank #' + fmt(c.rank) + '</div>' : '')
    + '<div class="sum">' + c.qty + (c.qty === 1 ? ' copy' : ' copies') + ' · ' + total + (c.unpriced ? ' <span class="ty">(' + c.unpriced + ' unpriced)</span>' : '') + '</div>'
    + '<h4>' + (pr.length > 1 ? 'Your ' + pr.length + ' printings' : 'Your printing') + '</h4>'
    + pr.map((x, k) => '<button type="button" class="br-pr' + (k === LB.p ? ' on' : '') + '" data-k="' + k + '">'
      + '<img loading="lazy" alt="" src="' + smallImg(x.id) + '">'
      + '<span class="nm">' + esc(names[x.set] || x.set || 'Unknown set') + (x.f ? '<span class="tag">' + (BR.surge.has(x.id) ? 'Surge foil' : finishName(x.f)) + '</span>' : '') + '</span>'
      + '<span class="px">' + (x.p != null ? money(x.p * x.q) + (x.q > 1 ? '<small>' + money(x.p) + ' each</small>' : '') : '—') + '</span>'
      + '<span class="sub">' + esc(x.set) + (x.n ? ' #' + esc(x.n) : '') + ' · ×' + x.q + '</span></button>').join('');
  brEl('br-lb-info').insertAdjacentHTML('beforeend', '<div class="br-hist"><h4>Price history ' + PRICE_INFO + '</h4><div id="br-lb-hist"></div></div>');
  lbHist(cur);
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
  hideZoom(); LB.i = i; LB.p = lbStart(); LB.face = 'front'; brEl('br-lb').classList.add('show'); document.body.style.overflow = 'hidden'; lbRender(); }
// which printing the lightbox starts on: in Browse sorted by date added, the one the tile shows
function lbStart() { const c = LB.list[LB.i]; return c && LB.list === BR.rows && shownPr(c) ? Math.max(0, c.pr.indexOf(shownPr(c))) : 0; }
function lbClose() { brEl('br-lb').classList.remove('show'); document.body.style.overflow = ''; LB.i = -1; }
function lbStep(d) { const n = (LB.list || []).length; if (!n) return; LB.i = (LB.i + d + n) % n; LB.p = lbStart(); LB.face = 'front'; lbRender(); }
brEl('br-results').addEventListener('click', (e) => {
  if (e.target.closest('.flip') || e.target.closest('#br-more')) return;
  const t = e.target.closest('[data-i]'); if (t) lbOpen(Number(t.dataset.i));
});
brEl('br-lb').addEventListener('click', (e) => { if (e.target === brEl('br-lb')) lbClose(); });
brEl('br-lb-close').addEventListener('click', lbClose);
brEl('br-lb-prev').addEventListener('click', () => lbStep(-1));
brEl('br-lb-next').addEventListener('click', () => lbStep(1));
brEl('br-lb-flip').addEventListener('click', () => { LB.face = LB.face === 'back' ? 'front' : 'back'; lbRender(); });
brEl('br-lb-info').addEventListener('click', (e) => { const b = e.target.closest('.br-pr'); if (b) { LB.p = Number(b.dataset.k); LB.face = 'front'; lbRender(); } });
document.addEventListener('keydown', (e) => {
  if (!brEl('br-lb').classList.contains('show')) return;
  if (e.key === 'Escape') lbClose(); else if (e.key === 'ArrowLeft') lbStep(-1); else if (e.key === 'ArrowRight') lbStep(1);
});
if (location.hash === '#browse') setView('browse');

// Open a card's lightbox (its price history is in there) right where you are on Insights: Browse's own view and filters are not touched.
// The arrows step through the same list of movers (risers or fallers) the card was clicked in.
function brShowCard(name, names) {
  brLoad();
  let tries = 0;
  const go = () => {
    if (!BR.loaded) { if (++tries < 300) setTimeout(go, 100); return; }
    const byName = {}; BR.data.cards.forEach((c) => { byName[c.name] = c; });
    const rows = names.map((n) => byName[n]).filter(Boolean);
    const i = rows.findIndex((c) => c.name === name);
    if (i < 0) return;
    lbOpen(i, rows);
  };
  go();
}
// ---- Value over time (needs the price history file; see price_history.py) ----
let histPoll = null;
function histPanelEl() { return document.getElementById('ins-hist'); }
function histStart() {
  fetch('/collection/history/build', { method: 'POST' }).then((r) => r.json()).then((d) => {
    if (d.error) { histPanelEl().innerHTML = '<div class="card ins-section"><h2>Value over time</h2><p class="ins-sub">' + esc(d.error) + '</p></div>'; return; }
    histWatch();
  });
}
function histWatch() {
  clearInterval(histPoll);
  const tick = () => fetch('/collection/history/status').then((r) => r.json()).then((st) => {
    const el = histPanelEl(); if (!el) return;
    if (st.job.running) {
      const j = st.job, pct = j.total ? Math.min(100, Math.round(100 * j.done / j.total)) : 0;
      const txt = j.stage === 'processing' ? 'Reading the data for your cards\u2026 this takes about a minute.' : 'Downloading price data\u2026 ' + (j.total ? Math.round(j.done / 1048576) + ' of ' + Math.round(j.total / 1048576) + ' MB' : '');
      el.innerHTML = '<div class="card ins-section"><h2>Value over time</h2><p class="ins-sub">' + txt + '</p><div class="ph-progress"><i style="width:' + pct + '%"></i></div></div>';
    } else {
      clearInterval(histPoll); histPoll = null;
      if (st.job.error) el.innerHTML = '<div class="card ins-section"><h2>Value over time</h2><p class="ins-sub">Could not fetch the price history: ' + esc(st.job.error) + '</p><button type="button" class="btn small" id="ph-get">Try again</button></div>', document.getElementById('ph-get').addEventListener('click', histStart);
      else location.reload();  // Browse picks up the history (sorts, charts) on a fresh load
    }
  });
  tick(); histPoll = setInterval(tick, 2000);
}
function loadHistPanel() {
  const el = histPanelEl(); if (!el) return;
  fetch('/collection/history/status').then((r) => r.json()).then((st) => {
    if (st.job.running) { histWatch(); return; }
    return fetch('/collection/history/total').then((r) => r.json()).then((h) => {
      if (h.error) { el.innerHTML = ''; return; }
      if (!h.has_history) {
        el.innerHTML = '<div class="card ins-section"><h2>Value over time</h2><p class="ins-sub">See what your collection was worth over the last 90 days, how each card has moved, and a price chart for every card in Browse. This downloads MTGJSON\u2019s price data once (a few hundred MB, about a minute to read) and keeps the history of your own cards from then on.</p><button type="button" class="btn small" id="ph-get">Get price history</button></div>';
        document.getElementById('ph-get').addEventListener('click', histStart); return;
      }
      const now = h.values[h.values.length - 1];
      const chips = '<span class="ph-chip"><small>Latest, ' + new Date(h.dates[h.dates.length - 1] + 'T12:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) + '</small>' + money(now) + '</span>' + ['7', '30', '90'].filter((k) => h.changes[k] != null).map((k) => '<span class="ph-chip"><small>' + k + ' days</small>' + chgHtml(h.changes[k]) + '</span>').join('');
      const list = (arr, dir) => arr.length ? arr.map((m) => '<a data-dir="' + dir + '" data-name="' + esc(m.name) + '" data-id="' + esc(m.id || '') + '"><span>' + esc(m.name) + '</span>' + chgHtml(m.chg30) + '</a>').join('') : '<div class="ins-empty" style="padding:6px 0;">None</div>';
      const cover = h.covered < h.total_copies ? ' ' + fmt(h.total_copies - h.covered) + ' of your ' + fmt(h.total_copies) + ' copies are left out because they have no history yet (they join after the next database refresh).' : '';
      el.innerHTML = '<div class="card ins-section"><h2>Value over time ' + HIST_INFO + '</h2>'
        + '<div class="ph-chips">' + chips + '</div><div id="ph-total"></div>'
        + '<div class="ph-movers"><div><h3>Biggest risers, 30 days</h3>' + list(h.risers, 'rise') + '</div><div><h3>Biggest fallers, 30 days</h3>' + list(h.fallers, 'fall') + '</div></div>'
        + '<p class="ph-note">Updated ' + esc(st.updated || '') + ' \u00b7 refreshing the card database also extends the history.' + cover + ' <a href="#" id="ph-update">Update now</a></p></div>';
      const tot = document.getElementById('ph-total'); tot.innerHTML = phChart(h.dates, h.values); phWire(tot, h.dates, h.values);
      document.getElementById('ph-update').addEventListener('click', (e) => { e.preventDefault(); histStart(); });
      attachZoom(el.querySelector('.ph-movers'));
      el.querySelectorAll('.ph-movers a').forEach((a) => a.addEventListener('click', () => { hideZoom(); brShowCard(a.dataset.name, [...a.parentElement.querySelectorAll('a')].map((x) => x.dataset.name)); }));
    });
  });
}

// ---- Collection health: a score for how much variety of Commander decks you could build (numbers from /collection/health) ----
const HL_NAMES = { W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green' };
const hlPips = (ci) => (ci ? ci.split('') : ['C']).map((c) => '<img src="/static/mana/' + c + '.svg" alt="' + c + '">').join('');
const hlLevel = (n) => (n >= 70 ? 'deep' : (n < 40 ? 'thin' : ''));
const HEALTH_INFO = '<span class="ph-info"' + tipAttr(tipHtml('About the health score', [
  'A commander counts as <b>viable</b> when your collection fills at least 75% of its EDHREC deck with cards that deck really plays, and you own at least a quarter of its 40 strongest synergy cards.',
  'The score blends four parts: how many viable commanders you own (30%), how many of the 32 color combinations they cover (25%), how many different deck types they play (20%), and whether their colors have enough ramp, card draw and interaction (25%).',
  'It only looks at commanders you own, and it counts each one on its own. Two commanders that want the same cards both count, so it does not tell you how many decks you could build at the same time.'
], null, 'Worked out on your computer from your commander ratings.')) + ' aria-label="About the health score">ⓘ</span>';

function healthJob(r, none) {
  if (r.running) {
    const pct = r.total ? Math.max(4, Math.round(100 * r.done / r.total)) : 4;
    return '<div class="hl-job"><div class="ph-note">Rating your commanders (' + fmt(r.done) + ' of ' + fmt(r.total) + ')' + (r.current ? ': ' + esc(r.current) : '') + '</div><div class="ph-progress"><i style="width:' + pct + '%"></i></div></div>';
  }
  if (!r.pending) return '';
  const what = none ? 'Rate ' + fmt(r.pending) + ' commanders' : 'Update ' + fmt(r.pending) + ' ratings';
  const note = none ? 'This builds each commander’s deck from your collection once and keeps the result, so it takes a few minutes. It also fills the commander scores in the Deck Builder.'
    : fmt(r.pending) + ' commanders are new, or share colors with cards you have added or removed since they were last rated.';
  return '<div class="hl-job"><div class="ph-note">' + note + '</div><button type="button" class="btn small" id="hl-rate">' + what + '</button></div>';
}

function packingHtml(pk, thr) {
  const head = '<div class="hl-h3">Decks you could build at the same time</div>';
  const btn = (label) => '<button type="button" class="btn small" id="hl-pack-go" style="margin-top:8px;">' + label + '</button>';
  if (pk.running) {
    const pct = pk.total ? Math.max(4, Math.round(100 * pk.done / pk.total)) : 4;
    return head + '<div class="hl-pack"><div class="ph-note" style="margin:0;">Building decks from what is left (' + fmt(pk.done) + ' of ' + fmt(pk.total) + ' commanders tried, ' + fmt(pk.found) + ' fit so far)' + (pk.current ? ': ' + esc(pk.current) : '') + '</div><div class="ph-progress"><i style="width:' + pct + '%"></i></div></div>';
  }
  const r = pk.result;
  const err = pk.error ? '<div class="ph-note" style="color:var(--missing);">Could not finish: ' + esc(pk.error) + '</div>' : '';
  if (!r) {
    return head + '<div class="hl-pack"><div>How many of your viable commanders could you build <b>at once</b>, with no two decks needing the same card? It goes through them best first, giving each the cards the earlier ones left over.</div><div class="ph-note">This builds up to a few hundred decks one after another, so it takes a few minutes, and the answer is kept until your collection changes.</div>' + btn('Work it out') + err + '</div>';
  }
  const n = r.decks.length;
  const chips = r.decks.map((d) => '<span class="ins-chip"' + tipAttr(tipHtml(d.name, [d.pct + '% of its EDHREC deck filled from cards no earlier deck uses', d.core_owned + ' of ' + d.core_total + ' signature cards owned' + (d.deck_type ? ' · ' + esc(d.deck_type) : '')], d.id ? [{ name: d.name, id: d.id }] : [], '', false)) + '>' + esc(d.name) + ' <b>' + d.pct + '%</b></span>').join('');
  const why = r.stopped === 'cap' ? 'It stopped counting at ' + n + '.' : 'It tried ' + fmt(r.tried) + ' of your ' + fmt(r.candidates) + ' viable commanders.';
  return head + '<div class="hl-pack"><div class="big">' + (n ? 'At least <b>' + n + '</b> deck' + (n === 1 ? '' : 's') + ' at once' : 'No deck fits at once: <b>0</b> found') + '</div>'
    + '<div class="ph-note">Each fills at least ' + thr + '% of its EDHREC deck from cards none of the others use (a card you own twice can go in two). ' + why + ' It tries the best decks first, so a different mix might fit one or two more.' + (pk.stale ? ' <b>This was worked out for an earlier version of your collection.</b>' : '') + '</div>'
    + (n ? '<details><summary>Show the ' + n + ' deck' + (n === 1 ? '' : 's') + '</summary><div class="ins-tribes">' + chips + '</div></details>' : '')
    + (pk.stale ? btn('Work it out again') : '') + err + '</div>';
}

function fixesHtml(fixes, fp) {
  if (!fixes || !fixes.length) return '';
  const colName = { W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green' };
  const roleName = { 'Ramp': 'ramp', 'Card draw': 'card draw', 'Interaction': 'interaction' };
  const blocks = fixes.map((f) => {
    const tiles = f.cards.map((c) => '<a class="hl-fc" target="_blank" rel="noopener noreferrer" href="' + esc(c.url || scryUrl(c.name)) + '" title="Open the cheapest listing">'
      + (c.scryfall_id ? '<img loading="lazy" alt="' + esc(c.name) + '" src="' + smallImg(c.scryfall_id) + '">' : '')
      + '<div class="nm">' + esc(c.name.split(' // ')[0]) + '</div><div class="pr" title="Cheapest nonfoil listing on ' + esc(STORES[c.store] || c.store || 'your stores') + (c.set ? ' (' + esc(c.set) + ' printing)' : '') + '">$' + Number(c.price).toFixed(2) + ' · ' + esc(c.store || '') + (c.set ? ' · ' + esc(c.set) : '') + '</div>' + (c.any ? '<div class="any">fits any deck</div>' : '') + '</a>').join('');
    return '<div class="hl-fix"><div class="hd"><b>' + colName[f.color] + ' ' + roleName[f.role] + '</b><span>you have ' + f.have + ', a deck wants about ' + f.target + '</span></div>'
      + (tiles ? '<div class="hl-fixcards">' + tiles + '</div>' : '<div class="ph-note">No popular card under $' + fp.max + ' that fills this and you do not own.</div>') + '</div>';
  }).join('');
  return '<div class="hl-h3">Cheap fixes for thin spots</div><div class="ph-note" style="margin:0 0 10px;">Popular cards (EDHREC rank ' + fmt(fp.rank) + ' or better) under $' + fp.max + ' that you do not own, for the spots above. Prices are for the printing shown, the cheapest nonfoil from ' + esc(priceStores) + '; click a card to open that listing.</div>' + blocks;
}

// Popular commanders for one color combination (click a cell of the grid): who people play, and how much of each one's deck your
// collection could fill, worked out one commander at a time with the same rating the builder uses.
let hlThr = { pct: 75, core: 25 };
const hlReady = {};   // commander name -> rating (from your saved ratings, or /research/buildable)
let hlIdeasSeq = 0;
function hlReadyHtml(sc) {
  if (!sc) return ['Checking your collection…', ''];
  if (sc.pct === undefined) return ['No EDHREC deck data to compare with', ''];
  const share = sc.core_total ? Math.round(100 * sc.core_owned / sc.core_total) : 100;
  const viable = sc.pct >= hlThr.pct && share >= hlThr.core;
  return ['You could fill ' + sc.pct + '% of its deck' + (sc.core_total ? ' · ' + sc.core_owned + ' of ' + sc.core_total + ' signature cards' : '') + (viable ? ' — viable' : ''), viable ? 'good' : (sc.pct >= 60 ? 'near' : '')];
}
const hlModal = document.getElementById('hl-modal');
function hlCloseIdeas() { hlIdeasSeq++; hlModal.classList.remove('show'); document.body.style.overflow = ''; }
document.getElementById('hl-modal-close').addEventListener('click', hlCloseIdeas);
hlModal.addEventListener('click', (e) => { if (e.target === hlModal) hlCloseIdeas(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && hlModal.classList.contains('show')) hlCloseIdeas(); });
function hlOpenIdeas(ci) {
  const mine = ++hlIdeasSeq, body = document.getElementById('hl-modal-body');
  const label = ci ? ci.split('').map((c) => ({ W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green' }[c])).join('-') : 'Colorless';
  document.getElementById('hl-modal-title').textContent = 'Popular ' + label + ' commanders';
  document.getElementById('hl-modal-sub').textContent = 'Most played first. Click one to research it.';
  body.innerHTML = '<div class="hl-ideas"><div class="ph-note" style="margin:0;">Finding popular commanders…</div><div class="load-bar ind"><i></i></div></div>';
  hlModal.classList.add('show'); document.body.style.overflow = 'hidden';
  fetch('/collection/commander-ideas?ci=' + encodeURIComponent(ci)).then((r) => r.json()).then((d) => {
    if (mine !== hlIdeasSeq) return;
    if (!d.commanders.length) { body.innerHTML = '<div class="ins-empty">No commanders with EDHREC play data in these colors.</div>'; return; }
    d.commanders.forEach((c) => { if (c.score && !hlReady[c.name]) hlReady[c.name] = c.score; });
    const tile = (c) => '<a class="hl-fc" target="_blank" rel="noopener noreferrer" href="/research?commander=' + encodeURIComponent(c.name) + '" title="Open this commander in Commander research">'
      + (c.id ? '<img loading="lazy" alt="' + esc(c.name) + '" src="' + smallImg(c.id) + '">' : '')
      + '<div class="nm">' + esc(c.name.split(' // ')[0]) + '</div><div class="rk">#' + fmt(c.rank) + ' as a commander</div>'
      + (c.owned ? '<span class="own">you own it</span>' : '') + '<div class="rd" data-name="' + esc(c.name) + '"></div></a>';
    body.innerHTML = '<div class="hl-ideas"><div class="hl-fixcards">' + d.commanders.map(tile).join('') + '</div></div>';
    const paint = (c) => { const el = body.querySelector('.rd[data-name="' + CSS.escape(c.name) + '"]'); if (!el) return; const [t, cls] = hlReadyHtml(hlReady[c.name]); el.textContent = t; el.className = 'rd ' + cls; };
    d.commanders.forEach(paint);
    (async () => {
      for (const c of d.commanders) {
        if (hlReady[c.name] || mine !== hlIdeasSeq) continue;
        try {
          const r = await (await fetch('/research/buildable?name=' + encodeURIComponent(c.name))).json();
          hlReady[c.name] = r.score && r.score.pct !== undefined ? r.score : { status: 'no-data' };
        } catch (e) { hlReady[c.name] = { status: 'no-data' }; }
        if (mine === hlIdeasSeq) paint(c);
      }
    })();
  }).catch(() => { if (mine === hlIdeasSeq) body.innerHTML = '<div class="ins-empty">Could not reach the server.</div>'; });
}

function healthHtml(r) {
  const h = r.health || {};
  const head = '<h2>Collection health ' + HEALTH_INFO + '</h2>';
  if (!h.rated) {
    return '<div class="card ins-section" id="hl-card">' + head + '<p class="ins-sub">Do you own enough variety to build a range of Commander decks? This scores that from how well your collection can fill each commander you own, and it needs those commanders rated first.</p>' + (healthJob(r, true) || '<p class="ins-sub">None of your commanders could be rated.</p>') + '</div>';
  }
  const p = h.parts;
  const part = (name, sub, score, tip) => '<div class="ins-theme hl-part ' + hlLevel(score) + '"' + tipAttr(tip) + '><div class="nm">' + name + '<small>' + sub + '</small></div>'
    + '<div class="ins-meter"><div class="fill" style="width:' + score + '%;"></div></div><div class="ins-pill">' + score + ' / 100</div></div>';
  const parts = part('Commanders you can build', fmt(p.reach.viable) + ' of ' + fmt(p.reach.rated) + ' are viable', p.reach.score,
      tipHtml('Commanders you can build', ['<b>' + fmt(p.reach.viable) + '</b> of the ' + fmt(p.reach.rated) + ' commanders you own are viable (' + h.thresholds.pct + '%+ of the deck filled, ' + h.thresholds.core + '%+ of the signature cards owned).', 'Full marks at ' + p.reach.full + ' viable commanders.'], null, 'Weight: 30%'))
    + part('Color combinations covered', p.colors.covered + ' of ' + p.colors.total + ' have a viable commander', p.colors.score,
      tipHtml('Color combinations covered', ['A combination counts when at least one viable commander has exactly that color identity, colorless included.', '<b>' + p.colors.covered + '</b> of the 32 are covered. The grid below shows which.'], null, 'Weight: 25%'))
    + part('Different plans', p.spread.types + ' deck types among them', p.spread.score,
      tipHtml('Different plans', ['Each viable commander plays one EDHREC deck type (tokens, aristocrats, spellslinger...). <b>' + p.spread.types + '</b> different ones turn up.', 'Full marks at ' + p.spread.full + '.'], null, 'Weight: 20%'))
    + part('Ramp, draw and interaction', 'enough in the colors they play', p.roles.score,
      tipHtml('Ramp, draw and interaction', ['For each viable commander: how much of about 10 ramp, 10 card draw and 10 removal or counterspells your colors give it, judged by its weakest of the three. This is the average.', 'Only single-color and colorless cards count, so it is a floor: multicolor cards would add to it.'], null, 'Weight: 25%'));

  const bySize = [[], [], [], [], [], []];
  h.combos.forEach((c) => bySize[c.ci.length].push(c));
  const sizeName = ['No color', 'One color', 'Two colors', 'Three colors', 'Four colors', 'Five colors'];
  const cell = (c) => {
    const cls = c.viable ? 'v' : (c.owned ? 'o' : 'n');
    const lines = c.owned ? ['<b>' + c.viable + '</b> viable of the ' + c.owned + ' commander' + (c.owned === 1 ? '' : 's') + ' you own in these colors']
      : ['You do not own a commander in these colors.'];
    if (!c.viable && c.closest) lines.push('Closest: <b>' + esc(c.closest.name) + '</b>, ' + c.closest.pct + '% filled, ' + c.closest.core_owned + ' of ' + c.closest.core_total + ' signature cards owned.');
    lines.push('Click for the most popular commanders in these colors.');
    const top = c.viable ? c.top : (c.closest ? [{ name: c.closest.name, id: c.closest.id }] : []);
    return '<div class="hl-cell ' + cls + '" data-ci="' + c.ci + '"' + tipAttr(tipHtml(c.label + (c.ci ? ' (' + c.ci + ')' : ''), lines, top, '', c.viable ? 'Best' : false)) + '><span class="pips">' + hlPips(c.ci) + '</span><b>' + (c.owned ? c.viable : '\u2013') + '</b><span class="nm">' + esc(c.label) + '</span></div>';
  };
  const grid = bySize.map((cs, i) => '<div class="hl-group"><span class="lbl">' + sizeName[i] + '</span><div class="hl-cells">' + cs.map(cell).join('') + '</div></div>').join('')
    + '<div class="hl-key"><span><i class="v"></i>Has a viable commander</span><span><i class="o"></i>You own commanders here, none viable yet</span><span><i class="n"></i>No commander owned</span><span>Click a combination for popular commanders to look at</span></div>';

  const arch = h.archetypes.slice(0, 18).map((a) => '<span class="ins-chip">' + esc(a.name) + ' <b>' + a.count + '</b></span>').join('')
    + (h.archetypes.length > 18 ? '<span class="ins-chip" style="color:var(--text-dim);">+' + (h.archetypes.length - 18) + ' more</span>' : '');
  const tips = h.tips.length ? '<div class="hl-h3">What would help most</div><ul class="hl-tips">' + h.tips.map((t) => '<li>' + esc(t.text) + '</li>').join('') + '</ul>' : '';
  const sum = 'You own <b>' + fmt(h.viable) + '</b> commander' + (h.viable === 1 ? '' : 's') + ' that can be built to a decent standard, covering <b>' + p.colors.covered + ' of 32</b> color combinations and <b>' + p.spread.types + '</b> different deck types.';
  const stale = r.running ? '' : (r.pending ? '<div class="ph-note">The score uses the ratings as they are until you update them.</div>' : '');
  return '<div class="card ins-section" id="hl-card">' + head
    + '<p class="ins-sub">Do you own enough variety to build a range of Commander decks? Each commander you own is rated by how much of its EDHREC deck your collection can fill.</p>'
    + '<div class="hl-top"><div class="hl-score">' + h.score + '<small>/ 100</small></div><div><span class="hl-grade ' + hlLevel(h.score) + '">' + esc(h.grade) + '</span><div class="hl-sum">' + sum + '</div></div></div>'
    + parts + packingHtml(r.packing || {}, h.thresholds.pct)
    + '<div class="hl-h3">Color combinations, with the number of viable commanders in each</div>' + grid
    + '<div class="hl-h3">Plans your viable commanders play</div><div class="ins-tribes">' + arch + '</div>'
    + tips + fixesHtml(r.fixes, r.fix_price || {}) + healthJob(r, false) + stale
    + '<p class="ins-note" style="margin-top:14px;">Based on ' + fmt(h.rated) + ' rated commanders' + (h.no_data ? ' (' + fmt(h.no_data) + ' more had no EDHREC data and are left out)' : '') + '. Hover any part for how it is worked out.</p></div>';
}

let healthTimer = null;
function loadHealth() {
  clearTimeout(healthTimer);
  fetch('/collection/health').then((r) => r.json()).then((r) => {
    const el = document.getElementById('ins-health');
    if (!el) return;
    if (r.error) { el.innerHTML = ''; return; }
    el.innerHTML = healthHtml(r);
    const b = document.getElementById('hl-rate');
    if (b) b.addEventListener('click', () => { b.disabled = true; fetch('/builder/commander-scores/start', { method: 'POST' }).then(() => setTimeout(loadHealth, 500)); });
    if (r.health && r.health.thresholds) hlThr = r.health.thresholds;
    document.querySelectorAll('.hl-cell').forEach((el) => el.addEventListener('click', () => hlOpenIdeas(el.dataset.ci)));
    const pg = document.getElementById('hl-pack-go');
    if (pg) pg.addEventListener('click', () => { pg.disabled = true; fetch('/collection/packing/start', { method: 'POST' }).then(() => setTimeout(loadHealth, 500)); });
    if (r.running || (r.packing && r.packing.running)) healthTimer = setTimeout(loadHealth, 2500);
  }).catch(() => {});
}

// ---- Simulation coverage: how much of the collection the goldfish simulations read (brewlist/coverage.py) ----
let covTimer = null;
function covHtml(r) {
  const head = '<h2>Simulation coverage</h2>';
  const sub = '<p class="ins-sub">The simulations play cards by reading their rules text line by line. This audit reads every card you own the same way and says which lines change how a card plays, so you can see what the simulations still ignore.</p>';
  const job = r.job || {};
  if (!r.audited) {
    return '<div class="card ins-section" id="cov-card">' + head + sub
      + '<p class="ins-sub">' + (job.running ? 'Reading your collection now. This takes a few minutes.' : 'Not run yet.') + '</p>'
      + (job.running ? '' : '<button type="button" class="btn small" id="cov-run">Audit my collection</button>') + (job.error ? '<p class="ins-note">The audit failed: ' + esc(job.error) + '</p>' : '') + '</div>';
  }
  const s = r.summary, total = s.cards || 1;
  const tile = (value, label, sub, tip) => '<div class="stat-tile"' + (tip || '') + '><div class="stat-value">' + value + '</div><div class="stat-label">' + label + '</div>' + (sub ? '<div class="stat-sub">' + sub + '</div>' : '') + '</div>';
  const pct = (n) => (100 * n / total).toFixed(1) + '%';
  const tiles = '<div class="stat-tiles">'
    + tile(fmt(s.verified), 'Fully read and checked', pct(s.verified) + ' of ' + fmt(s.cards) + ' cards', ' title="Every rules line changes the card or is one the goldfish never meets, and the reading was checked against the card: a test names it, or its readings were reviewed."')
    + tile(fmt(s.na || 0), "Doesn't apply to goldfishing", pct(s.na || 0), ' title="Every rules line is one a goldfish game never meets (ward, counter target spell, destroy target creature and the like), or the card has no rules text. The Rules lines skipped below say why."')
    + tile(fmt(s.todo || 0), 'Still to do', pct(s.todo || 0), ' title="' + fmt(s.read) + ' read but not yet checked against the card, ' + fmt(s.changed || 0) + ' checked but read differently since, ' + fmt(s.unseen || 0) + ' with a line no probe game uses, ' + fmt(s.gaps) + ' with a line the simulation does not read or reads only in part."')
    + tile(fmt(s.gaps), 'Of those, a line not read', pct(s.gaps), ' title="At least one line of rules text is not read, or is read without its condition, count or limit. These need modelling, or a reason the goldfish never meets them."') + '</div>';
  const bar = '<div class="ins-colorbar" style="margin-bottom:14px;"><div style="width:' + pct(s.verified) + ';background:#4f9d69;"></div><div style="width:' + pct(s.na || 0) + ';background:#6fa8c9;"></div><div style="width:' + pct((s.todo || 0) - s.gaps) + ';background:#c9a227;"></div><div style="width:' + pct(s.gaps) + ';background:#b5533c;"></div></div>';
  let stale = '';
  if (job.running) stale = '<div class="hl-job"><div class="ph-note">Auditing now. This takes a few minutes.</div></div>';
  else if (r.pending || r.code_changed) {
    const why = [];
    if (r.pending) why.push(fmt(r.pending) + ' card' + (r.pending === 1 ? ' is' : 's are') + ' new or changed since the last audit' + (r.pending_names.length ? ' (' + r.pending_names.slice(0, 4).map(esc).join(', ') + (r.pending > 4 ? ', ...' : '') + ')' : ''));
    if (r.code_changed) why.push('the simulation rules changed since the last audit, so every card needs reading again');
    stale = '<div class="hl-job"><div class="ph-note">Out of date: ' + why.join(', and ') + '.</div><button type="button" class="btn small" id="cov-run">Audit now</button></div>';
  }
  const fams = (r.families || []).map((f) => '<details class="cov-fam"><summary><b>' + fmt(f.count) + '</b> ' + esc(f.text) + '</summary><div class="ins-tribes">'
    + f.cards.map((n) => '<span class="ins-chip">' + esc(n.split(' // ')[0]) + '</span>').join('') + (f.count > f.cards.length ? '<span class="ins-chip" style="color:var(--text-dim);">+' + fmt(f.count - f.cards.length) + ' more</span>' : '') + '</div></details>').join('');
  const skips = (r.skipped || []).map((f) => '<details class="cov-fam"><summary><b>' + fmt(f.count) + '</b> card' + (f.count === 1 ? '' : 's') + ': ' + esc(f.reason) + '</summary><div class="ins-tribes">'
    + f.cards.map((n) => '<span class="ins-chip">' + esc(n.split(' // ')[0]) + '</span>').join('') + (f.count > f.cards.length ? '<span class="ins-chip" style="color:var(--text-dim);">+' + fmt(f.count - f.cards.length) + ' more</span>' : '') + '</div></details>').join('');
  const flagBlock = (r.flagged || []).length ? '<details class="cov-skipped" style="margin-top:16px;"><summary style="cursor:pointer;font-weight:600;font-size:1rem;">Misreadings found in review <span style="font-weight:400;color:var(--text-dim);font-size:0.85rem;">(' + fmt(r.flagged.length) + ' cards)</span></summary><p class="ins-sub">Cards whose reading was checked against the text and found to drop something that matters. They count as still to do until fixed.</p>' + r.flagged.map((f) => '<p class="ins-sub"><b>' + esc(f.name.split(' // ')[0]) + '</b>: ' + esc(f.note) + '</p>').join('') + '</details>' : '';
  const skipBlock = skips ? '<details class="cov-skipped" style="margin-top:16px;"><summary style="cursor:pointer;font-weight:600;font-size:1rem;">Rules lines skipped on purpose <span style="font-weight:400;color:var(--text-dim);font-size:0.85rem;">(' + fmt(r.skipped_lines) + ' lines on ' + fmt(r.skipped_cards) + ' cards)</span></summary><p class="ins-sub">These lines can not change a goldfish game, so the audit counts them as handled instead of unread: nobody blocks, removes or counters anything, and the opponents never cast, discard or attack. Open a reason to see which cards.</p>' + skips + '</details>' : '';
  return '<div class="card ins-section" id="cov-card">' + head + sub + tiles + bar + stale + skipBlock
    + '<details class="cov-wordings" style="margin-top:16px;"><summary style="cursor:pointer;font-weight:600;font-size:1rem;">Wordings the simulations do not read yet <span style="font-weight:400;color:var(--text-dim);font-size:0.85rem;">(' + fmt(r.wordings) + ')</span></summary><p class="ins-sub">' + fmt(r.wordings) + ' different wordings across your cards, the most common first. Many are rules that do not matter in a goldfish game (what an opponent does, combat tricks).</p>'
    + fams + (r.wordings > (r.families || []).length ? '<p class="ins-note">Showing the ' + (r.families || []).length + ' most common. Run <code>python3 -m brewlist.coverage --gaps</code> for the rest, or <code>--card "Name"</code> for one card.</p>' : '') + '</details></div>';
}

function loadCoverage() {
  clearTimeout(covTimer);
  fetch('/collection/coverage').then((r) => r.json()).then((r) => {
    const el = document.getElementById('ins-coverage');
    if (!el) return;
    if (r.error) { el.innerHTML = ''; return; }
    el.innerHTML = covHtml(r);
    const b = document.getElementById('cov-run');
    if (b) b.addEventListener('click', () => { b.disabled = true; fetch('/collection/coverage/run', { method: 'POST' }).then(() => setTimeout(loadCoverage, 600)); });
    if (r.job && r.job.running) covTimer = setTimeout(loadCoverage, 3000);
  }).catch(() => {});
}

// ---- Bracket staples: Game Changers, tutors, fast mana (what moves a deck up the brackets) ----
function staplesHtml(st) {
  if (!st || !st.groups) return '';
  const gcMax = st.gc_max || {};
  const note = {
    gc: 'Wizards’ list of cards that raise a deck’s bracket. A Bracket 1-2 deck plays ' + (gcMax['1-2'] === 0 ? 'none' : 'up to ' + gcMax['1-2']) + '; Bracket 3 allows up to ' + gcMax['3'] + ', none of them Permanent Fast Mana; Bracket 4 allows up to ' + gcMax['4'] + ', at most three of them Permanent Fast Mana.',
    tutor: 'Cards that search for a specific card. Land-fetchers like Cultivate are not counted. This is the same count Analyze uses in its Rule 0 line.',
    fast: 'Mana sources that cost one mana or less (Sol Ring, Moxen, rituals), plus lands that tap for extra mana (Ancient Tomb, Mishra’s Workshop).'
  };
  const lbl = { gc: 'Game Changers you own', tutor: 'Tutors you own', fast: 'Fast mana you own' };
  const blocks = st.groups.map((g) => '<div class="ins-staple" data-key="staple:' + g.key + '" data-title="' + esc(g.label) + '"'
    + tipAttr(tipHtml(g.label, ['You own <b>' + fmt(g.owned) + '</b> of the ' + fmt(g.pool) + ' Commander-legal cards that count'], g.top, 'Click to see them, or for the most popular ones you do not own yet'))
    + '><div class="n">' + fmt(g.owned) + '<small>of ' + fmt(g.pool) + '</small></div><div class="lb">' + lbl[g.key] + '</div><p>' + note[g.key] + '</p>'
    + (!g.names.length ? '<div class="ph-note" style="margin-top:10px;">None yet. Click for the most popular ones.</div>' : '') + (g.names.length ? '<div class="ins-tribes">' + g.names.slice(0, 6).map((n) => '<span class="ins-chip">' + esc(n.split(' // ')[0]) + '</span>').join('') + (g.owned > 6 ? '<span class="ins-chip" style="color:var(--text-dim);">+' + (g.owned - 6) + ' more</span>' : '') + '</div>' : '')
    + '</div>').join('');
  return '<div class="card ins-section"><h2>Bracket staples</h2><p class="ins-sub">The cards that decide how high a deck sits in the brackets and how fast it plays. Click one to see the cards you own, or the most popular ones you do not.</p><div class="ins-staples">' + blocks + '</div></div>';
}

// Slow first loads (a big collection's insights; looking up foil printings on Scryfall) show what the server is doing: poll its progress
// while `active()` says the page is still waiting, and write it into the label and bar.
function watchProgress(labelId, barId, active) {
  const tick = () => {
    if (!active()) return;
    fetch('/collection/progress').then((r) => r.json()).then((p) => {
      const lab = document.getElementById(labelId), bar = document.getElementById(barId);
      if (!active() || !lab || !bar || !p.running) return;
      if (p.kind === 'printings') { lab.textContent = p.label + ' (' + p.step + ' of ' + p.total + ')'; bar.style.width = Math.max(4, Math.round(100 * p.step / p.total)) + '%'; }
      else if (p.step) { lab.textContent = p.label + ' (' + p.step + ' of ' + p.total + ')'; bar.style.width = Math.round(100 * (p.step - 0.5) / p.total) + '%'; }
    }).catch(() => {}).then(() => { if (active()) setTimeout(tick, 300); });
  };
  tick();
}
let insPolling = true;
watchProgress('ins-prog-label', 'ins-prog-bar', () => insPolling);
fetch('/collection/data').then((r) => r.json()).then((d) => {
  insPolling = false;
  const el = document.getElementById('insights');
  if (d.error) { el.innerHTML = '<div class="card"><p>' + esc(d.error) + '</p><a class="btn small" href="/">Go to Setup</a></div>'; return; }
  if (d.price_stores && d.price_stores.length) priceStores = d.price_stores.join(', ');
  el.innerHTML = snapshotHtml(d.snapshot) + '<div id="ins-hist"></div><div id="ins-health"></div><div id="ins-coverage"></div>' + staplesHtml(d.staples) + colorsHtml(d.colors) + rolesHtml(d.roles) + themesHtml(d.themes) + typesHtml(d.types)
    + '<p class="ins-note">All of this is worked out on your computer from your collection and the local card database (' + fmt(d.pool_size) + ' Commander-legal nonland cards; you own ' + d.baseline_pct + '% of them). Nothing is sent anywhere.</p>';
  paintHeat(); loadHistPanel(); loadHealth(); loadCoverage();
}).catch(() => { insPolling = false; showError('Could not reach the server.'); document.getElementById('insights').innerHTML = ''; });
"""


def render_collection_page(page_style: str, header_html: str, footer_html: str, shared_scripts: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>Brewlist -- Collection</title>
<style>{page_style}</style>
<style>{COLLECTION_STYLE}</style>
</head>
<body>
<main class="wide">
  {header_html}
  {COLLECTION_BODY}
  {footer_html}
</main>
<script>
{COLLECTION_SCRIPT}
{shared_scripts}
</script>
</body>
</html>
"""
