"""The Legalizer's several-decks box: it is on the page, its script is valid, and the bookmark that sends a folder's decks reads the
decks of a page the way the site lists them."""
import os
import re
import subprocess
import tempfile

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


html = A.app.test_client().get("/legalizer").get_data(as_text=True)
for ident in ("lg-multi", "lg-multi-text", "lg-multi-bracket", "lg-multi-go", "lg-multi-retry", "lg-multi-out", "lg-bm"):
    check(f"the page has #{ident}", f'id="{ident}"' in html)
script = re.findall(r"<script>(.*?)</script>", html, re.S)[-1]
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "page.js")
    with open(path, "w") as f:
        f.write(script)
    done = subprocess.run(["node", "--check", path], capture_output=True, text=True)
check("the page script has no syntax error", done.returncode == 0, done.stderr[:300])

# the bookmark's own code, run against a pretend list page
m = re.search(r'\$\(\'lg-bm\'\)\.href = "(javascript:.*?)" \+ location\.origin \+ "(.*?)";', script, re.S)
check("the bookmark is built in the page", bool(m))
if m:
    code = (m.group(1) + "ORIGIN" + m.group(2)).replace("javascript:", "", 1).replace("\\\\", "\\")
    test = f"""
const links = ['/decks/personal', '/decks/AbC123xyz_-', '/decks/AbC123xyz_-', '/decks/12345/some-name', '/decks/public', '/users/foo', '/decks/new', 'https://other.example/decks/zzz'];
global.document = {{}};
document.querySelectorAll = () => {{ const arr = links.map((h) => ({{ getAttribute: () => h }})); return arr; }};
global.location = {{ origin: 'https://moxfield.com' }};
let opened = null; global.window = {{ open: (u) => {{ opened = u; }} }}; global.alert = () => {{ opened = 'ALERT'; }};
global.encodeURIComponent = encodeURIComponent;
{code.replace("window.open('ORIGIN", "window.open('http://127.0.0.1:5050")}
console.log(opened);
"""
    out = subprocess.run(["node", "-e", test], capture_output=True, text=True)
    got = out.stdout.strip()
    check("it opens the app with each deck once, by its full address, leaving out the list pages",
          got.startswith("http://127.0.0.1:5050/legalizer#decks=") and
          __import__("urllib.parse").parse.unquote(got.split("#decks=")[1]) == "https://moxfield.com/decks/AbC123xyz_-,https://moxfield.com/decks/12345", got + out.stderr[:300])
print("FAILURES:", fails if fails else "none")
