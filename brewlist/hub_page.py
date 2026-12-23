"""The launch page: a hub of big tiles, one for each part of Brewlist, with a slim strip saying whether the collection and prices are ready.

The look: a soft glow that follows the cursor across the page, a spotlight and a glowing edge on each tile that follow it too (a tile's
edge lights up as the cursor comes near, before it touches), and a lean toward the cursor while you are on a tile.
A touch screen gets none of the pointer effects, and "reduce motion" keeps the glow but drops the lean and the entrance.

Behind each tile's words is the art of a card picked at random from the collection (a different one on every visit), faded to the right and
washed with the tile's colour. Basic lands are left out of the draw; with no collection there is no art. Hovering a tile names that card, in the artist line.

Everything here is markup and style: the numbers come in as `facts` from app.py.
"""
from __future__ import annotations

import csv
import html
import os
import random
import re

from .focal import FOCAL_JS

# One colour per tile (a hue, mixed into the theme in CSS so it reads on the dark and the light theme alike).
ICONS = {
    "decks": '<rect x="4" y="5" width="11" height="15" rx="2"/><path d="M8 3h9a2 2 0 0 1 2 2v12"/><path d="M7.5 10h4M7.5 13.5h4"/>',
    "collection": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "research": '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/><path d="M11 8.5v5M8.5 11h5"/>',
    "fastest": '<path d="M13 2 4.5 13.5H11L10 22l9-12h-6.5z"/>',
    "legalizer": '<path d="M12 3 4 6v6c0 4.5 3.2 7.8 8 9 4.8-1.2 8-4.5 8-9V6z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
    "setup": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1"/>',
}

_BASICS = {"plains", "island", "swamp", "mountain", "forest", "wastes", "snow-covered plains", "snow-covered island", "snow-covered swamp",
           "snow-covered mountain", "snow-covered forest"}
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_ART_CACHE: dict = {"key": None, "ids": [], "names": {}}


def art_ids(path: str) -> list[str]:
    """One picture id per distinct non-basic card in the ManaBox export (read again only when the file changes)."""
    try:
        st = os.stat(path)
    except OSError:
        return []
    key = (path, st.st_mtime_ns, st.st_size)
    if _ART_CACHE["key"] == key:
        return _ART_CACHE["ids"]
    seen: dict[str, str] = {}
    names: dict[str, str] = {}
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                printed = (row.get("Name") or "").strip()
                name = printed.lower()
                sid = (row.get("Scryfall ID") or "").strip().lower()
                if name and name not in _BASICS and _UUID.fullmatch(sid) and name not in seen:
                    seen[name] = sid
                    names.setdefault(sid, printed)
    except (OSError, csv.Error, UnicodeDecodeError):
        return []
    _ART_CACHE["key"], _ART_CACHE["ids"], _ART_CACHE["names"] = key, list(seen.values()), names
    return _ART_CACHE["ids"]


def art_names(path: str) -> dict[str, str]:
    """Picture id -> card name, for the pictures `art_ids` can draw."""
    return _ART_CACHE["names"] if art_ids(path) else {}


def random_art(path: str, n: int) -> list[str]:
    ids = art_ids(path)
    return random.sample(ids, min(n, len(ids)))


