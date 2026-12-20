"""The light and dark switch. The app follows the computer's setting until the sun or moon button in a page's header is
pressed; after that this browser keeps the choice. The colours live in each page's own style, under the system query and
under :root[data-theme="light"]; this adds the script that sets the attribute, before the page is drawn, and the button."""
from __future__ import annotations

THEME_HEAD = r"""<style>
.theme-btn { flex:none; width:34px; height:34px; display:inline-grid; place-items:center; padding:0; border-radius:8px; cursor:pointer;
  font:inherit; font-size:1.05rem; line-height:1; background:transparent; color:var(--text); border:1px solid var(--card-border); }
.theme-btn:hover { border-color:var(--accent); color:var(--accent); }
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
