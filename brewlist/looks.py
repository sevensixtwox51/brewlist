"""Themes: whole looks for the app (lettering, backgrounds, tabs, panels, buttons, deck tiles), picked in Settings and
saved on this computer, so every browser that opens this copy of Brewlist gets the same one. Classic is the app as it was
and adds nothing to a page. Each other theme is one stylesheet in static/looks/ on top of common.css, which keeps theme
colour off card art. The sun and moon button still works: every theme has a light and a dark side (CSS light-dark())."""
from __future__ import annotations

import html
import json
import os

from . import symbols

# key, name, what it is. The five after Classic are the colors of the game, in their usual order.
LOOKS = (
    ("classic", "Classic", "Brewlist's own look"),
    ("citadel", "Sun Citadel", "White: order, law and community"),
    ("tide", "Tide Archive", "Blue: knowledge and the deep"),
    ("mire", "Mire", "Black: death and ambition"),
    ("wildfire", "Wildfire", "Red: freedom and fire"),
    ("overgrowth", "Overgrowth", "Green: the forest takes it back"),
    ("outrun", "Outrun", "Sunset road, chrome lettering"),
    ("glass", "Stained Glass", "A leaded window in jewel colors"),
    ("pixel", "8-bit Quest", "An old role-playing game menu"),
    ("drafting", "Drafting Table", "Blueprint by night, graph paper by day"),
)
GEMS = {"citadel": "W", "tide": "U", "mire": "B", "wildfire": "R", "overgrowth": "G"}    # which color's theme it is
KEYS = tuple(look[0] for look in LOOKS)
_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "looks")


def current(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            key = json.load(f).get("look")
    except (OSError, ValueError, AttributeError):
        return "classic"
    return key if key in KEYS else "classic"


def save(path: str, key) -> bool:
    if key not in KEYS:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"look": key}, f)
    return True


def _sheet(name: str) -> str:
    try:
        stamp = int(os.path.getmtime(os.path.join(_FOLDER, name + ".css")))    # an edited sheet is fetched again
    except OSError:
        stamp = 0
    return f'<link rel="stylesheet" href="/static/looks/{name}.css?v={stamp}">'


def apply(page: str, key: str) -> str:
    """`page` dressed in the theme `key` (unchanged for Classic, an unknown theme or a page without a head)."""
    if key == "classic" or key not in KEYS or "</head>" not in page:
        return page
    page = page.replace("<html", f'<html data-look="{key}"', 1)
    return page.replace("</head>", _sheet("common") + _sheet(key) + "</head>", 1)


def _preview(key: str, mode: str) -> str:
    """The picture of a theme that Settings shows (scripts/make_look_previews.py takes them)."""
    try:
        stamp = int(os.path.getmtime(os.path.join(_FOLDER, "previews", f"{key}-{mode}.jpg")))
    except OSError:
        stamp = 0
    return f"/static/looks/previews/{key}-{mode}.jpg?v={stamp}"


def picker_html(chosen: str) -> str:
    """The Theme card in Settings."""
    tiles = []
    for key, name, words in LOOKS:
        checked = " checked" if key == chosen else ""
        gem = f'<img class="look-gem" src="{symbols.data_uri(GEMS[key])}" alt="">' if key in GEMS else ""
        shots = "".join(f'<img class="look-shot {mode}" src="{_preview(key, mode)}" alt="{html.escape(name)} on the Decks page" loading="lazy">'
                        for mode in ("dark", "light"))
        tiles.append(
            f'<label class="look-tile"><input type="radio" name="look" value="{key}"{checked}>{shots}'
            f'<span class="look-name">{gem}{name}</span><span class="look-words">{html.escape(words)}</span></label>')
    return ('<div class="card" id="look-card"><label>Theme</label>'
            '<div class="hint" style="margin-top:-8px;margin-bottom:10px;">Saved on this computer. The sun and moon button still switches '
            'between light and dark.</div>'
            f'<div class="look-grid">{"".join(tiles)}</div></div>')


PICKER_CSS = """
.setup-grid > #look-card { grid-column:1 / -1; }
.look-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(250px, 1fr)); gap:14px; }
.look-grid .look-tile { background:var(--card-bg); display:flex; flex-direction:column; gap:3px; margin:0; padding:8px; cursor:pointer; border:2px solid var(--card-border); border-radius:10px; position:relative; }
.look-tile input { position:absolute; opacity:0; }
.look-tile:has(:checked) { border-color:var(--accent); background:color-mix(in srgb, var(--accent) 12%, transparent); box-shadow:0 0 0 1px var(--accent); }
.look-tile:has(:focus-visible) { outline:2px solid var(--accent); outline-offset:2px; }
.look-shot { display:block; width:100%; aspect-ratio:30 / 19; border-radius:6px; border:1px solid var(--card-border); margin-bottom:5px; }
.look-shot.light { display:none; }
@media (prefers-color-scheme: light) {
  :root:not([data-theme="dark"]) .look-shot.dark { display:none; }
  :root:not([data-theme="dark"]) .look-shot.light { display:block; }
}
:root[data-theme="light"] .look-shot.dark { display:none; }
:root[data-theme="light"] .look-shot.light { display:block; }
.look-name { display:flex; align-items:center; gap:6px; font-size:0.95rem; }
.look-gem { width:17px; height:17px; }
.look-words { font-size:0.76rem; font-weight:400; color:var(--text-dim); line-height:1.3; }
"""

PICKER_JS = r"""
document.querySelectorAll('#look-card input[name=look]').forEach(radio => radio.addEventListener('change', async () => {
  try {
    const resp = await fetch('/settings/look', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ look: radio.value }) });
    if (!resp.ok) throw new Error((await resp.json()).error);
    location.reload();                                   // the page puts the new theme on
  } catch (e) {
    bwAlert('The theme could not be saved: ' + e.message);
  }
}));
"""
