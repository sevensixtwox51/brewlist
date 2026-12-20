"""Writes static/mana/ and the logo's five bubbles from brewlist/symbols.py, so there is one drawing of each. Run after
changing that module (or brewlist/symbol_font.py), then scripts/make_brew_loader.py for the animated logo:
    python3 scripts/make_symbols.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from brewlist import symbols  # noqa: E402

folder = os.path.join(ROOT, "static", "mana")
for token in symbols.TOKENS + ["unknown"]:
    with open(os.path.join(folder, token + ".svg"), "w", encoding="utf-8") as f:
        f.write(symbols.svg("?" if token == "unknown" else token))

logo_path = os.path.join(ROOT, "static", "logo.svg")
with open(logo_path, encoding="utf-8") as f:
    logo = f.read()
# the logo's bubbles, from the top left round: each is a nested <svg> whose old drawing (or an earlier bubble) is replaced
ORDER = re.findall(r'<circle cx="\d+" cy="\d+" r="\d+" fill="#14110f"/>\s*<svg [^>]*x=', logo)
assert len(ORDER) == 5, "expected the logo's five bubbles"


def redraw(match: re.Match) -> str:
    head, body = match.group(1), match.group(2)
    named = re.search(r'data-mana="([WUBRG])"', head)
    old = {"#F8F6D8": "W", "#C1D7E9": "U", "#CAC5C0": "B", "#E49977": "R", "#A3C095": "G"}
    letter = named.group(1) if named else next(v for k, v in old.items() if k in body)
    head = head if named else head.replace("<svg ", f'<svg data-mana="{letter}" ', 1)
    return head + symbols.bubble(letter) + "</svg>"


logo = re.sub(r"(<svg (?:data-mana=\"[WUBRG]\" )?x=[^>]*>)(.*?)</svg>", redraw, logo, flags=re.S)
with open(logo_path, "w", encoding="utf-8") as f:
    f.write(logo)
print(len(symbols.TOKENS) + 1, "symbols and the logo written")