HUB_STYLE = """
main.hub-main { max-width: 1080px; }
.hub-glow { position:fixed; inset:0; pointer-events:none; z-index:0;
  background: radial-gradient(560px circle at var(--gx, 50%) var(--gy, 28%), color-mix(in srgb, var(--gold) 13%, transparent), transparent 70%); }
main.hub-main > * { position:relative; z-index:1; }
main.hub-main > .sticky-top { z-index:50; }
.hub-strip { display:flex; flex-wrap:wrap; align-items:center; gap:6px 18px; margin:0 0 22px; padding:10px 16px; border:1px solid var(--card-border);
  border-radius:12px; background:color-mix(in srgb, var(--bg-elevated) 85%, transparent); font-size:0.88rem; color:var(--text-dim); }
.hub-strip .dot { width:9px; height:9px; border-radius:50%; background:var(--owned); box-shadow:0 0 8px var(--owned); flex:none; }
.hub-strip .dot.off { background:var(--missing); box-shadow:0 0 8px var(--missing); }
.hub-strip .grow { flex:1; }
.hub-strip a { text-decoration:none; font-weight:600; }
.hub-strip a:hover { text-decoration:underline; }
.hub-grid { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:18px; }
.hub-tile { --tc:#e9c46a; --mx:-999px; --my:-999px; --rx:0deg; --ry:0deg;
  position:relative; display:flex; flex-direction:column; gap:6px; min-height:196px; padding:24px 24px 20px; border-radius:20px; overflow:hidden; isolation:isolate;
  color:var(--text); text-decoration:none; cursor:pointer;
  background:linear-gradient(155deg, color-mix(in srgb, var(--tc) 10%, var(--bg-elevated)), var(--bg-elevated) 70%);
  border:1px solid color-mix(in srgb, var(--tc) 24%, var(--card-border)); box-shadow:var(--shadow);
  transform:perspective(900px) rotateX(var(--rx)) rotateY(var(--ry)); transition:transform .16s ease-out, box-shadow .3s, border-color .3s;
  animation:hub-rise .6s cubic-bezier(.2,.8,.25,1) both; animation-delay:calc(var(--i, 0) * 70ms); }
.hub-tile.wide { grid-column:span 2; }
.hub-tile[data-card] { padding-bottom:32px; }   /* a long card name takes the artist line to two lines; it must not cover the text above */
.hub-tile::before { content:""; position:absolute; inset:0; z-index:-3; opacity:0; transition:opacity .3s;
  background:radial-gradient(380px circle at var(--mx) var(--my), color-mix(in srgb, var(--tc) 30%, transparent), transparent 65%); }
.hub-tile::after { content:""; position:absolute; inset:0; border-radius:inherit; padding:2px; pointer-events:none;
  background:radial-gradient(260px circle at var(--mx) var(--my), var(--tc), transparent 72%);
  -webkit-mask:linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0); -webkit-mask-composite:xor; mask:linear-gradient(#000 0 0) content-box exclude, linear-gradient(#000 0 0); }
.hub-tile:focus-visible { outline:2px solid var(--tc); outline-offset:3px; }
.hub-bg { position:absolute; inset:0; z-index:-2; overflow:hidden; border-radius:inherit; pointer-events:none; isolation:isolate;
  -webkit-mask-image:linear-gradient(to bottom left, #000 8%, transparent 80%); mask-image:linear-gradient(to bottom left, #000 8%, transparent 80%); }
.hub-bg img { position:absolute; inset:-6%; width:112%; height:112%; object-fit:cover; opacity:0;
  transition:opacity .9s ease, transform .5s ease-out; }
.hub-bg img.in { opacity:.5; }
.hub-ico { width:54px; height:54px; border-radius:15px; display:grid; place-items:center; margin-bottom:10px; flex:none;
  color:color-mix(in srgb, var(--tc) var(--tc-ink, 100%), var(--text)); background:color-mix(in srgb, var(--tc) 15%, transparent); border:1px solid color-mix(in srgb, var(--tc) 35%, transparent);
  box-shadow:0 0 22px -6px var(--tc); transition:box-shadow .3s, transform .3s; }
.hub-ico svg { width:28px; height:28px; fill:none; stroke:currentColor; stroke-width:1.7; stroke-linecap:round; stroke-linejoin:round; }
.hub-title, .hub-blurb, .hub-foot { text-shadow:0 0 10px var(--bg-elevated), 0 0 3px var(--bg-elevated); }
.hub-title { font-family:var(--serif); font-weight:600; font-size:1.35rem; line-height:1.2; }
.hub-tile.wide .hub-title { font-size:1.6rem; }
.hub-blurb { color:color-mix(in srgb, var(--text) 78%, var(--text-dim)); font-size:0.92rem; line-height:1.4; }
.hub-foot { margin-top:auto; padding-top:12px; display:flex; align-items:center; justify-content:space-between; gap:10px; font-size:0.84rem; color:color-mix(in srgb, var(--tc) var(--tc-ink, 100%), var(--text)); font-weight:600; }
.hub-foot .go { font-size:1.2rem; line-height:1; transition:transform .25s; }
.hub-tile.first-run { grid-column:1 / -1; min-height:150px; --tc:#e9c46a; animation:hub-rise .6s cubic-bezier(.2,.8,.25,1) both, hub-pulse 1.8s ease-in-out .7s infinite; }
.hub-tile.dim { opacity:.72; }
@keyframes hub-rise { from { opacity:0; transform:translateY(18px) scale(.97); } to { opacity:1; } }
@keyframes hub-pulse { 0%,100% { box-shadow:0 0 0 0 color-mix(in srgb, var(--gold) 60%, transparent), 0 0 14px -2px var(--gold); } 50% { box-shadow:0 0 0 9px color-mix(in srgb, var(--gold) 0%, transparent), 0 0 34px 2px var(--gold); } }
/* hover effects only where something can hover: on a phone they would make the first tap count as the hover (two taps to open a tile) */
@media (hover: hover) {
  .hub-tile:hover, .hub-tile:focus-visible { box-shadow:0 14px 38px -10px color-mix(in srgb, var(--tc) 55%, #000), var(--shadow); border-color:color-mix(in srgb, var(--tc) 55%, var(--card-border)); outline:none; }
  .hub-tile:hover::before, .hub-tile:focus-visible::before { opacity:1; }
  .hub-tile:hover .hub-bg img.in { opacity:.9; transform:scale(1.07) translate(calc(var(--mx) * -0.02), calc(var(--my) * -0.02)); }
  .hub-tile:hover .hub-ico { box-shadow:0 0 30px -2px var(--tc); }
  .hub-tile:hover .go, .hub-tile:focus-visible .go { transform:translateX(6px); }
  .hub-tile.dim:hover { opacity:1; }
}
@media (max-width: 900px) { .hub-grid { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .hub-grid { grid-template-columns:minmax(0, 1fr); } .hub-tile.wide { grid-column:auto; } .hub-tile { min-height:150px; } }
@media (prefers-reduced-motion: reduce) {
  .hub-tile, .hub-tile.first-run { animation:none; transform:none; transition:box-shadow .3s, border-color .3s; }
  .hub-tile.first-run { box-shadow:0 0 0 3px var(--gold), 0 0 22px -2px var(--gold); }
  .hub-tile .go, .hub-ico, .hub-bg img { transition:none; }
  .hub-tile:hover .hub-bg img.in { transform:none; }
}
"""

