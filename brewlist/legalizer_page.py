"""The Legalizer page (/legalizer): paste a Moxfield or Archidekt link, pick a bracket, read what isn't legal and why, and swap each card
for something you own or a popular card to buy. Picking another bracket checks the same deck again.

Pure presentation. app.py supplies the shared page shell (style, header, footer, scripts) and the routes the page calls
(/legalizer/load, /legalizer/check, /legalizer/options); legalizer.py does the checking.
"""

import json

from .cardbox import CARDBOX_CSS, CARDBOX_HTML
from .cardpic import CARDPIC_CSS, CARDPIC_HTML, CARDPIC_JS
from .thumb_lightbox import THUMB_LIGHTBOX_JS
from .legalizer import BRACKET_COLUMNS, LIMITS, bracket_rules
from .landscape import LANDSCAPE_CSS, LANDSCAPE_JS

LEGALIZER_STYLE = LANDSCAPE_CSS + CARDBOX_CSS + CARDPIC_CSS + """
.lg-panel { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px; padding:16px 18px 18px; margin-bottom:18px; }
.lg-panel h2 { font-family:var(--serif); font-weight:600; font-size:1.3rem; color:var(--accent); margin:0 0 6px; }
.lg-sub { color:var(--text-dim); font-size:0.85rem; margin:0 0 12px; }
.lg-load { display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
.lg-url-wrap { position:relative; display:flex; flex:1 1 320px; min-width:0; }
.lg-clear { position:absolute; right:6px; top:50%; transform:translateY(-50%); width:24px; height:24px; border:0; border-radius:50%; background:transparent; color:var(--text-dim); font-size:1.2rem; line-height:1; cursor:pointer; padding:0; }
.lg-clear:hover { background:var(--card-border); color:var(--text); }
.lg-load input[type=text] { flex:1 1 auto; width:100%; margin:0; padding-right:34px; min-width:0; padding:9px 34px 9px 12px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.95rem; }
.lg-deck { margin:14px 0 4px; font-size:0.95rem; }
.lg-deck a { color:var(--accent); }
.lg-deck small { color:var(--text-dim); }
.lg-brackets { display:flex; flex-wrap:wrap; gap:8px; margin:8px 0 4px; }
.lg-brackets button { position:relative; cursor:pointer; text-align:left; padding:9px 14px; border-radius:10px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font:inherit; flex:1 1 170px; max-width:260px; }
.lg-brackets button small { display:block; color:var(--text-dim); font-size:0.74rem; margin-top:2px; }
.lg-brackets button:hover { border-color:var(--accent); }
.lg-brackets button.on { border-color:var(--accent); background:color-mix(in srgb, var(--accent) 16%, var(--bg)); }
.lg-brackets button:disabled { opacity:0.6; cursor:default; }
.lg-info { position:absolute; top:7px; right:8px; width:20px; height:20px; line-height:18px; text-align:center; border-radius:50%; border:1px solid var(--card-border); color:var(--text-dim); font-size:0.8rem; }
.lg-info:hover, .lg-info:focus-visible { color:var(--accent); border-color:var(--accent); outline:none; }
#lg-rules { position:fixed; inset:0; z-index:700; background:rgba(0,0,0,0.78); display:flex; align-items:center; justify-content:center; padding:10px 20px; }
#lg-rules[hidden] { display:none; }
.lg-rules-box { position:relative; width:min(1180px, 100%); max-height:95vh; overflow:auto; background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:14px; padding:14px 24px 10px; line-height:1.35; }
.lg-rules-box h2 { margin:0 0 2px; font-family:var(--serif); font-size:1.3rem; }
.lg-rules-close { position:absolute; top:10px; right:12px; width:32px; height:32px; border-radius:50%; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:1.2rem; line-height:1; cursor:pointer; }
.lg-rules-close:hover { color:var(--accent); border-color:var(--accent); }
.lg-always { display:grid; grid-template-columns:repeat(4, minmax(0, 1fr)); gap:6px 18px; margin:6px 0 6px; padding:6px 14px; border:1px solid var(--card-border); border-radius:10px; }
.lg-always b { font-size:0.84rem; margin-right:6px; } .lg-always span { font-size:0.78rem; color:var(--text-dim); }
.lg-always h3 { grid-column:1 / -1; margin:0; font-size:0.74rem; font-weight:600; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.06em; }
table.lg-matrix { width:100%; border-collapse:separate; border-spacing:0; table-layout:fixed; }
.lg-matrix th, .lg-matrix td { padding:4px 12px; text-align:left; vertical-align:top; border-top:1px solid var(--card-border); }
.lg-matrix thead th { border-top:0; vertical-align:bottom; cursor:pointer; font-weight:600; }
.lg-matrix .num { color:var(--accent); margin-right:2px; }
.lg-matrix tr.soft td.exp { font-size:0.76rem; font-weight:400; color:var(--text-dim); }
.lg-matrix tr.soft th.rule { font-size:0.82rem; color:var(--text-dim); font-weight:600; }
.lg-matrix tr.unless th.rule { color:var(--accent); font-size:0.78rem; text-transform:uppercase; letter-spacing:0.05em; }
.lg-matrix tr.unless td { font-size:0.78rem; font-weight:400; color:var(--text-dim); }
.lg-matrix th.rule { width:30%; cursor:default; font-weight:600; }
.lg-matrix th.rule span { display:block; margin-top:2px; font-weight:400; font-size:0.78rem; color:var(--text-dim); }
.lg-matrix td { font-size:1rem; font-weight:600; }
.lg-matrix td small { display:block; margin-top:1px; font-size:0.72rem; font-weight:400; color:var(--text-dim); }
.lg-matrix tr.sub th.rule { padding-left:26px; }
.lg-matrix td.no { color:#ff8a7a; } .lg-matrix td.yes { color:var(--owned); } .lg-matrix td.mid { color:var(--accent); }
.lg-matrix .pick { background:color-mix(in srgb, var(--accent) 12%, transparent); }
.lg-matrix thead th.pick { border-radius:10px 10px 0 0; box-shadow:inset 0 2px 0 var(--accent); }
.lg-rules-notes { margin:6px 0 0; padding:0 0 0 18px; color:var(--text-dim); font-size:0.78rem; }
@media (max-width:820px) { .lg-always { grid-template-columns:1fr 1fr; } .lg-matrix th.rule { width:42%; } .lg-matrix th, .lg-matrix td { padding:7px 6px; } }
.lg-again { color:var(--text-dim); font-size:0.78rem; margin:4px 0 0; }
.lg-verdict { font-size:1.05rem; margin:0 0 6px; }
.lg-verdict.ok { color:var(--owned); }
.lg-verdict.bad { color:var(--missing); }
.lg-notes { color:var(--text-dim); font-size:0.82rem; margin:6px 0 0; }
.lg-limits { margin:10px 0 0; padding:0; list-style:none; }
.lg-limits li { font-size:0.85rem; padding:6px 10px; margin:0 0 6px; border-left:3px solid var(--accent); background:var(--bg); border-radius:0 8px 8px 0; }
.lg-limits li.covered { opacity:0.75; }
.lg-limits b { color:var(--accent); }
.lg-cards { margin:14px 0 0; display:flex; flex-direction:column; gap:10px; }
.lg-card { display:grid; grid-template-columns:64px minmax(0, 1fr) auto; gap:12px; align-items:start; padding:10px; border:1px solid var(--card-border); border-radius:12px; background:var(--bg); }
.lg-card > .cp { width:64px; }
.lg-card h3 { margin:0 0 2px; font-size:1rem; }
.lg-card h3 small { color:var(--text-dim); font-weight:400; margin-left:6px; }
.lg-reasons { margin:4px 0 0; padding-left:18px; font-size:0.84rem; }
.lg-reasons li { margin:2px 0; }
.lg-tag { display:inline-block; font-size:0.7rem; padding:1px 7px; border-radius:99px; margin-left:6px; vertical-align:middle; border:1px solid var(--card-border); }
.lg-tag.must { color:var(--missing); border-color:var(--missing); }
.lg-tag.cut { color:var(--accent); border-color:var(--accent); }
/* the builder's round icon buttons (its ⇄ swap button), so a row doesn't spend a column on a word */
.lg-icon-btn { width:26px; height:26px; padding:0; display:inline-flex; align-items:center; justify-content:center; border-radius:50%; font-size:0.95rem; line-height:1; flex-shrink:0; }
.lg-options { grid-column:1 / -1; display:grid; grid-template-columns:repeat(auto-fit, minmax(300px, 1fr)); gap:14px; padding-top:10px; border-top:1px solid var(--card-border); }
.lg-options h4 { margin:0 0 6px; font-size:0.85rem; color:var(--accent); }
.lg-opt { display:grid; grid-template-columns:44px minmax(0, 1fr) auto; gap:9px; align-items:center; padding:5px 0; font-size:0.84rem; }
.lg-opt > .cp { width:44px; }
.lg-opt .cp-flip { width:18px; height:18px; font-size:0.62rem; }
.lg-opt .why { color:var(--text-dim); font-size:0.75rem; }
.lg-opt .price { color:var(--text-dim); font-size:0.78rem; white-space:nowrap; }
.lg-opt a { color:var(--accent); }
.lg-empty { color:var(--text-dim); font-size:0.82rem; }
.lg-swaps { margin:14px 0 0; padding-top:10px; border-top:1px solid var(--card-border); font-size:0.85rem; }
.lg-swaps ul { margin:6px 0; padding-left:18px; }
.lg-link { background:none; border:none; padding:0 0 0 10px; color:var(--accent); cursor:pointer; font:inherit; font-size:0.8rem; text-decoration:underline; }
.lg-swaps li { margin:3px 0; }
.lg-actions { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-top:10px; }
#lg-print { display:none; }
/* the deck being worked on, kept in view while the page scrolls */
.lg-now { position:sticky; top:var(--lg-top, 0px); z-index:40; display:flex; flex-wrap:wrap; gap:6px 14px; align-items:center; margin:0 0 14px; padding:9px 14px; border:1px solid var(--accent); border-radius:12px; background:color-mix(in srgb, var(--accent) 14%, var(--bg-elevated)); box-shadow:0 6px 18px rgba(0,0,0,0.45); }
.lg-now[hidden] { display:none; }
.lg-now .lbl { font-size:0.72rem; text-transform:uppercase; letter-spacing:0.07em; color:var(--text-dim); }
.lg-now b { font-family:var(--serif); font-size:1.05rem; }
.lg-now b a { color:inherit; }
.lg-now small { color:var(--text-dim); }
.lg-now .sep { flex:1 1 auto; }
.lg-now.flash { animation:lg-flash 1.2s ease-out; }
@keyframes lg-flash { from { background:var(--accent); } }
/* several decks at once: a list of links (or a folder, through the bookmark) checked against one bracket */
details.lg-multi { margin:14px 0 0; border-top:1px solid var(--card-border); padding-top:10px; }
details.lg-multi > summary { cursor:pointer; font-weight:600; color:var(--accent); }
.lg-multi textarea { width:100%; min-height:90px; box-sizing:border-box; margin-top:8px; padding:8px 10px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font:inherit; font-size:0.85rem; }
.lg-multi select { padding:8px 10px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); }
.lg-multi a.lg-bm { display:inline-block; padding:4px 10px; border:1px dashed var(--accent); border-radius:8px; color:var(--accent); text-decoration:none; font-size:0.85rem; cursor:grab; }
table.lg-mtable { width:100%; border-collapse:collapse; margin-top:10px; font-size:0.88rem; }
.lg-mtable td { padding:6px 8px; border-top:1px solid var(--card-border); vertical-align:middle; }
.lg-mtable td.st { white-space:nowrap; } .lg-mtable td.st.ok { color:var(--owned); } .lg-mtable td.st.bad { color:var(--missing); } .lg-mtable td.st.err { color:var(--text-dim); }
.lg-mtable small { color:var(--text-dim); display:block; font-size:0.74rem; }
/* the page in two columns on a wide screen: the deck and its results on the left, the card list kept in view on the right */
.lg-layout { display:flex; flex-direction:column; }
.lg-side { order:-1; }   /* on a narrow screen the list is the collapsible bar above the deck box */
.lg-main { min-width:0; }
@media (min-width:1180px) {
  .lg-layout { display:grid; grid-template-columns:minmax(0, 1fr) 400px; gap:18px; align-items:start; }
  .lg-side { order:0; position:sticky; top:calc(var(--lg-top, 0px) + 12px); max-height:calc(100vh - var(--lg-top, 0px) - 24px); overflow:auto; }
  .lg-side .lg-panel { margin-bottom:0; }
  details.lg-list.side > summary { cursor:default; }
  details.lg-list.side > summary::before { display:none; }
  .lg-side .lg-li { grid-template-columns:44px minmax(0, 1fr) auto; }
  .lg-side .lg-li .lg-seg { grid-column:2 / 4; justify-self:start; }
  .lg-side .lg-li .rm { grid-row:1; grid-column:3; }
}
/* the card list: cards picked to get hold of, marked off as they are obtained */
details.lg-list > summary { cursor:pointer; list-style:none; font-family:var(--serif); font-weight:600; font-size:1.3rem; color:var(--accent); }
details.lg-list > summary::-webkit-details-marker { display:none; }
details.lg-list > summary::before { content:"\\25B8"; display:inline-block; width:1.1em; transition:transform 0.15s; }
details.lg-list[open] > summary::before { transform:rotate(90deg); }
details.lg-list > summary small { font-family:inherit; font-weight:400; font-size:0.82rem; color:var(--text-dim); margin-left:8px; }
.lg-list-bar { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin:10px 0; }
.lg-list-bar select { padding:7px 9px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); max-width:100%; min-width:0; text-overflow:ellipsis; }
.lg-list-bar .sep { flex:1 1 auto; }
.lg-list-bar select, .lg-list-bar .btn { height:36px; box-sizing:border-box; }
.lg-list-bar .btn { padding-top:0; padding-bottom:0; }
.lg-load input[type=text], .lg-load .btn { height:40px; box-sizing:border-box; }
.lg-load .btn { padding-top:0; padding-bottom:0; }
.lg-list-deck { margin:14px 0 4px; font-size:0.95rem; font-weight:600; }
.lg-list-deck a { color:var(--accent); }
.lg-li { display:grid; grid-template-columns:44px minmax(0, 1fr) auto auto; gap:10px; align-items:center; padding:6px 0; border-top:1px solid var(--card-border); font-size:0.9rem; }
.lg-li > .cp { width:44px; }
.lg-li .nm small { color:var(--text-dim); margin-left:6px; }
.lg-li .rp { color:var(--text-dim); font-size:0.78rem; margin-top:1px; }
.lg-li .rp b { color:var(--text); font-weight:600; }
.lg-li.done .nm > b { text-decoration:line-through; color:var(--text-dim); }
.lg-li input[type=number] { width:52px; padding:4px 6px; border-radius:6px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); margin:0; }
.lg-seg { display:inline-flex; border:1px solid var(--card-border); border-radius:8px; overflow:hidden; }
.lg-seg button { border:0; background:var(--bg); color:var(--text-dim); padding:5px 10px; font:inherit; font-size:0.78rem; cursor:pointer; border-left:1px solid var(--card-border); }
.lg-seg button:first-child { border-left:0; }
.lg-seg button:hover { color:var(--text); }
.lg-seg button.on { background:color-mix(in srgb, var(--accent) 22%, var(--bg)); color:var(--text); font-weight:600; }
.lg-list-add { margin-top:12px; }
.lg-list-add textarea { width:100%; min-height:70px; box-sizing:border-box; padding:8px 10px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font:inherit; font-size:0.88rem; }
.lg-icon-btn.on { color:var(--owned); border-color:var(--owned); }
/* the list popup: the same one the compare report's Shopping list uses (a text box of "qty name" lines, Close, Copy to Clipboard) */
#lg-copy-modal { position:fixed; inset:0; z-index:700; background:rgba(0,0,0,0.6); display:flex; align-items:center; justify-content:center; padding:20px; }
#lg-copy-modal[hidden] { display:none; }
.lg-copy-box { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px; padding:20px; max-width:460px; width:100%; box-shadow:var(--shadow); }
.lg-copy-box h2 { margin:0 0 4px; font-family:var(--serif); font-weight:600; font-size:1.1rem; }
.lg-copy-box p.hint { margin:0 0 12px; color:var(--text-dim); font-size:0.8rem; }
.lg-copy-box textarea { width:100%; height:320px; box-sizing:border-box; background:var(--bg); color:var(--text); border:1px solid var(--card-border); border-radius:8px; padding:10px; font-family:ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size:0.85rem; resize:vertical; }
.lg-copy-actions { display:flex; gap:10px; margin-top:12px; justify-content:flex-end; }
@media (max-width:600px) { .lg-li { grid-template-columns:44px minmax(0, 1fr) auto; } .lg-li .lg-seg { grid-column:2 / 4; justify-self:start; } .lg-li .rm { grid-row:1; grid-column:3; } }
.lg-soft { margin:14px 0 0; padding:10px 14px; border:1px dashed var(--card-border); border-radius:10px; }
.lg-soft h3 { margin:0; font-size:1rem; }
.lg-soft-item { display:flex; gap:12px; align-items:center; margin:8px 0; }
.lg-soft-item p { margin:0; font-size:0.9rem; color:var(--text-dim); }
.lg-soft-pics { display:flex; gap:6px; flex:0 0 auto; }
.lg-soft-pics > .cp { width:56px; }
@media print {
  @page { margin:14mm; }
  html, body { background:#fff !important; color:#111 !important; }
  main.wide > *:not(#lg-print) { display:none !important; }
  main.wide { max-width:none !important; padding:0 !important; margin:0 !important; }
  #lg-print { display:block; font-family:-apple-system, "Segoe UI", Helvetica, Arial, sans-serif; font-size:10.5pt; line-height:1.4; color:#111; }
  #lg-print h1 { font-family:inherit; font-weight:700; color:#111; font-size:20pt; margin:0 0 2pt; }
  #lg-print h2 { font-size:13pt; margin:16pt 0 4pt; border-bottom:1px solid #999; padding-bottom:2pt; }
  #lg-print .pr-sub { color:#555; margin:0 0 10pt; }
  #lg-print table { width:100%; border-collapse:collapse; margin:4pt 0; }
  #lg-print th, #lg-print td { text-align:left; vertical-align:top; padding:4pt 6pt; border-bottom:1px solid #ccc; }
  #lg-print th { background:#eee; font-size:9.5pt; }
  #lg-print tr { page-break-inside:avoid; }
  #lg-print .meta td:first-child { width:28%; font-weight:600; color:#444; }
  #lg-print .own { color:#1b6e34; font-weight:600; }
  #lg-print .buy { color:#9a4b00; font-weight:600; }
  #lg-print .bad { color:#a3261a; }
  #lg-print .ok { color:#1b6e34; }
  #lg-print .total { text-align:right; font-weight:700; margin:4pt 0 0; }
  #lg-print ul { margin:2pt 0 2pt 16pt; padding:0; }
  #lg-print .deck { columns:3; column-gap:18pt; font-size:9.5pt; }
  #lg-print .deck div { break-inside:avoid; }
  #lg-print a { color:#111; text-decoration:none; }
  #lg-print .small { font-size:9pt; color:#555; }
}
@media (max-width:600px) { .lg-card { grid-template-columns:48px minmax(0, 1fr); } .lg-card > .cp { width:48px; } .lg-card .lg-go { grid-column:1 / -1; } }
"""

