"""The Tokens panel's look and its HTML builder, shared by the builder's Analyze and the compare report's Deck Analysis.
(Commander research draws its store pills with tokenPills too.)

Plain strings so each page can drop them in without escaping braces: TOKENS_CSS goes in a <style>, TOKENS_JS in a <script>
next to the page's own escapeHtml(text) and muImg(scryfallId). tokensHtml(res) turns the /builder/tokens answer (see tokens.py)
into the panel's contents.
"""

TOKENS_CSS = r"""
details.tk-fold > summary { cursor: pointer; list-style: none; font-size: 0.85rem; color: var(--text-dim); padding: 2px 0; }
details.tk-fold > summary::-webkit-details-marker { display: none; }
details.tk-fold > summary::before { content: "\25B8  "; }
details.tk-fold[open] > summary::before { content: "\25BE  "; }
details.tk-fold > summary:hover { color: var(--accent); }
details.tk-fold > .hint { margin-top: 8px; }
.tk-group { margin: 0 0 14px; }
.tk-sub { margin: 0 0 8px; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--text-dim); }
.tk-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 12px; }
.tk-card { min-width: 0; }
.tk-img { display: block; width: 100%; aspect-ratio: 488 / 680; border-radius: 4.75% / 3.5%; background: var(--bg-elevated); border: 1px solid var(--card-border); object-fit: cover; }
.tk-name { margin-top: 5px; font-size: 0.82rem; font-weight: 700; line-height: 1.2; }
.tk-name i { font-style: normal; font-weight: 400; color: var(--text-dim); margin-left: 4px; }
.tk-buy { margin-top: 6px; display: flex; flex-wrap: wrap; gap: 5px; }
.tk-pill { font-size: 0.68rem; padding: 2px 8px; border-radius: 999px; background: var(--bg); border: 1px solid var(--card-border); color: var(--text); text-decoration: none; white-space: nowrap; }
.tk-pill:hover { border-color: var(--accent); color: var(--accent); }
.tk-pill.best { background: color-mix(in srgb, var(--gold) 18%, var(--card-bg)); border-color: var(--gold); color: var(--gold); font-weight: 600; }
.tk-pill.search { border-style: dashed; color: var(--text-dim); }
.tk-by { margin-top: 2px; font-size: 0.72rem; color: var(--text-dim); line-height: 1.3; }
"""

TOKENS_JS = r"""
// Needs the page to provide escapeHtml(text) and muImg(scryfallId).
// Store pills the way the report draws them: the store, its price, cheapest first and highlighted; a store with no price and no exact card page to link (just a search) is a dashed pill.
function tokenPills(links) {
  if (!links || !links.length) return '';
  const short = { TCGplayer: 'TCGP', 'Card Kingdom': 'CK', ManaPool: 'MP', Cardmarket: 'CM' };
  const sorted = links.slice().sort((a, b) => (a.price ? 0 : 1) - (b.price ? 0 : 1) || (a.price || 0) - (b.price || 0));
  return '<div class="tk-buy">' + sorted.map((l, i) => {
    const tip = l.tip || ((l.exact ? l.label + ': this card' : 'Search ' + l.label + ' for this token') + (l.price ? '. The price is the cheapest printing' + (l.exact ? ', which this link opens.' : '.') : '.'));
    return '<a class="tk-pill' + (l.price && i === 0 ? ' best' : '') + (l.exact || l.price ? '' : ' search') + '" href="' + escapeHtml(l.url) + '" target="_blank" rel="noopener noreferrer" title="' + escapeHtml(tip) + '">'
      + (short[l.label] || escapeHtml(l.label)) + (l.price ? ' $' + l.price.toFixed(2) : '') + '</a>';
  }).join('') + '</div>';
}
function tokensHtml(res) {
  const group = (title, list) => {
    if (!list || !list.length) return '';
    return '<div class="tk-group"><div class="tk-sub">' + title + ' (' + list.length + ')</div><div class="tk-grid">' + list.map((t) => {
      const by = t.makers.length > 3 ? t.makers.slice(0, 3).join(', ') + ' and ' + (t.makers.length - 3) + ' more' : t.makers.join(', ');
      const tip = [t.type_line, t.text].filter(Boolean).join('\n') + '\nMade by: ' + t.makers.join(', ');
      return '<div class="tk-card" title="' + escapeHtml(tip) + '"><img class="tk-img" loading="lazy" alt="' + escapeHtml(t.name) + '" src="' + muImg(t.id) + '">'
        + '<div class="tk-name">' + escapeHtml(t.name.split(' // ')[0]) + (t.pt ? '<i>' + escapeHtml(t.pt) + '</i>' : '') + '</div>'
        + '<div class="tk-by">' + escapeHtml(by) + '</div>'
        + tokenPills(t.links)
        + '</div>';
    }).join('') + '</div></div>';
  };
  const total = res.tokens.length + res.emblems.length + res.markers.length;
  const plural = (n, w) => n + ' ' + w + (n === 1 ? '' : 's');
  const parts = [res.tokens.length && plural(res.tokens.length, 'token'), res.emblems.length && plural(res.emblems.length, 'emblem'), res.markers.length && plural(res.markers.length, 'game card')].filter(Boolean);
  let html = total
    ? '<details class="tk-fold"><summary>' + parts.join(', ') + '</summary>'
      + '<div class="hint">Tokens, emblems and game cards the cards in this deck can make, with the cards that make each. Have these on hand at the table.</div>'
      + group('Tokens', res.tokens) + group('Emblems', res.emblems) + group('Game cards', res.markers) + '</details>'
    : '<div class="hint">None of the cards in this deck make tokens.</div>';
  if (res.unchecked && res.unchecked.length) {
    html += '<div class="hint">Could not look up ' + res.unchecked.length + ' card' + (res.unchecked.length === 1 ? '' : 's') + ' (offline, or not found): ' + escapeHtml(res.unchecked.slice(0, 6).join(', ')) + (res.unchecked.length > 6 ? '...' : '') + '. Their tokens are not listed.</div>';
  }
  return html;
}
"""
