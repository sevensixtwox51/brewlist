"""Themes: the choice is saved and reaches every page, Classic leaves pages as they were, and no theme puts colour or an
effect over card art."""
import glob
import hashlib
import json
import os
import re
import sys
import tempfile
import xml.dom.minidom

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import app as A  # noqa: E402
from brewlist import looks as L  # noqa: E402

failures = []


def check(what, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f"  {detail}"))
    if not ok:
        failures.append(what)


keys = [look[0] for look in L.LOOKS]
check("the themes on offer", keys == ["classic", "citadel", "tide", "mire", "wildfire", "overgrowth", "outrun", "glass", "pixel", "drafting"], keys)

page = '<!doctype html><html lang="en"><head><title>x</title></head><body></body></html>'
check("Classic leaves a page exactly as it was", L.apply(page, "classic") == page)
check("so does a theme that doesn't exist", L.apply(page, "nope") == page)
themed = L.apply(page, "outrun")
check("a theme is named on the page", '<html data-look="outrun" lang="en">' in themed, themed)
check("and brings its stylesheets, the art rules included",
      "/static/looks/common.css" in themed and "/static/looks/outrun.css" in themed and themed.index("outrun.css") < themed.index("</head>"), themed)

tmp = tempfile.mkdtemp()
A.LOOK_PATH = os.path.join(tmp, "look.json")
client = A.app.test_client()
check("with nothing saved it is Classic", L.current(A.LOOK_PATH) == "classic" and "data-look" not in client.get("/setup").get_data(as_text=True).split("<head>")[0])
check("picking a theme is accepted", client.post("/settings/look", json={"look": "tide"}).status_code == 200)
check("and saved", L.current(A.LOOK_PATH) == "tide")
for path in ("/", "/decks", "/setup", "/builder", "/collection", "/research", "/fastest", "/legalizer"):
    got = client.get(path).get_data(as_text=True)
    check(f"{path} wears it", '<html data-look="tide"' in got and "/static/looks/tide.css" in got, got[:80])
check("a made-up theme is refused", client.post("/settings/look", json={"look": "../x"}).status_code == 400 and L.current(A.LOOK_PATH) == "tide")
with open(A.LOOK_PATH, "w") as f:
    f.write("not json")
check("a damaged setting falls back to Classic", L.current(A.LOOK_PATH) == "classic")

setup = client.get("/setup").get_data(as_text=True)
check("Settings offers every theme", all(f'value="{key}"' in setup for key in keys))
check("and marks the one in use", re.search(r'value="classic" checked', setup) is not None)

# -- the stylesheets ------------------------------------------------------------------------------------------------------
folder = os.path.join(ROOT, "static", "looks")
sheets = {os.path.basename(p)[:-4]: open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(folder, "*.css"))}
check("one stylesheet per theme, plus the shared one", sorted(sheets) == sorted(keys[1:] + ["common"]), sorted(sheets))

common = re.sub(r"\s+", " ", sheets.get("common", ""))
for what, needle in (("the tile art has no colour fade", ".deck-art::after { content: none; }"),
                     ("the banners are dimmed with plain black", "& .an-hero::before, & .hero-banner::before { background: linear-gradient(90deg, rgba(0, 0, 0,"),
                     ("the commander art behind the page is left out", "& body::before, & body::after { display: none; }"),
                     ("the home tiles have no coloured glow behind their art", ".hub-tile::before { content: none; }")):
    check(what, needle in common)

for name, css in sheets.items():
    bare = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    check(f"{name}: only its own theme is styled", name == "common" or f':root[data-look="{name}"]' in bare)
    effects = re.findall(r"(?:sepia|saturate|hue-rotate|grayscale|invert|contrast|blur)\(", bare)
    check(f"{name}: no colour or blur effects", not effects, effects)
    check(f"{name}: no blend modes", "blend-mode" not in bare)
    # a rule on a picture may frame it or size it, never paint it
    painted = [sel.strip() for sel, body in re.findall(r"([^{};]+)\{([^{}]*)\}", bare)
               if re.search(r"\bimg\b|card-thumb|\.cp-pic|deck-art(?!::after)|\.wz-img", sel) and re.search(r"(?:^|;)\s*(?:filter|opacity|background[\w-]*)\s*:", body)
               and "hub-bg" not in sel]
    check(f"{name}: pictures are not repainted", not painted, painted)
    check(f"{name}: nothing is laid over the whole page", not re.search(r"z-index:\s*[0-9]", bare))

