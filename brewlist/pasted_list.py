"""Comparing a deck from its card list, for a deck site Brewlist can't read itself (TappedOut answers a program with a bot
check). The list is pasted into the Decks page, or taken off the page you are looking at by the "Compare this deck" bookmark.
The names are read by brewlist_core.parse_pasted_decklist; here is what the Decks page needs around that."""
from __future__ import annotations

import hashlib
import html

from .brewlist_core import CardEntry, parse_pasted_decklist

MAX_TEXT = 40000        # a deck with every printing written out is a few thousand characters
_SHOWN_UNREAD = 20
_DECK_SECTIONS = ("commander", "mainboard", "companion")


def read_list(text: str, commander: str = "") -> dict:
    """parse_pasted_decklist, with the commander typed beside the list applied to it. "problem" is what to tell the user
    when there is nothing to compare, else ""."""
    got = parse_pasted_decklist(text[:MAX_TEXT])
    got["problem"] = ""
    entries: list[CardEntry] = got["entries"]
    if commander.strip():
        named = parse_pasted_decklist("Commander\n1 " + commander.strip())["entries"]
        if not named:
            got["problem"] = f"No card is called “{commander.strip()[:80]}”. Check the commander's spelling."
            return got
        chosen = named[0]
        listed = next((e for e in entries if e.name == chosen.name and e.section in _DECK_SECTIONS), None)
        if listed and listed.quantity > 1:
            listed.quantity -= 1
            entries.append(chosen)
        elif listed:
            listed.section = "commander"
        else:
            entries.append(chosen)
        got["commander_missing"] = False
    if not entries:
        got["problem"] = "No card names were found in that list. Paste one card a line, like “1 Sol Ring”."
    return got


def is_commander_deck(entries: list[CardEntry]) -> bool:
    """A list has no format written on it: a named commander, or a deck of a commander deck's size, is taken as one."""
    deck = [e for e in entries if e.section in _DECK_SECTIONS]
    return any(e.section == "commander" for e in deck) or 99 <= sum(e.quantity for e in deck) <= 101


def list_key(url: str, name: str, entries: list[CardEntry]) -> str:
    """The saved project a list belongs to, so comparing the same deck again updates its tile: its page, else its name, else
    the cards themselves (two unnamed decks must not overwrite each other)."""
    source = url.strip().lower() or name.strip().lower() or "|".join(sorted(f"{e.quantity} {e.name}" for e in entries))
    return "list-" + hashlib.sha1(source.encode("utf-8")).hexdigest()[:12]


def notice_html(unresolved: list[str], commander_missing: bool) -> str:
    """What the report says about a list it could not fully read."""
    parts = []
    if commander_missing:
        parts.append("<p><strong>No commander was read.</strong> The list has a Commander heading with no name under it "
                     "(a site that shows the commander as a picture copies that way). Type the name in the Commander box "
                     "and compare again.</p>")
    if unresolved:
        lines = "".join(f"<li>{html.escape(line.strip()[:120])}</li>" for line in unresolved[:_SHOWN_UNREAD])
        more = len(unresolved) - _SHOWN_UNREAD
        parts.append(f"<p><strong>{len(unresolved)} line{'s' if len(unresolved) != 1 else ''} of your list "
                     f"{'were' if len(unresolved) != 1 else 'was'} not read as a card</strong>, and "
                     f"{'are' if len(unresolved) != 1 else 'is'} not counted:</p><ul>{lines}</ul>"
                     + (f"<p>and {more} more.</p>" if more > 0 else ""))
    if not parts:
        return ""
    return ('<div class="list-notice" style="margin:12px 16px;padding:10px 16px;border:1px solid var(--accent, #c9a227);'
            'border-radius:10px;font-size:0.9rem;overflow-wrap:anywhere;">' + "".join(parts) + "</div>")


PASTE_CSS = """
.cmp-list[hidden] { display: none; }
.cmp-list { margin-bottom: 10px; }
.cmp-list textarea { display: block; width: 100%; box-sizing: border-box; padding: 12px 14px; border-radius: 8px; border: 1px solid var(--card-border);
  background: var(--bg); color: var(--text); font: inherit; font-size: 0.9rem; line-height: 1.45; resize: vertical; }
.cmp-list-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 8px; margin-top: 8px; }
.cmp-list-fields input { width: 100%; box-sizing: border-box; margin: 0; }
.cmp-switch { margin: 8px 0 0; padding: 0; border: 0; background: none; color: var(--gold); font: inherit; font-size: 0.85rem; cursor: pointer; text-decoration: underline; }
#cmp-list:not([hidden]) + .compare-row .btn { padding: 11px 28px; }
"""

PASTE_HTML = """<div class="cmp-list" id="cmp-list" hidden>
      <textarea id="card_list" name="card_list" rows="10" spellcheck="false" aria-label="Card list" disabled required
        placeholder="One card a line, as a deck site copies or exports it:&#10;Commander&#10;1 Teval, the Balanced Scale&#10;&#10;1 Sol Ring&#10;6 Forest"></textarea>
      <div class="cmp-list-fields">
        <input type="text" id="list_name" name="list_name" placeholder="Deck name (optional)" aria-label="Deck name" maxlength="120" disabled>
        <input type="text" id="list_commander" name="list_commander" placeholder="Commander (optional)" aria-label="Commander" maxlength="120" disabled>
        <input type="url" id="list_url" name="list_url" placeholder="Link to the deck (optional)" aria-label="Link to the deck" maxlength="300" disabled>
      </div>
      <input type="hidden" id="list_id" name="list_id" disabled>
    </div>"""

