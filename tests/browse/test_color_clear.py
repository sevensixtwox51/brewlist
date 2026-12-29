"""The × after the color gems clears them all: on Collection, Find a commander, the compare report and the Deck Builder."""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


import app as A  # noqa: E402
from brewlist import brewlist_core  # noqa: E402
from brewlist.colorpips import COLOR_PIPS_JS  # noqa: E402

client = A.app.test_client()
collection = client.get("/collection").get_data(as_text=True)
research = client.get("/research").get_data(as_text=True)
E = lambda n: brewlist_core.CardEntry(name=n, quantity=1, type_line="Artifact", is_foil=False, section="mainboard")
names, buckets, totals = brewlist_core.build_comparison([E("Sol Ring")], {}, ignore_basics=True, is_commander_format=False)
report = brewlist_core.render_html("Test deck", "", "t1", names, buckets, totals, overrides_endpoint="/api/overrides/t1", is_commander_format=False)

CLEAR = r'<button type="button" class="pip-clear"[^>]*title="Clear all colors"[^>]*style="display:none;">&times;</button></span>'
for where, html, row in (("Collection", collection, "br-pips"), ("Find a commander", research, "rs-colors"), ("the compare report", report, "color-pips")):
    check(where + " has the × at the end of its color gems, hidden until one is lit",
          re.search(r'id="%s"(?:(?!</span>).|<img[^>]*>|</button>)*?%s' % (row, CLEAR), html, re.S))
    check(where + " clears the colors when it is clicked", "bwPipClear(" in html.split("function bwPipClear(")[-1])
check("one look for it, on every page", ".pip-clear {" in A.PAGE_STYLE and ".pip-clear {" in report and ".pip-clear {" not in A.BUILDER_STYLE)

node = shutil.which("node")
if not node:
    print("skip  node is not installed")
else:
    script = COLOR_PIPS_JS + r"""
const clear = { style: { display: 'none' } };
const row = { querySelector: (s) => (s === '.pip-clear' ? clear : null) };
const gems = 'WUBRGC'.split('').map((c) => ({ dataset: { c }, parentElement: row, classList: { toggle() {} } }));
const exact = { disabled: false, closest: () => ({ style: {} }) };
const s = { pips: { W: 0, U: 0, B: 0, R: 0, G: 0 }, colorless: false }, seen = [];
const show = () => { bwPipShow(gems, exact, s); seen.push(clear.style.display); };
show();
bwPipClick(s, 'U'); show();
bwPipClear(s); show();
bwPipClick(s, 'C'); show();
bwPipClear(s); bwPipClick(s, 'R'); bwPipClick(s, 'R'); show();
bwPipClear(s); show();
bwPipShow([], exact, s);
console.log(JSON.stringify({ seen, left: s, off: exact.disabled }));
"""
    run = subprocess.run([node, "-e", script], capture_output=True, text=True)
    got = run.stdout.strip() if run.returncode == 0 else run.stderr[-400:]
    want = '{"seen":["none","","none","","","none"],"left":{"pips":{"W":0,"U":0,"B":0,"R":0,"G":0},"colorless":false},"off":false}'
    check("the × shows only while a color is lit, and clearing turns every gem off", got == want, got)

print("FAILURES:", failures or "none")
sys.exit(1 if failures else 0)
