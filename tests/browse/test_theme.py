"""The light and dark switch: on every page, and both sets of colours reachable by choice and by the system's setting."""
import os
import re
import subprocess
import tempfile

import app
from brewlist import brewlist_core as core
from brewlist.theme import THEME_HEAD, add_theme

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else got)
    if not ok:
        fails.append(name)


client = app.app.test_client()
for path in ("/", "/setup", "/decks", "/builder", "/collection", "/research", "/fastest", "/legalizer"):
    page = client.get(path).get_data(as_text=True)
    head = page.split("</head>")[0]
    check(f"{path} has the switch once, in its head", page.count("brewlist-theme") == 1 and "brewlist-theme" in head)
    check(f"{path} has somewhere to put the button", 'class="header-actions"' in page)
    check(f"{path} has both ways to light", ':root:not([data-theme="dark"])' in page and ':root[data-theme="light"]' in page)
check("the report template has both too", ':root:not([data-theme="dark"])' in core.HTML_TEMPLATE and ':root[data-theme="light"]' in core.HTML_TEMPLATE)


def colours(text, start):
    block = text[text.index(start):]
    return re.findall(r"--[a-z-]+:\s*[^;]+", block[block.index("{") + 1:block.index("}")])


for name, text, brace in (("the app", app.PAGE_STYLE, "{"), ("the report", core.HTML_TEMPLATE, "{{")):
    a = colours(text, ':root:not([data-theme="dark"]) ' + brace).copy() if brace == "{" else colours(text.replace("{{", "{").replace("}}", "}"), ':root:not([data-theme="dark"]) {')
    plain = text if brace == "{" else text.replace("{{", "{").replace("}}", "}")
    b = colours(plain, ':root[data-theme="light"] {')
    check(f"{name}: chosen light and system light are the same colours", a == b and len(a) >= 10, (a, b))
check("a page with no head is left alone", add_theme("<p>x</p>") == "<p>x</p>")
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "t.js")
    with open(path, "w") as f:
        f.write(THEME_HEAD.split("<script>")[1].split("</script>")[0])
    done = subprocess.run(["node", "--check", path], capture_output=True, text=True)
check("the switch's script has no syntax error", done.returncode == 0, done.stderr[:300])
print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
