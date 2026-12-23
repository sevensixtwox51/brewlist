"""Hovering the logo beside the title brews it: the loading screen's animation on the logo's own dark tile."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


import app as A
from make_brew_loader import build

logo = open(os.path.join(ROOT, "static", "logo.svg"), encoding="utf-8").read()
path = os.path.join(ROOT, "static", "logo-brew.svg")
brew = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
check("the brewing logo is there, built from the logo as it is now", brew == build(logo, tile=True), len(brew))
check("it keeps the logo's tile and framing, so nothing jumps on hover",
      'viewBox="0 0 256 256"' in brew and '<rect width="256" height="256" rx="52" fill="#14110f"/>' in brew)
check("it moves, and holds still for people who ask for less motion", "@keyframes rise0" in brew and "prefers-reduced-motion: reduce" in brew)
check("the loading screen's own animation is as it was",
      open(os.path.join(ROOT, "static", "brew-loader.svg"), encoding="utf-8").read() == build(logo))

rule = A.PAGE_STYLE.split(".wordmark:hover .logo {", 1)
check("hovering the title's logo shows it", len(rule) == 2 and 'url("/static/logo-brew.svg")' in rule[1].split("}", 1)[0]
      and rule[0].rstrip().endswith("@media (hover: hover) {"), len(rule))
client = A.app.test_client()
served = client.get("/static/logo-brew.svg")
check("the app serves it", served.status_code == 200 and served.mimetype == "image/svg+xml", (served.status_code, served.mimetype))
served.close()

print("FAILURES:", failures or "none")
