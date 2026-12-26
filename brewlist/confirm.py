"""Questions and error messages in the app's own box instead of the browser's.

bwConfirm({title, text, ok}) resolves true for the yes button and false for Cancel, Escape or a click outside. The button is
red, for something that deletes or throws work away; safe: true makes it gold. Cancel has the focus, so a stray Enter does
nothing. bwAlert({title, text}) only tells: one gold OK button.

It looks like the Deck Builder's "Unsaved changes" box and carries its own style, so the pages and the compare report share it.
"""

CONFIRM_JS = r"""function bwConfirm(o) {
  let wrap = document.getElementById('bw-confirm');
  if (!wrap) {
    const css = document.createElement('style');
    css.textContent = '#bw-confirm{position:fixed;inset:0;z-index:10000;display:none;align-items:center;justify-content:center;padding:20px;background:rgba(0,0,0,.6)}'
      + '#bw-confirm.show{display:flex}'
      + '#bw-confirm .bw-ask{width:fit-content;min-width:min(280px,100%);max-width:min(400px,100%);max-height:85vh;display:flex;flex-direction:column;overflow:hidden;text-align:center;'
      + 'background:var(--bg-elevated);color:var(--text);border:1px solid var(--card-border);border-radius:12px;box-shadow:0 10px 40px rgba(0,0,0,.45)}'
      + '#bw-confirm h3{margin:0;padding:14px 18px;border-bottom:1px solid var(--card-border);font-family:var(--serif,Georgia,serif);font-size:1.15rem;font-weight:600;letter-spacing:.01em}'
      + '#bw-confirm .bw-say{padding:16px 18px;overflow-y:auto;font-size:.95rem;line-height:1.45;white-space:pre-line;text-wrap:pretty;overflow-wrap:anywhere}'
      + '#bw-confirm .bw-row{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;padding:12px 18px;border-top:1px solid var(--card-border)}'
      + '#bw-confirm button{cursor:pointer;border-radius:8px;padding:7px 14px;font-family:inherit;font-size:.85rem;font-weight:500;background:transparent;color:var(--text);border:1px solid var(--card-border)}'
      + '#bw-confirm button:hover{color:var(--accent);border-color:var(--accent)}'
      + '#bw-confirm button.bw-yes{color:color-mix(in srgb,var(--missing) 55%,var(--text-dim));border-color:color-mix(in srgb,var(--missing) 45%,var(--card-border))}'
      + '#bw-confirm button.bw-yes:hover{color:var(--missing);border-color:var(--missing)}'
      + '#bw-confirm button.bw-yes.bw-safe{background:var(--gold);color:#241f00;border-color:transparent;font-weight:600}'
      + '#bw-confirm button.bw-yes.bw-safe:hover{color:#241f00;border-color:transparent;filter:brightness(1.08)}'
      + '#bw-confirm button[hidden]{display:none}'
      + '#bw-confirm button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}';
    document.head.appendChild(css);
    wrap = document.createElement('div');
    wrap.id = 'bw-confirm';
    wrap.innerHTML = '<div class="bw-ask" role="alertdialog" aria-modal="true" aria-labelledby="bw-ask-title" aria-describedby="bw-ask-say">'
      + '<h3 id="bw-ask-title"></h3><div class="bw-say" id="bw-ask-say"></div>'
      + '<div class="bw-row"><button type="button" class="bw-no">Cancel</button><button type="button" class="bw-yes"></button></div></div>';
    document.body.appendChild(wrap);
  }
  if (wrap.bwDone) wrap.bwDone(false);   // one question at a time
  const no = wrap.querySelector('.bw-no'), yes = wrap.querySelector('.bw-yes'), before = document.activeElement;
  wrap.querySelector('h3').textContent = o.title;
  wrap.querySelector('.bw-say').textContent = o.text;
  yes.textContent = o.ok;
  yes.classList.toggle('bw-safe', !!o.safe);
  no.hidden = !!o.tell;
  wrap.querySelector('.bw-ask').setAttribute('role', o.safe ? 'dialog' : 'alertdialog');
  return new Promise((resolve) => {
    const done = (answer) => {
      wrap.classList.remove('show');
      wrap.bwDone = null;
      document.removeEventListener('keydown', key, true);
      if (before && before.focus) before.focus();
      resolve(answer);
    };
    const key = (e) => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(false); }
      else if (e.key === 'Tab') { e.preventDefault(); (document.activeElement === no || o.tell ? yes : no).focus(); }
    };
    wrap.bwDone = done;
    // clicks stay in the box, so they don't close whatever the page has open behind it
    wrap.onclick = (e) => { e.stopPropagation(); if (e.target === yes) done(true); else if (e.target === no || e.target === wrap) done(false); };
    document.addEventListener('keydown', key, true);
    wrap.classList.add('show');
    (o.tell ? yes : no).focus();
  });
}
function bwAlert(o) { return bwConfirm({ title: o.title, text: o.text, ok: 'OK', safe: true, tell: true }); }
"""
