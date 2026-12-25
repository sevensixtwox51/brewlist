"""The Decks page's "Compare this deck" bookmark: it is on the page, the page script is valid, and the bookmark sends the deck being looked at
(and only a deck's own page) to the Compare form."""
import os
import re
import subprocess
import tempfile
import urllib.parse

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

grab = script[script.index("function bwGrab("):script.index("// end bwBookmarkHref")]
built = subprocess.run(["node", "-e", grab + "\nconsole.log(bwBookmarkHref('ORIGIN'))"], capture_output=True, text=True)
href = built.stdout.strip()
check("the bookmark is built in the page", href.startswith("javascript:") and "bwBookmarkHref(location.origin)" in script, href[:80] + built.stderr[:200])
if href:
    code = urllib.parse.unquote(href[len("javascript:"):])
    for where, host, path_, want in (
        ("a Moxfield deck", "moxfield.com", "/decks/AbC123xyz_-", "https://moxfield.com/decks/AbC123xyz_-"),
        ("an Archidekt deck with its name", "archidekt.com", "/decks/12345/some-name", "https://archidekt.com/decks/12345"),
        ("a folder list page", "moxfield.com", "/decks/personal", "ALERT"),
        ("a page that is not a deck", "moxfield.com", "/users/foo", "ALERT"),
        ("a TappedOut deck", "tappedout.net", "/mtg-decks/ripples/", "LIST"),
    ):
        test = f"""
global.location = {{ origin: 'https://{host}', hostname: '{host}', pathname: '{path_}' }};
global.document = {{ title: 'Deck', querySelectorAll: () => [], getElementById: () => ('{host}' === 'tappedout.net' ? {{ value: '1x Sol Ring' }} : null) }};
let opened = null; global.window = {{ open: (u) => {{ opened = u; }}, getSelection: () => '' }}; global.alert = () => {{ opened = 'ALERT'; }};
eval({code!r});
console.log(opened);
"""
        out = subprocess.run(["node", "-e", test], capture_output=True, text=True)
        got = out.stdout.strip()
        if want == "ALERT":
            ok, does = got == "ALERT", "tells you to open a deck"
        elif want == "LIST":
            ok, does = got.startswith("ORIGIN/decks#list=1x+Sol+Ring&"), "sends the card list"
        else:
            ok, does = got == "ORIGIN/decks?deck=" + urllib.parse.quote(want, safe=""), "sends that deck"
        check(f"on {where} it {does}", ok, got + out.stderr[:200])
print("FAILURES:", fails if fails else "none")