LEGALIZER_BODY = """
  <div class="lg-layout">
  <div class="lg-main">
  <div class="lg-panel">
    <h2>Legalizer</h2>
    <p class="lg-sub">Paste a Moxfield or Archidekt deck link and pick a bracket. It lists what in the deck isn't legal for that bracket and says why, and for each card
    offers replacements from your own collection or popular ones to buy.</p>
    <div class="lg-load">
      <span class="lg-url-wrap">
        <input type="text" id="lg-url" placeholder="https://moxfield.com/decks/... or https://archidekt.com/decks/..." autocomplete="off" spellcheck="false">
        <button type="button" class="lg-clear" id="lg-clear" title="Clear the link" aria-label="Clear the link" hidden>&times;</button>
      </span>
      <button type="button" class="btn" id="lg-go">Load deck</button>
    </div>
    <details class="lg-multi" id="lg-multi">
      <summary>Check several decks at once</summary>
      <p class="lg-sub" style="margin:8px 0 0;">Paste deck links, one per line, and pick a bracket: every deck is loaded and checked, and you open any of them for the full view.
      To bring in a whole Moxfield or Archidekt folder in one click, drag <a class="lg-bm" id="lg-bm" href="#" title="Drag this to your bookmarks bar">Send decks to Brewlist</a> to your bookmarks bar once,
      then open a folder on the site and click that bookmark: it opens this page with every deck on the page already in the list.</p>
      <textarea id="lg-multi-text" placeholder="https://moxfield.com/decks/...&#10;https://archidekt.com/decks/..." spellcheck="false"></textarea>
      <div class="lg-actions"><select id="lg-multi-bracket" aria-label="Bracket"><option value="1-2">Bracket 1-2</option><option value="3">Bracket 3</option><option value="4">Bracket 4</option><option value="5">Bracket 5</option></select>
        <button type="button" class="btn small" id="lg-multi-go">Check all</button><button type="button" class="btn small ghost" id="lg-multi-retry" hidden>Try the failed ones again</button><span class="lg-empty" id="lg-multi-msg"></span></div>
      <div id="lg-multi-out"></div>
    </details>
    <div id="lg-deck" class="lg-deck" hidden></div>
    <div id="lg-bracket-box" hidden>
      <p class="lg-sub" style="margin:12px 0 4px;">Bracket:</p>
      <div class="lg-brackets" id="lg-brackets">
        <button type="button" data-b="1-2">Bracket 1-2<span class="lg-info" role="button" tabindex="0" data-rules="1-2" title="Show every rule for Bracket 1-2" aria-label="Show every rule for Bracket 1-2">&#9432;</span><small>No Game Changers, one extra turn at most, no two-card combos that loop, lock or win, no mass land denial</small></button>
        <button type="button" data-b="3">Bracket 3<span class="lg-info" role="button" tabindex="0" data-rules="3" title="Show every rule for Bracket 3" aria-label="Show every rule for Bracket 3">&#9432;</span><small>Up to 3 Game Changers (none Permanent Fast Mana), same extra-turn, combo and land rules</small></button>
        <button type="button" data-b="4">Bracket 4<span class="lg-info" role="button" tabindex="0" data-rules="4" title="Show every rule for Bracket 4" aria-label="Show every rule for Bracket 4">&#9432;</span><small>Up to 6 Game Changers, up to 3 of them Permanent Fast Mana, no mass land denial</small></button>
        <button type="button" data-b="5">Bracket 5<span class="lg-info" role="button" tabindex="0" data-rules="5" title="Show every rule for Bracket 5" aria-label="Show every rule for Bracket 5">&#9432;</span><small>No limits: only what the format itself bans</small></button>
      </div>
      <p class="lg-again" id="lg-measured" hidden></p>
      <p class="lg-again">Picking another bracket checks the same deck again from the original list (swaps you made are cleared).</p>
    </div>
  </div>
  <div class="lg-now" id="lg-now" hidden><span class="lbl">Working on</span><b id="lg-now-name"></b><small id="lg-now-info"></small><span class="sep"></span><button type="button" class="btn small ghost" id="lg-now-back" hidden>&larr; All decks</button></div>
  <div id="lg-result"></div>
  </div>
  <aside class="lg-side">
  <details class="lg-panel lg-list" id="lg-list-box">
    <summary>Card list<small id="lg-list-count"></small></summary>
    <p class="lg-sub" style="margin:8px 0 0;">Cards you want to obtain, from any deck. Add them with the + on a replacement, or paste a list below; mark each one
    off as you obtain it. It is saved on this computer, so you can come back to it.</p>
    <div class="lg-list-bar">
      <select id="lg-list-status" aria-label="Which cards to show"><option value="need">Still to get</option><option value="obtained">Obtained</option><option value="all">Everything</option></select>
      <select id="lg-list-deck" aria-label="Which deck"><option value="*">All decks</option></select>
      <span class="sep"></span>
      <button type="button" class="btn small" id="lg-list-copy" title="Copy the cards shown as one line each, to paste into a store's bulk list">Copy list</button>
      <button type="button" class="btn small ghost" id="lg-list-dl">Download .txt</button>
      <span class="lg-empty" id="lg-list-msg"></span>
    </div>
    <div class="lg-list-bar">
      <span class="lg-empty">Mark the cards shown as</span>
      <button type="button" class="btn small ghost" id="lg-list-allgot">Obtained</button>
      <button type="button" class="btn small ghost" id="lg-list-allneed">Still to get</button>
      <span class="sep"></span>
      <button type="button" class="btn small ghost" id="lg-list-remove" title="Take the cards shown off the list">Remove shown</button>
    </div>
    <div id="lg-list-rows" data-lbgroup="1"></div>
    <div class="lg-list-add">
      <textarea id="lg-list-text" placeholder="Paste cards to add, one per line:&#10;2 Sol Ring&#10;Arcane Signet" spellcheck="false"></textarea>
      <div class="lg-actions"><button type="button" class="btn small" id="lg-list-addbtn">Add to list</button><label class="lg-empty"><input type="checkbox" id="lg-list-withdeck"> for the loaded deck</label></div>
    </div>
  </details>
  </aside>
  </div>
  <div id="lg-copy-modal" hidden role="dialog" aria-modal="true" aria-labelledby="lg-copy-title"><div class="lg-copy-box">
    <h2 id="lg-copy-title">Card list</h2>
    <p class="hint" id="lg-copy-hint"></p>
    <textarea id="lg-copy-text" readonly spellcheck="false"></textarea>
    <div class="lg-copy-actions"><button type="button" class="btn ghost" id="lg-copy-close">Close</button><button type="button" class="btn" id="lg-copy-go">Copy to Clipboard</button></div>
  </div></div>
  <div id="lg-rules" hidden role="dialog" aria-modal="true" aria-label="Bracket rules"><div class="lg-rules-box"><button type="button" class="lg-rules-close" id="lg-rules-close" aria-label="Close">&times;</button><div id="lg-rules-body"></div></div></div>
  <div id="lg-print"></div>
""" + CARDBOX_HTML + CARDPIC_HTML

