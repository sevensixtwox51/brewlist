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
    check(f"{letter} shows its letter", f">{letter}</text>" in symbols.svg(letter))
check("the six colors look different", len({symbols.COLORS[c][0] for c in "WUBRGC"}) == 6)
check("a hybrid shows both letters", ">W</text>" in symbols.svg("WU") and ">U</text>" in symbols.svg("WU"))
check("the report carries its own copy, nothing from Scryfall", core.mana_symbol_url("U").startswith("data:image/svg+xml,")
      and core.mana_pip_symbol_url("2/W") == symbols.data_uri("2W"))
logo = open(os.path.join(root, "static", "logo.svg"), encoding="utf-8").read()
check("the logo's five bubbles are letters", all(f'data-mana="{c}"' in logo and f">{c}</text>" in logo for c in "WUBRG") and logo.count("<path d=\"M91.965") == 0)

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
