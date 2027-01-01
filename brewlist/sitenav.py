"""The row of tabs along the top of every page past the launch hub: Decks, Collection, Commander Research,
Fastest Table Kill and Legalizer, with the page you are on lit, and a gear at the right end that goes to Setup (the
collection upload and settings). The Brewlist wordmark above it goes back to the hub.

The style travels with the markup, so a page needs nothing but the string this returns.
"""
from __future__ import annotations

import html

TABS = (
    ("decks", "/decks", "Decks", "Your saved decks, comparing a decklist, and building a new one"),
    ("collection", "/collection", "Collection", "Where your collection is deep and where it is thin"),
    ("research", "/research", "Commander Research", "Pick any commander: how it's built, what you own of it, and what it's weak to"),
    ("fastest", "/fastest", "Fastest Table Kill", "Which deck from your cards finishes the whole table soonest, in the bracket you pick"),
    ("legalizer", "/legalizer", "Legalizer", "Paste a deck link: what isn't legal for the bracket you pick, and what could replace it"),
)

# Wizards' Fan Content Policy asks for its first three sentences word for word (company.wizards.com/en/legal/fancontentpolicy).
# Written once here: every page and the saved report carry it.
LEGAL_WORDS = ("Brewlist is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards. "
               "Portions of the materials used are property of Wizards of the Coast. &copy;Wizards of the Coast LLC.")
DATA_CREDITS = "Data from Scryfall, MTGJSON, Commander Spellbook and EDHREC. Brewlist is not affiliated with or endorsed by any of them."

NAV_CSS = """
.site-nav { display:flex; align-items:flex-end; gap:2px; margin:10px 0 14px; overflow-x:auto; overflow-y:hidden; overscroll-behavior-x:contain; scrollbar-width:none;
  box-shadow:inset 0 -1px 0 var(--card-border); }   /* the bar's bottom line is drawn inside it: a tab overlapping a real border (margin-bottom:-1px) made the tabs
                                                       1px taller than the bar, so on a phone the bar could be dragged up and down */
.site-nav::-webkit-scrollbar { display:none; }
.site-nav a { color:var(--text-dim); text-decoration:none; font-size:0.92rem; white-space:nowrap; padding:9px 16px 8px;
  border-bottom:2px solid transparent; border-radius:8px 8px 0 0; }
.site-nav a:hover { color:var(--text); background:color-mix(in srgb, var(--accent) 7%, transparent); }
.site-nav a.on { color:var(--accent); font-weight:600; border-bottom-color:var(--accent); background:color-mix(in srgb, var(--accent) 10%, transparent); }
/* A page inside a section (the Deck Builder is inside Decks): the tab says where you are, and on hover that it takes you back. The two
   labels share one spot, so the tab is as wide as the longer one and the tabs beside it don't move. */
.site-nav a.crumb { display:inline-grid; justify-items:center; }
.site-nav a.crumb > span { grid-area:1 / 1; }
.site-nav a.crumb .back { visibility:hidden; }
@media (hover: hover) {
  .site-nav a.crumb:hover .now, .site-nav a.crumb:focus-visible .now { visibility:hidden; }
  .site-nav a.crumb:hover .back, .site-nav a.crumb:focus-visible .back { visibility:visible; }
}
@media (hover: none) { .site-nav a.crumb .now::before { content:"‹ "; } }   /* no hover on a phone: an arrow says it goes back */
.site-nav .site-gear { margin-left:auto; font-size:1.15rem; line-height:1; padding:8px 12px 7px; }
"""


# the logo and name above the tabs
WORDMARK_CSS = r"""
.wordmark { display: flex; align-items: center; gap: 12px; }
.wordmark .logo { width: 46px; height: 46px; display: block; flex: none; }
/* hovered, the logo brews: its own picture is moved out of the way and the animated one shows in its place */
@media (hover: hover) {
  .wordmark:hover .logo { object-position: -999px 0; background: url("/static/logo-brew.svg") center / contain no-repeat; }
}
.wordmark h1 { margin: 0; }
"""


def site_nav(active: str | None, inside: str | None = None) -> str:
    """The tab row with `active` ("decks", "collection", "research", "fastest" or "legalizer") lit; nothing for another value.
    `inside` names a page within that section ("Builder" within Decks): the lit tab then reads "Decks: Builder", and on hover
    "Back to Decks", which is what clicking it does."""
    here = ' class="on" aria-current="page"'

    def tab(key, href, label, hint):
        if key == active and inside:
            name, sub = html.escape(label), html.escape(inside)
            return (f'<a href="{href}" class="on crumb" aria-current="true" aria-label="{name}: {sub}. Back to {name}">'
                    f'<span class="now">{name}: {sub}</span><span class="back" aria-hidden="true">&#8592; Back to {name}</span></a>')
        return f'<a href="{href}" title="{html.escape(hint)}"{here if key == active else ""}>{html.escape(label)}</a>'

    tabs = "".join(tab(*t) for t in TABS)
    gear = (f'<a class="site-gear{" on" if active == "setup" else ""}" href="/setup" title="Collection &amp; settings" aria-label="Collection and settings"'
            f'{" aria-current=\"page\"" if active == "setup" else ""}><span>&#9881;</span></a>')
    return f'<style>{NAV_CSS}</style><nav class="site-nav" aria-label="Brewlist sections">{tabs}{gear}</nav>'
