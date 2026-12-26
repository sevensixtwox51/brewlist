"""Writes each theme drawing's fingerprint into the stylesheet that uses it, as url(/static/looks/...svg?v=1a2b3c4d).
Browsers keep the app's pictures for a day, so an address that stayed the same would go on showing the old drawing."""
from __future__ import annotations

import glob
import hashlib
import os
import re

LOOKS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "looks")


def stamp():
    for sheet in glob.glob(os.path.join(LOOKS, "*.css")):
        with open(sheet, encoding="utf-8") as f:
            css = f.read()

        def fingerprint(match):
            with open(os.path.join(LOOKS, match.group(1)), "rb") as picture:
                return f"url(/static/looks/{match.group(1)}?v={hashlib.md5(picture.read()).hexdigest()[:8]})"

        new = re.sub(r"url\(/static/looks/([\w/-]+\.svg)(?:\?v=\w+)?\)", fingerprint, css)
        if new != css:
            with open(sheet, "w", encoding="utf-8") as f:
                f.write(new)
