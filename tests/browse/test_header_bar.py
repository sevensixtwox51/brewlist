"""The title and tabs at the top of a page must not sit in a box of their own: a flat dark rectangle, only as wide as that page's
column, floated over the page's glow. Nothing is painted there until the page scrolls under the pinned title, and then the paint
runs the full width of the window."""
import re

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


client = A.app.test_client()
for path in ("/", "/decks", "/setup", "/collection", "/research", "/fastest", "/legalizer"):
    page = client.get(path).get_data(as_text=True)
    at_rest = re.search(r"\n\.sticky-top \{(.*?)\}", page, re.S)
    stuck = re.search(r"\.sticky-top\.stuck \{(.*?)\}", page, re.S)
    check(f"{path}: no box behind the title at rest", at_rest and "background" not in at_rest.group(1), at_rest and at_rest.group(1))
    check(f"{path}: the pinned bar is painted across the whole window", stuck and "100vmax" in stuck.group(1) and "background" in stuck.group(1))
    check(f"{path}: the header is marked once the page has scrolled", "classList.toggle('stuck'" in page)

print("FAILURES:", fails if fails else "none")
