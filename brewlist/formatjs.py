"""The small formatting helpers every page script needs, written once: esc (HTML-escape), fmt (a whole number with separators) and
money (dollars with separators and two decimals: $1,234.56).

FORMAT_JS goes at the top of a page's script, before any code that calls them. Pages that load thumb_lightbox.py get it from there.
Not run through str.format, so its braces are single.

The brewing pot that fills the waits is written once as well: loader_img() for HTML a page writes out, loaderImg() for what its script builds.
"""
from __future__ import annotations

LOADER_SRC = "/static/brew-loader.svg"


def loader_img(size: int = 96, margin: str = "0 auto 10px") -> str:
    return f'<img src="{LOADER_SRC}" alt="" width="{size}" height="{size}" style="display:block;margin:{margin}">'


FORMAT_JS = r"""// ---- formatting helpers shared by the pages (formatjs.py) ----
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (n) => Number(n || 0).toLocaleString();
const loaderImg = (size, margin) => '<img src="/static/brew-loader.svg" alt="" width="' + size + '" height="' + size + '" style="display:block;margin:' + (margin || '0 auto 10px') + '">';
const money = (n) => '$' + Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
"""

# Copy what is in a read-only text box, with the button saying what happened. The saved report has it through its lightbox script, which
# carries FORMAT_JS.
COPY_BOX_JS = r"""function bwCopyBox(box, btn) {
  box.select(); box.setSelectionRange(0, 999999);
  let copied = false;
  try { copied = document.execCommand('copy'); } catch (err) {}
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(box.value).catch(() => {});
  btn.textContent = copied ? 'Copied!' : 'Selected \u2014 press Cmd/Ctrl+C';
  setTimeout(() => { btn.textContent = 'Copy to Clipboard'; }, 1600);
}
"""
FORMAT_JS += COPY_BOX_JS
