"""On a phone the page header (title, buttons, tabs, and on a report every filter) must scroll away with the page: pinned, it took a third
of the screen on most pages and over half on a report, and the report's buttons and cards also ran off the right edge."""
import app as A
from brewlist import brewlist_core as C, legalizer_page as L

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


page = A.app.test_client().get("/decks").get_data(as_text=True)
check("the site header is not pinned on a narrow screen",
      "@media (max-width: 700px) { .sticky-top { position: static; backdrop-filter: none; }" in page)
check("the site header still pins on a wide screen", ".sticky-top {\n  position: sticky; top: 0;" in page)

t = C.HTML_TEMPLATE
check("the report's filters are not pinned on a narrow screen", "@media (max-width: 700px) {{\n  .filter-bar {{ position: static;" in t)
check("the report's filters still pin on a wide screen", ".filter-bar {{ position: sticky; top: 0;" in t)
check("the report's Home / Shut Down / coffee buttons wrap instead of running off the screen",
      ".header-actions {{ margin-left: 0; flex-shrink: 1; flex-wrap: wrap; }}" in t)
check("the report's card columns yield to a narrow screen", "minmax(min(300px, 100%), 1fr)" in t and "minmax(min(340px, 100%), 1fr)" in t and "minmax(340px, 1fr)" not in t)
check("the Legalizer's stuck bar only sits under the site header when that header is pinned",
      "getComputedStyle(h).position === 'sticky'" in L.LEGALIZER_SCRIPT)
print("FAILURES:", fails if fails else "none")