LEGALIZER_SCRIPT = LANDSCAPE_JS + CARDPIC_JS + THUMB_LIGHTBOX_JS + r"""
const $ = (id) => document.getElementById(id);
// A card picture is cardPic (cardpic.py): hover to enlarge, click for the Browse lightbox, a Flip button when it has two faces, and
// the foil effects of a printing you own as a foil.
const thumb = (id, layout, name, info) => cardPic(id, { name, layout, info });
// the lightbox says why a card is flagged
function lbMore(c) {
  return c.reasons && c.reasons.length ? '<h4>Why it is flagged</h4><ul class="lg-reasons" style="margin:0 0 12px;">' + c.reasons.map((r) => '<li>' + esc(r) + '</li>').join('') + '</ul>' : '';
}
const KIND = { banned: 'Banned', not_legal: 'Not legal', colors: 'Colors', copies: 'Copies', commander: 'Commander' };
let deck = null;                       // what was loaded: { name, url, cards }
let work = [];                         // the deck as it stands now, with any swaps
let swaps = [];                        // [{ out, inn }]
let bracket = localStorage.getItem('brewlist-legalizer-bracket') || '3';
let last = null;                       // the last check
const opened = new Set();              // cards whose replacements are showing
let busy = false;
let note = '';                         // what undoing a swap also undid

let mine = {};                         // { card name: { printed, id } }, the loaded deck's own copies
let yours = {};                        // the same for renamed cards in your collection, which a replacement comes from
// A card as its owner can find it: a copy printed under another name ("Kratos' Rage" is Pyrohemia) is called by that name first.
// The deck's own copy counts before one in the collection.
const called = (name) => { const c = mine[name] || yours[name]; return c && c.printed ? c.printed + ' (' + name + ')' : name; };
const inWords = (text) => [...new Set(Object.keys(mine).concat(swaps.map((s) => s.inn)))].filter((n) => called(n) !== n).reduce((t, n) => t.split(n).join(called(n)), text);
const myPrint = (name, fallback) => (mine[name] && mine[name].id) || fallback;     // the picture of the printing in the deck
function say(message) { const box = document.getElementById('error-box'); if (box) { box.textContent = message || ''; box.style.display = message ? 'block' : 'none'; } }
async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || ('Something went wrong (' + r.status + ').'));
  return data;
}
const copyOf = (cards) => cards.map((c) => ({ name: c.name, quantity: c.quantity, section: c.section }));

function renderDeckLine() {
  const n = work.reduce((t, c) => t + c.quantity, 0);
  const cmd = work.filter((c) => c.section === 'commander').map((c) => called(c.name)).join(' / ');
  $('lg-deck').hidden = false;
  $('lg-deck').innerHTML = '<b>' + (deck.url ? '<a href="' + esc(deck.url) + '" target="_blank" rel="noopener noreferrer">' + esc(deck.name) + '</a>' : esc(deck.name)) + '</b> <small>' + n + ' cards' + (cmd ? ', commander ' + esc(cmd) : ', no commander found') + '</small>';
  $('lg-bracket-box').hidden = false;
  $('lg-now').hidden = false;
  $('lg-now-name').innerHTML = deck.url ? '<a href="' + esc(deck.url) + '" target="_blank" rel="noopener noreferrer">' + esc(deck.name) + '</a>' : esc(deck.name);
  $('lg-now-info').textContent = (cmd || 'no commander found') + ' \u00b7 ' + n + ' cards' + (swaps.length ? ' \u00b7 ' + swaps.length + ' swap' + (swaps.length === 1 ? '' : 's') : '') + ' \u00b7 ' + (BRACKET_RULES[bracket] ? BRACKET_RULES[bracket].name.split(' (')[0] : 'Bracket ' + bracket);
  $('lg-now-back').hidden = !rows.length;
  const m = $('lg-measured');
  m.hidden = !deck.measured;
  if (deck.measured) m.textContent = 'Measured: this deck fits ' + deck.measured.name + ', the lowest bracket whose limits it stays inside' + (deck.measured.key === '1-2' ? ' (Brackets 1 and 2 can\u2019t be told apart from a list)' : '') + (deck.measured.key === '1-2' ? '.' : (deck.measured.why && deck.measured.why.length ? '. ' + deck.measured.lower + ' doesn\u2019t fit: ' + inWords(deck.measured.why.join('; ')) + '. Pick it to see what it would take.' : '. Pick a lower one to see what it would take to get there.'));
  document.querySelectorAll('#lg-brackets button').forEach((b) => { b.classList.toggle('on', b.dataset.b === bracket); b.disabled = busy; });
}

function reasonHtml(p) {
  return '<ul class="lg-reasons">' + p.reasons.map((r) => '<li>' + esc(inWords(r.text)) + '</li>').join('') + '</ul>';
}

function cardHtml(p) {
  const tag = p.must ? '<span class="lg-tag must">has to go</span>' : (p.suggested_cut ? '<span class="lg-tag cut">suggested cut</span>' : '<span class="lg-tag">over a limit</span>');
  const open = opened.has(p.name);
  return '<div class="lg-card" data-name="' + esc(p.name) + '">' + thumb(myPrint(p.name, p.scryfall_id), p.layout, p.name, { type_line: p.type_line, reasons: p.reasons.map((r) => inWords(r.text)) })
    + '<div><h3>' + esc(called(p.name)) + cpStar(myPrint(p.name, p.scryfall_id)) + (p.quantity > 1 ? ' <small>x' + p.quantity + '</small>' : '') + tag + '</h3>' + reasonHtml(p) + '</div>'
    + '<div class="lg-go"><button type="button" class="btn small ghost lg-find">' + (open ? 'Hide replacements' : 'Find replacements') + '</button></div>'
    + (open ? '<div class="lg-options" data-for="' + esc(p.name) + '"><p class="lg-empty">Looking…</p></div>' : '') + '</div>';
}

function render() {
  renderDeckLine();
  if (!last) { $('lg-result').innerHTML = ''; return; }
  const c = last, n = c.problems.length;
  const must = c.problems.filter((p) => p.must), rest = c.problems.filter((p) => !p.must);
  let html = '<div class="lg-panel">';
  html += n ? '<p class="lg-verdict bad">' + n + ' card' + (n === 1 ? '' : 's') + ' not legal for ' + esc(c.bracket_name) + '</p>'
            : '<p class="lg-verdict ok">&#10003; Nothing in this deck breaks the rules for ' + esc(c.bracket_name) + '.</p>';
  html += '<div class="lg-actions"><button type="button" class="btn small" id="lg-pdf" title="Opens your browser\u2019s print window: choose Save as PDF">Save as PDF</button><span class="lg-empty">A one-page plan of the deck, the bracket and your swaps.</span></div>';
  if (c.notes.length) html += '<p class="lg-notes">' + c.notes.map(esc).join(' ') + '</p>';
  if ((c.warnings || []).length) html += '<div class="lg-soft"><h3>Worth a look</h3><p class="lg-empty" style="margin:2px 0 8px;">Not counted as illegal, and nothing here has to be cut.</p>' + c.warnings.map((w) => '<div class="lg-soft-item" data-lbgroup="1"><span class="lg-soft-pics">' + w.cards.map((x) => thumb(myPrint(x.name, x.scryfall_id), x.layout, x.name, { type_line: x.type_line })).join('') + '</span><p>' + esc(inWords(w.text)) + '</p></div>').join('') + '</div>';
  if (c.groups.length) html += '<ul class="lg-limits">' + c.groups.map((g) => '<li class="' + (g.covered ? 'covered' : '') + '"><b>' + esc(inWords(g.title)) + '.</b> ' + esc(inWords(g.text)) + '</li>').join('') + '</ul>';
  if (must.length) html += '<h3 style="margin:16px 0 0;font-size:1rem;">Has to go</h3><p class="lg-sub" style="margin:2px 0 0;">Not allowed at all, or not allowed in this bracket (a limit of none), so there is nothing to choose.</p><div class="lg-cards" data-lbgroup="1">' + must.map(cardHtml).join('') + '</div>';
  if (rest.length) html += '<h3 style="margin:16px 0 0;font-size:1rem;">Over ' + esc(c.bracket_name.split(' (')[0]) + '&rsquo;s limits</h3><p class="lg-sub" style="margin:2px 0 0;">Pick which cards go. The ones marked are the suggestion: the cards that turn up least in decks of this commander.</p><div class="lg-cards" data-lbgroup="1">' + rest.map(cardHtml).join('') + '</div>';
  if (swaps.length) {
    html += '<div class="lg-swaps"><b>Swaps so far</b><ul>' + swaps.map((s, i) => '<li>' + esc(called(s.out)) + ' &rarr; ' + esc(called(s.inn)) + ' <span class="lg-empty">(' + (s.src === 'buy' ? 'to buy' + (s.price != null ? ', ' + money(s.price) : '') : 'you own it') + ')</span> <button type="button" class="lg-link lg-change" data-i="' + i + '" title="Take this swap back and pick another card for ' + esc(called(s.out)) + '">Change</button><button type="button" class="lg-link lg-undo" data-i="' + i + '" title="Take this swap back: ' + esc(called(s.out)) + ' stays in the deck">Undo</button></li>').join('') + '</ul>' + (note ? '<p class="lg-notes">' + esc(note) + '</p>' : '')
      + '<div class="lg-actions"><button type="button" class="btn small" id="lg-copy">Copy updated decklist</button><button type="button" class="btn small ghost" id="lg-reset">Undo all swaps</button><button type="button" class="btn small ghost" id="lg-list-swaps" title="Put every card swapped in on the card list, to proxy or buy">Add swapped-in cards to the card list</button><span class="lg-empty" id="lg-copied"></span></div></div>';
  }
  if (!swaps.length && note) html += '<div class="lg-swaps"><p class="lg-notes">' + esc(note) + '</p></div>';
  html += '</div>';
  $('lg-result').innerHTML = html;
  c.problems.filter((p) => opened.has(p.name)).forEach(loadOptions);
}

async function check() {
  busy = true; say(''); renderDeckLine();
  try { last = await post('/legalizer/check', { cards: work, bracket }); }
  catch (e) { say(e.message); last = null; }
  busy = false; render();
}

async function loadOptions(p) {
  const box = document.querySelector('.lg-options[data-for="' + CSS.escape(p.name) + '"]');
  if (!box) return;
  try {
    const o = await post('/legalizer/options', { cards: work, bracket, name: p.name });
    o.owned.forEach((c) => { if (c.printed) yours[c.name] = { printed: c.printed, id: c.scryfall_id }; });
    const row = (c, buy) => '<div class="lg-opt">' + thumb(c.scryfall_id, c.layout, c.name, { type_line: c.type_line, offer: buy && c.price != null ? { price: c.price, store: c.store_name || c.store, url: c.url } : null }) + '<div><b>' + esc(called(c.name)) + '</b>' + cpStar(c.scryfall_id) + ' <span class="why">' + esc(c.mana_cost || '') + '</span><div class="why">' + esc(c.reason || '') + '</div></div>'
      + '<div style="display:flex; align-items:center; justify-content:flex-end; gap:8px;">' + (buy ? '<div class="price">' + (c.price != null ? money(c.price) : 'no price') + (c.url && c.url.startsWith('https://') ? ' &middot; <a href="' + esc(c.url) + '" target="_blank" rel="noopener noreferrer">' + esc(c.store_name || c.store || 'buy') + '</a>' : '') + '</div>' : '')
      + '<button type="button" class="btn ghost lg-icon-btn lg-swap" title="Swap this in for ' + esc(called(p.name)) + '" aria-label="Swap ' + esc(called(c.name)) + ' in" data-out="' + esc(p.name) + '" data-in="' + esc(c.name) + '" data-src="' + (buy ? 'buy' : 'owned') + '" data-price="' + (c.price != null ? c.price : '') + '" data-store="' + esc(c.store_name || c.store || '') + '" data-url="' + esc(c.url && c.url.startsWith('https://') ? c.url : '') + '">&#8644;</button>' + listBtn(c.name, p.name) + '</div></div>';
    box.innerHTML = '<div data-lbgroup="1"><h4>From your collection</h4>' + (o.owned.length ? o.owned.map((c) => row(c, false)).join('') : '<p class="lg-empty">' + (o.have_collection ? 'Nothing you own fits here.' : 'No collection loaded yet: upload one on the gear page.') + '</p>') + '</div>'
      + '<div data-lbgroup="1"><h4>Popular, to buy</h4>' + (o.buy.length ? o.buy.map((c) => row(c, true)).join('') : '<p class="lg-empty">No suggestions found.</p>') + '</div>';
  } catch (e) { box.innerHTML = '<p class="lg-empty">' + esc(e.message) + '</p>'; }
}

// One swap on a list of cards: one copy of what comes out is replaced by one of what goes in. False when what comes out isn't there.
function applySwap(list, s) {
  const at = list.findIndex((c) => c.name === s.out && c.section !== 'commander');
  if (at < 0) return false;
  list[at].quantity -= 1;
  if (list[at].quantity <= 0) list.splice(at, 1);
  const have = list.find((c) => c.name === s.inn && c.section !== 'commander');
  if (have) have.quantity += 1; else list.push({ name: s.inn, quantity: 1, section: 'mainboard' });
  return true;
}

// ---------- swaps are remembered: per deck and per bracket, on this computer, so a later load picks up where you left off ----------
let saved = {};                         // { deck link: { name, last, brackets: { bracket: { swaps, updated } } } }
const workReady = fetch('/legalizer/work').then((r) => r.json()).then((d) => { saved = d.decks || {}; }).catch(() => {});
const savedFor = (url, br) => JSON.parse(JSON.stringify((((saved[url] || {}).brackets || {})[br] || {}).swaps || []));
// The deck's cards with swaps laid over them, and the swaps that still apply (one whose card is no longer in the deck has already happened).
function withSwaps(cards, list) {
  const out = copyOf(cards), kept = list.filter((s) => applySwap(out, s));
  return { cards: out, kept, dropped: list.length - kept.length };
}
async function persist() {
  if (!deck || !deck.url) return;
  try {
    const r = await post('/legalizer/work', { url: deck.url, name: deck.name, bracket, swaps });
    saved = r.decks || saved;
  } catch (e) { say('Couldn\u2019t save your swaps: ' + e.message); }
  rows.filter((r) => r.deck && r.deck.url === deck.url).forEach((r) => checkRow(r).then(renderRows));
}
// The deck is always the loaded list with the swaps made on top of it, so any one swap can be taken back and the rest stay.
// A swap that took out a card an undone swap had put in has nothing left to act on: it goes too (returned).
function rebuild() {
  work = copyOf(deck.cards);
  const dropped = [];
  swaps = swaps.filter((s) => applySwap(work, s) || (dropped.push(s), false));
  return dropped;
}

function swap(d) {
  const s = { out: d.out, inn: d.in, src: d.src, price: d.price === '' || d.price == null ? null : Number(d.price), store: d.store || '', url: d.url || '',
              why: (last && last.problems.find((p) => p.name === d.out) || { reasons: [] }).reasons.map((r) => r.text) };
  if (!applySwap(work, s)) return;
  swaps.push(s);
  note = '';
  opened.clear();
  persist();
  check();
}

function undoSwap(i, change) {
  const gone = swaps.splice(i, 1)[0];
  if (!gone) return;
  const dropped = rebuild();
  note = dropped.length ? 'Also undone, because it started from ' + gone.inn + ': ' + dropped.map((x) => called(x.out) + ' \u2192 ' + called(x.inn)).join(', ') + '.' : '';
  opened.clear();
  if (change) opened.add(gone.out);     // the card is back in the list: its replacements open so another can be picked
  persist();
  check();
}

function planHtml() {
  const c = last;
  const today = new Date().toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' });
  const buys = swaps.filter((s) => s.src === 'buy');
  const total = buys.reduce((t, s) => t + (s.price || 0), 0), unpriced = buys.filter((s) => s.price == null).length;
  const n = c.problems.length;
  const link = (u, text) => u ? '<a href="' + esc(u) + '">' + esc(text) + '</a>' : esc(text);
  let h = '<h1>Legalizer plan</h1><p class="pr-sub">' + esc(deck.name) + ' &middot; ' + esc(c.bracket_name) + ' &middot; ' + esc(today) + '</p>';
  h += '<table class="meta">'
    + '<tr><td>Deck</td><td>' + esc(deck.name) + (deck.url ? '<br><span class="small">' + esc(deck.url) + '</span>' : '') + '</td></tr>'
    + '<tr><td>Commander</td><td>' + (c.deck.commanders.length ? esc(c.deck.commanders.map(called).join(' / ')) : 'none found') + (c.deck.colors ? ' <span class="small">(' + esc(c.deck.colors.join('') || 'colorless') + ')</span>' : '') + '</td></tr>'
    + '<tr><td>Target bracket</td><td>' + esc(c.bracket_name) + '</td></tr>'
    + '<tr><td>Cards</td><td>' + c.deck.cards + '</td></tr>'
    + '<tr><td>Game Changers</td><td>' + c.deck.game_changers + '</td></tr>'
    + '<tr><td>Status</td><td>' + (n ? '<span class="bad">' + n + ' card' + (n === 1 ? '' : 's') + ' still not legal</span>' : '<span class="ok">Legal for this bracket</span>') + '</td></tr></table>';
  h += '<h2>Swaps (' + swaps.length + ')</h2>';
  if (swaps.length) {
    h += '<table><tr><th>Take out</th><th>Why</th><th>Put in</th><th>Where from</th></tr>' + swaps.map((s) => '<tr><td><b>' + esc(called(s.out)) + '</b></td><td>' + (s.why.length ? '<ul>' + s.why.map((w) => '<li>' + esc(inWords(w)) + '</li>').join('') + '</ul>' : '') + '</td><td><b>' + esc(called(s.inn)) + '</b></td><td>'
      + (s.src === 'buy' ? '<span class="buy">Buy</span>' + (s.price != null ? ' ' + money(s.price) : '') + (s.store ? '<br>' + link(s.url, s.store) : '') : '<span class="own">Own it</span><br><span class="small">from your collection</span>') + '</td></tr>').join('') + '</table>';
  } else { h += '<p class="small">No swaps made yet.</p>'; }
  if (buys.length) {
    h += '<h2>Shopping list</h2><table><tr><th>Card</th><th>Store</th><th>Price</th></tr>' + buys.map((s) => '<tr><td>' + esc(s.inn) + '</td><td>' + (s.store ? link(s.url, s.store) : '') + '</td><td>' + (s.price != null ? money(s.price) : 'no price') + '</td></tr>').join('') + '</table>'
      + '<p class="total">About $' + total.toFixed(2) + (unpriced ? ' (+ ' + unpriced + ' without a price)' : '') + '</p><p class="small">Prices come from the card database on this computer and move; check the store before you buy.</p>';
  }
  if ((c.warnings || []).length) h += '<h2>Worth a look (not counted as illegal)</h2><ul>' + c.warnings.map((w) => '<li>' + esc(inWords(w.text)) + '</li>').join('') + '</ul>';
  if (n) {
    h += '<h2>Still not legal</h2>' + (c.groups.length ? '<ul>' + c.groups.map((g) => '<li><b>' + esc(inWords(g.title)) + '.</b> ' + esc(inWords(g.text)) + '</li>').join('') + '</ul><p class="small">The cards involved:</p>' : '') + '<ul>' + c.problems.map((p) => '<li><b>' + esc(called(p.name)) + '</b>: ' + p.reasons.map((r) => esc(inWords(r.text))).join(' ') + '</li>').join('') + '</ul>';
  }
  const line = (x) => '<div>' + x.quantity + ' ' + esc(x.name) + '</div>';
  h += '<h2>Updated decklist</h2><div class="deck">' + work.filter((x) => x.section === 'commander').map(line).join('') + work.filter((x) => x.section !== 'commander').slice().sort((a, b) => a.name.localeCompare(b.name)).map(line).join('') + '</div>';
  return h;
}

function printPlan() {
  if (!deck || !last) return;
  const title = document.title;
  $('lg-print').innerHTML = planHtml();
  document.title = deck.name + ' - ' + last.bracket_name + ' plan';
  window.addEventListener('afterprint', () => { document.title = title; $('lg-print').innerHTML = ''; }, { once: true });
  window.print();
}

function listText() {
  const line = (c) => c.quantity + ' ' + c.name;
  return work.filter((c) => c.section === 'commander').map(line).concat(work.filter((c) => c.section !== 'commander').map(line)).join('\n');
}

// the site header sticks to the top of the window too, so the bar sticks just under it
const stickTop = () => { const h = document.querySelector('.sticky-top'); const pinned = h && getComputedStyle(h).position === 'sticky'; document.documentElement.style.setProperty('--lg-top', (pinned ? Math.round(h.getBoundingClientRect().height) : 0) + 'px'); };
stickTop(); window.addEventListener('resize', stickTop); window.addEventListener('load', stickTop);
// Makes a loaded deck the one the page works on.
async function openDeck(data, useBracket) {
  deck = data; last = null; note = ''; opened.clear();
  mine = Object.fromEntries(deck.cards.map((c) => [c.name, { printed: c.printed || '', id: c.scryfall_id || '' }]));
  yours = deck.yours || {};
  // loading a deck can name cards already on the card list, so the list is read again
  fetch('/legalizer/list').then((r) => r.json()).then((d) => { if (d.items) { list = d; renderList(); markListButtons(); } }).catch(() => {});
  await workReady;
  const before = saved[deck.url];
  if (useBracket) bracket = useBracket;
  else if (before && before.last) bracket = before.last;   // the bracket you last worked this deck on
  else if (deck.measured) bracket = deck.measured.key;   // start from the lowest bracket the deck fits (a pick of your own still sticks)
  swaps = savedFor(deck.url, bracket);
  const dropped = rebuild();
  if (swaps.length) note = 'Picked up where you left off: ' + swaps.length + ' saved swap' + (swaps.length === 1 ? '' : 's') + ' applied.';
  if (dropped.length) { note += (note ? ' ' : '') + dropped.length + ' saved swap' + (dropped.length === 1 ? ' was' : 's were') + ' dropped because the card is no longer in the deck.'; persist(); }
  renderList();
  await check();
  loadBrowse();
}
$('lg-go').addEventListener('click', async () => {
  const url = $('lg-url').value.trim();
  if (!url) { say('Paste a Moxfield or Archidekt deck link.'); return; }
  $('lg-go').disabled = true; $('lg-go').textContent = 'Loading…'; say('');
  try {
    await openDeck(await post('/legalizer/load', { url }));
  } catch (e) { say(e.message); }
  $('lg-go').disabled = false; $('lg-go').textContent = 'Load deck';
});
$('lg-url').addEventListener('keydown', (e) => { if (e.key === 'Enter') $('lg-go').click(); });
$('lg-url').addEventListener('input', () => { $('lg-clear').hidden = !$('lg-url').value; });
$('lg-clear').addEventListener('click', () => { $('lg-url').value = ''; $('lg-clear').hidden = true; $('lg-url').focus(); });
// ---------- several decks at once ----------
let rows = [];                          // [{ ref, state: 'wait'|'loading'|'done'|'error', deck, res, error }]
const bracketName = { '1-2': 'Bracket 1-2', '3': 'Bracket 3', '4': 'Bracket 4', '5': 'Bracket 5' };
$('lg-multi-bracket').value = bracketName[bracket] ? bracket : '3';
const multiBracket = () => $('lg-multi-bracket').value;
// The bookmark opens this page with the decks it found in the address (#decks=...): one bookmark for a Moxfield or an Archidekt folder.
$('lg-bm').href = "javascript:(function(){var seen={},out=[];document.querySelectorAll('a[href]').forEach(function(a){var m=(a.getAttribute('href')||'').match(/^\\/decks\\/([A-Za-z0-9_-]{3,})(?:\\/|$)/);if(m&&!/^(personal|public|following|liked|bookmarked|private|new)$/.test(m[1])&&!seen[m[1]]){seen[m[1]]=1;out.push(location.origin+'/decks/'+m[1])}});if(!out.length){alert('No decks found on this page. Open a folder or a list of decks first.');return}window.open('" + location.origin + "/legalizer#decks='+encodeURIComponent(out.join(',')))})();";
$('lg-bm').addEventListener('click', (e) => { e.preventDefault(); $('lg-multi-msg').textContent = 'Drag it to your bookmarks bar; clicking it here does nothing.'; });
function renderRows() {
  if (!rows.length) { $('lg-multi-out').innerHTML = ''; return; }
  const done = rows.filter((r) => r.state === 'done' || r.state === 'error').length;
  $('lg-multi-msg').textContent = done < rows.length ? 'Checked ' + done + ' of ' + rows.length + '…' : rows.length + ' decks checked.';
  $('lg-multi-retry').hidden = !rows.some((r) => r.state === 'error');
  $('lg-multi-out').innerHTML = '<table class="lg-mtable">' + rows.map((r, i) => {
    let name = esc(r.ref.replace(/^https?:\/\/(www\.)?/, '').slice(0, 60)), cmd = '', st = '<td class="st err">' + (r.state === 'loading' ? 'Loading…' : 'Waiting…') + '</td>', go = '';
    if (r.deck) {
      name = (r.deck.url ? '<a href="' + esc(r.deck.url) + '" target="_blank" rel="noopener noreferrer">' + esc(r.deck.name) + '</a>' : esc(r.deck.name));
      const n = r.res ? r.res.problems.length : 0;
      cmd = r.res && r.res.deck.commanders.length ? '<small>' + esc(r.res.deck.commanders.join(' / ')) + '</small>' : '';
      const sw = r.swapCount ? ' <small>' + r.swapCount + ' swap' + (r.swapCount === 1 ? '' : 's') + ' saved</small>' : '';
      if (r.res) st = n ? '<td class="st bad">' + n + ' card' + (n === 1 ? '' : 's') + ' not legal' + sw + '</td>' : '<td class="st ok">&#10003; ' + (r.swapCount ? 'legal after your swaps' : 'legal') + sw + '</td>';
      if (r.res) go = '<button type="button" class="btn small ghost lg-open" data-i="' + i + '">Open</button>';
    } else if (r.state === 'error') { st = '<td class="st err">' + esc(r.error) + '</td>'; }
    return '<tr><td>' + name + cmd + '</td>' + st + '<td style="text-align:right;">' + go + '</td></tr>';
  }).join('') + '</table>';
}
async function checkRow(r) {
  try { const w = withSwaps(r.deck.cards, savedFor(r.deck.url, multiBracket())); r.swapCount = w.kept.length; r.res = await post('/legalizer/check', { cards: w.cards, bracket: multiBracket() }); r.error = ''; }
  catch (e) { r.res = null; r.error = e.message; }
}
async function loadRow(r) {
  r.state = 'loading'; renderRows();
  try { r.deck = await post('/legalizer/load', { url: r.ref }); await workReady; await checkRow(r); r.state = 'done'; }
  catch (e) { r.state = 'error'; r.error = e.message; }
  renderRows();
}
async function runRows(list) {
  $('lg-multi-go').disabled = true;
  const queue = list.slice();
  await Promise.all([0, 1, 2].map(async () => { while (queue.length) { await loadRow(queue.shift()); await new Promise((ok) => setTimeout(ok, 250)); } }));
  $('lg-multi-go').disabled = false; renderRows();
}
function startMulti() {
  const refs = [...new Set($('lg-multi-text').value.split(/[\s,]+/).map((x) => x.trim()).filter(Boolean))];
  if (!refs.length) { $('lg-multi-msg').textContent = 'Paste some deck links first.'; return; }
  rows = refs.map((ref) => ({ ref, state: 'wait', deck: null, res: null, error: '' }));
  localStorage.setItem('brewlist-legalizer-bracket', multiBracket());
  renderRows(); runRows(rows);
}
$('lg-multi-go').addEventListener('click', startMulti);
$('lg-now-back').addEventListener('click', () => { $('lg-multi').open = true; $('lg-multi').scrollIntoView({ behavior: 'smooth', block: 'start' }); });
$('lg-multi-retry').addEventListener('click', () => runRows(rows.filter((r) => r.state === 'error')));
$('lg-multi-bracket').addEventListener('change', async () => {
  localStorage.setItem('brewlist-legalizer-bracket', multiBracket());
  const todo = rows.filter((x) => x.state === 'done' && x.deck);       // three at a time, as the first load does
  await Promise.all([0, 1, 2].map(async () => { while (todo.length) { await checkRow(todo.shift()); renderRows(); } }));
});
$('lg-multi-out').addEventListener('click', async (e) => {
  const b = e.target.closest('.lg-open'); if (!b) return;
  const r = rows[Number(b.dataset.i)]; if (!r || !r.deck) return;
  bracket = multiBracket();
  document.querySelectorAll('#lg-brackets button').forEach((x) => x.classList.toggle('on', x.dataset.b === bracket));
  say(''); await openDeck(r.deck, bracket);
  $('lg-now').classList.remove('flash'); void $('lg-now').offsetWidth; $('lg-now').classList.add('flash');
  $('lg-deck').scrollIntoView({ behavior: 'smooth', block: 'start' });
});
const fromAddress = (location.hash.match(/^#decks=(.+)$/) || [])[1];
if (fromAddress) {
  history.replaceState(null, '', location.pathname);
  $('lg-multi').open = true;
  $('lg-multi-text').value = decodeURIComponent(fromAddress).split(',').join('\n');
  startMulti();
}
// ---------- the card list: what to obtain, saved on this computer ----------
let list = { items: [], counts: { need: 0, obtained: 0 } };
const deckName = () => (deck ? deck.name : '');
const onList = (name) => list.items.find((x) => x.name.toLowerCase() === name.toLowerCase() && x.deck === deckName());
function listBtn(name, out) {
  const on = !!onList(name);
  return '<button type="button" class="btn ghost lg-icon-btn lg-listadd' + (on ? ' on' : '') + '" data-name="' + esc(name) + '" data-out="' + esc(out || '') + '" title="' + (on ? 'On the card list: click to take it off' : 'Add to the card list') + '" aria-label="' + (on ? 'Take ' + esc(name) + ' off the card list' : 'Add ' + esc(name) + ' to the card list') + '">' + (on ? '&#10003;' : '+') + '</button>';
}
function markListButtons() {
  document.querySelectorAll('.lg-listadd').forEach((b) => { b.outerHTML = listBtn(b.dataset.name, b.dataset.out); });
}
function listMsg(text) { $('lg-list-msg').textContent = text || ''; }
async function sendList(body, okText) {
  try { const r = await post('/legalizer/list', body); list = r; renderList(); markListButtons(); listMsg(okText || ''); if (r.unknown && r.unknown.length) listMsg('Not found: ' + r.unknown.slice(0, 5).join(', ') + (r.unknown.length > 5 ? '…' : '')); return r; }
  catch (e) { listMsg(e.message); return null; }
}
const addToList = (cards, text) => sendList({ action: 'add', cards, deck: deckName(), deck_url: deck ? deck.url : '' }, text);
function toggleOnList(name, out) {
  const at = onList(name);
  if (at) sendList({ action: 'remove', ids: [at.id] }, 'Taken off the card list.'); else addToList([{ name, quantity: 1, replaces: out || '', replaces_as: (mine[out] && mine[out].printed) || '' }], 'Added to the card list.');
}
const statusFilter = () => $('lg-list-status').value, deckFilter = () => $('lg-list-deck').value;
const shownItems = () => list.items.filter((x) => (statusFilter() === 'all' || x.status === statusFilter()) && (deckFilter() === '*' || x.deck === deckFilter()));
function renderList() {
  const c = list.counts, n = c.need + c.obtained;
  $('lg-list-count').textContent = n ? c.need + ' to get, ' + c.obtained + ' obtained' : 'empty';
  const decks = [...new Set(list.items.map((x) => x.deck))];
  const keep = deckFilter();
  $('lg-list-deck').innerHTML = '<option value="*">All decks</option>' + decks.map((d) => '<option value="' + esc(d) + '">' + esc(d || 'No deck') + '</option>').join('');
  $('lg-list-deck').value = decks.includes(keep) ? keep : '*';
  const shown = shownItems();
  const by = new Map(); shown.forEach((x) => { if (!by.has(x.deck)) by.set(x.deck, []); by.get(x.deck).push(x); });
  const seg = (x) => '<span class="lg-seg" data-id="' + esc(x.id) + '">' + [['need', 'To get'], ['obtained', 'Obtained']].map(([k, t]) => '<button type="button" data-st="' + k + '" class="' + (x.status === k ? 'on' : '') + '">' + t + '</button>').join('') + '</span>';
  $('lg-list-rows').innerHTML = shown.length ? [...by.entries()].map(([d, xs]) => '<div class="lg-list-deck">' + (d ? (xs[0].deck_url ? '<a href="' + esc(xs[0].deck_url) + '" target="_blank" rel="noopener noreferrer">' + esc(d) + '</a>' : esc(d)) : 'No deck') + ' <small class="lg-empty">' + xs.reduce((t, x) => t + x.quantity, 0) + ' cards</small></div>'
    + xs.slice().sort((a, b) => a.name.localeCompare(b.name)).map((x) => '<div class="lg-li' + (x.status !== 'need' ? ' done' : '') + '" data-id="' + esc(x.id) + '">' + thumb(x.scryfall_id, x.layout, x.name, { type_line: x.type_line })
      + '<div class="nm"><b>' + esc(x.name_as ? x.name_as + ' (' + x.name + ')' : x.name) + '</b><small>x <input type="number" class="lg-qty" min="1" max="99" value="' + x.quantity + '" aria-label="Copies of ' + esc(x.name) + '"></small>' + (x.replaces ? '<div class="rp">replaces <b>' + esc(x.replaces_as ? x.replaces_as + ' (' + x.replaces + ')' : x.replaces) + '</b></div>' : '') + '</div>' + seg(x)
      + '<button type="button" class="btn ghost lg-icon-btn rm" title="Take it off the list" aria-label="Take ' + esc(x.name) + ' off the list">&times;</button></div>').join('')).join('')
    : '<p class="lg-empty" style="margin:10px 0;">' + (n ? 'Nothing here with these filters.' : 'Nothing on the list yet.') + '</p>';
  ['lg-list-copy', 'lg-list-dl', 'lg-list-allgot', 'lg-list-allneed', 'lg-list-remove'].forEach((id) => { $(id).disabled = !shown.length; });
  const w = $('lg-list-withdeck'); w.parentElement.hidden = !deck; if (deck && !w.dataset.touched) w.checked = true;
}
// Beside the deck on a wide screen it is always open; on a narrow one it is the collapsible panel under the deck box, and stays as it was left.
const wideScreen = window.matchMedia('(min-width: 1180px)');
const placeList = () => {
  $('lg-list-box').classList.toggle('side', wideScreen.matches);
  if (wideScreen.matches) $('lg-list-box').open = true;
  else $('lg-list-box').open = localStorage.getItem('brewlist-legalizer-list-open') === '1';
};
placeList(); wideScreen.addEventListener('change', placeList);
$('lg-list-box').addEventListener('toggle', () => { if (!wideScreen.matches) localStorage.setItem('brewlist-legalizer-list-open', $('lg-list-box').open ? '1' : '0'); });
$('lg-list-box').querySelector('summary').addEventListener('click', (e) => { if (wideScreen.matches) e.preventDefault(); });
$('lg-list-withdeck').addEventListener('change', (e) => { e.target.dataset.touched = '1'; });
$('lg-list-status').addEventListener('change', renderList);
$('lg-list-deck').addEventListener('change', renderList);
$('lg-list-rows').addEventListener('click', (e) => {
  const row = e.target.closest('.lg-li'); if (!row) return;
  const st = e.target.closest('.lg-seg button'); if (st) { sendList({ action: 'status', ids: [row.dataset.id], status: st.dataset.st }); return; }
  if (e.target.closest('.rm')) sendList({ action: 'remove', ids: [row.dataset.id] }, 'Taken off the card list.');
});
$('lg-list-rows').addEventListener('change', (e) => {
  const q = e.target.closest('.lg-qty'); if (q) sendList({ action: 'quantity', id: q.closest('.lg-li').dataset.id, quantity: q.value });
});
async function exportShown() {
  const r = await fetch('/legalizer/list/export?status=' + encodeURIComponent(statusFilter()) + '&deck=' + encodeURIComponent(deckFilter()));
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || 'Couldn’t make the list.');
  return d;
}
const statusWords = { need: 'still to get', obtained: 'obtained', all: 'all' };
$('lg-list-copy').addEventListener('click', async () => {
  try {
    const d = await exportShown();
    $('lg-copy-text').value = d.text;
    $('lg-copy-hint').innerHTML = 'One line per card on the list (' + d.cards + ' cards, ' + statusWords[statusFilter()] + (deckFilter() === '*' ? ', every deck' : ', ' + esc(deckFilter() || 'no deck')) + '), &ldquo;qty name&rdquo; &mdash; paste into a store’s bulk/mass-entry box.';
    $('lg-copy-modal').hidden = false; cpHide();
    $('lg-copy-text').focus(); $('lg-copy-text').select();
  } catch (e) { listMsg(e.message || 'Couldn’t make the list.'); }
});
const closeCopy = () => { $('lg-copy-modal').hidden = true; };
$('lg-copy-close').addEventListener('click', closeCopy);
$('lg-copy-modal').addEventListener('click', (e) => { if (e.target.id === 'lg-copy-modal') closeCopy(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('lg-copy-modal').hidden) closeCopy(); });
$('lg-copy-go').addEventListener('click', () => bwCopyBox($('lg-copy-text'), $('lg-copy-go')));
$('lg-list-dl').addEventListener('click', async () => {
  try {
    const d = await exportShown();
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([d.text + '\n'], { type: 'text/plain' }));
    a.download = 'brewlist-card-list.txt'; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    listMsg('Saved ' + d.cards + ' cards.');
  } catch (e) { listMsg(e.message); }
});
[['lg-list-allgot', 'obtained'], ['lg-list-allneed', 'need']].forEach(([id, st]) => $(id).addEventListener('click', () => sendList({ action: 'status', ids: shownItems().map((x) => x.id), status: st }, 'Marked ' + shownItems().length + ' entries.')));
$('lg-list-remove').addEventListener('click', async () => {
  const ids = shownItems().map((x) => x.id);
  if (!ids.length) return;
  if (await bwConfirm({ title: 'Take off the card list?', text: ids.length + ' entr' + (ids.length === 1 ? 'y' : 'ies') + ' will be removed. This can’t be undone.', ok: 'Remove' })) sendList({ action: 'remove', ids }, 'Removed.');
});
$('lg-list-addbtn').addEventListener('click', async () => {
  const text = $('lg-list-text').value.trim(); if (!text) { listMsg('Paste some cards first.'); return; }
  const withDeck = deck && $('lg-list-withdeck').checked;
  const r = await sendList({ action: 'add', text, deck: withDeck ? deck.name : '', deck_url: withDeck ? deck.url : '' }, 'Added.');
  if (r && !(r.unknown && r.unknown.length)) $('lg-list-text').value = '';
});
fetch('/legalizer/list').then((r) => r.json()).then((d) => { if (d.items) { list = d; renderList(); markListButtons(); } else listMsg(d.error || ''); }).catch(() => {});
renderList();
// ---------- the rules of a bracket, in a popup ----------
const limitClass = (v) => (v === 'none' ? 'no' : (v === 'allowed' || v === 'no limit' ? 'yes' : 'mid'));
const cap = (v) => v.charAt(0).toUpperCase() + v.slice(1);
// All five brackets side by side, like Wizards' one-page graphic; the bracket you opened it from is highlighted.
function showRules(key) {
  const first = BRACKET_RULES['3'].rules;
  const fixed = first.filter((x) => x.limit === 'always'), rows = first.filter((x) => x.limit !== 'always');
  const pick = (c) => (c.key === key ? ' pick' : '');
  const notes = [...new Set(Object.keys(BRACKET_RULES).flatMap((k) => BRACKET_RULES[k].notes))];
  const cols = (fn) => BRACKET_COLUMNS.map(fn).join('');
  $('lg-rules-body').innerHTML = '<h2>Commander bracket rules</h2><p class="lg-empty" style="margin:0;">Everything the Legalizer checks, for every bracket. ' + esc(BRACKET_RULES[key].name) + ' is highlighted; click a heading to highlight another.</p>'
    + '<div class="lg-always"><h3>In every bracket</h3>' + fixed.map((x) => '<div><b>' + esc(x.label) + '</b><span>' + esc(x.about) + '</span></div>').join('') + '</div>'
    + '<table class="lg-matrix"><thead><tr><th class="rule"></th>' + cols((c) => '<th data-rules="' + esc(c.key) + '" class="' + pick(c).trim() + '"><span class="num">' + c.number + '</span> ' + esc(c.name) + '</th>') + '</tr></thead><tbody>'
    + '<tr class="soft"><th class="rule" scope="row">Players expect<span>and the turns of setup before losing</span></th>' + cols((c) => '<td class="exp' + pick(c) + '">' + esc(c.expect) + '<br><b>' + esc(c.turns) + (c.turns === 'any turn' ? '' : ' turns') + '</b></td>') + '</tr>'
    + '<tr class="unless"><th class="rule" scope="row" colspan="1">Unless agreed upon</th><td colspan="5">The deck rules below are baseline expectations the table can change by agreement.</td></tr>'
    + rows.map((x) => {
      const fm = x.label === 'Permanent Fast Mana', gcRow = x.label === 'Game Changers';
      return '<tr' + (fm ? ' class="sub"' : '') + '><th class="rule" scope="row">' + (fm ? '&#8627; Of those, ' : '') + esc(fm ? 'Permanent Fast Mana' : x.label) + '<span>' + esc(x.about) + '</span></th>'
        + cols((c) => {
          const lim = (label) => BRACKET_RULES[c.key].rules.find((y) => y.label === label).limit;
          const v = lim(x.label); let text = cap(v), extra = '';
          if (fm && v === 'none') text = 'None of them';
          if (fm && v.startsWith('up to')) text = cap(v) + ' of them';
          if (gcRow && v.startsWith('up to')) { const f = lim('Permanent Fast Mana'); extra = '<small>' + (f === 'none' ? 'none of them Permanent Fast Mana' : esc(f) + ' of them Permanent Fast Mana') + '</small>'; }
          return '<td class="' + limitClass(v) + pick(c) + '">' + esc(text) + extra + '</td>';
        }) + '</tr>';
    }).join('')
    + '</tbody></table><ul class="lg-rules-notes">' + notes.map((n) => '<li>' + esc(n) + '</li>').join('') + '</ul>';
  $('lg-rules').hidden = false; cpHide();
}
const closeRules = () => { $('lg-rules').hidden = true; };
$('lg-rules').addEventListener('click', (e) => {
  if (e.target.id === 'lg-rules' || e.target.id === 'lg-rules-close') { closeRules(); return; }
  const t = e.target.closest('.lg-matrix thead th[data-rules]'); if (t) showRules(t.dataset.rules);   // click a column heading to highlight that bracket
});
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('lg-rules').hidden) closeRules(); });
$('lg-brackets').addEventListener('keydown', (e) => {
  const i = e.target.closest && e.target.closest('.lg-info');
  if (i && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); e.stopPropagation(); showRules(i.dataset.rules); }
});
$('lg-brackets').addEventListener('click', (e) => {
  const info = e.target.closest('.lg-info');
  if (info) { e.preventDefault(); e.stopPropagation(); showRules(info.dataset.rules); return; }   // the mark opens the rules; it doesn't pick the bracket
  const b = e.target.closest('button'); if (!b || !deck || busy) return;
  bracket = b.dataset.b; localStorage.setItem('brewlist-legalizer-bracket', bracket);
  swaps = savedFor(deck.url, bracket); const dropped = rebuild(); opened.clear();
  note = swaps.length ? 'Your saved swaps for ' + (BRACKET_RULES[bracket] ? BRACKET_RULES[bracket].name.split(' (')[0] : 'this bracket') + ' are applied.' : '';
  if (dropped.length) persist();
  check();
});
$('lg-result').addEventListener('click', (e) => {
  const find = e.target.closest('.lg-find');
  if (find) { const name = find.closest('.lg-card').dataset.name; if (opened.has(name)) opened.delete(name); else opened.add(name); render(); return; }
  const sw = e.target.closest('.lg-swap');
  if (sw) { swap(sw.dataset); return; }
  if (e.target.id === 'lg-pdf') { printPlan(); return; }
  const la = e.target.closest('.lg-listadd'); if (la) { toggleOnList(la.dataset.name, la.dataset.out); return; }
  if (e.target.id === 'lg-list-swaps') { addToList(swaps.map((s) => ({ name: s.inn, quantity: 1, replaces: s.out, replaces_as: (mine[s.out] && mine[s.out].printed) || '' })), 'Added to the card list.'); return; }
  const undo = e.target.closest('.lg-undo, .lg-change');
  if (undo) { undoSwap(Number(undo.dataset.i), undo.classList.contains('lg-change')); return; }
  if (e.target.id === 'lg-reset') { work = copyOf(deck.cards); swaps = []; note = ''; opened.clear(); persist(); check(); return; }
  if (e.target.id === 'lg-copy') {
    bwCopyText(listText(), 'Deck list').then((copied) => { $('lg-copied').textContent = copied ? 'Copied. Paste it into Moxfield or Archidekt’s import.' : 'Your browser would not copy, so the list is open to copy by hand.'; });
  }
});
document.querySelectorAll('#lg-brackets button').forEach((b) => b.classList.toggle('on', b.dataset.b === bracket));
"""


def render_legalizer_page(page_style: str, header_html: str, footer_html: str, shared_scripts: str) -> str:
    rules_json = json.dumps({b: bracket_rules(b) for b in LIMITS}).replace("</", "<\\/")
    columns_json = json.dumps(BRACKET_COLUMNS).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>Brewlist -- Legalizer</title>
<style>{page_style}</style>
<style>{LEGALIZER_STYLE}</style>
</head>
<body>
<main class="wide">
  {header_html}
  {LEGALIZER_BODY}
  {footer_html}
</main>
<script>
const BRACKET_RULES = {rules_json};
const BRACKET_COLUMNS = {columns_json};
{LEGALIZER_SCRIPT}
{shared_scripts}
</script>
</body>
</html>
"""
