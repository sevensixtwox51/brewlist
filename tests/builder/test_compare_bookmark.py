"""The Decks page's "Compare this deck" bookmark: it is on the page, the page script is valid, and the bookmark sends the deck being looked at
(and only a deck's own page) to the Compare form."""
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


html = A.app.test_client().get("/decks").get_data(as_text=True)
check("the page has the bookmark", 'id="cmp-bm"' in html)
script = next(s for s in re.findall(r"<script>(.*?)</script>", html, re.S) if "cmp-bm" in s)
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "page.js")
    with open(path, "w") as f:
        f.write(script)
    done = subprocess.run(["node", "--check", path], capture_output=True, text=True)
    check("the page script has no syntax error", done.returncode == 0, done.stderr[:300])

m = re.search(r'getElementById\(\'cmp-bm\'\)\.href = "(javascript:.*?)" \+ location\.origin \+ "(.*?)";', script, re.S)
check("the bookmark is built in the page", bool(m))
if m:
    code = (m.group(1) + "ORIGIN" + m.group(2)).replace("javascript:", "", 1)
    for where, origin, path_, want in (
        ("a Moxfield deck", "https://moxfield.com", "/decks/AbC123xyz_-", "https://moxfield.com/decks/AbC123xyz_-"),
        ("an Archidekt deck with its name", "https://archidekt.com", "/decks/12345/some-name", "https://archidekt.com/decks/12345"),
        ("a folder list page", "https://moxfield.com", "/decks/personal", "ALERT"),
        ("a page that is not a deck", "https://moxfield.com", "/users/foo", "ALERT"),
    ):
        test = f"""
global.location = {{ origin: '{origin}', pathname: '{path_}' }};
let opened = null; global.window = {{ open: (u) => {{ opened = u; }} }}; global.alert = () => {{ opened = 'ALERT'; }};
eval({code!r});
console.log(opened);
"""
        out = subprocess.run(["node", "-e", test], capture_output=True, text=True)
        got = out.stdout.strip()
        if want == "ALERT":
            ok = got == "ALERT"
        else:
            ok = got == "ORIGIN/decks?deck=" + want.replace(":", "%3A").replace("/", "%2F")
        check(f"on {where} it {'tells you to open a deck' if want == 'ALERT' else 'sends that deck'}", ok, got + out.stderr[:200])
print("FAILURES:", fails if fails else "none")
