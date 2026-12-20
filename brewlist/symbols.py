"""Brewlist's own cost and color symbols: a letter or number in a colored bubble. Wizards' Fan Content Policy lists the mana
symbols among the trademarks fan projects may not use, so these stand in for them everywhere the app draws its own (card
pictures keep what is printed on them). static/mana/ holds them as files (scripts/make_symbols.py writes those); a report
that may be opened from disk carries its own copy in the address instead (see data_uri)."""
from __future__ import annotations

from urllib.parse import quote

#            bubble     letter
COLORS = {"W": ("#f3ecd4", "#3b3320"), "U": ("#62a0d8", "#0a2238"), "B": ("#4b4355", "#f4effb"),
          "R": ("#e26a4f", "#33100a"), "G": ("#5cab6d", "#0b2a13"), "C": ("#b3b3b3", "#222222")}
NUMBERED = ("#d3cdc0", "#26221b")     # generic costs, X, and the other things that are not a color
SNOW = ("#d9f0f7", "#12333f")
FONT = "-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif"

HYBRIDS = ["WU", "WB", "UB", "UR", "BR", "BG", "RG", "RW", "GW", "GU"]
TOKENS = ([str(n) for n in range(21)] + ["100", "1000000", "X", "Y", "Z"] + list("WUBRGC") + HYBRIDS
          + [h + "P" for h in HYBRIDS] + [c + "P" for c in "WUBRGC"] + ["2" + c for c in "WUBRG"]
          + ["C" + c for c in "WUBRG"] + ["H" + c for c in "WUBRG"] + ["S", "T", "Q", "E", "P", "D", "L"])


def _paint(part: str) -> tuple[str, str]:
    return COLORS.get(part) or (SNOW if part == "S" else NUMBERED)


def _text(x: float, y: float, size: float, fill: str, words: str) -> str:
    return (f'<text x="{x:g}" y="{y:g}" font-family="{FONT}" font-size="{size:g}" font-weight="700" text-anchor="middle" '
            f'dominant-baseline="central" fill="{fill}">{words}</text>')


def bubble(token: str) -> str:
    """The inside of a 100 x 100 symbol for one cost token as the files name it ("W", "3", "WU", "2W", "RP", "GWP")."""
    ring = '<circle cx="50" cy="50" r="48" fill="none" stroke="#ffffff" stroke-opacity=".35" stroke-width="3"/>'
    phyrexian = len(token) > 1 and token.endswith("P")
    parts = token[:-1] if phyrexian else token
    split = len(parts) == 2 and not parts.isdigit() and parts[0] != "H"
    if split:                                   # hybrid: halved along the diagonal, one letter in each half
        (first, first_ink), (second, second_ink) = _paint(parts[0]), _paint(parts[1])
        art = (f'<circle cx="50" cy="50" r="50" fill="{second}"/><path d="M14.6 85.4A50 50 0 0 1 85.4 14.6Z" fill="{first}"/>'
               + _text(33, 34, 38, first_ink, parts[0]) + _text(68, 68, 38, second_ink, parts[1]))
        if phyrexian:
            art += f'<circle cx="50" cy="50" r="15" fill="#14110f"/>' + _text(50, 51, 22, "#f4effb", "P")
        return art + ring
    fill, ink = _paint(parts[-1] if parts and parts[0] == "H" else parts)
    words = "\u00bd" + parts[1] if len(parts) == 2 and parts[0] == "H" else ("\u221e" if parts == "1000000" else parts)
    size = 62 if len(words) == 1 else 48 if len(words) == 2 else 36
    art = f'<circle cx="50" cy="50" r="50" fill="{fill}"/>'
    if phyrexian:
        return art + _text(43, 51, 58, ink, words) + _text(74, 72, 28, ink, "P") + ring
    return art + _text(50, 52, size, ink, words) + ring


def svg(token: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">{bubble(token)}</svg>'


def data_uri(token: str) -> str:
    return "data:image/svg+xml," + quote(svg(token))
