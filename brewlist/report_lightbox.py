"""The compare report's card lightbox: the Browse cards one (cardbox.py) through thumb_lightbox.py, so a card clicked in a report is held
in the hand, steps with the arrow keys, shows the printings you own with what each is worth, and the price history.

What this adds is what the report's own tiles tell the lightbox: data-display-name, data-type-line and the price attributes of each
.card tile, and the section (details.bucket) a picture is in. The report is a static page, so it has no other source for them.
REPORT_LIGHTBOX_JS is dropped into the report's own script. It is not run through str.format, so its braces are single.
"""

import json

from .brewlist_core import STORE_DISPLAY_NAMES
from .cardbox import CARDBOX_CSS, CARDBOX_HTML
from .built_decks import BUILT_JS
from .thumb_lightbox import THUMB_LIGHTBOX_JS

REPORT_LIGHTBOX_CSS = CARDBOX_CSS
REPORT_LIGHTBOX_HTML = CARDBOX_HTML

_REPORT_JS = r"""// ---- what the report's tiles tell the lightbox ----
const STORE_NAMES = __STORE_NAMES__;
function lbThumbInfo(img) {
  const tile = img.closest('.card'), id = thumbId(img);
  let name = tile ? tile.dataset.displayName : (img.alt || '');
  if (!name && id) {      // the commander strip in the header: find the same picture on a tile
    for (const t of document.querySelectorAll('.card')) { const i2 = t.querySelector('img.card-thumb'); if (i2 && thumbId(i2) === id) { name = t.dataset.displayName; break; } }
  }
  const info = { name: name || '', id, layout: img.dataset.backFull ? 'transform' : '', type_line: tile ? (tile.dataset.typeLine || '') : '', ownedQty: 0, offer: null, face: img.dataset.showingBack === '1' ? 'back' : 'front' };
  if (tile && tile.classList.contains('owned')) info.ownedQty = Number(tile.dataset.deckQty || tile.dataset.qty) || 0;
  if (tile && tile.classList.contains('missing')) {
    const foil = tile.classList.contains('foil'), p = Number(foil ? tile.dataset.priceFoil : tile.dataset.priceNonfoil), store = foil ? tile.dataset.storeFoil : tile.dataset.storeNonfoil;
    if (p > 0) info.offer = { price: p, store: STORE_NAMES[store] || store };
  }
  return info;
}
function lbScope(img) {     // the cards of this section, in the order shown
  const scope = img.closest('details.bucket') || img.closest('#sample-hand-cards');
  return scope ? [...scope.querySelectorAll('.card:not(.hidden) img.card-thumb, img.sample-hand-thumb')] : [img];
}
function lbClickable() { return true; }
"""

REPORT_LIGHTBOX_JS = (_REPORT_JS + THUMB_LIGHTBOX_JS + BUILT_JS).replace("__STORE_NAMES__", json.dumps(STORE_DISPLAY_NAMES))
