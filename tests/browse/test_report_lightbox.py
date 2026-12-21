"""The compare report's card lightbox is the Browse one (cardbox.py): same tilt, printings you own, price history, arrow keys."""
import os
import re
import shutil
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


from brewlist import brewlist_core as core
from brewlist import cardbox
from brewlist.report_lightbox import REPORT_LIGHTBOX_CSS, REPORT_LIGHTBOX_HTML, REPORT_LIGHTBOX_JS

E = lambda n, t: core.CardEntry(name=n, quantity=1, type_line=t, is_foil=False, section="mainboard")
entries = [E("Sol Ring", "Artifact"), E("Tergrid, God of Fright // Tergrid's Lantern", "Legendary Creature — God"), E("Command Tower", "Land")]
names, buckets, totals = core.build_comparison(entries, {}, ignore_basics=True, is_commander_format=False)
page = core.render_html("Test deck", "", "t1", names, buckets, totals, overrides_endpoint="/api/overrides/t1", is_commander_format=False)

check("the report has the Browse lightbox", 'id="br-lb"' in page and 'id="br-tilt"' in page and 'id="br-lb-info"' in page)
from brewlist.sitenav import LEGAL_WORDS
from brewlist.theme import LIGHT_CSS
check("the report carries the shared light palette and legal note", LIGHT_CSS in page and LEGAL_WORDS in page and "{light_css}" not in page and "{legal_words}" not in page)
check("the shopping list copies with the shared copy function", page.count("function bwCopyBox") == 1 and page.count("function bwCopyText") == 1 and page.count("execCommand") == 2 and "bwCopyBox(shoppingText, modalCopy)" in page)
from brewlist.legalizer_page import LEGALIZER_SCRIPT
check("the Legalizer's card list copies with it too", "bwCopyBox($('lg-copy-text')" in LEGALIZER_SCRIPT and LEGALIZER_SCRIPT.count("function bwCopyBox") == 1 and LEGALIZER_SCRIPT.count("function bwCopyText") == 1 and LEGALIZER_SCRIPT.count("execCommand") == 2)
check("the old simplified lightbox is gone", "card-lightbox" not in page and 'id="lightbox-img"' not in page and "openLightbox" not in page and "bwLb" not in page)
check("it steps with arrows and shows printings and price history", "lbStep(" in page and "br-lb-prev" in page and "lbHist(" in page and "/collection/history/card" in page)
check("it uses the shared code, not a copy", cardbox.CARDBOX_LIGHTBOX_JS in page and cardbox.CARDBOX_CSS in page and REPORT_LIGHTBOX_HTML in page)
check("each tile carries its type line for the lightbox", 'data-type-line="Legendary Creature — God"' in page and 'data-type-line="Artifact"' in page)
check("store codes are spelled out for a card to buy", '"MP": "ManaPool"' in REPORT_LIGHTBOX_JS and "__STORE_NAMES__" not in REPORT_LIGHTBOX_JS)
check("a card opens on the printing its tile shows and the face it shows", "function lbStart()" in REPORT_LIGHTBOX_JS and "showingBack" in REPORT_LIGHTBOX_JS)
check("a saved copy of the report (no app to ask) still opens cards", "location.protocol.indexOf('http') !== 0" in REPORT_LIGHTBOX_JS)
check("its stylesheet is in the report", REPORT_LIGHTBOX_CSS in page)

# A surge foil's picture gets the moving bands, a plain foil's does not, and the flip button still finds its picture.
SID = "98c6c15b-6267-4c5b-a61d-50a49b4cb906"
PLAIN = "11111111-2222-4333-8444-555555555555"
foils = [core.CardEntry(name="Endless Sands", quantity=1, type_line="Land", is_foil=True, section="mainboard", scryfall_id=SID),
         core.CardEntry(name="Sol Ring", quantity=1, type_line="Artifact", is_foil=True, section="mainboard", scryfall_id=PLAIN)]
names2, buckets2, totals2 = core.build_comparison(foils, {}, ignore_basics=False, is_commander_format=False)
real_surge = core.surge_foil_ids
core.surge_foil_ids = lambda ids: {i for i in ids if i == SID}
try:
    page2 = core.render_html("Foils", "", "t2", names2, buckets2, totals2, overrides_endpoint="/api/overrides/t2", is_commander_format=False)
finally:
    core.surge_foil_ids = real_surge
