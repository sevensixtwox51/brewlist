"""The small formatting helpers every page script needs, written once: esc (HTML-escape), fmt (a whole number with separators) and
money (dollars with separators and two decimals: $1,234.56).

FORMAT_JS goes at the top of a page's script, before any code that calls them. Pages that load thumb_lightbox.py get it from there.
Not run through str.format, so its braces are single.
"""

FORMAT_JS = r"""// ---- formatting helpers shared by the pages (formatjs.py) ----
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (n) => Number(n || 0).toLocaleString();
const money = (n) => '$' + Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
"""
