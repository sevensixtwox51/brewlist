"""An x inside a search box that clears what was typed.

bwClearable(input) wraps the input once and adds the button. The button shows only while the box has text (CSS :placeholder-shown,
so it also follows the page setting .value from code, e.g. a "clear filters" button). The wrapper takes over the input's
layout (flex, width, margins), so the box keeps its place in whatever row or grid it sits in.
"""

CLEARABLE_CSS = """
.clr-wrap { position: relative; display: inline-block; vertical-align: middle; box-sizing: border-box; }
.clr-wrap > input { width: 100% !important; margin: 0 !important; min-width: 0 !important; box-sizing: border-box; padding-right: 30px; }
.clr-x { position: absolute; right: 5px; top: 50%; transform: translateY(-50%); width: 22px; height: 22px; padding: 0; margin: 0; border: 0; border-radius: 50%;
  background: transparent; color: var(--muted, #9aa0a6); font-size: 17px; line-height: 20px; cursor: pointer; display: none; }
.clr-x:hover { color: var(--text, #fff); background: rgba(128,128,128,0.25); }
.clr-wrap > input:not(:placeholder-shown) ~ .clr-x { display: block; }
"""

CLEARABLE_JS = r"""
(function () {
  window.bwClearable = function (input) {
    if (!input || !input.parentNode || input.parentNode.classList.contains('clr-wrap')) return;
    const cs = getComputedStyle(input), wrap = document.createElement('span');
    wrap.className = 'clr-wrap';
    wrap.style.flex = cs.flex; wrap.style.margin = cs.margin; wrap.style.minWidth = cs.minWidth; wrap.style.maxWidth = cs.maxWidth;
    if (cs.width !== 'auto' && cs.display !== 'none') wrap.style.width = cs.width;
    if (!input.placeholder) input.placeholder = ' ';
    const x = document.createElement('button');
    x.type = 'button'; x.className = 'clr-x'; x.setAttribute('aria-label', 'Clear'); x.title = 'Clear'; x.textContent = '×';
    x.addEventListener('mousedown', e => e.preventDefault());
    x.addEventListener('click', () => {
      input.value = '';
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.focus();
    });
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input); wrap.appendChild(x);
  };
})();
"""
