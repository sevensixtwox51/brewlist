"""Themes: whole looks for the app (lettering, backgrounds, tabs, panels, buttons, deck tiles), picked in Settings and
saved on this computer, so every browser that opens this copy of Brewlist gets the same one. Classic is the app as it was
and adds nothing to a page. Each other theme is one stylesheet in static/looks/ on top of common.css, which keeps theme
colour off card art. The sun and moon button still works: every theme has a light and a dark side (CSS light-dark())."""
from __future__ import annotations

import html
import json
import os

# key, name, what it is, and the little picture of it in Settings: background, panel, accent, words on the accent, font
LOOKS = (
    ("classic", "Classic", "Brewlist's own look",
     ("light-dark(#f6f0e4,#14110f)", "light-dark(#fffaf0,#1e1a17)", "light-dark(#e0b04a,#e9c46a)", "#241f00", "'Iowan Old Style',Palatino,Georgia,serif")),
    ("outrun", "Outrun", "Sunset road, chrome lettering",
     ("linear-gradient(light-dark(#ffd9c2,#3a0f5c),light-dark(#ff9ec4,#a81f72) 45%,light-dark(#fff1e6,#170a33) 46%)",
      "light-dark(#fffaf6,#1e0f3f)", "linear-gradient(#ffd36b,#ff2e88)", "#21062f", "'Avenir Next Condensed',Futura,sans-serif")),
    ("spellbook", "Spellbook", "Midnight tome, gilt and sapphire",
     ("light-dark(#d5ddef,#0a1230)", "light-dark(#f1f4fc,#141f48)", "light-dark(#233f96,#3a5cc4)", "#fdf1cd", "Luminari,'Hoefler Text',Georgia,serif")),
    ("glass", "Stained Glass", "Leaded panes and jewel colors",
     ("light-dark(#d9d5cc,#101014)", "light-dark(#f2efe8,#1b1a22)", "linear-gradient(90deg,#1f5fbf,#7a2a9a,#b3232b,#1f7a45)", "#fff", "'Grenze Gotisch',Didot,Georgia,serif")),
    ("pixel", "8-bit Quest", "An old role-playing game menu",
     ("light-dark(#c9d8a0,#0f0f23)", "light-dark(#eef4d3,#1b1b3a)", "light-dark(#2f5d23,#ffd23f)", "light-dark(#fff,#1b1b3a)", "BrewPixel,Menlo,monospace")),
    ("drafting", "Drafting Table", "Blueprint by night, graph paper by day",
     ("light-dark(#f4f6f2,#0c3a66)", "light-dark(#fff,#11467a)", "light-dark(#b3341f,#ffe08a)", "light-dark(#fff,#0c2c4d)", "'DIN Condensed','DIN Alternate',sans-serif")),
    ("overgrowth", "Overgrowth", "Mossy ruins the forest took back",
     ("light-dark(#dfe6c8,#10170d)", "light-dark(#f1f3df,#1d2817)", "light-dark(#3f6b2a,#8fbf5a)", "light-dark(#fff,#102008)", "Cochin,Palatino,Georgia,serif")),
)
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


def picker_html(chosen: str) -> str:
    """The Theme card in Settings."""
    tiles = []
    for key, name, words, (bg, panel, accent, ink, font) in LOOKS:
        checked = " checked" if key == chosen else ""
        tiles.append(
            f'<label class="look-tile"><input type="radio" name="look" value="{key}"{checked}>'
            f'<span class="look-swatch" style="background:{bg};"><span class="look-panel" style="background:{panel};">'
            f'<span class="look-button" style="background:{accent};color:{ink};font-family:{html.escape(font)};">Aa</span></span></span>'
            f'<span class="look-name">{name}</span><span class="look-words">{html.escape(words)}</span></label>')
    return ('<div class="card" id="look-card"><label>Theme</label>'
            '<div class="hint" style="margin-top:-8px;margin-bottom:10px;">Saved on this computer. The sun and moon button still switches '
            'between light and dark.</div>'
            f'<div class="look-grid">{"".join(tiles)}</div></div>')


PICKER_CSS = """
@font-face { font-family:BrewPixel; src:url(/static/fonts/brewpixel.ttf); }
@font-face { font-family:"Grenze Gotisch"; src:url(/static/fonts/GrenzeGotisch.ttf); font-weight:100 900; }
.setup-grid > #look-card { grid-column:1 / -1; }
.look-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(150px, 1fr)); gap:12px; }
.look-grid .look-tile { display:flex; flex-direction:column; gap:3px; margin:0; padding:8px; cursor:pointer; border:2px solid var(--card-border); border-radius:10px; position:relative; }
.look-tile input { position:absolute; opacity:0; }
.look-tile:has(:checked) { border-color:var(--accent); background:color-mix(in srgb, var(--accent) 12%, transparent); }
.look-tile:has(:focus-visible) { outline:2px solid var(--accent); outline-offset:2px; }
.look-swatch { display:flex; align-items:flex-end; height:74px; border-radius:6px; padding:0 8px; overflow:hidden; border:1px solid var(--card-border); }
.look-panel { display:flex; align-items:center; justify-content:center; width:100%; height:44px; border-radius:6px 6px 0 0; }
.look-button { padding:2px 16px; border-radius:5px; font-size:0.95rem; }
.look-name { font-size:0.9rem; }
.look-words { font-size:0.74rem; font-weight:400; color:var(--text-dim); line-height:1.3; }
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
