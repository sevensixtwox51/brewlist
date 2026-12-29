# Brewlist standards

How things look and behave in this app. These are settled: follow them without being asked.

## Before building anything a person will see

This starts at the proposal: look at how the app already does it **before describing a design**, not after.

1. Find it in the table below and **use the named shared piece**. Do not write a second version.
2. Not in the table? Search **every** page for how it is already done, not just one or two. If there is no single answer,
   **ask before inventing a look**.
3. A page listed under "Not following it yet" is a known gap. **Never copy from it.**
4. In the reply, say which shared piece was used.
5. When a new standard is agreed, or one is repeated to you, add it here.

## The standards

| Standard | Shared piece | Test that guards it |
|---|---|---|
| **Where to buy a card:** pills with the short store name and price (`MP $2.00`, `TCGP`, `CK`), one per store ticked in Settings, cheapest first and highlighted gold. Never a plain text link. | `tokenPills` + `TOKENS_CSS` (`brewlist/tokens_ui.py`); offers from `store_offers` (`brewlist/brewlist_core.py`). The compare report draws the same pill itself (`.price-pill`). | `test_research_store_links.py` (Commander research only) |
| **The Deck Builder uses your cards:** Suggest never puts a card you don't own in a deck; a job you run out of cards for is filled with other cards of yours as slot filler. Cards to buy are offered only in the swap box (your cards left, to buy right) and in the list for slots nothing of yours fits. | `openSwapBox` and `shortNoteHtml` (`app.py`), `stand_ins` in `suggest_builder_cards` | `test_swap_box.py` |
| **Card pictures:** hover enlarges, two-faced cards flip, a click opens the Browse lightbox, foils are marked, sideways cards turn upright. | `cardPic` (`brewlist/cardpic.py`); Builder and compare report go through `brewlist/thumb_lightbox.py`; sideways cards `brewlist/landscape.py`. | `test_card_surfaces.py`, `test_report_lightbox.py`, `test_builder_lightbox.py` |
| **Filtering by color:** gem buttons; one click allows, a second requires, a third clears, and a small × after the gems clears them all. An **Exact colors** box. Colorless is its own gem. | `brewlist/colorpips.py` (rule and look: `COLOR_PIPS_JS`, `COLOR_PIPS_CSS`). Collection has its own copy of the look; the Deck Builder its own copy of the rule. | `test_research_filters.py`, `test_report_layout.py` |
| **Filtering by price:** typed **min** and **max** boxes; cards with no price are left out, and the page says so. | `price_range_html` and `PRICE_RANGE_CSS` (`brewlist/pricerange.py`), as on Collection's **Browse cards**. A single "most you'll pay" box is `price_max_html`, as on the Deck Builder's **Price limit**. Don't narrow these boxes: desktop browsers keep room inside them for arrows. | `test_research_filters.py`, `test_price_limit_routes.py` |
| **Popups** (a question, or an error to read) use the app's own box, never the browser's `confirm()` or `alert()`. Red button when it deletes or throws work away, gold otherwise. The box is as wide as its words need (up to a limit), with its title, words and buttons all centred. Bookmarklets run on other sites and keep the browser's. | `bwConfirm` and `bwAlert` (`brewlist/confirm.py`) | `test_confirm.py` |
| **Long lists** load more; never cut off at a fixed number with no way to see the rest. The button reads `Show 24 more (56 not shown)`. A list opened from a count shows that many. | Deck Builder popups: `pagedList` (`app.py`). No piece shared across pages yet: `.br-more` on Collection, `addMore` (`brewlist/research_page.py`). | `test_color_popup.py`, `test_missing_more.py`, `test_popup_more.py` |
| **Cards held by a built deck** show a gold-edged `In <deck>` label and are left out of suggestions. A new place that shows a card goes in `PLACES`; a new suggestion path leaves out `_held_back`. | `brewlist/built_decks.py` (`BUILT_JS`), `_held_back` (`app.py`) | `test_built_decks.py` |
| **Money** is written `$1,234.56`. | `money` in `brewlist/formatjs.py` | `test_card_surfaces.py` |
| **Waiting** shows the brewing pot. | `loader_img` / `loaderImg` (`brewlist/formatjs.py`) | |
| **Long jobs** show a count, a bar and the time left. A bar with colours has a visible key. No half-finished results while it runs. | No shared piece yet. Closest: the job progress in `brewlist/collection_page.py`. | `test_job_progress.py` (Collection only) |
| **Search boxes** have an × to clear them. | `bwClearable` (`brewlist/clearable.py`) | |
| **Mana and color symbols** are Brewlist's own gems, never Wizards' symbols. | `brewlist/symbols.py` | `test_symbols.py` |
| **Light and dark** both work; colours come from the page's `var(--…)` values. Checkboxes, dropdown lists and scrollbars follow too: never restyle one to work around that. | `brewlist/theme.py` | `test_theme.py` |
| **Themes** (Settings) restyle every page, so build from the shared classes and `var(--…)` colours. A theme never colours or filters card art, and no card picture is see-through (a theme would show through it): a new wash over a picture gets a plain black version in `common.css`. Themes leave out the commander art backdrop; Classic keeps it. A theme's drawings are its own, sit only behind content and keep to panel margins so no words or buttons are on them. After changing how a theme looks, run `scripts/make_look_previews.py` (the pictures in Settings). | `brewlist/looks.py`, `static/looks/` | `test_looks.py` |
| **Header and tabs** are the same width on every tab (`main.wide`), have no box behind them, and scroll away on phones. | `brewlist/sitenav.py` (tabs and `WORDMARK_CSS`), the page style in `app.py`. The compare report builds the same header and pins its filter panel. | `test_header_bar.py`, `test_phone_headers.py`, `test_report_layout.py` |
| **Tiles on phones** open on the first tap; hover effects only where a pointer can hover. | | `test_touch_tiles.py` |
| **Controls side by side are one height**, a popup never runs off the screen, and a big figure is sized from its tile so it stays inside it. Look in the pixel theme too: its letters are the widest. | A height on the row (`.builder-filters`, `.builder-top`, `.filter-bar`); `keepOnScreen` (`app.py`); `.stat-value` with `clamp(… cqi …)` as on Collection. | `test_control_sizes.py`, `test_builder_toolbar.py` |
| **The not-affiliated note** is on every page, word for word. | | `test_legal_note.py` |

Tests are in `tests/browse/`; run them with `python3 tests/run.py <part of a file name>`.

## Not following it yet

Change these only when asked.

- **Store pills:** the Deck Builder (its "Not owned" badges, arrow links and name links), Collection, Legalizer, the
  enlarged card's "Cheapest: … at …" line and the "All printings" list. The Legalizer's printable swap sheet is a printed
  document, where plain text is fine.

## Before saying a visual change is done

Look at it wide, at about 900px and at phone width, **in every theme, light and dark**, and read the screenshot. Check
two-faced cards, owned and not owned. Words that sit straight on the page (a heading outside a panel) end up on a theme's
drawings: give them a panel.
