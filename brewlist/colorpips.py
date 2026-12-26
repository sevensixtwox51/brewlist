"""The color gems' behaviour, shared by Collection's Browse cards and Find a commander: a click allows a color, a second
requires it, a third clears it. The Deck Builder works the same way through its own code (app.py).

state = {pips: {W, U, B, R, G: 0 off, 1 allowed, 2 required}, colorless: true/false}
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
}
"""
