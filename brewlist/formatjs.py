"""The small formatting helpers every page script needs, written once: esc (HTML-escape), fmt (a whole number with separators) and
money (dollars with separators and two decimals: $1,234.56).

FORMAT_JS goes at the top of a page's script, before any code that calls them. Pages that load thumb_lightbox.py get it from there.
Not run through str.format, so its braces are single.

The brewing pot that fills the waits is written once as well: loader_img() for HTML a page writes out, loaderImg() for what its script builds.
"""
from __future__ import annotations

LOADER_SRC = "/static/brew-loader.svg"


def loader_img(size: int = 96, margin: str = "0 auto 10px") -> str:
    return f'<img src="{LOADER_SRC}" alt="" width="{size}" height="{size}" style="display:block;margin:{margin}">'


def money_text(n) -> str:
    """`money` for what Python writes out."""
    return f"${n:,.2f}"


FORMAT_JS = r"""// ---- formatting helpers shared by the pages (formatjs.py) ----
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (n) => Number(n || 0).toLocaleString();
const loaderImg = (size, margin) => '<img src="/static/brew-loader.svg" alt="" width="' + size + '" height="' + size + '" style="display:block;margin:' + (margin || '0 auto 10px') + '">';
const money = (n) => '$' + Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
"""

# Copy what is in a read-only text box, with the button saying what happened. The saved report has it through its lightbox script, which
# carries FORMAT_JS.
COPY_BOX_JS = r"""function bwCopyBox(box, btn) {
  box.select(); box.setSelectionRange(0, 999999);
  let copied = false;
  try { copied = document.execCommand('copy'); } catch (err) {}
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(box.value).catch(() => {});
  btn.textContent = copied ? 'Copied!' : 'Selected \u2014 press Cmd/Ctrl+C';
  setTimeout(() => { btn.textContent = 'Copy to Clipboard'; }, 1600);
}
"""
FORMAT_JS += COPY_BOX_JS

# Copy some text, wherever the page is served from. The browser's clipboard is only there on a secure page (https, or this computer),
# and the app is often opened from a tablet at a plain http address on the home network; the older copy command still works there
# in most browsers, and when it does not either, the text is put in a box to select and copy by hand. Resolves true when it was
# copied, false when the box was shown instead.
COPY_TEXT_JS = r"""function bwShowText(text, title) {
  let wrap = document.getElementById('bw-copy-modal');
  if (!wrap) {
    const css = document.createElement('style');
    css.textContent = '#bw-copy-modal{position:fixed;inset:0;z-index:9999;display:none;align-items:center;justify-content:center;padding:14px;background:rgba(0,0,0,.6)}'
      + '#bw-copy-modal.show{display:flex}#bw-copy-modal .bw-box{width:min(640px,100%);max-height:100%;display:flex;flex-direction:column;gap:10px;padding:16px;border-radius:12px;'
      + 'background:var(--bg-elevated,#fffaf0);color:var(--text,#2a2218);border:1px solid var(--card-border,#e3d7bd);box-shadow:0 10px 40px rgba(0,0,0,.45)}'
      + '#bw-copy-modal h3{margin:0;font-size:1.05rem}#bw-copy-modal p{margin:0;font-size:.88rem;color:var(--text-dim,#7a6c55)}'
      + '#bw-copy-modal textarea{width:100%;min-height:40vh;resize:vertical;box-sizing:border-box;padding:10px;border-radius:8px;font:13px/1.45 ui-monospace,Menlo,Consolas,monospace;'
      + 'background:var(--bg,#f6f0e4);color:var(--text,#2a2218);border:1px solid var(--card-border,#e3d7bd)}'
      + '#bw-copy-modal .bw-row{display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap}';
    document.head.appendChild(css);
    wrap = document.createElement('div');
    wrap.id = 'bw-copy-modal';
    wrap.innerHTML = '<div class="bw-box" role="dialog" aria-modal="true"><h3></h3>'
      + '<p>This browser would not copy by itself, so the text is here. Press Select all, then Copy in the menu that pops up (or long-press the text).</p>'
      + '<textarea readonly spellcheck="false"></textarea>'
      + '<div class="bw-row"><button type="button" class="btn ghost" data-act="close">Close</button><button type="button" class="btn" data-act="select">Select all</button></div></div>';
    document.body.appendChild(wrap);
    const box = wrap.querySelector('textarea');
    const select = () => { box.focus(); box.select(); box.setSelectionRange(0, box.value.length); };
    wrap.addEventListener('click', (e) => {
      const act = e.target.closest('[data-act]');
      if (e.target === wrap || (act && act.dataset.act === 'close')) wrap.classList.remove('show');
      else if (act) select();
    });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') wrap.classList.remove('show'); });
    wrap.select = select;
  }
  wrap.querySelector('h3').textContent = title || 'Copy this';
  wrap.querySelector('textarea').value = text;
  wrap.classList.add('show');
  wrap.select();
}
function bwCopyText(text, title) {
  const viaOldCommand = () => {
    const t = document.createElement('textarea');
    t.value = text; t.setAttribute('readonly', '');
    t.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;opacity:0';
    document.body.appendChild(t);
    t.focus(); t.select(); t.setSelectionRange(0, text.length);
    let done = false;
    try { done = document.execCommand('copy'); } catch (err) {}
    t.remove();
    return done;
  };
  const byHand = () => { bwShowText(text, title); return false; };
  if (window.isSecureContext && navigator.clipboard && navigator.clipboard.writeText) {
    return navigator.clipboard.writeText(text).then(() => true, () => viaOldCommand() || byHand());
  }
  return Promise.resolve(viaOldCommand() || byHand());
}
"""
FORMAT_JS += COPY_TEXT_JS
