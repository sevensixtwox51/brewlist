"""The light and dark switch. The app follows the computer's setting until the sun or moon button in a page's header is
pressed; after that this browser keeps the choice. The colours live in each page's own style, under the system query and
under :root[data-theme="light"]; this adds the script that sets the attribute, before the page is drawn, and the button."""
from __future__ import annotations

# The light colours, written once: the app's pages and the saved report both take this block (the report through a format argument,
# so its braces are not doubled here).
LIGHT = (
    ("--bg", "#f6f0e4"), ("--bg-elevated", "#fffaf0"), ("--card-bg", "#fffaf0"), ("--card-border", "#e3d7bd"),
    ("--text", "#2a2218"), ("--text-dim", "#7a6c55"), ("--accent", "#9a6a14"), ("--owned", "#2f8a4a"),
    ("--missing", "#c0392b"), ("--gold", "#e0b04a"), ("--shadow", "0 2px 10px rgba(60,40,10,0.1)"), ("--series-a", "#2f7ea1"),
    ("--scroll-thumb", "#a89677"), ("--scroll-track", "#ece3cf"), ("--tc-ink", "55%"),
)


def _vars(indent: str) -> str:
    return "\n".join(f"{indent}{name}: {value};" for name, value in LIGHT)


# color-scheme and accent-color tell the browser how to draw what it draws itself: checkboxes, dropdown lists, scrollbars
# and number arrows. Without them those stay light and blue whatever the page's own colours are.
LIGHT_CSS = (':root { color-scheme: dark; accent-color: var(--accent); }\n'
             '@media (prefers-color-scheme: light) {\n  :root:not([data-theme="dark"]) {\n    color-scheme: light;\n' + _vars("    ") + "\n  }\n}\n"
             ':root[data-theme="light"] {\n  color-scheme: light;\n' + _vars("  ") + "\n}\n"
             '@media print { :root:root { color-scheme: light; } }\n')

THEME_HEAD = r"""<style>
.theme-btn { flex:none; width:34px; height:34px; display:inline-grid; place-items:center; padding:0; border-radius:8px; cursor:pointer;
  font:inherit; font-size:1.05rem; line-height:1; background:transparent; color:var(--text); border:1px solid var(--card-border); }
.theme-btn:hover { border-color:var(--accent); color:var(--accent); }
.header-actions > .theme-btn, .header-actions > .btn { align-self:stretch; height:auto; min-height:34px; }
@media print { .theme-btn { display:none; } }
</style>
<script>
(function () {
  const root = document.documentElement, key = 'brewlist-theme', system = window.matchMedia('(prefers-color-scheme: light)');
  const apply = () => {
    let saved = null;
    try { saved = localStorage.getItem(key); } catch (e) { /* storage turned off: follow the system */ }
    if (saved === 'light' || saved === 'dark') root.setAttribute('data-theme', saved);
  };
  const now = () => root.getAttribute('data-theme') || (system.matches ? 'light' : 'dark');
  apply();
  document.addEventListener('DOMContentLoaded', () => {
    const bar = document.querySelector('.header-actions');
    if (!bar) return;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'theme-btn';
    const draw = () => {
      const light = now() === 'light', label = light ? 'Switch to dark mode' : 'Switch to light mode';
      button.textContent = light ? '\u263E\uFE0E' : '\u2600\uFE0E';     // shows where a press takes you
      button.title = label;
      button.setAttribute('aria-label', label);
    };
    button.addEventListener('click', () => {
      const next = now() === 'light' ? 'dark' : 'light';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem(key, next); } catch (e) { /* then it lasts until the page is left */ }
      draw();
    });
    system.addEventListener('change', draw);
    window.addEventListener('pageshow', () => { apply(); draw(); });    // coming Back to a page: pick up a change made since
    draw();
    bar.insertBefore(button, bar.firstChild);
  });
})();
</script>
"""


def add_theme(page: str) -> str:
    """`page` with the switch in its head (unchanged if it has no head)."""
    return page.replace("</head>", THEME_HEAD + "</head>", 1)