HUB_FRAMING = r"""
// each tile's card art is centered on where the face usually is (or the point set with Adjust art), like the banners
document.querySelectorAll('.hub-bg img').forEach((img) => {
  const m = /\/([0-9a-f-]{36})\.jpg/.exec(img.getAttribute('src') || '');
  if (m) bwFocal.apply(img, m[1]);
});
"""

HUB_SCRIPT = r"""
(function () {
  const tiles = [...document.querySelectorAll('.hub-tile')];
  const glow = document.getElementById('hub-glow');
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let px = null, py = null, over = null, queued = 0;
  function frame() {
    queued = 0;
    if (px === null) return;
    glow.style.setProperty('--gx', px + 'px'); glow.style.setProperty('--gy', py + 'px');
    for (const t of tiles) {
      const r = t.getBoundingClientRect();
      const mx = px - r.left, my = py - r.top;
      t.style.setProperty('--mx', mx + 'px'); t.style.setProperty('--my', my + 'px');
      if (!calm && t === over) {           // lean a few degrees toward the cursor
        t.style.setProperty('--rx', ((my / r.height - 0.5) * -6).toFixed(2) + 'deg');
        t.style.setProperty('--ry', ((mx / r.width - 0.5) * 6).toFixed(2) + 'deg');
      }
    }
  }
  const ask = () => { if (!queued) queued = requestAnimationFrame(frame); };
  addEventListener('pointermove', (e) => { if (e.pointerType === 'touch') return; px = e.clientX; py = e.clientY; ask(); }, { passive: true });
  addEventListener('scroll', ask, { passive: true });
  for (const t of tiles) {
    t.addEventListener('pointerenter', (e) => { if (e.pointerType !== 'touch') over = t; });
    t.addEventListener('pointerleave', () => { if (over === t) over = null; t.style.setProperty('--rx', '0deg'); t.style.setProperty('--ry', '0deg'); });
  }
})();
"""


def _esc(s) -> str:
    return html.escape(str(s), quote=True)


def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


