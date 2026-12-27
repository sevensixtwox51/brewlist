"""The Deck Builder's results (Optimize Deck, New cards, Quick suggest) open in the deck panel and the deck list makes
room for them. They were once squeezed to a sliver by a long deck list, which looked like the button had done nothing."""
import re

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


page = A.render_builder_page()
tall = re.search(r"@media \(min-width: 901px\) and \(min-height: 640px\) \{(.*?)\n\}", page, re.S)
rules = tall.group(1) if tall else ""

check("any result makes the deck list give way, a plain message as much as a list of cards",
      ".deck-panel > #suggestions-panel:not(:empty) ~ #deck-list { flex:1 1 0; min-height:110px; }" in rules
      and ":has(.suggestion-row)" not in rules, rules)
check("they slide open as they arrive, unless motion is turned down",
      "new MutationObserver(openResults).observe(" in page and "panel.animate([{ maxHeight" in page and "prefers-reduced-motion: reduce" in page)
check("on a narrow screen, where the panel is under the whole collection, the page isn't thrown down to it",
      "if (!matchMedia('(min-width: 901px)').matches && box.top >= window.innerHeight) return;" in page)
check("a Close button sits above the results and only shows while there are some",
      re.search(r'<button[^>]*id="suggestions-close"[^>]*>[^<]*Close</button>\s*<div id="suggestions-panel">', page)
      and "#suggestions-close { display:none;" in page
      and "#suggestions-close:has(+ #suggestions-panel:not(:empty)) { display:block; }" in page)
check("...and empties them",
      "document.getElementById('suggestions-close').addEventListener('click', () => { document.getElementById('suggestions-panel').innerHTML = ''; });" in page)

print("FAILURES:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
