"""The animated logo shown while something loads: built from the logo, five pips bubbling out of the pot."""
import importlib.util
import xml.dom.minidom

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


spec = importlib.util.spec_from_file_location("make_brew_loader", "scripts/make_brew_loader.py")
maker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(maker)
logo = open("static/logo.svg", encoding="utf-8").read()
svg = open("static/brew-loader.svg", encoding="utf-8").read()
check("the file matches what the script makes from the logo (run it again after changing the logo)", svg == maker.build(logo))
check("it is valid SVG", bool(xml.dom.minidom.parseString(svg)))
check("all five mana pips come up", all(f'class="pip p{i}"' in svg and f"@keyframes rise{i} " in svg for i in range(5)))
check("with reduced motion it stands still, as the logo", "prefers-reduced-motion: reduce) { .pip, .bub { animation:none; } }" in svg)

from brewlist import formatjs

check("the markup is written once, in formatjs", formatjs.loader_img(96).count("/static/brew-loader.svg") == 1 and "loaderImg = " in formatjs.FORMAT_JS)
app = open("app.py", encoding="utf-8").read()
check("the Builder's waits use it (suggestions, combos, new cards, the collection)", app.count("loader_img(") >= 2 and "loaderImg(" in app and "brew-pips" not in app)
for page in ("research_page", "collection_page", "fastest_page"):
    code = open(f"brewlist/{page}.py", encoding="utf-8").read()
    check(page + " uses it", "loaderImg(" in code or "loader_img(" in code)
check("no page pastes the picture's address by hand any more",
      not any("/static/brew-loader.svg" in open(f, encoding="utf-8").read() for f in ("app.py", "brewlist/research_page.py", "brewlist/collection_page.py", "brewlist/fastest_page.py")))

check("in the research results grid it takes the whole row, not the first slot",
      "text-align:center; grid-column:1 / -1; }" in open("brewlist/research_page.py", encoding="utf-8").read())

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
