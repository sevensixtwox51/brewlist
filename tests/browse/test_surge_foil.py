"""Browse: a surge foil's streak texture exists, can be remade exactly, and the lightbox and tiles use it."""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


png = open(os.path.join(ROOT, "static", "surge_strokes.png"), "rb").read()
width, height, depth, kind = struct.unpack(">IIBB", png[16:26])
check("the texture is a PNG", png[:8] == b"\x89PNG\r\n\x1a\n")
check("360 by 504, 8-bit grey with alpha", (width, height, depth, kind) == (360, 504, 8, 4), (width, height, depth, kind))

with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, "again.png")
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "make_surge_strokes.py"), out], check=True, capture_output=True)
    check("the script remakes it exactly", open(out, "rb").read() == png)

from brewlist import collection_page as page
from brewlist import cardbox  # the lightbox and its foil effects live here now, shared with the Legalizer
source = open(page.__file__, encoding="utf-8").read() + open(cardbox.__file__, encoding="utf-8").read()
check("the stylesheet paints through the texture", "mask-image: url(/static/surge_strokes.png)" in source)
check("the lightbox has a surge layer and marks surge printings", 'class="br-surge"' in source and "classList.toggle('surge'" in source)
check("tiles of surge printings get the layers", 'class="br-surge"><i></i><i></i><i></i></span>' in source and "BR.surge.has(id)" in source)
check("the colors don't cycle; the bands move", "br-surge-1" in source and "background-position: 0 100%" not in source)
check("the pointer drives the lightbox bands, forward and back", "sgWiggle(" in source and "(nx - sgPrev[0])" in source and "SG.auto" in source)
check("reduced motion stops the bands", "animation: none" in source)
print("FAILURES:", failures or "none")