def tiles_for(facts: dict) -> list[dict]:
    """The tiles in order: {key, href, title, blurb, stat, color, wide, dim}. A tile that needs the collection is dimmed until there is one."""
    ready = bool(facts.get("has_collection"))
    decks, brews = int(facts.get("decks", 0)), int(facts.get("brews", 0))
    need = int(facts.get("list_need", 0))
    return [
        {"key": "decks", "href": "/decks", "title": "Decks", "color": "#e9c46a", "wide": True, "dim": False,
         "blurb": "Brew a new deck from the cards you own, or compare any Moxfield or Archidekt list against your collection with live prices.",
         "stat": f"{_plural(decks, 'deck')} saved" + (f" · {brews:,} brewed here" if brews else "") if decks else "Start your first deck"},
        {"key": "collection", "href": "/collection", "title": "Collection", "color": "#4fd1c5", "wide": False, "dim": not ready,
         "blurb": "Where your collection is deep, where it is thin, and how many decks it can really support.",
         "stat": "Health score and gaps" if ready else "Upload your collection first"},
        {"key": "research", "href": "/research", "title": "Commander research", "color": "#a78bfa", "wide": False, "dim": not ready,
         "blurb": "Pick any commander: how people build it, how much of it you own, and what it is weak to.",
         "stat": "Any commander on EDHREC"},
        {"key": "fastest", "href": "/fastest", "title": "Fastest table kill", "color": "#f2784b", "wide": False, "dim": not ready,
         "blurb": "Which deck from your cards finishes the whole table soonest, in the bracket you pick.",
         "stat": "Search your cards"},
        {"key": "legalizer", "href": "/legalizer", "title": "Legalizer", "color": "#6fa8c9", "wide": False, "dim": False,
         "blurb": "Paste a deck link, or a whole folder: what is not legal for a bracket, and what could take its place.",
         "stat": f"{need:,} card{'s' if need != 1 else ''} on your list" if need else "Fix a deck for a bracket"},
    ]


def _art_html(sid: str | None) -> str:
    if not sid or not _UUID.fullmatch(sid):
        return ""
    return (f'<div class="hub-bg" aria-hidden="true"><img alt="" decoding="async" src="/img/art_crop/front/{sid[0]}/{sid[1]}/{sid}.jpg" '
            f'onload="this.classList.add(\'in\')" onerror="this.remove()"></div>')


def _tile_html(t: dict, i: int, sid: str | None = None, name: str = "") -> str:
    cls = "hub-tile" + (" wide" if t.get("wide") else "") + (" dim" if t.get("dim") else "")
    return (f'<a class="{cls}" href="{_esc(t["href"])}" style="--tc:{_esc(t["color"])};--i:{i}" data-tile="{_esc(t["key"])}"' + (f' data-card="{_esc(name)}"' if name and sid else "") + '>'
            f'{_art_html(sid)}<div class="hub-ico"><svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[t["key"]]}</svg></div>'
            f'<div class="hub-title">{_esc(t["title"])}</div><div class="hub-blurb">{_esc(t["blurb"])}</div>'
            f'<div class="hub-foot"><span>{_esc(t["stat"])}</span><span class="go" aria-hidden="true">&rarr;</span></div></a>')


def render_hub_page(page_style: str, header_html: str, footer_html: str, shared_scripts: str, facts: dict) -> str:
    ready = bool(facts.get("has_collection"))
    strip = (
        f'<div class="hub-strip"><span class="dot{"" if ready else " off"}"></span>'
        f'<span>{_esc(facts.get("collection_line") or "No collection yet")}</span>'
        f'<span>{_esc(facts.get("prices_line") or "")}</span><span class="grow"></span>'
        f'<a href="/setup">{"Settings" if ready else "Set up now"}</a>'
        + ('<a href="/logout" title="Sign out of Brewlist on this device">Sign out</a>' if facts.get("password") else "") + '</div>'
    )
    first = ""
    if not ready:
        first = (
            '<a class="hub-tile first-run" href="/setup" style="--tc:#e9c46a;--i:0" data-tile="setup">'
            f'<div class="hub-ico"><svg viewBox="0 0 24 24" aria-hidden="true">{ICONS["setup"]}</svg></div>'
            '<div class="hub-title">Set up your collection</div>'
            '<div class="hub-blurb">Upload your ManaBox export and download the card database once. Everything else in Brewlist builds on it.</div>'
            '<div class="hub-foot"><span>Start here</span><span class="go" aria-hidden="true">&rarr;</span></div></a>'
        )
    art = list(facts.get("art") or [])
    names = facts.get("art_names") or {}
    tiles = "".join(_tile_html(t, i + 1, art[i] if i < len(art) else None, names.get(art[i], "") if i < len(art) else "")
                    for i, t in enumerate(tiles_for(facts)))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>Brewlist</title>
<style>{page_style}</style>
<style>{HUB_STYLE}</style>
</head>
<body>
<div class="hub-glow" id="hub-glow" aria-hidden="true"></div>
<main class="wide hub-main">
  {header_html}
  {strip}
  <div class="hub-grid">{first}{tiles}</div>
  {footer_html}
</main>
<script>{HUB_SCRIPT}
{FOCAL_JS}
{HUB_FRAMING}
{shared_scripts}</script>
</body>
</html>"""
