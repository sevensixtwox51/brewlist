"""The Deck Builder's swap box (your cards, and cards to buy) loads more instead of stopping."""
import json
import os
import re
import shutil
import subprocess

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


page = A.render_builder_page()
found = re.search(r"^function pagedList\(.*?^}$", page, re.S | re.M)
fn = found.group(0) if found else ""
column = page[page.index("function swapColumn("):page.index("function openSwapBox(")]
check("both of its lists load more, not stopping at a first screenful", "pagedList(col, cards, 6, 12," in column and ".slice(0," not in column)
node = shutil.which("node")
if not node:
    print("skip  node is not installed")
else:
    js = """
const made = () => ({ html: '', innerHTML: '', className: '', kids: [], on: {}, append(...e) { this.kids.push(...e); },
  insertAdjacentHTML(where, h) { this.html += h; }, addEventListener(type, f) { this.on[type] = f; } });
const document = { createElement: made };
""" + fn + """
const box = made(), out = [];
pagedList(box, Array.from({ length: 20 }, (_, i) => 'c' + i), 6, 12, (c, i) => '[' + c + ':' + i + ']');
const [list, more] = box.kids;
const look = () => [list.html.split('[').length - 1, more.innerHTML.replace(/<[^>]*>/g, '')];
out.push(look());
let stopped = 0;
const press = () => more.on.click({ stopPropagation() { stopped++; }, target: { closest: () => true } });
press(); out.push(look());
press(); out.push(look());
out.push(stopped, list.html.endsWith('[c19:19]'));
console.log(JSON.stringify(out));
"""
    done = subprocess.run([node, "-e", js], capture_output=True, text=True)
    got = json.loads(done.stdout) if done.returncode == 0 else done.stderr[-300:]
    check("a first screenful, then the rest, with how many are left", got == [[6, "Show 12 more (14 not shown)"], [18, "Show 2 more (2 not shown)"], [20, ""], 2, True], got)

asked = []
real = A.suggest_replacements, A.load_collection, A.owned_collection_gameplay_view, A.gameplay_data_in_index, A.COLLECTION_PATH
A.suggest_replacements = lambda *a, **kw: asked.append(kw.get("limit", 6)) or []
A.load_collection, A.owned_collection_gameplay_view = (lambda p: []), (lambda o, g: [])
A.gameplay_data_in_index, A.COLLECTION_PATH = (lambda: {}), __file__
try:
    A.app.test_client().post("/builder/replace", json={"card_name": "Sol Ring", "cards": []})
finally:
    A.suggest_replacements, A.load_collection, A.owned_collection_gameplay_view, A.gameplay_data_in_index, A.COLLECTION_PATH = real
check("and the box is sent every card for both sides, not only six", len(asked) == 2 and min(asked) >= 500, asked)
print("FAILURES:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
