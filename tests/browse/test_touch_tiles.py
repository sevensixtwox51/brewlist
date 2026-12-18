"""On a phone the first tap on a tile must open it: a tile that changes on hover makes iOS treat that tap as the hover. So the deck tiles'
and the home tiles' hover effects only exist where a pointer can hover, and the deck tile's delete button is always there on touch."""
import re

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


def outside_hover_blocks(css: str) -> str:
    """The css with every `@media (hover: hover) { ... }` block taken out (blocks are brace-balanced)."""
    out, i = [], 0
    while True:
        j = css.find("@media (hover: hover) {", i)
        if j < 0:
            out.append(css[i:])
            return "".join(out)
        out.append(css[i:j])
        depth, k = 0, css.index("{", j)
        while True:
            depth += css[k] == "{"
            depth -= css[k] == "}"
            k += 1
            if depth == 0:
                break
        i = k


c = A.app.test_client()
decks = c.get("/decks").get_data(as_text=True)
loose = outside_hover_blocks(decks)
deck_hovers = [m for m in re.findall(r"[^\n]*\.deck-tile[^\n]*:hover[^\n]*", loose) if "prefers-reduced-motion" not in m and ".bracket-badge" not in m]
check("deck tile hover effects are only for devices that can hover", not deck_hovers, deck_hovers[:3])
touch_rule = "@media (hover: none) { .deck-tile .delete-deck-btn { opacity: .85; } }"
check("the delete button is shown on a touch screen, after the rule that hides it (same specificity: the later one wins)",
      touch_rule in decks and decks.index(touch_rule) > decks.index(".deck-tile .delete-deck-btn { position: absolute;"))
home = c.get("/").get_data(as_text=True)
loose_home = outside_hover_blocks(home)
tile_hovers = [m for m in re.findall(r"[^\n]*\.hub-tile[^\n]*:hover[^\n]*", loose_home) if "prefers-reduced" not in m]
check("home tile hover effects are only for devices that can hover", all(".hub-tile:hover .hub-bg img.in { transform:none; }" in m for m in tile_hovers), tile_hovers[:3])
from brewlist.cardbox import CARDBOX_LIGHTBOX_JS
check("the lightbox card does not tilt under a finger (touch pointers are ignored; a mouse or pen still tilts it)",
      "if (noMotion || e.pointerType === 'touch') return;" in CARDBOX_LIGHTBOX_JS)
from brewlist.cardbox import CARDBOX_CSS
check("the lightbox is sized by the height actually showing (dvh, after a vh fallback), so its top is not under a phone's address bar",
      "padding: 3vh 16px; padding: 3dvh 16px;" in CARDBOX_CSS and "max-height: 94vh; max-height: 94dvh;" in CARDBOX_CSS)
check("on a phone the lightbox's X is pinned to the screen's corner, not the top of a scrolling panel",
      "@media (max-width: 760px) {\n  .br-lb-close { position: fixed;" in CARDBOX_CSS)
from brewlist.sitenav import NAV_CSS
check("the tab bar cannot be dragged up and down (no vertical scrolling, and no tab overlapping the bar's edge to make one)",
      "overflow-y:hidden" in NAV_CSS.split(".site-nav::")[0] and "margin-bottom:-1px" not in re.sub(r"/\*.*?\*/", "", NAV_CSS, flags=re.S))
check("a foil's shine sweeps on its own while no mouse is on it, on a phone and on a computer",
      "\n.br-tilt.holo .br-glare::after { animation: br-sheen" in CARDBOX_CSS and "@media (hover: none)" not in CARDBOX_CSS.split("br-sheen")[0][-400:])
check("with the mouse on the card the shine follows the mouse instead", ".br-tilt.holo.live .br-glare::after," in CARDBOX_CSS)
from brewlist import brewlist_core, report_lightbox
for path in ("/builder", "/collection", "/legalizer", "/research", "/fastest"):
    served = c.get(path).get_data(as_text=True)
    check(f"{path}: its card lightbox has the phone fixes (foil shine, pinned X, visible-height size)",
          "br-sheen" in served and ".br-lb-close { position: fixed;" in served and "94dvh" in served)
check("the reports' lightbox is the same stylesheet", report_lightbox.REPORT_LIGHTBOX_CSS is CARDBOX_CSS)
print("FAILURES:", fails if fails else "none")
