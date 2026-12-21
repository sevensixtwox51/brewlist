"""Costs and colors are drawn as Brewlist's own letter bubbles, never with Wizards' mana symbols."""
import glob
import os
import xml.dom.minidom

from brewlist import brewlist_core as core
from brewlist import symbols

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else got)
    if not ok:
        fails.append(name)


root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
folder = os.path.join(root, "static", "mana")
stale = [t for t in symbols.TOKENS if open(os.path.join(folder, t + ".svg"), encoding="utf-8").read() != symbols.svg(t)]
check("every symbol file is the drawing in symbols.py (run scripts/make_symbols.py)", not stale, stale[:5])
extra = sorted(os.path.basename(f)[:-4] for f in glob.glob(folder + "/*.svg"))
check("and there is nothing else in the folder", extra == sorted(symbols.TOKENS + ["unknown"]), set(extra) ^ set(symbols.TOKENS + ["unknown"]))
check("each one is a well-formed picture", all(xml.dom.minidom.parseString(symbols.svg(t)) for t in symbols.TOKENS))
for letter in "WUBRGC":
    check(f"{letter} shows its letter", f'data-char="{letter}"' in symbols.svg(letter))
check("the six colors look different", len({symbols.COLORS[c][0] for c in "WUBRGC"}) == 6)
check("a hybrid shows both letters", 'data-char="W"' in symbols.svg("WU") and 'data-char="U"' in symbols.svg("WU"))
check("letters are drawn as shapes, so they need no font on the computer showing them", not any("<text" in symbols.svg(t) for t in symbols.TOKENS))
img = core.mana_img("2/w", "mana-icon", "2/w")
check("a symbol's picture is named, not carried, where it is used", 'data-sym="2W"' in img and "src=" not in img and 'class="mana-icon"' in img, img)
page = core.inline_symbols("<body>" + core.mana_img("U") * 50 + core.mana_img("W/U") + "</body>")
check("the report carries one copy of each symbol, nothing from Scryfall", page.count("data:image/svg+xml,") == 2 and page.count("<img") == 51
      and symbols.data_uri("WU") in page and symbols.data_uri("U") in page and "scryfall" not in page.lower(), page.count("data:image/svg+xml,"))
check("a page with none is left alone", core.inline_symbols("<body>x</body>") == "<body>x</body>")
logo = open(os.path.join(root, "static", "logo.svg"), encoding="utf-8").read()
check("the logo's five bubbles are letters", all(f'data-mana="{c}"' in logo and f'data-char="{c}"' in logo for c in "WUBRG") and logo.count("<path d=\"M91.965") == 0)

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
