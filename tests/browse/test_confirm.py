"""The app asks and reports in its own box (brewlist/confirm.py), never the browser's confirm() or alert()."""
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


import app as A  # noqa: E402
from brewlist import brewlist_core as core  # noqa: E402

# The two bookmarklets keep the browser's alert(): they run on other sites, where the app's box is not there.
BOOKMARKLETS = ("JSON.stringify(help)", "No decks found on this page")

E = lambda n, t: core.CardEntry(name=n, quantity=1, type_line=t, is_foil=False, section="mainboard")
names, buckets, totals = core.build_comparison([E("Sol Ring", "Artifact")], {}, ignore_basics=True, is_commander_format=False)
client = A.app.test_client()
pages = {path: client.get(path).get_data(as_text=True) for path in ("/", "/setup", "/decks", "/builder", "/collection", "/research", "/fastest", "/legalizer")}
pages["compare report"] = core.render_html("Test deck", "", "t1", names, buckets, totals, overrides_endpoint="/api/overrides/t1", is_commander_format=False)

for where, page in pages.items():
    plain = [page[m.start():m.start() + 90] for m in re.finditer(r"(?:window\.|(?<![\w$.]))(?:confirm|alert|prompt)\(", page)]
    plain = [p for p in plain if not any(s in p for s in BOOKMARKLETS)]
    check(f"{where} never uses the browser's own popups", not plain, plain)
    if "bwConfirm(" in page or "bwAlert(" in page:
        check(f"{where} carries the app's box once", page.count("function bwConfirm(") == 1, page.count("function bwConfirm("))
    if 'id="shutdown-btn"' in page:
        check(f"{where} asks before shutting down", re.search(r"bwConfirm\(\{[^}]*ok: [^}]*'Shut down", page) and "function bwConfirm(" in page)
check("deleting a deck asks", "title: 'Delete this deck?'" in pages["/decks"])
check("removing every card asks", "title: 'Remove all cards?'" in pages["/builder"])
check("taking entries off the card list asks", "title: 'Take off the card list?'" in pages["/legalizer"])
check("replacing a written pitch asks", "title: 'Replace your pitch?'" in pages["/builder"])
check("searching all four brackets asks, in gold rather than red", re.search(r"title: 'Search all four brackets\?'[^;]*safe: true", pages["/fastest"]))
check("its two paragraphs are split by a line break, not by the letters \\n", r"'\n\nThe new results" in pages["/fastest"])
for title in ("start", "stop", "save"):
    check(f"a failed {title} on Fastest Table Kill says so in the box", re.search(r"bwAlert\(\{ title: 'Could not %s" % title, pages["/fastest"]))
check("the bookmark hint on Decks is a line on the page, as on the Legalizer", 'id="cmp-bm-msg"' in pages["/decks"])

from brewlist.confirm import CONFIRM_JS as BOX  # noqa: E402
check("the box is as wide as its words need, within limits", "width:fit-content" in BOX and "min-width:min(280px,100%)" in BOX and "max-width:min(400px,100%)" in BOX)
check("its title and words are centred over its buttons", "text-align:center" in BOX and "text-align:left" not in BOX)
leave = pages["/builder"].split('id="leave-modal"')[1].split("leave-stay")[0]
check("the Unsaved changes box centres its words the same way (it stays wider: three buttons on one line)", leave.count("text-align:center") >= 2, leave[:200])

node = shutil.which("node")
if not node:
    print("skip  node is not installed")
else:
    from brewlist.confirm import CONFIRM_JS
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "c.js")
        with open(path, "w") as f:
            f.write(CONFIRM_JS)
        done = subprocess.run([node, "--check", path], capture_output=True, text=True)
    check("the box's script has no syntax error", done.returncode == 0, done.stderr[:300])

print("FAILURES:", failures or "none")
sys.exit(1 if failures else 0)
