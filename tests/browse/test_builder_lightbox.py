"""The Deck Builder's card lightbox is the Browse one (cardbox.py) through thumb_lightbox.py, like the compare report's."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


import app
from brewlist import cardbox
from brewlist.thumb_lightbox import THUMB_LIGHTBOX_JS

page = app.render_builder_page()
check("the builder has the Browse lightbox", 'id="br-lb"' in page and 'id="br-tilt"' in page and 'id="br-lb-info"' in page)
check("the old simplified lightbox is gone", "card-lightbox" not in page and 'id="lightbox-img"' not in page and "openLightbox" not in page and "bwLb" not in page and "bwTiltArt" not in page)
check("it is the shared code, not a copy", cardbox.CARDBOX_LIGHTBOX_JS in page and cardbox.CARDBOX_CSS in page and THUMB_LIGHTBOX_JS in page)
check("pictures tell the lightbox whose they are", 'data-name="${escapeHtml(card.name' in page and "lbThumbInfo(img)" in page)
check("the guided wizard still uses a click to select", "lbClickable(img)" in page and ".builder-tile, .deck-row, .commander-slot" in page and "wz-tile" not in page.split("function lbClickable")[1].split("\n")[0])
check("every list is a section to step through", "#collection-grid, #deck-list, #suggestions-panel, #replace-popup" in page)
check("a popup under the lightbox is not closed by it", "e.key === 'Escape' && brEl('br-lb').classList.contains('show')" in THUMB_LIGHTBOX_JS and "brEl('br-lb').addEventListener('click', (e) => e.stopPropagation())" in THUMB_LIGHTBOX_JS)
check("landscape cards are turned upright once landscape.js is there", "bwUpright(document.getElementById('br-lb-img'))" in page)

check("a surge foil's picture gets the moving bands (as in Browse)", "surgeIds.has(scryfallId)" in page and 'class="br-surge"' in page)
check("a card is a foil when the printing it shows is one you own as a foil (deck, suggestions, pickers carry no finish)",
      "function isFoilCard(scryfallId, card)" in page and "foilIds = new Set(collection.filter(" in page)
check("the foil star is drawn on deck rows, suggestion rows, the replace popup and the commander banner",
      page.count("foilMarkHtml(") >= 8, page.count("foilMarkHtml("))
check("the surge foil layer is shown on a thumb", ".thumb-wrap .br-surge { opacity:1; }" in page)

node = shutil.which("node")
if node:
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    with tempfile.TemporaryDirectory() as tmp:
        ok = True
        for k, body in enumerate(scripts):
            f = os.path.join(tmp, f"s{k}.js")
            open(f, "w", encoding="utf-8").write(body)
            done = subprocess.run([node, "--check", f], capture_output=True, text=True)
            if done.returncode:
                ok = False
                print(done.stderr[:600])
        check("every script on the builder page parses", ok)
else:
    print("note: node not found, script syntax not checked")
print("FAILURES:", failures or "none")
