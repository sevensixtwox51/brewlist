"""Decks marked Built on the Decks page: their cards are sitting in a real deck, so they aren't free for another one.

A card is taken when the built decks hold as many copies as you own (basic lands are never counted, and the deck being looked
at never counts against itself). taken() is that rule; BUILT_JS labels a taken card "In <deck>" wherever a page shows it, and
wires the builder's "Use cards from built decks" checkbox. The app leaves taken cards out of its suggestions unless that is on.
"""
from __future__ import annotations

import collections

from .brewlist_core import normalize_name


def front(name: str) -> str:
    """A card's name as decks and collections agree on it: the front face, normalized."""
    return normalize_name(name or "").split(" // ")[0]


def deck_cards(project: dict) -> collections.Counter:
    """{front name: copies} a saved deck holds: a brew's own cards and commander; a compared deck's kept card list."""
    cards: collections.Counter = collections.Counter()
    if project.get("type") == "brew":
        for c in project.get("cards") or []:
            cards[front(c.get("name"))] += int(c.get("quantity") or 1)
        if (project.get("commander") or {}).get("name"):
            cards[front(project["commander"]["name"])] += 1
    else:
        for c in project.get("built_cards") or []:
            cards[front(c.get("name"))] += int(c.get("quantity") or 1)
    return cards


def label(project: dict) -> str:
    name = (project.get("deck_name") or "").strip()
    if name and name != "Untitled brew":
        return name
    return ((project.get("commander") or {}).get("name") or "a built deck").split(",")[0]


def taken(projects: list[dict], owned: dict, gameplay: dict, exclude: str = "") -> dict[str, list[str]]:
    """{collection name: [built decks holding it]} for every card with no free copy left."""
    used: collections.Counter = collections.Counter()
    where: dict[str, set[str]] = collections.defaultdict(set)
    for project in projects:
        if not project.get("built") or (exclude and project.get("deck_id") == exclude):
            continue
        for name, quantity in deck_cards(project).items():
            used[name] += quantity
            where[name].add(label(project))
    if not used:
        return {}
    out = {}
    for key, card in owned.items():
        name = front(key)
        if name not in used or used[name] < card.total:
            continue
        if "Basic" in ((gameplay.get(key) or {}).get("type_line") or ""):
            continue
        out[key] = sorted(where[name])
    return out


# Not run through str.format, so its braces are single. It carries its own style, so the pages and the compare report share it.
BUILT_JS = r"""// ---- cards sitting in a built deck (built_decks.py) ----
(function () {
  if (window.bwBuiltStarted || location.protocol.indexOf('http') !== 0) return;
  window.bwBuiltStarted = true;
  const norm = (n) => String(n || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/[\u2018\u2019]/g, "'").replace(/\s+/g, ' ').trim().toLowerCase().split(' // ')[0];
  const pictured = (el) => { const i = el.querySelector('img[data-name]'); return i ? i.dataset.name : ''; };
  const altOf = (el, pick) => { const i = el.querySelector(pick || 'img[alt]'); return i ? i.alt : ''; };
  // every place a card is shown: the element, how to read its name there, where the label goes, and how it sits
  const PLACES = [
    ['.cp[data-cp-name]', (el) => el.dataset.cpName, '.cp-pic', 'over'],
    ['.ins-card[data-name]', (el) => el.dataset.name, '.pic', 'over'],
    ['#br-results .ins-cards .ins-card[data-i]', (el) => altOf(el, '.pic img[alt]'), '.pic', 'over'],
    ['#br-results tr.ins-card', (el) => (el.cells[0].firstChild || {}).textContent || '', 'td', 'line'],
    ['.hl-fc[data-id]', (el) => altOf(el), '.pic', 'over'],
    ['.builder-tile', (el) => (el.querySelector('.name-text') || {}).textContent, '.meta', 'line'],
    ['.deck-row, .suggestion-row', pictured, '.row-name > span:not(.thumb-wrap)', 'line'],
    ['.replace-item', pictured, ':scope > div:last-child > div:first-child', 'line'],
    ['.wz-tile', pictured, '.wz-name', 'line'],
    ['.syn-tile[data-name]', (el) => el.dataset.name, '.syn-name', 'line'],
    ['.card[data-display-name]', (el) => el.dataset.displayName, '.card-name', 'line'],
    ['#br-lb-info', (el) => (el.querySelector('h3') || {}).textContent, 'h3', 'line'],
  ];
  let taken = {}, queued = false;
  function mark() {
    queued = false;
    for (const [selector, nameOf, spot, how] of PLACES) {
      document.querySelectorAll(selector).forEach((el) => {
        const box = el.querySelector(spot);
        if (!box) return;
        let tag = box.querySelector(':scope > .bw-indeck');
        // a label inside the element the name is read from must not be read as part of the name
        const name = String(nameOf(el) || '').replace(tag ? tag.textContent : '', '');
        const where = name ? taken[norm(name)] : null;
        if (!where) { if (tag) tag.remove(); return; }
        const text = 'In ' + where[0] + (where.length > 1 ? ' +' + (where.length - 1) : '');
        if (!tag) { tag = document.createElement('span'); box.appendChild(tag); }
        if (tag.textContent !== text) { tag.className = 'bw-indeck ' + how; tag.textContent = text; tag.title = 'In a built deck: ' + where.join(', '); }
        if (how === 'over') tag.classList.toggle('small', box.clientWidth > 0 && box.clientWidth < 100);   // the Legalizer's thumbnails
      });
    }
  }
  const soon = () => { if (!queued) { queued = true; requestAnimationFrame(mark); } };
  // the deck this page is about, whose own cards don't count
  const own = () => (typeof deckId !== 'undefined' && deckId) || (typeof DECK_ID !== 'undefined' && DECK_ID) || '';
  function load() {
    fetch('/built/taken?deck=' + encodeURIComponent(own())).then((r) => r.json()).then((d) => {
      taken = d.cards || {};
      const box = document.getElementById('bw-use-built');
      if (box) { box.checked = !!d.use_built; box.closest('label').hidden = !d.any_built; }
      mark();
    }).catch(() => {});
  }
  function start() {
    const css = document.createElement('style');
    css.textContent = '.bw-indeck{display:inline-block;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:middle;'
      + 'font:600 .68rem/1.5 system-ui,sans-serif;padding:0 6px;border-radius:999px;border:1px solid color-mix(in srgb,var(--gold) 60%,transparent)}'
      + '.bw-indeck.line{margin-left:6px;color:var(--accent)}'
      + '.bw-indeck.over{position:absolute;left:50%;bottom:26px;transform:translateX(-50%);z-index:2;background:rgba(0,0,0,.82);color:#f4d675;pointer-events:none}'
      + '.bw-indeck.over.small{bottom:2px;font-size:.54rem;padding:0 2px;width:max-content}';
    document.head.appendChild(css);
    new MutationObserver(soon).observe(document.body, { childList: true, subtree: true });
    load();
    const box = document.getElementById('bw-use-built');
    if (box) box.addEventListener('change', () => {
      fetch('/built/use', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ use_built: box.checked }) })
        .then(() => document.dispatchEvent(new Event('bw-use-built'))).catch(() => {});
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else setTimeout(start, 0);
})();
"""
