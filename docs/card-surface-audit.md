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
