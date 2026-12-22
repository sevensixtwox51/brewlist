"""Brewlist as an app on a phone or tablet: the manifest that names it and gives it an icon, the (empty) service worker Chrome wants
to see, and the head of every page that points at them, with an Install button when the browser offers one.

The browser only offers to install a site that is served over https (or from this computer): at a plain http address on the home
network it will not, whatever the page says, and it hides the clipboard from the page as well. The icons are in static/."""
from __future__ import annotations

COLOR = "#14110f"

MANIFEST = {
    "id": "/",
    "name": "Brewlist",
    "short_name": "Brewlist",
    "description": "Commander deck building from the cards you own.",
    "start_url": "/",
    "scope": "/",
    "display": "standalone",
    "background_color": COLOR,
    "theme_color": COLOR,
    "icons": [
        {"src": "/static/app-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "/static/app-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "/static/app-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
    # Chrome's richer install dialog (the app's name and description with pictures) needs at least one screenshot of each shape.
    # These are the README's pictures of made-up sample data, shrunk, never anything from a real collection.
    "screenshots": [
        {"src": "/static/app-shots/wide-builder.png", "sizes": "1280x800", "type": "image/png", "form_factor": "wide", "label": "Build a deck from the cards you own"},
        {"src": "/static/app-shots/wide-suggest.png", "sizes": "1280x800", "type": "image/png", "form_factor": "wide", "label": "Review suggestions one deck role at a time"},
        {"src": "/static/app-shots/wide-analyze.png", "sizes": "1280x800", "type": "image/png", "form_factor": "wide", "label": "Analyze a deck's curve, colors and weak spots"},
        {"src": "/static/app-shots/narrow-matchups.png", "sizes": "733x1000", "type": "image/png", "form_factor": "narrow", "label": "See what a build is weak and strong against"},
    ],
}

# Nothing is kept for later: the app is always the live one. Chrome only treats a site as installable when it has a service worker
# that answers fetches, so this one has the handler and leaves every request to the network.
SERVICE_WORKER = """self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => {});
"""

PUBLIC_PATHS = ("/manifest.webmanifest", "/sw.js")     # the browser asks for these before anyone has signed in

APP_HEAD = r"""<link rel="manifest" href="/manifest.webmanifest">
<meta name="theme-color" content="#14110f">
<link rel="apple-touch-icon" href="/static/app-192.png">
<style>
.install-btn { flex:none; height:34px; padding:0 12px; border-radius:8px; cursor:pointer; font:inherit; font-size:.85rem; background:transparent;
  color:var(--text); border:1px solid var(--card-border); }
.install-btn:hover { border-color:var(--accent); color:var(--accent); }
@media print, (display-mode: standalone) { .install-btn { display:none; } }
</style>
<script>
(function () {
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});   // only there on a secure page
  let offered = null;
  window.addEventListener('beforeinstallprompt', (event) => {
    // The button is for phones and tablets. On a computer the app would only be a window onto this same address, and Chrome
    // already has its own install icon in the address bar, so leave the event alone there.
    if (!matchMedia('(pointer: coarse)').matches) return;
    event.preventDefault();
    offered = event;
    document.querySelectorAll('.install-btn').forEach((b) => { b.hidden = false; });
    if (document.querySelector('.install-btn')) return;
    const bar = document.querySelector('.header-actions');
    if (!bar) return;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'install-btn';
    button.textContent = 'Install app';
    button.title = 'Put Brewlist on this device like an app';
    button.addEventListener('click', async () => {
      if (!offered) return;
      offered.prompt();
      await offered.userChoice.catch(() => {});
      offered = null;
      button.remove();
    });
    bar.insertBefore(button, bar.firstChild);
  });
  window.addEventListener('appinstalled', () => document.querySelectorAll('.install-btn').forEach((b) => b.remove()));
})();
</script>
"""


def add_app_head(page: str) -> str:
    """`page` with the app's links and install button in its head (unchanged if it has no head)."""
    return page.replace("</head>", APP_HEAD + "</head>", 1)