check("a surge foil's picture is wrapped with the moving bands", page2.count('<span class="thumb-wrap surge-on">') == 1 and 'class="br-surge"' in page2, page2.count("thumb-wrap surge-on"))
check("a plain foil's is not", page2.count('<i></i><i></i><i></i></span></span>') == 1 and PLAIN in page2, page2.count('<i></i><i></i><i></i></span></span>'))
check("the flip button looks inside a wrapper for its picture", "classList.contains('thumb-wrap')" in page2)

# The sample hand wears the foil's star and a surge foil's bands too (its cards are drawn by script from this list).
import json
hand = {c["scryfall_id"]: c for c in json.loads(re.search(r"const SAMPLE_HAND_LIBRARY = (\[.*?\]);\n", page2, re.S).group(1))}
check("the sample hand list says which cards are foils and which are surge foils", hand[SID]["foil"] and hand[SID]["surge"] and hand[PLAIN]["foil"] and not hand[PLAIN]["surge"], str(hand))
check("a drawn hand puts the star and the bands on those cards", 'class="hand-star"' in page2 and "c.surge ? '<span class=\"br-surge\"" in page2)

# The commander's picture in the header wears the star, and the bands when it is a surge foil.
cmd = [core.CardEntry(name="Endless Sands", quantity=1, type_line="Legendary Land", is_foil=True, section="commander", scryfall_id=SID),
       core.CardEntry(name="Sol Ring", quantity=1, type_line="Artifact", is_foil=False, section="mainboard", scryfall_id=PLAIN)]
n3, b3, t3 = core.build_comparison(cmd, {}, ignore_basics=False, is_commander_format=True)
core.surge_foil_ids = lambda ids: {i for i in ids if i == SID}
try:
    page3 = core.render_html("Cmd", "", "t3", n3, b3, t3, overrides_endpoint="/api/overrides/t3", is_commander_format=True)
finally:
    core.surge_foil_ids = real_surge
strip = page3[page3.index('<span class="commander-pic">'):page3.index('<div class="header-title">')]
check("the commander's picture in the header has the star and the surge bands", "hand-star" in strip and "br-surge" in strip, strip[:300])

# A double-faced surge foil gets the bands too, the flip button stays a sibling of the picture's wrapper (the flip handler looks
# at the element before it), and the sample hand puts the button right after the picture for the same reason.
DFC = "Sephiroth, Fabled SOLDIER // Sephiroth, One-Winged Angel"
DSID = "33333333-2222-4333-8444-555555555555"
dfc_entries = [core.CardEntry(name=DFC, quantity=1, type_line="Legendary Creature", is_foil=True, section="mainboard", scryfall_id=DSID)]
n4, b4, t4 = core.build_comparison(dfc_entries, {}, ignore_basics=False, is_commander_format=False)
real_gp = core.gameplay_data_in_index
core.gameplay_data_in_index = lambda: {core.normalize_name(DFC): {"layout": "transform"}}
core.surge_foil_ids = lambda ids: {i for i in ids if i == DSID}
try:
    page4 = core.render_html("Dfc", "", "t4", n4, b4, t4, overrides_endpoint="/api/overrides/t4", is_commander_format=False)
finally:
    core.surge_foil_ids = real_surge
    core.gameplay_data_in_index = real_gp
tile = re.search(r'<span class="thumb-wrap surge-on"><img[^>]*data-back-small[^>]*>.*?</span></span><button type="button" class="flip-btn"', page4, re.S)
check("a double-faced surge foil's picture has the bands and its flip button right after the wrapper", tile is not None)
hand_js = page4[page4.index("const backFull"):page4.index("const drawHandBtn")]
check("in a drawn hand the flip button follows the picture, before the star and bands", hand_js.index("flip-btn") < hand_js.index("+ surge + star"))

# The page's script must still parse: the report is built with str.format, which turns a stray brace into a broken page.
node = shutil.which("node")
if node:
    scripts = re.findall(r"<script>(.*?)</script>", page + page2 + page3 + page4, re.S)
    with tempfile.TemporaryDirectory() as tmp:
        ok = True
        for k, body in enumerate(scripts):
            f = os.path.join(tmp, f"s{k}.js")
            open(f, "w", encoding="utf-8").write(body)
            done = subprocess.run([node, "--check", f], capture_output=True, text=True)
            if done.returncode:
                ok = False
                print(done.stderr[:600])
        check("every script in the report parses", ok)
else:
    print("note: node not found, script syntax not checked")
print("FAILURES:", failures or "none")