# bwGrab and bwBookmarkHref are kept free of anything else on the page: the bookmark carries bwGrab's own text, and the tests
# run both on their own.
PASTE_JS = r"""
function bwGrab(doc, loc, picked) {
  var p = loc.pathname.split('/');
  if (/(^|\.)(moxfield|archidekt)\.com$/.test(loc.hostname)) {
    if (p[1] !== 'decks' || !p[2] || /^(personal|public|following|liked|bookmarked|private|new)$/.test(p[2])) return '';
    return '?deck=' + encodeURIComponent(loc.origin + '/decks/' + p[2]);
  }
  function boards() {    // TappedOut's list as it is shown, so signed in or not: a count link per card, the commander a picture
    var rows = doc.querySelectorAll('.board-container a.qty[data-name][data-qty]');
    if (!rows.length) return '';
    var commanders = [], heading = false;
    doc.querySelectorAll('.board-container h3').forEach(function (h) {
      if (!/^\s*Commander/.test(h.textContent)) return;
      heading = true;
      for (var el = h.nextElementSibling; el && el.tagName !== 'H3'; el = el.nextElementSibling) {
        el.querySelectorAll('a[data-name]').forEach(function (a) {
          if (commanders.indexOf(a.getAttribute('data-name')) < 0) commanders.push(a.getAttribute('data-name'));
        });
      }
    });
    var lines = heading ? ['Commander'].concat(commanders.map(function (n) { return '1 ' + n; }), ['']) : [];
    [['main', 'Deck'], ['side', 'Sideboard'], ['maybe', 'Maybeboard']].forEach(function (board) {
      var here = [];
      rows.forEach(function (a) {
        var name = a.getAttribute('data-name');
        if (a.getAttribute('data-board') === board[0] && commanders.indexOf(name) < 0) here.push(a.getAttribute('data-qty') + ' ' + name);
      });
      if (here.length) lines = lines.concat([board[1]], here, ['']);
    });
    return lines.join('\n').trim();
  }
  var text = (picked || '').trim();
  var out = new URLSearchParams();
  var named = text.indexOf('\n') >= 0;           // several lines selected: that is the list
  if (!named) {
    text = boards();
    named = !!text;
    if (!text) {
      var box = doc.getElementById('mtga-textarea');   // TappedOut's export box, which names the deck itself
      text = box ? box.value.trim() : '';
    }
  }
  if (!text) return '';
  if (named) out.set('name', doc.title.split(/ \(| \| | - /)[0]);
  out.set('list', text);
  out.set('url', loc.origin + loc.pathname);
  return '#' + out.toString();
}
// end bwGrab
function bwBookmarkHref(origin) {
  var help = 'Open a deck first, then click this. On a site other than Moxfield, Archidekt or TappedOut, select the card list on the page first.';
  return 'javascript:' + encodeURIComponent('(function(){var grab=' + bwGrab.toString()
    + ';var s=grab(document,location,String(window.getSelection()));if(s){window.open(' + JSON.stringify(origin + '/decks') + '+s)}else{alert(' + JSON.stringify(help) + ')}})()');
}
// end bwBookmarkHref

const cmpList = document.getElementById('cmp-list'), cmpSwitch = document.getElementById('cmp-switch');
const listFields = {};
['card_list', 'list_name', 'list_commander', 'list_url', 'list_id'].forEach((id) => { listFields[id] = document.getElementById(id); });
const linkInput = document.getElementById('moxfield_url');
let listMode = false;
function cmpMode(list) {       // a hidden field is also disabled, so it is neither sent nor required
  listMode = list;
  cmpList.hidden = !list;
  Object.values(listFields).forEach((f) => { f.disabled = !list; });
  linkInput.hidden = list; linkInput.disabled = list;
  cmpSwitch.textContent = list ? 'Use a deck link instead' : 'Paste a card list instead';
}
function cmpFill(values) {
  cmpMode(true);
  Object.keys(listFields).forEach((id) => { listFields[id].value = values[id] || ''; });
}
cmpSwitch.addEventListener('click', () => { cmpMode(!listMode); (listMode ? listFields.card_list : linkInput).focus(); });
listFields.list_name.addEventListener('input', () => { listFields.list_id.value = ''; });   // another name: not that tile any more
// A list handed over by the bookmark, after the # so it never goes to a server until Compare is pressed
function cmpHandedOver() {
  const got = new URLSearchParams(location.hash.slice(1));
  if (!got.get('list')) return false;
  cmpFill({ card_list: got.get('list'), list_name: got.get('name'), list_url: /^https?:\/\//.test(got.get('url') || '') ? got.get('url') : '' });
  history.replaceState(null, '', location.pathname + location.search);
  return true;
}
"""
