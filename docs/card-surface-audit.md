# Card surface audit (2026-12-15)

Every place a card picture is drawn, and which shared behaviours it has. Found by reading each page's code and probing the
running pages with real cards (DOM checks, a click on one picture per surface). Nothing was changed.

Legend: yes = has it, **NO** = missing and should have it, - = does not apply or deliberately left out.

| Surface | Foil ✦ | Foil shimmer | Surge bands | Flip (DFC) | Lightbox | Image version | Shows owned printing |
|---|---|---|---|---|---|---|---|
| Builder: collection tiles (Cards, Gallery) | yes | yes | yes (added today) | yes | yes | yes | yes |
| Builder: deck rows | yes (fixed) | - | yes (fixed) | yes | yes | yes | yes |
| Builder: commander banner / thumb | yes (fixed) | - | yes (fixed) | - | yes | yes | yes |
| Builder: Suggest / Optimize / New cards rows, replace popup | yes (fixed) | - | yes (fixed) | yes | yes | yes | yes |
| Builder: buy popup, synergy tiles | - (mostly unowned) | - | - | yes | yes | yes | - |
| Builder: sample hand | **NO** | **NO** | yes (fixed) | only if known | yes | yes | yes |
| Builder: wizard tiles and fan | - | - | - | tiles no, fan **NO** | - (deliberate) | yes | - |
| Compare report: tiles | yes | yes | yes (fixed; not on double-faced cards) | yes | yes | yes (server side) | yes (fixed today) |
| Compare report: commander, sample hand | **NO** | **NO** | **NO** | - | yes | yes | yes |
| Collection: Browse cards | yes | yes | yes | yes | yes | yes (the /img/ route picks it) | yes |
| Collection: Insights tooltips, fix tiles, commander ideas | - | - | - | - | - (link tiles) | **NO** | - |
| Legalizer | **NO** | **NO** | **NO** | yes (own `lg-flip` button) | yes (its own copy of the glue) | **NO** | **NO** |
| Fastest table kill | **NO** | **NO** | **NO** | yes (own `fk-flip` button) | **NO** (own zoom only) | **NO** | cached search result |
| Commander research: commander tiles | - | - | - | **NO** | **NO** (own zoom only) | **NO** | yes |
| Commander research: deck cards | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** | **NO** (default printing even when owned) |
| Matchups pills, tokens panel | - | - | - | - | - (hover only) | **NO** | - |

## Duplicated code behind the gaps

- Six separate hover-zoom boxes: builder and report `#hover-preview`, `#ins-zoom`, `#lg-zoom`, `#fk-zoom`, `#rs-zoom`.
- Three separate flip buttons (`flip-btn`, `lg-flip`, `fk-flip`) and a flip-by-hand per page.
- Four separate `imgUrl` builders (`scryfallImg`, `cardImg`/`smallImg`, `imgUrl` in fastest, `imgUrl` in research, `muImg`); only two append the image version.
- The Legalizer carries its own lightbox glue (the shared `thumb_lightbox.py` is used by the builder, Browse and the report).
- `money()` is written five times; Commander research's has no thousands separator ($1234.56 vs $1,234.56 elsewhere).

## Causes

1. Foil, finish and surge are properties of the owned printing, but most surfaces receive only a name and a picture id, so they cannot show them.
2. The picture address is built per page, so a fix (image versions, upright landscape cards) has to be repeated in every page.
3. The `/img/` route knows the current version of a picture but only uses it when the page happens to ask for it.

## Done 2026-12-15

1. The `/img/` route uses the version Brewlist last found for a printing when a page does not send one (browser told to check back), so every page shows the current picture. Pages that send the version are unchanged.
2. Foil is resolved from the printing shown (`foilIds`) in the builder, so deck rows, suggestions, the replace popup and the commander banner get the star and the surge bands; the report's tiles get the surge bands (server side).

## Done 2026-12-15 (second pass: steps 3 to 5)

3. New `brewlist/cardpic.py`: one card picture (hover zoom, flip button, foil star/shimmer/surge bands, `/img/` address, click opens the Browse lightbox). Fastest table kill and Commander research now use it, so both gain the lightbox, foil marks and the shared flip. Commander research's deck cards also gain a flip and show their cheapest price in the lightbox. A page-owned zoom box (`#fk-zoom`, `#rs-zoom`, `#lg-zoom`) and flip button (`fk-flip`, `lg-flip`) no longer exist.
4. The Legalizer drops its own lightbox glue and uses `thumb_lightbox.py` through the shared picture; its "Why it is flagged" and "Cheapest ... at (store link)" lines are now `lbMore` and part of the shared `lbExtra`. Its swap button is the builder's round ⇄ button.
5. `brewlist/formatjs.py`: one `esc`, `fmt` and `money` for Collection, Legalizer, Fastest, Research and the lightbox. Commander research now shows $1,234.56 like everywhere else.
6. The lightbox printings list shows a plain foil as the star (Etched and Surge foil keep a word beside the star).
7. New `/collection/finishes` route (foil and surge printing ids) so a page that only knows a picture id can still mark foils.

Done 2026-12-15 (third pass): the sample hand, in the builder and in the compare report, and the report's commander picture show the star on foils and the moving bands on surge foils.

Done 2026-12-15 (fourth pass): the report draws a double-faced surge foil's bands too (over either face; the flip button still sits beside the picture).

Still open: Matchups pills and Insights tooltips stay hover-only on purpose.
