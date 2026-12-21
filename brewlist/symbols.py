"""Brewlist's own cost and color symbols: a letter or number (in Cinzel, see symbol_font.py) on a colored gem. Wizards' Fan Content Policy lists the mana
symbols among the trademarks fan projects may not use, so these stand in for them everywhere the app draws its own (card
pictures keep what is printed on them). static/mana/ holds them as files (scripts/make_symbols.py writes those); a report
that may be opened from disk carries its own copy in the address instead (see data_uri)."""
from __future__ import annotations

from functools import lru_cache
from urllib.parse import quote

from brewlist import symbol_font

#            gem        letter     light      shade
COLORS = {"W": ("#f3ecd4", "#3b3320", "#fffdf2", "#c9bd8f"), "U": ("#62a0d8", "#0a2238", "#a9d4ff", "#2f6ea8"),
          "B": ("#4b4355", "#f4effb", "#7d7290", "#27212f"), "R": ("#e26a4f", "#33100a", "#ffa58c", "#a83b24"),
          "G": ("#5cab6d", "#0b2a13", "#99dba6", "#2e7540"), "C": ("#b3b3b3", "#222222", "#e6e6e6", "#7b7b7b")}
NUMBERED = ("#d3cdc0", "#26221b", "#f4f0e6", "#9d9584")     # generic costs, X, and the other things that are not a color
SNOW = ("#d9f0f7", "#12333f", "#f5fdff", "#94bfcc")

HYBRIDS = ["WU", "WB", "UB", "UR", "BR", "BG", "RG", "RW", "GW", "GU"]
TOKENS = ([str(n) for n in range(21)] + ["100", "1000000", "X", "Y", "Z"] + list("WUBRGC") + HYBRIDS
          + [h + "P" for h in HYBRIDS] + [c + "P" for c in "WUBRGC"] + ["2" + c for c in "WUBRG"]
          + ["C" + c for c in "WUBRG"] + ["H" + c for c in "WUBRG"] + ["S", "T", "Q", "E", "P", "D", "L"])


def _paint(part: str) -> tuple[str, str, str, str]:
    return COLORS.get(part) or (SNOW if part == "S" else NUMBERED)


def _letters(x: float, y: float, size: float, fill: str, words: str, extra: str = "") -> str:
    """The words as shapes, centred on x, y."""
    chars = [symbol_font.GLYPHS[c] for c in words]
    scale = size / symbol_font.UNITS_PER_EM
    across = sum(g[0] for g in chars[:-1])
    left = x - (chars[0][1] + across + chars[-1][2]) / 2 * scale       # centred on the ink, not on the spacing around it
    baseline = y + symbol_font.CAP_HEIGHT * scale / 2
    art, at = "", 0
    for advance, _, _, path in chars:
        art += f'<path transform="translate({left + at * scale:.1f} {baseline:.1f}) scale({scale:g} {-scale:g})" d="{path}"/>'
        at += advance
    return f'<g data-char="{words}" fill="{fill}"{extra}>{art}</g>'


def _engraved(x: float, y: float, size: float, ink: str, words: str) -> str:
    """Letters cut into the gem: a lit edge below dark ink, a shadow above light ink."""
    light = ink == COLORS["B"][1]
    return _letters(x, y + (-2 if light else 2) * size / 62, size, "#000" if light else "#fff", words, ' opacity=".55"') + _letters(x, y, size, ink, words)


def _stops(part: str) -> str:
    fill, _, light, shade = _paint(part)
    return (f'<radialGradient id="gem-{part}" cx=".35" cy=".28" r=".85"><stop offset="0" stop-color="{light}"/>'
            f'<stop offset=".55" stop-color="{fill}"/><stop offset="1" stop-color="{shade}"/></radialGradient>')


def bubble(token: str) -> str:
    """The inside of a 100 x 100 symbol for one cost token as the files name it ("W", "3", "WU", "2W", "RP", "GWP")."""
    finish = ('<circle cx="50" cy="50" r="45" fill="none" stroke="#000" stroke-opacity=".28" stroke-width="2"/>'
              '<ellipse cx="42" cy="22" rx="24" ry="11" fill="#fff" opacity=".28"/>')
    phyrexian = len(token) > 1 and token.endswith("P")
    parts = token[:-1] if phyrexian else token
    split = len(parts) == 2 and not parts.isdigit() and parts[0] != "H"
    if split:                                   # hybrid: halved along the diagonal, one letter in each half
        first, second = parts[0], parts[1]
        art = (f'<defs>{_stops(first)}{_stops(second)}</defs>'
               f'<circle cx="50" cy="50" r="50" fill="{_paint(second)[3]}"/><path d="M14.6 85.4A50 50 0 0 1 85.4 14.6Z" fill="{_paint(first)[3]}"/>'
               f'<circle cx="50" cy="50" r="45" fill="url(#gem-{second})"/><path d="M18.2 81.8A45 45 0 0 1 81.8 18.2Z" fill="url(#gem-{first})"/>'
               + finish + _engraved(33, 35, 36, _paint(first)[1], first) + _engraved(68, 67, 36, _paint(second)[1], second))
        if phyrexian:
            art += f'<circle cx="50" cy="50" r="15" fill="#14110f"/>' + _letters(50, 50, 22, "#f4effb", "P")
        return art
    part = parts[-1] if parts and parts[0] == "H" else parts
    fill, ink, _, shade = _paint(part)
    words = "\u00bd" + parts[1] if len(parts) == 2 and parts[0] == "H" else ("\u221e" if parts == "1000000" else parts)
    size = 62 if len(words) == 1 else 46 if len(words) == 2 else 32
    key = part if part in COLORS or part == "S" else "N"
    gem = (f'<defs>{_stops(part).replace(f"gem-{part}", f"gem-{key}")}</defs><circle cx="50" cy="50" r="50" fill="{shade}"/>'
           f'<circle cx="50" cy="50" r="45" fill="url(#gem-{key})"/>') + finish
    if phyrexian:
        return gem + _engraved(43, 51, 56, ink, words) + _engraved(74, 72, 26, ink, "P")
    return gem + _engraved(50, 51, size, ink, words)


def svg(token: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">{bubble(token)}</svg>'


@lru_cache(maxsize=None)
def data_uri(token: str) -> str:
    return "data:image/svg+xml," + quote(svg(token))
