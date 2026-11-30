"""The Tokens panel's look and its HTML builder, shared by the builder's Analyze and the compare report's Deck Analysis.

Plain strings so each page can drop them in without escaping braces: TOKENS_CSS goes in a <style>, TOKENS_JS in a <script>
next to the page's own escapeHtml(text) and muImg(scryfallId). tokensHtml(res) turns the /builder/tokens answer (see tokens.py)
into the panel's contents.
"""

TOKENS_CSS = r"""
.tk-group { margin: 0 0 14px; }
.tk-sub { margin: 0 0 8px; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--text-dim); }
.tk-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 12px; }
.tk-card { min-width: 0; }
.tk-img { display: block; width: 100%; aspect-ratio: 488 / 680; border-radius: 4.75% / 3.5%; background: var(--bg-elevated); border: 1px solid var(--card-border); object-fit: cover; }
.tk-name { margin-top: 5px; font-size: 0.82rem; font-weight: 700; line-height: 1.2; }
.tk-name i { font-style: normal; font-weight: 400; color: var(--text-dim); margin-left: 4px; }
.tk-buy { margin-top: 4px; display: flex; flex-wrap: wrap; gap: 2px 10px; font-size: 0.72rem; }
.tk-buy a { color: var(--accent); text-decoration: none; }
.tk-buy a:hover { text-decoration: underline; }
.tk-by { margin-top: 2px; font-size: 0.72rem; color: var(--text-dim); line-height: 1.3; }
"""

TOKENS_JS = r"""
// Needs the page to provide escapeHtml(text) and muImg(scryfallId).
function tokensHtml(res) {
  const group = (title, list) => {
    if (!list || !list.length) return '';
    return '<div class="tk-group"><div class="tk-sub">' + title + ' (' + list.length + ')</div><div class="tk-grid">' + list.map((t) => {
      const by = t.makers.length > 3 ? t.makers.slice(0, 3).join(', ') + ' and ' + (t.makers.length - 3) + ' more' : t.makers.join(', ');
      const tip = [t.type_line, t.text].filter(Boolean).join('\n') + '\nMade by: ' + t.makers.join(', ');
      return '<div class="tk-card" title="' + escapeHtml(tip) + '"><img class="tk-img" loading="lazy" alt="' + escapeHtml(t.name) + '" src="' + muImg(t.id) + '">'
        + '<div class="tk-name">' + escapeHtml(t.name.split(' // ')[0]) + (t.pt ? '<i>' + escapeHtml(t.pt) + '</i>' : '') + '</div>'
        + '<div class="tk-by">' + escapeHtml(by) + '</div>'
        + ((t.links || []).length ? '<div class="tk-buy">' + t.links.map((l) => '<a href="' + escapeHtml(l.url) + '" target="_blank" rel="noopener" title="' + (l.exact ? 'This card at ' : 'Search ') + escapeHtml(l.label) + (l.exact ? '' : ' for it') + (l.price ? '. Price is the cheapest printing' + (l.exact ? ', which this link opens' : '') + '.' : '') + '">' + escapeHtml(l.label) + (l.price ? ' $' + l.price.toFixed(2) : '') + (l.exact ? '' : ' <span aria-hidden="true">&#128269;</span>') + '</a>').join('') + '</div>' : '')
        + '</div>';
    }).join('') + '</div></div>';
  };
  const total = res.tokens.length + res.emblems.length + res.markers.length;
  let html = total
    ? '<div class="hint">Tokens, emblems and game cards the cards in this deck can make, with the cards that make each. Have these on hand at the table.</div>'
      + group('Tokens', res.tokens) + group('Emblems', res.emblems) + group('Game cards', res.markers)
    : '<div class="hint">None of the cards in this deck make tokens.</div>';
  if (res.unchecked && res.unchecked.length) {
    html += '<div class="hint">Could not look up ' + res.unchecked.length + ' card' + (res.unchecked.length === 1 ? '' : 's') + ' (offline, or not found): ' + escapeHtml(res.unchecked.slice(0, 6).join(', ')) + (res.unchecked.length > 6 ? '...' : '') + '. Their tokens are not listed.</div>';
  }
  return html;
}
"""
