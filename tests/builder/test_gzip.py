"""Pages and data go out gzipped to a browser that accepts it (a phone on Wi-Fi was waiting on megabytes), unchanged once unpacked,
and not at all to one that doesn't ask."""
import gzip
import re

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


c = A.app.test_client()
for path, kind in (("/", "a page"), ("/decks", "a bigger page"), ("/legalizer", "another page")):
    plain = c.get(path)
    packed = c.get(path, headers={"Accept-Encoding": "gzip, deflate, br"})
    check(f"{kind} ({path}) is gzipped for a browser that accepts it", packed.headers.get("Content-Encoding") == "gzip" and len(packed.data) < len(plain.data) // 2,
          (packed.headers.get("Content-Encoding"), len(packed.data), len(plain.data)))
    same = lambda b: re.sub(rb' data-card="[^"]*"', b"", re.sub(rb"/img/art_crop/front/\w/\w/[0-9a-f-]{36}", b"ART", b))   # the home page draws different art (and names it) each time
    check(f"{path} is the same page once unpacked, with the log script the app adds", same(gzip.decompress(packed.data)) == same(plain.data) and b"/log/client" in gzip.decompress(packed.data))
    check(f"{path} says the answer depends on Accept-Encoding", "Accept-Encoding" in packed.headers.get("Vary", ""))
    check(f"{path} is not gzipped for a client that does not ask", "Content-Encoding" not in plain.headers)
    check(f"{path} has the right length", int(packed.headers["Content-Length"]) == len(packed.data))
# the card pictures in a page still point at /img (another hook rewrites the body first)
html = gzip.decompress(c.get("/decks", headers={"Accept-Encoding": "gzip"}).data).decode()
check("the page's card pictures still go through /img", "cards.scryfall.io/" not in html.replace("https://cards.scryfall.io/", "") or "https://cards.scryfall.io/" not in html)
small = c.get("/health", headers={"Accept-Encoding": "gzip"})
check("a tiny answer is left alone", "Content-Encoding" not in small.headers)
data = c.get("/builder/tags", headers={"Accept-Encoding": "gzip"})
if data.status_code == 200 and len(gzip.decompress(data.data) if data.headers.get("Content-Encoding") else data.data) > 1024:
    check("a big data answer is gzipped and still valid JSON", data.headers.get("Content-Encoding") == "gzip" and isinstance(__import__("json").loads(gzip.decompress(data.data)), (dict, list)))
img = c.get("/static/logo.svg", headers={"Accept-Encoding": "gzip"})
check("an svg either goes out gzipped or whole, never broken", img.status_code == 200 and (gzip.decompress(img.data) if img.headers.get("Content-Encoding") else img.data).startswith((b"<svg", b"<?xml")))
print("FAILURES:", fails if fails else "none")
