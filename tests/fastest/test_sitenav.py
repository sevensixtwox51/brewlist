"""The tab row at the top of every page past the launch screen."""
from brewlist.sitenav import site_nav

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


for key, label in (("decks", "Decks"), ("collection", "Collection"), ("research", "Commander Research"), ("fastest", "Fastest Table Kill"), ("legalizer", "Legalizer")):
    page = site_nav(key)
    check(f"{key}: exactly one tab is lit", page.count('class="on"') == 1, page.count('class="on"'))
    check(f"{key}: the lit tab is {label}", f'aria-current="page">{label}</a>' in page)
check("all five tabs and the gear are there", all(h in site_nav("decks") for h in ('href="/decks"', 'href="/collection"', 'href="/research"', 'href="/fastest"', 'href="/legalizer"', 'class="site-gear" href="/setup"')))
check("the gear is lit on the Setup page and only there", 'class="site-gear on" href="/setup"' in site_nav("setup") and 'class="site-gear on"' not in site_nav("decks"))
check("another page lights nothing", 'class="on"' not in site_nav(None))
inner = site_nav("decks", inside="Builder")
check("a page inside a section: its tab says so, and offers the way back",
      '<span class="now">Decks: Builder</span>' in inner and "&#8592; Back to Decks</span>" in inner and 'href="/decks" class="on crumb"' in inner)
check("only that tab changes", inner.count("crumb\"") == 1 and ">Collection</a>" in inner and "Back to Collection" not in inner)
check("the hover swap is for a pointer that can hover (no two-tap on a phone)", "@media (hover: hover) {\n  .site-nav a.crumb:hover .now" in inner)
print("FAILURES:", failures or "none")
