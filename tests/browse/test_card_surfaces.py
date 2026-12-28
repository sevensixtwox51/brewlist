"""The Legalizer, Fastest table kill and Commander research pages draw cards with the shared picture (cardpic.py): hover to enlarge,
flip, the Browse lightbox, foil marks, and one money format (formatjs.py). The /collection/finishes route feeds the foil marks."""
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


import app as A
from brewlist import cardpic, formatjs

client = A.app.test_client()
pages = {"legalizer": client.get("/legalizer"), "fastest": client.get("/fastest"), "research": client.get("/research")}
for name, r in pages.items():
    html = r.get_data(as_text=True)
    check(f"{name}: the page is there", r.status_code == 200)
    check(f"{name}: draws cards with the shared picture, zoom and lightbox", all(t in html for t in ("function cardPic(", 'id="cp-zoom"', 'id="br-lb"', "cp-flip", "lbThumbInfo")))
    check(f"{name}: no page-owned zoom box, flip button or money()", not any(t in html for t in ('id="lg-zoom"', 'id="fk-zoom"', 'id="rs-zoom"', "lg-flip", "fk-flip", ".toFixed(2)) ? ", "Number(n).toFixed(2)")))
    check(f"{name}: one money format with separators", html.count("const money =") == 1 and "toLocaleString(undefined, { minimumFractionDigits: 2" in html)
    check(f"{name}: one esc", html.count("const esc =") == 1)

check("the lightbox prints a plain foil as the star, not a Foil pill", "&#10022;" in client.get("/legalizer").get_data(as_text=True) and "'Foil' : 'Nonfoil'" in client.get("/legalizer").get_data(as_text=True))
check("the Legalizer's swap is the builder's round arrows button", "lg-icon-btn lg-swap" in pages["legalizer"].get_data(as_text=True) and "&#8644;" in pages["legalizer"].get_data(as_text=True))
faded = re.findall(r"[^{}\n]*(?:cp-pic|card-thumb)[^{}\n]*\{[^}]*(?<![\w-])opacity\s*:\s*0?\.\d[^}]*\}", pages["research"].get_data(as_text=True))
check("no card picture on Commander research is see-through: a theme's drawings would show through it and tint the art", not faded, faded)
b = client.get("/builder").get_data(as_text=True)
check("the builder's sample hand puts the foil star on foils (its surge bands come from thumbHtml)", 'class="hand-card"' in b and 'class="hand-star"' in b and "isFoilCard(c.scryfall_id, c)" in b)
from brewlist import cardbox  # noqa: E402
flip = re.search(r"\.br-lb-art \.flip \{[^}]*\}", cardbox.CARDBOX_CSS).group(0)
check("the lightbox's flip button glows like the other buttons that want a click", "animation: br-flip-pulse" in flip and "@keyframes br-flip-pulse" in cardbox.CARDBOX_CSS, flip)
check("and it is solid gold with a dark arrow, so it stands out from a dark card corner in light and dark alike", "background: var(--gold)" in flip and "color: #241f00" in flip, flip)
check("and it sits at the bottom centre of the card, near the edge", "bottom: 8px; left: 50%; transform: translateX(-50%);" in flip and "top:" not in flip, flip)
from brewlist import collection_page  # noqa: E402
small = {"card tiles": re.search(r"\.cp-flip \{[^}]*\}", cardpic.CARDPIC_CSS).group(0),
         "Collection": re.search(r"\.ins-card \.flip, \.hl-fc \.flip \{[^}]*\}", open(collection_page.__file__, encoding="utf-8").read()).group(0)}
check("the small flip buttons have a white arrow too: their circle is dark in light mode as well",
      all(re.search(r"color: ?#fff", css) for css in small.values()), small)
from brewlist import fastest_page, research_page  # noqa: E402
dark = {}
for module, selector in ((cardbox, ".br-lb-nav"), (cardbox, ".ph-tip"), (collection_page, ".ins-card .rank"), (research_page, ".rs-card .pill"), (fastest_page, ".fk-card .qty")):
    dark[selector] = re.search("^" + re.escape(selector) + r" \{[^}]*\}", open(module.__file__, encoding="utf-8").read(), re.M).group(0)
pale = [name for name, css in dark.items() if not re.search(r"(?<![-a-z])color: ?#fff", css)]
check("other words on a dark patch are white, so light mode can't print them near-black", not pale, pale)
check("the shared pieces carry no str.format braces problems", "{{" not in cardpic.CARDPIC_JS and "{{" not in formatjs.FORMAT_JS)

# -- /collection/finishes: the printings you own as a foil, and which are surge foils
real_load, real_surge, real_path = A.load_collection, A.surge_foil_ids, A.COLLECTION_PATH
fd, tmp_csv = tempfile.mkstemp(suffix=".csv")
os.close(fd)
try:
    class P:
        def __init__(self, sid, foil=False, etched=False):
            self.scryfall_id, self.foil, self.etched = sid, foil, etched

    class OC:
        def __init__(self, *ps):
            self.printings = list(ps)

    A.COLLECTION_PATH = tmp_csv
    A.load_collection = lambda path: {"a": OC(P("id-plain"), P("id-foil", foil=True)), "b": OC(P("id-etched", etched=True), P("id-surge", foil=True))}
    A.surge_foil_ids = lambda ids: {i for i in ids if i == "id-surge"}
    d = client.get("/collection/finishes").get_json()
    check("finishes lists every foil and etched printing, not the plain ones", d["foil"] == ["id-etched", "id-foil", "id-surge"], str(d))
    check("finishes says which of those are surge foils", d["surge"] == ["id-surge"], str(d))
    A.COLLECTION_PATH = tmp_csv + ".missing"
    check("finishes with no collection file is empty, not an error", client.get("/collection/finishes").get_json() == {"foil": [], "surge": []})
finally:
    A.load_collection, A.surge_foil_ids, A.COLLECTION_PATH = real_load, real_surge, real_path
    os.unlink(tmp_csv)

node = shutil.which("node")
if node:
    with tempfile.TemporaryDirectory() as tmp:
        ok = True
        for name, r in pages.items():
            html = r.get_data(as_text=True)
            for k, body in enumerate(re.findall(r"<script>(.*?)</script>", html, re.S)):
                f = os.path.join(tmp, f"{name}{k}.js")
                open(f, "w", encoding="utf-8").write(body)
                done = subprocess.run([node, "--check", f], capture_output=True, text=True)
                if done.returncode:
                    ok = False
                    print(name, done.stderr[:600])
        check("every script on the three pages parses", ok)
else:
    print("note: node not found, script syntax not checked")
print("FAILURES:", failures or "none")
