"""The color gems' look and behaviour, shared by Find a commander and the compare report (Collection has its own copy): a click allows a color, a second
requires it, a third clears it, and the × after the gems clears them all. The Deck Builder works the same way through its own code (app.py).

state = {pips: {W, U, B, R, G: 0 off, 1 allowed, 2 required}, colorless: true/false}
"""

# the × that goes after the gems; bwPipShow shows it while a color is lit
PIP_CLEAR_HTML = '<button type="button" class="pip-clear" title="Clear all colors" aria-label="Clear all colors" style="display:none;">&times;</button>'

# the gems, their × and the Exact colors box beside them
COLOR_PIPS_CSS = r"""
.exact-color-toggle {
  display:flex; align-items:center; gap:5px; font-size:0.8rem; color:var(--text-dim);
  white-space:nowrap; cursor:pointer; user-select:none;
}
.exact-color-toggle input { margin:0; cursor:pointer; }
.exact-color-toggle[hidden] { display:none; }
.color-pips { display:inline-flex; align-items:center; gap:3px; }
.color-pip { width:30px; height:30px; padding:0; border-radius:50%; border:2px solid transparent; background:none; cursor:pointer; opacity:0.45; transition:opacity .12s ease, transform .12s ease, border-color .12s ease; display:flex; align-items:center; justify-content:center; }
.color-pip img { width:24px; height:24px; display:block; }
.color-pip:hover { opacity:0.85; transform:translateY(-1px); }
.color-pip.on { opacity:1; border-color:var(--accent); box-shadow:0 0 10px -2px var(--accent); }
.color-pip.on:not(.must) { border-style:dashed; }
.color-pip.must { border-style:solid; border-width:3px; box-shadow:0 0 12px 0 var(--accent); position:relative; }
.color-pip.must::after { content:"✓"; position:absolute; top:-6px; right:-6px; width:15px; height:15px; border-radius:50%; background:var(--accent); color:var(--bg); font-size:0.62rem; font-weight:700; line-height:15px; text-align:center; }
.color-pip.muted { opacity:0.2; cursor:not-allowed; }
.pip-clear { width:26px; height:26px; margin-left:4px; padding:0; border-radius:50%; border:1px solid var(--card-border); background:transparent; color:var(--text-dim); font-size:1rem; line-height:1; cursor:pointer; flex:none; }
.pip-clear:hover { color:var(--accent); border-color:var(--accent); }
@media (prefers-reduced-motion: reduce) { .color-pip { transition:none; } }
"""

COLOR_PIPS_JS = r"""
// Does a card with this color identity pass? Colorless is a choice of its own, never part of a set of colors.
function bwColorMatch(ci, state, exact) {
  const must = 'WUBRG'.split('').filter((c) => state.pips[c] === 2), allowed = 'WUBRG'.split('').filter((c) => state.pips[c] >= 1);
  if (must.length) return must.every((c) => ci.includes(c)) && ci.every((c) => allowed.includes(c));
  if (allowed.length) {
    if (exact) return (ci.length === allowed.length && allowed.every((c) => ci.includes(c))) || (state.colorless && ci.length === 0);
    if (allowed.length === 1) return ci.includes(allowed[0]) || (state.colorless && ci.length === 0);
    return (ci.length > 0 && ci.every((c) => allowed.includes(c))) || (state.colorless && ci.length === 0);
  }
  return state.colorless ? ci.length === 0 : true;
}
// A gem was clicked. False when the click does nothing (colorless cards have none of a required color).
function bwPipClick(state, c) {
  if (c === 'C') {
    if ('WUBRG'.split('').some((x) => state.pips[x] === 2)) return false;
    state.colorless = !state.colorless;
  } else {
    state.pips[c] = (state.pips[c] + 1) % 3;
    if (state.pips[c] === 2) state.colorless = false;
  }
  return true;
}
// Lights the gems to match the state; "Exact colors" is not used while a color is required.
function bwPipShow(gems, exactBox, state) {
  gems.forEach((b) => {
    const c = b.dataset.c;
    const lit = c === 'C' ? (state.colorless ? 1 : 0) : state.pips[c];
    b.classList.toggle('on', lit === 1); b.classList.toggle('must', lit === 2);
  });
  const required = 'WUBRG'.split('').some((c) => state.pips[c] === 2);
  exactBox.disabled = required;
  exactBox.closest('label').style.opacity = required ? '0.45' : '';
  const clear = gems.length && gems[0].parentElement.querySelector('.pip-clear');
  if (clear) clear.style.display = state.colorless || Object.values(state.pips).some(Boolean) ? '' : 'none';
}
// The ×: every color off.
function bwPipClear(state) {
  Object.keys(state.pips).forEach((c) => { state.pips[c] = 0; });
  state.colorless = false;
}
"""
