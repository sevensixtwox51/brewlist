"""Brewlist as an app on a tablet: the manifest, the service worker, the icons, a head that points at them on every page, and
deck lists that can be copied from a page the browser gives no clipboard to."""
import json
import os

import app as brew_app
from brewlist import access
from brewlist.formatjs import FORMAT_JS
from brewlist.legalizer_page import LEGALIZER_SCRIPT

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else got)
    if not ok:
        fails.append(name)


client = brew_app.app.test_client()

man = client.get("/manifest.webmanifest")
check("the manifest is served as one", man.status_code == 200 and man.mimetype == "application/manifest+json", (man.status_code, man.mimetype))
data = json.loads(man.data)
check("it names the app and starts at the front page", data["name"] == "Brewlist" and data["start_url"] == "/" and data["scope"] == "/", data)
check("it opens as an app, not a browser tab", data["display"] == "standalone", data["display"])
sizes = {(i["sizes"], i["purpose"]) for i in data["icons"]}
check("it has the two icon sizes Chrome asks for, and one for round masks",
      {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= sizes, sizes)
here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
check("every icon it names is a real picture", all(client.get(i["src"]).status_code == 200 and client.get(i["src"]).mimetype == "image/png" for i in data["icons"]),
      [(i["src"], client.get(i["src"]).status_code) for i in data["icons"]])

sw = client.get("/sw.js")
check("the service worker is served as a script", sw.status_code == 200 and "javascript" in sw.mimetype, (sw.status_code, sw.mimetype))
check("it answers fetches, which Chrome looks for, and keeps nothing", b"addEventListener('fetch'" in sw.data and b"caches" not in sw.data)

page = client.get("/").get_data(as_text=True)
check("a page points at the manifest and has the install button's script", '<link rel="manifest" href="/manifest.webmanifest">' in page and "beforeinstallprompt" in page)
check("only once", page.count('rel="manifest"') == 1, page.count('rel="manifest"'))

# the browser asks for these before anyone has signed in
real_password, access.password = access.password, lambda: "secret"
check("the manifest and the worker are there without signing in", client.get("/manifest.webmanifest").status_code == 200 and client.get("/sw.js").status_code == 200)
check("a page still needs the password", client.get("/decks", headers={"Accept": "text/html"}).status_code == 302)
access.password = real_password

# the app's own pictures are kept a day, so a device does not ask for them over and over
for picture in ("/static/surge_strokes.png", "/static/brew-loader.svg", "/static/app-192.png"):
    got = client.get(picture)
    check(picture + " is kept for a day", got.headers.get("Cache-Control") == "public, max-age=86400", got.headers.get("Cache-Control"))
    again = client.get(picture, headers={"If-None-Match": got.headers.get("ETag", "")})
    check("...and still is when the device asks whether it changed", again.status_code == 304 and again.headers.get("Cache-Control") == "public, max-age=86400",
          (again.status_code, again.headers.get("Cache-Control")))

# copying on a page with no clipboard: the old command, then a box to copy from by hand
check("a deck list is copied by one function on every page that has a copy button", "function bwCopyText(" in FORMAT_JS and "function bwShowText(" in FORMAT_JS)
check("it only trusts the clipboard on a secure page", "window.isSecureContext && navigator.clipboard" in FORMAT_JS)
check("it tries the older copy command next, then the box", FORMAT_JS.index("viaOldCommand() || byHand()") > FORMAT_JS.index("document.execCommand('copy')"))
core_source = open(os.path.join(here, "brewlist", "brewlist_core.py"), encoding="utf-8").read()
builder_source = open(os.path.join(here, "app.py"), encoding="utf-8").read()
check("the Builder, the report and the Legalizer all copy through it",
      "bwCopyText(text, 'Deck list')" in builder_source and "bwCopyText(text, 'Deck list')" in core_source and "bwCopyText(listText(), 'Deck list')" in LEGALIZER_SCRIPT)
legalizer_source = open(os.path.join(here, "brewlist", "legalizer_page.py"), encoding="utf-8").read()
check("and none of them asks for the clipboard itself any more", "navigator.clipboard" not in legalizer_source and
      "navigator.clipboard" not in core_source and "navigator.clipboard" not in builder_source)

from brewlist.webapp import APP_HEAD
check("the Install button is only offered on a touch screen (a phone or tablet); on a computer Chrome's own install icon is left alone",
      "if (!matchMedia('(pointer: coarse)').matches) return;" in APP_HEAD and APP_HEAD.index("(pointer: coarse)") < APP_HEAD.index("event.preventDefault()"))

import os, struct
from brewlist.webapp import MANIFEST
shots = MANIFEST["screenshots"]
def png_size(path):
    with open(path, "rb") as f:
        return struct.unpack(">II", f.read(24)[16:24])
check("the manifest has a wide and a narrow screenshot, so Chrome shows its fuller install dialog",
      {s["form_factor"] for s in shots} == {"wide", "narrow"})
check("each screenshot is a real file of the size the manifest says",
      all(os.path.isfile(os.path.join(brew_app.app.root_path, s["src"].lstrip("/"))) and "x".join(map(str, png_size(os.path.join(brew_app.app.root_path, s["src"].lstrip("/"))))) == s["sizes"] for s in shots))
real_password, access.password = access.password, lambda: "secret"
check("and is served before anyone has signed in", all(client.get(s["src"]).status_code == 200 for s in shots))
access.password = real_password

print("FAILURES:", fails or "none")
