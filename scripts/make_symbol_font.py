"""Writes brewlist/symbol_font.py: the letter shapes the cost symbols are drawn with, taken from Cinzel (SIL Open Font
License, a copy is in brewlist/symbol_font_OFL.txt). Kept as shapes so a symbol looks the same on every computer and in a
saved report. Only needed to change the letters or the font: needs fontTools (pip install fonttools) and Cinzel[wght].ttf
from https://github.com/google/fonts/tree/main/ofl/cinzel, then scripts/make_symbols.py.
    python3 scripts/make_symbol_font.py path/to/Cinzel-wght.ttf
"""
import os
import sys

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

CHARS = "0123456789WUBRGCXYZSTQEPDL?\u00bd\u221e"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

font = instancer.instantiateVariableFont(TTFont(sys.argv[1]), {"wght": 900})
glyphs, names, cmap = font.getGlyphSet(), font["hmtx"], font.getBestCmap()
rows = []
for char in CHARS:
    if ord(char) not in cmap:
        print("not in the font:", repr(char))
        continue
    name = cmap[ord(char)]
    path, box = SVGPathPen(glyphs, lambda v: str(round(v))), BoundsPen(glyphs)
    glyphs[name].draw(path)
    glyphs[name].draw(box)
    x_min, _, x_max, _ = box.bounds
    rows.append(f"    {char!r}: ({names[name][0]}, {round(x_min)}, {round(x_max)}, {path.getCommands()!r}),")
with open(os.path.join(ROOT, "brewlist", "symbol_font.py"), "w", encoding="utf-8") as f:
    f.write('"""Letter shapes from Cinzel Black, Copyright 2020 The Cinzel Project Authors (https://github.com/NDISCOVER/Cinzel), SIL Open\n'
            'Font License 1.1 (symbol_font_OFL.txt). Written by scripts/make_symbol_font.py; do not edit by hand."""\n'
            f"UNITS_PER_EM = {font['head'].unitsPerEm}\nCAP_HEIGHT = {font['OS/2'].sCapHeight}\n"
            "# character: (advance, left edge of the ink, right edge of the ink, outline with y going up)\nGLYPHS = {\n" + "\n".join(rows) + "\n}\n")
print(len(rows), "letters written")
