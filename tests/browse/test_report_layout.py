"""The compare report looks like the rest of the app: the same width and header as the tabs, the filters pinned in one panel,
cards as rows like the Deck Builder's, and the color gems everyone else uses."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import app as A  # noqa: E402
from brewlist import brewlist_core as core, colorpips  # noqa: E402

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


def report(deck_id="d1", endpoint="/api/overrides/d1", cards=None):
    entries = cards or [core.CardEntry(name="Sol Ring", quantity=1, type_line="Artifact", is_foil=False, section="mainboard")]
    names, buckets, totals = core.build_comparison(entries, {}, ignore_basics=True, is_commander_format=True)
    return core.render_html("My <deck>", "https://moxfield.com/decks/x", deck_id, names, buckets, totals,
                            overrides_endpoint=endpoint, is_commander_format=True)


def rule(page, selector):
    found = re.search(r"(?m)^\s*" + re.escape(selector) + r" \{([^}]*)\}", page)
    return found.group(1) if found else ""


page = report()
head = page[page.index("<header>"):page.index("</header>")]
check("as wide as the tabs", "max-width: 1560px" in rule(page, "main") and "max-width: 1560px" in rule(page, ".hero") and "max-width: 1560px" in rule(page, "header"),
      (rule(page, "main"), rule(page, ".hero"), rule(page, "header")))
check("the Brewlist logo and name, linking home, as on every page", '<a class="wordmark" href="/"' in head and "/static/logo.svg" in head and "<h1>Brewlist</h1>" in head)
check("...with the deck's name under it", re.search(r'<p class="subtitle">[^\n]*My &lt;deck&gt;', head), head[:600])
check("no band behind the header, and it is not pinned", "background" not in rule(page, "header") and "sticky" not in rule(page, "header"), rule(page, "header"))
check("the filters are a panel of their own, pinned while you scroll", "sticky" in rule(page, ".filter-bar") and page.index('<div class="filter-bar">') > page.index("</header>"),
      rule(page, ".filter-bar"))
check("...but not on a phone", re.search(r"@media \(max-width: 700px\) \{[^@]*\.filter-bar \{ position: static;", page))
check("Shut Down is the button the other pages have", 'class="btn small danger" id="shutdown-btn"' in head)

check("cards are rows like the Deck Builder's, several across", "minmax(min(300px, 100%), 1fr)" in rule(page, ".grid"), rule(page, ".grid"))
check("...with the app's plain card names", "serif" not in rule(page, ".card-name") and not re.search(r"\n\.card-name \{ font-family: var\(--serif\)", page))
check("a type's cards sit under a heading, not in a box", "border" not in rule(page, "details.bucket") and "background" not in rule(page, "details.bucket"), rule(page, "details.bucket"))
check("the compact list runs in columns", "columns: 340px" in rule(page, "body.compact .grid"), rule(page, "body.compact .grid"))

check("the color gems follow the shared rule (allow, require, clear)", "function bwColorMatch(" in page and "bwPipClick(colorState" in page and "activeColors" not in page)
check("...with Exact colors", 'id="exact-colors"' in page and "Exact colors" in page)
check("...and look the same as everywhere", colorpips.COLOR_PIPS_CSS.strip() in page and colorpips.COLOR_PIPS_CSS.strip() in A.PAGE_STYLE)

two = report(cards=[core.CardEntry(name=n, quantity=1, type_line="Legendary Creature", is_foil=False, section="commander")
                    for n in ("Kraum, Ludevic's Opus", "Tymna the Weaver")])
check("partners are both named in the banner", re.search(r'<div class="hero-name">Kraum, Ludevic&#x27;s Opus &amp; Tymna the Weaver</div>', two),
      re.findall(r'<div class="hero-name">.*?</div>', two))

saved = report(endpoint=None)
saved_head = saved[saved.index("<header>"):saved.index("</header>")]
check("a downloaded file keeps the deck's name as its title, with no logo or link it cannot load",
      "<h1>My &lt;deck&gt;</h1>" in saved_head and "/static/logo.svg" not in saved_head and 'href="/"' not in saved_head, saved_head)

# with three store pills beside it the line has little room: it breaks at the dot, never leaving a lone number behind
short = re.findall(r'<div class="qty">.*?</div>', report())
check("what you still need breaks between its phrases, not inside one",
      short and all(re.fullmatch(r'<div class="qty">(<span>[^<]*</span>)( &middot; <span>[^<]*</span>)+</div>', q) for q in short)
      and rule(report(), ".qty span") and "white-space: nowrap" in rule(report(), ".qty span"), short[:2])

looks = [p for p in glob.glob(os.path.join(ROOT, "static", "looks", "*.css")) if ".lg-panel" in open(p).read()]
missing = [os.path.basename(p) for p in looks for line in open(p).read().splitlines() if ".lg-panel" in line and ".filter-bar" not in line]
check("themes dress the filter panel like their other panels", looks and not missing, missing)

print("FAILURES:", failures or "none")
raise SystemExit(1 if failures else 0)
