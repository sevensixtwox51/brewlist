"""What a sweep of every page turned up: a popup that ran off a phone's edge, controls of different heights side by side, and
money without its thousands separator."""
import os
import re

import app as A
from brewlist import brewlist_core as core, formatjs

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


client = A.app.test_client()
builder = client.get("/builder").get_data(as_text=True)
check("the Set Selection popup is pulled back inside the screen", "keepOnScreen(popup)" in builder)
check("...and its buttons keep their words on one line", re.search(r"\.set-selection-quick \.btn, \.set-selection-actions \.btn \{[^}]*nowrap", builder))
for what, selector in (("the mix targets' boxes are one height", ".builder-top input[type=number]"),
                       ("Analyze and Optimize are one height", ".deck-actions .btn"),
                       ("the duel's list and button are one height", ".duel-controls .btn"),
                       ("the deck search is as tall as the filter beside it", ".deck-search input[type=\"text\"]")):
    found = [body for head, body in re.findall(r"(?m)^([^{}\n]+)\{([^}]*)\}", builder + client.get("/decks").get_data(as_text=True))
             if selector in head]
    check(what, any(re.search(r"(?<![-\w])height:\s*\d+px", body) for body in found), found)
check("opening a fold does not leave its neighbours floating halfway down",
      re.search(r"\.builder-actions \.action-group \{[^}]*align-items:\s*flex-start", builder))
check("the theme button is as tall as Shut Down", re.search(r"\.header-actions > \.theme-btn[^{]*\{[^}]*align-self:\s*stretch", builder))

check("money from Python has its separator", getattr(formatjs, "money_text", lambda n: "")(5134.57) == "$5,134.57")
entries = [core.CardEntry(name="Sol Ring", quantity=1000, type_line="Artifact", is_foil=False, section="mainboard")]
names, buckets, totals = core.build_comparison(entries, {}, ignore_basics=True, is_commander_format=True)
totals.update(cost_nonfoil=5134.57, cost_foil=10386.53, deck_value=5878.82, owned_value=1152.83)
page = core.render_html("Deck", "https://moxfield.com/decks/x", "d1", names, buckets, totals, overrides_endpoint="/api/overrides/d1", is_commander_format=True)
for words in ("$5,134.57", "$10,386.53", "$5,878.82", "$1,152.83"):
    check(f"the report writes {words}", words in page)
check("...and so does its script when it works the totals out again", "toFixed(2)" not in page[page.index("stat-cost-nonfoil').textContent"):][:600])
check("on a phone each money tile has a row to itself", re.search(r"\.stat-tile\.cost, \.stat-tile\.value \{\{?[^}]*grid-column:\s*1 / -1", page))


def sized(page_text, selector):
    """True when a style rule naming `selector` gives it a height."""
    return any(selector in head and re.search(r"(?<![-\w])height:\s*\d+px", body) for head, body in re.findall(r"(?m)^([^{}\n]+)\{+([^{}]*)\}", page_text))


collection = client.get("/collection").get_data(as_text=True)
legalizer = client.get("/legalizer").get_data(as_text=True)
research = client.get("/research").get_data(as_text=True)
for what, text, selector in (("a deck row's buttons are one height", builder, ".deck-row .qty-controls .btn"),
                             ("the report's buttons and price boxes are one height", page, ".filter-bar .price-range input[type=number]"),
                             ("Research's price boxes are as tall as its lists", research, ".rs-filters input[type=number]"),
                             ("the Legalizer's link box and button are one height", legalizer, ".lg-load .btn"),
                             ("the Legalizer's list bar is one height", legalizer, ".lg-list-bar .btn"),
                             ("Collection's sort arrow is as tall as the view switch", collection, "#br-viewmode")):
    check(what, sized(text, selector))
check("Collection's Sets popup is pulled back inside the screen, never off the left", "pop.style.right = '0'" not in collection
      and "getBoundingClientRect().right - (document.documentElement.clientWidth - 8)" in collection)
for what, text in (("the report", page), ("the builder", builder)):
    check(f"a big figure on {what} is sized from its tile", re.search(r"\.stat-value \{\{?[^}]*clamp\([^)]*cqi", text) and "container-type:inline-size" in text.replace(": ", ":"))
with open(os.path.join(A.PROJECT_DIR if hasattr(A, "PROJECT_DIR") else ".", "static", "looks", "pixel.css"), encoding="utf-8") as fh:
    check("the pixel theme's wider letters get a smaller size", re.search(r"& \.stat-value[^{]*\{[^}]*cqi", fh.read()))

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static", "looks", "outrun.css"), encoding="utf-8") as fh:
    outrun = fh.read()
with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static", "looks", "common.css"), encoding="utf-8") as fh:
    shared = fh.read().split("/* The five color themes")[0]
backed = " ".join(head for head, body in re.findall(r"(?m)^\s*& ([^{}\n]+)\{([^{}]*)\}", shared) if "background: var(--bg-elevated)" in body)
for words in (".builder-filters", ".grid-more", ".section-head", ".legal-note", ".hero-badges", "details.bucket > summary", "footer",
              ".rs-banner > .info", "#rs-deck > .rs-section", ".ins-note", ".hub-strip", ".ins-back .btn", ".deck-tile.new-deck", ".header-actions"):
    check(f"every theme gives {words} a backing, so its drawings do not run through the words", words in backed, backed)
check("every theme backs the line under the title", re.search(r"(?m)^\s*& p\.subtitle \{[^}]*background:", shared))
check("Outrun's sun is placed by width, clear of the title and buttons", all(v in outrun for v in ("--sun-y", "max-width: 700px", "max-width: 1200px", ":has(.hub-tile)")))
check("the new-cards date box is as tall as its button", re.search(r"dateIn\.style\.cssText = '[^']*height:(\d+)px", builder)
      and re.search(r"go\.style\.cssText = '[^']*height:(\d+)px", builder))

note = re.search(r"<p [^>]*>Brewlist is unofficial", page)
check("the report's footer note can be given a backing like every page's", note and 'class="legal-note"' in note.group(0) and "opacity" not in note.group(0),
      note and note.group(0))

check("Outrun's tabs tighten on narrower windows, so the settings gear is not cut off",
      re.search(r"(?s)@media \(min-width: 701px\) and \(max-width: 1000px\) \{[^}]*\.site-nav a \{[^}]*letter-spacing", outrun))

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static", "looks", "common.css"), encoding="utf-8") as fh:
    colors = fh.read().split("/* The five color themes")[1]
check("no corner drawing sits on the report's packed filter bar", re.search(r"(?m)^\s*& \.filter-bar\.filter-bar \{[^}]*background-image: none", colors))
check("Fastest's jump link stands clear of the corner drawing", re.search(r"(?m)^\s*& \.fk-jump \{[^}]*margin-right", colors))

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static", "looks", "citadel.css"), encoding="utf-8") as fh:
    citadel = fh.read()
check("Citadel's palace is drawn smaller on phones, clear of the title", re.search(r"@media \(max-width: 480px\) \{[^}]*background-size: 600px 112px", citadel))

print("FAILURES:", fails if fails else "none")
