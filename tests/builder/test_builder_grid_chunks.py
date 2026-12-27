"""The Deck Builder draws its card grid a screenful at a time (a tile for every card you own made the page too heavy for a phone)."""
import re

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


html = A.app.test_client().get("/builder").get_data(as_text=True)
body = html[html.index("function renderGrid()"):]
body = body[:body.index("const MANA_HEX")]
check("only a first chunk of tiles is drawn up front", "const GRID_CHUNK = 40;" in html and "addMore(GRID_CHUNK);" in body)
check("tiles are no longer all made in one loop", "cards.forEach(card =>" not in body and "const buildTile = (card) =>" in body)
check("more are added as the end comes near", "new IntersectionObserver" in body and "rootMargin" in body)
check("a redraw keeps the scroll position", "prevGridTop" in body and "grid.scrollTop = prevGridTop" in body and "window.scrollTo(0, prevWinY)" in body)
check("a redraw drops the old watcher so an old list can't add tiles", "gridObserver.disconnect()" in body and "token !== gridToken" in body)
check("a browser without IntersectionObserver still gets every tile", "else addMore(cards.length)" in body)
check("the 'Showing N of M' line is there", "more as you scroll" in body)
check("on a narrow screen the card list, deck list and suggestions are not scrolling boxes of their own",
      "@media (max-width: 900px) { .collection-grid, #deck-list, #suggestions-panel { max-height:none; overflow-y:visible; padding-right:0; } }" in html)
check("no full-screen blur to repaint as a phone scrolls", "filter: blur(" not in html and "filter:blur(" not in html)
check("the phone layout's column can shrink (minmax(0, 1fr)), so a wide child can't stretch the page", "@media (max-width: 900px) { .builder-layout { grid-template-columns: minmax(0, 1fr); }" in html)
check("the card grid's minimum column width yields to a narrow screen", "minmax(min(260px, 100%), 1fr)" in html and "minmax(min(340px, 100%), 1fr)" in html)
check("the message after Copy floats, so it can't push Save and the buttons beside it onto another line",
      "#save-label { position:absolute;" in html and ".builder-utility-actions { align-self:flex-start; position:relative; }" in html)
# the deck panel is as tall as the card list beside it: its lists once stopped at 38% of the screen, leaving a dead strip under it
tall = re.search(r"@media \(min-width: 901px\) and \(min-height: 640px\) \{(.*?)\n\}", html, re.S)
rules = tall.group(1) if tall else ""
check("on a wide screen the deck panel is the card list's height", ".collection-grid { max-height: calc(100vh - 48px); }" in html
      and re.search(r"\.deck-panel \{[^}]*\bheight:calc\(100vh - 48px\)", rules), rules)
check("...and its lists share the room left, with no cap of their own", "#suggestions-panel, #deck-list { max-height:none;" in rules, rules)
check("...the short caps come first, so this overrides them", tall is not None and html.index("#suggestions-panel { margin-top:10px; max-height:38vh;") < tall.start())
print("FAILURES:", fails if fails else "none")
