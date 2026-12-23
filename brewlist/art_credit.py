"""The artist and copyright line on cropped card art. A full card picture has both printed on it; a crop (banners, deck tiles,
hub tiles) cuts them off, and Scryfall asks that they be shown wherever a crop is used. One small line in a corner of each
such picture, readable as it is (phones have no hover) and fuller and brighter when the picture is hovered."""
from __future__ import annotations

import html

# Quiet until looked for: small faint text in the theme's own color, edged with the page color so it reads over any picture.
CSS = """
.art-credit.art-credit { position:absolute; right:6px; bottom:4px; left:auto; top:auto; z-index:3; max-width:calc(100% - 12px);
  box-sizing:border-box; margin:0; padding:0 3px; border-radius:5px; background:transparent;
  color:color-mix(in srgb, var(--text, #eee) 62%, transparent);
  text-shadow:0 0 2px var(--bg, #000), 0 0 3px var(--bg, #000), 0 0 5px var(--bg, #000);
  font:400 9px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; letter-spacing:.01em; text-transform:none;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; text-align:right; }
*:hover > .art-credit.art-credit { background:transparent; color:var(--text, #fff); white-space:normal;   /* over older reports' box too */
  text-shadow:0 0 2px var(--bg, #000), 0 0 2px var(--bg, #000), 0 0 3px var(--bg, #000), 0 0 5px var(--bg, #000), 0 0 7px var(--bg, #000); }
.art-credit .ac-more { display:none; }
*:hover > .art-credit .ac-more { display:inline; }
*:hover > .art-credit .ac-less { display:none; }
.deck-art .bracket-badge { left:8px; right:auto; bottom:6px; }
.deck-art > .art-credit.art-credit { max-width:calc(100% - 66px); white-space:normal; }
.commander-slot.commander-banner { padding-bottom:20px; }
"""

# Finds cropped art wherever a page draws it (and again whenever it redraws), then asks this computer for the artists' names.
SCRIPT = r"""
(() => {
  const RE = /art_crop\/front\/\w\/\w\/([0-9a-f-]{36})/;
  const names = {}, asked = new Set();
  let wanted = new Set(), due = false;
  function boxes() {
    const found = [];
    document.querySelectorAll('[style*="art_crop/front/"]:not(body):not(.bw-art-strip)').forEach((el) => {
      const m = RE.exec(el.getAttribute('style'));
      if (m) found.push([el, m[1]]);
    });
    document.querySelectorAll('img[src*="art_crop/front/"]').forEach((img) => {
      const m = RE.exec(img.getAttribute('src')), box = img.closest('.hub-tile') || img.parentElement;
      if (m && box) found.push([box, m[1]]);
    });
    return found;
  }
  function label(box, id) {
    const old = box.querySelector(':scope > .art-credit');
    if (old && old.dataset.art === id) return;
    if (old) old.remove();
    if (!names[id]) { if (!asked.has(id)) wanted.add(id); return; }
    const line = document.createElement('span');
    line.className = 'art-credit';
    line.dataset.art = id;
    line.title = 'Art by ' + names[id] + '. \u2122 & \u00a9 Wizards of the Coast';
    const card = box.getAttribute('data-card');     // a picture that doesn't say which card it is (a launch tile): named on hover
    if (card) line.appendChild(Object.assign(document.createElement('span'), { className: 'ac-more', textContent: card + ' \u00b7 ' }));
    line.append(names[id] + '\u2002');
    for (const [kind, words] of [['ac-less', '\u00a9 WotC'], ['ac-more', '\u2122 & \u00a9 Wizards of the Coast']]) {
      line.appendChild(Object.assign(document.createElement('span'), { className: kind, textContent: words }));
    }
    box.appendChild(line);
  }
  function sweep() {
    due = false;
    boxes().forEach(([box, id]) => label(box, id));
    if (!wanted.size) return;
    const ids = [...wanted].slice(0, 150);
    wanted = new Set();
    ids.forEach((id) => asked.add(id));
    fetch('/art-credits', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ids }) })
      .then((r) => r.json())
      .then((d) => { Object.assign(names, d.credits || {}); soon(); })
      .catch(() => {});            // no app behind the page (a saved report): it carries its own line
  }
  function soon() { if (!due) { due = true; setTimeout(sweep, 60); } }
  // only a change that can put new art on the page is worth a sweep (a card tilting or a tile glowing changes style all the time)
  const artChanged = (r) => (r.type === 'childList' ? r.addedNodes.length > 0 : /art_crop/.test(r.target.getAttribute(r.attributeName) || ''));
  new MutationObserver((records) => { if (records.some(artChanged)) soon(); })
    .observe(document.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: ['style', 'src'] });
  soon();
})();
"""


def line(scryfall_id: str, artist: str) -> str:
    """The same line written into a page, for a report that may be opened without the app."""
    name = html.escape(artist)
    return (f'<span class="art-credit" data-art="{html.escape(scryfall_id)}" title="Art by {name}. &trade; &amp; &copy; Wizards of the Coast">'
            f'{name}&ensp;<span class="ac-less">&copy; WotC</span><span class="ac-more">&trade; &amp; &copy; Wizards of the Coast</span></span>')


def add_art_credit(page: str) -> str:
    """The page with the credit script and its style, if it draws cropped art at all."""
    end = page.rfind("</body>")
    if end < 0 or "art_crop" not in page:
        return page
    return page[:end] + f"<style>{CSS}</style>\n<script>{SCRIPT}</script>\n" + page[end:]
