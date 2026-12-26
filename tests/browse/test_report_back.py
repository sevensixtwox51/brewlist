"""A report made from a brew has an obvious way back to it: a solid button, first thing in the header, not a dim link among the
donate and Shut Down buttons."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from brewlist import brewlist_core as core  # noqa: E402

failures = []


def check(what, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f"  {detail}"))
    if not ok:
        failures.append(what)


entries = [core.CardEntry(name="Sol Ring", quantity=1, type_line="Artifact", is_foil=False, section="mainboard")]
names, buckets, totals = core.build_comparison(entries, {}, ignore_basics=True, is_commander_format=False)


def header(deck_id, endpoint="/api/overrides/x"):
    page = core.render_html("Test deck", "", deck_id, names, buckets, totals, overrides_endpoint=endpoint, is_commander_format=False)
    return page[page.index("<header>"):page.index("</header>")]


brew = header("brew-abc123")
link = '<a class="btn primary back-link" href="/builder?id=brew-abc123"'
check("a brew's report has the button", link in brew and "Back to builder" in brew, brew[:300])
check("first thing in the header, before the deck's name", link in brew and brew.index(link) < brew.index("<h1>"))
check("only once", brew.count("Back to builder") == 1)
check("a compared deck has none: there is no builder to go back to", "Back to builder" not in header("moxfield-abc"))
check("the downloaded file has none", "Back to builder" not in header("brew-abc123", None))

print("FAILURES:", failures or "none")
raise SystemExit(1 if failures else 0)