font = os.path.join(ROOT, "static", "fonts", "brewpixel.ttf")
check("the pixel font is there", os.path.exists(font) and open(font, "rb").read(4) == b"\x00\x01\x00\x00")

def stamped(file):
    """The address of a drawing carries a fingerprint of it: browsers keep the app's pictures for a day, so without one a
    redrawn picture would not be fetched."""
    try:
        with open(os.path.join(folder, file), "rb") as f:
            return f"/static/looks/{file}?v={hashlib.md5(f.read()).hexdigest()[:8]}"
    except OSError:
        return f"/static/looks/{file}?v=missing"


window = os.path.join(folder, "glass-window.svg")
glass = open(window, encoding="utf-8").read() if os.path.exists(window) else ""
check("the window's address changes with the drawing", os.path.exists(window) and f"url({stamped('glass-window.svg')})" in sheets.get("glass", ""))
check("Stained Glass stands in front of a window of coloured panes", "/static/looks/glass-window.svg" in sheets.get("glass", "")
      and glass.count("<path") + glass.count("<polygon") > 150 and all(c in glass for c in ("#e8d48a", "#1f5fbf", "#5b3586", "#b3232b", "#1f7a45")))

# -- the five color themes: Brewlist's own drawings -------------------------------------------------------------------------
COLORS = {"citadel": "W", "tide": "U", "mire": "B", "wildfire": "R", "overgrowth": "G"}
PIECES = ("top", "perch", "floor", "corner", "foot", "left", "right")
for name in COLORS:
    bad = []
    for piece in PIECES:
        art = os.path.join(folder, "art", f"{name}-{piece}.svg")
        try:
            xml.dom.minidom.parse(art)
        except Exception as error:    # missing or broken
            bad.append(f"{piece}: {error}")
        if f"--art-{piece}: url({stamped(f'art/{name}-{piece}.svg')})" not in sheets.get(name, ""):
            bad.append(f"{piece} is not used, or its address doesn't change when the drawing does")
    check(f"{name}: its drawings are all there and used", not bad, bad)
    check(f"{name}: the shared layout places them", f':root[data-look="{name}"]' in common or f'[data-look="{name}"]' in common)
for piece in PIECES:
    check(f"the shared layout uses the {piece} drawing", f"var(--art-{piece})" in common)
check("each color theme shows Brewlist's own gem in Settings", setup.count('class="look-gem"') == 5)

# -- a real picture of every theme in Settings ------------------------------------------------------------------------------
for key in keys:
    for mode in ("dark", "light"):
        shot = os.path.join(folder, "previews", f"{key}-{mode}.jpg")
        check(f"{key}: a {mode} picture in Settings", f"/static/looks/previews/{key}-{mode}.jpg" in setup and os.path.exists(shot)
              and open(shot, "rb").read(3) == b"\xff\xd8\xff")

gothic = os.path.join(ROOT, "static", "fonts", "GrenzeGotisch.ttf")
check("Stained Glass has its gothic font", "/static/fonts/GrenzeGotisch.ttf" in sheets.get("glass", "") and os.path.exists(gothic)
      and open(gothic, "rb").read(4) == b"\x00\x01\x00\x00")
licence = os.path.join(ROOT, "static", "fonts", "GrenzeGotisch-OFL.txt")
check("with the licence it has to travel with", os.path.exists(licence) and "SIL Open Font License" in open(licence, encoding="utf-8").read())

print("FAILURES:", failures or "none")
raise SystemExit(1 if failures else 0)
