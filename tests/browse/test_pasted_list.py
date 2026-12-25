"""A deck whose site can't be read is compared from its card list: pasted in, or handed over by the bookmarklet. The list
comes in whatever shape the site copies out."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
from brewlist.brewlist_core import parse_pasted_decklist  # noqa: E402

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


def read(text):
    got = parse_pasted_decklist(text)
    return {(e.name, e.section): e.quantity for e in got["entries"]}, got["unresolved"]


# A TappedOut page copied with its links, its headings and its counts (the shape of a real paste)
T = "https://tappedout.net/mtg-decks/x/#"
cards, lost = read(f"""Creature (2)

* [1x]({T}) [Gravecrawler](https://tappedout.net/mtg-card/gravecrawler/)
* [1x]({T}) [Hedron Crab](https://tappedout.net/mtg-card/hedron-crab/)

Land (2)

* [6x]({T}) [Forest](https://tappedout.net/mtg-card/forest/)

Commander (1)

* [1x]({T}) [Teval, the Balanced Scale](https://tappedout.net/mtg-card/teval/)

Sorcery (1)

* [1x]({T}) [Victimize](https://tappedout.net/mtg-card/victimize/)
""")
check("links and bullets are read through", cards.get(("Gravecrawler", "mainboard")) == 1 and cards.get(("Forest", "mainboard")) == 6, cards)
check("the Commander heading marks the commander", cards.get(("Teval, the Balanced Scale", "commander")) == 1, cards)
check("the next heading ends it", cards.get(("Victimize", "mainboard")) == 1, cards)
check("headings are not reported as cards", lost == [], lost)

cards, lost = read("1x Teval, the Balanced Scale *CMDR*\n1x Sol Ring (C21) 263 *F*\n4 Island\n2 Island\nCounterspell\n"
                   "1 Arcane Signet [Ramp] ^Have,#37d67a^\nSB: 1 Negate\n\nSideboard\n1 Duress\nMaybeboard (1)\n1 Opt\n")
check("a *CMDR* mark names the commander", cards.get(("Teval, the Balanced Scale", "commander")) == 1, cards)
check("set, number, foil mark, category and tag are dropped", cards.get(("Sol Ring", "mainboard")) == 1 and cards.get(("Arcane Signet", "mainboard")) == 1, cards)
check("a foil is remembered", [e.is_foil for e in parse_pasted_decklist("1 Sol Ring *F*")["entries"]] == [True])
check("the same card on two lines is one entry", cards.get(("Island", "mainboard")) == 6, cards)
check("a line with no count is one copy", cards.get(("Counterspell", "mainboard")) == 1, cards)
check("sideboard and maybeboard are kept apart", cards.get(("Negate", "sideboard")) == 1 and cards.get(("Duress", "sideboard")) == 1
      and cards.get(("Opt", "maybeboard")) == 1, cards)

cards, lost = read("Commander\n1 Teval, the Balanced Scale\n\n1 Sol Ring\n")
check("a blank line after the commander ends that section", cards.get(("Sol Ring", "mainboard")) == 1
      and cards.get(("Teval, the Balanced Scale", "commander")) == 1, cards)
cards, lost = read("1 Atraxa, Praetors' Voice (2X2) 190 [Commander{top}]\n")
check("Archidekt's commander category counts", cards == {("Atraxa, Praetors' Voice", "commander"): 1}, cards)

full = "Malevolent Hermit // Benevolent Geist"
for form in ("Malevolent Hermit", "Malevolent Hermit // Benevolent Geist", "Malevolent Hermit / Benevolent Geist"):
    cards, lost = read("1 " + form)
    check(f"a double-faced card written '{form}' gets the name a collection uses", cards == {(full, "mainboard"): 1}, (cards, lost))

cards, lost = read("1 Sol Ring\n1 Not A Real Card Anywhere\nTotal price $512.33\n")
check("lines that are no card are reported, not dropped", len(lost) == 2 and cards == {("Sol Ring", "mainboard"): 1}, (cards, lost))

# TappedOut: a "Flip" link after a two-faced card, and the commander shown only as a picture
for form in ("1x Bala Ged Recovery Flip", "* [1x](https://t/#) [Bala Ged Recovery](https://t/a/)  [Flip](https://t/b/)"):
    cards, lost = read(form)
    check("the Flip link is not part of the name", list(cards) == [("Bala Ged Recovery // Bala Ged Sanctuary", "mainboard")] and lost == [], (cards, lost))
got = parse_pasted_decklist("Commander (1)\nSorcery (1)\n1x Victimize\n")
check("a Commander heading with no name under it is said, not guessed", got.get("commander_missing") is True, got.get("commander_missing"))
got = parse_pasted_decklist("Commander (1)\n![Teval, the Balanced Scale](https://t/teval.jpg)\nSorcery (1)\n1x Victimize\n")
check("a commander picture that carries its name is read", [(e.name, e.section) for e in got["entries"]][0] == ("Teval, the Balanced Scale", "commander")
      and got.get("commander_missing") is False, [(e.name, e.section) for e in got["entries"]])
cards, lost = read("1 teval the balanced scale\n1 urzas saga\n")
check("a name from a web address, without its punctuation, is still found", ("Teval, the Balanced Scale", "mainboard") in cards
      and ("Urza's Saga", "mainboard") in cards, (cards, lost))

# A deck site's own export: a two-line header that names the deck
got = parse_pasted_decklist("About\nName Ripples of Undeath\n\nCommander\n1x Teval, the Balanced Scale (TDC) 8\n\nDeck\n1x Victimize (SPG) 23\n")
check("the export's header gives the deck's name and is not reported", got.get("name") == "Ripples of Undeath" and got["unresolved"] == [], (got.get("name"), got["unresolved"]))
check("a card that is just called Name stays a card elsewhere", parse_pasted_decklist("1 Sol Ring").get("name") == "")

# ---- comparing from a list, through the app
import io  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
import types  # noqa: E402

import app as A  # noqa: E402

tmp = tempfile.mkdtemp()
seen = []


class Now:                                    # the job runs before the request returns
    def __init__(self, target=None, args=(), kwargs=None, daemon=None):
        self.run = lambda: target(*args, **(kwargs or {}))

    def start(self):
        self.run()


def fake_compare(entries, owned, **k):
    seen.append({(e.name, e.section): e.quantity for e in entries})
    return ["In collection"], {}, {}


A.PROJECTS_DIR = tmp
A.COLLECTION_PATH = os.path.join(tmp, "collection.csv")
open(A.COLLECTION_PATH, "w").close()
A.load_collection = lambda *a, **k: {}
A.save_store_prefs = lambda stores: None
A.build_comparison = fake_compare
A.render_html = lambda name, url, *a, **k: f"<header><h1>{name}</h1></header><main></main></body>"
A.threading = types.SimpleNamespace(Thread=Now, Lock=threading.Lock)
A.deck_wotc_bracket = lambda entries: ("3", "Upgraded")
client = A.app.test_client()


def compare(**form):
    r = client.post("/compare/start", data=form)
    d = r.get_json()
    page = client.get("/compare/result/" + d["job_id"]).get_data(as_text=True) if d.get("job_id") else ""
    return r.status_code, d, page


def projects():
    return {f[:-5]: json.load(open(os.path.join(tmp, f))) for f in os.listdir(tmp) if f.endswith(".json")}


paste = "Commander\n1 Teval, the Balanced Scale\n\n1 Sol Ring\n99 Forest\nSideboard\n1 Duress\nzzz not a card\n"
code, d, page = compare(card_list=paste, list_name="Ripples", list_url="https://tappedout.net/mtg-decks/ripples/")
check("a pasted list is compared", code == 200 and seen and seen[-1][("Teval, the Balanced Scale", "commander")] == 1 and seen[-1][("Sol Ring", "mainboard")] == 1, (code, d))
check("the sideboard is left out unless asked for", ("Duress", "sideboard") not in seen[-1])
check("the report says which lines were not read", "zzz not a card" in page and page.index("</header>") < page.index("zzz not a card"), page[:300])
saved = projects()
key = next(iter(saved), "")
check("it is saved like any comparison, with its list", len(saved) == 1 and key.startswith("list-") and saved[key]["deck_name"] == "Ripples"
      and saved[key]["list_text"] == paste and saved[key]["deck_url"].endswith("/ripples/") and saved[key]["commander"]["name"].startswith("Teval"), saved)

compare(card_list=paste + "1 Victimize\n", list_name="Ripples", list_url="https://tappedout.net/mtg-decks/ripples/", include_sideboard="on")
check("the same deck again updates its tile", len(projects()) == 1 and ("Duress", "sideboard") in seen[-1], (len(projects()), list(seen[-1])))
compare(card_list="1 Sol Ring\n1 Victimize\n", list_name="Another", list_id=key, list_url="https://tappedout.net/mtg-decks/ripples/")
check("a tile's own list keeps its tile, whatever it is renamed", list(projects()) == [key] and projects()[key]["deck_name"] == "Another", list(projects()))
compare(card_list="1 Sol Ring\n1 Victimize\n", list_id="list-nothing-here", list_commander="Teval, the Balanced Scale")
check("a commander typed in the box is added to the list", seen[-1].get(("Teval, the Balanced Scale", "commander")) == 1, seen[-1])
check("...and names the deck when nothing else does", sorted(p["deck_name"] for p in projects().values()) == ["Another", "Teval, the Balanced Scale"])
compare(card_list="1 Teval, the Balanced Scale\n1 Sol Ring\n", list_commander="teval, the balanced scale", list_name="Third")
check("a commander already in the list is not counted twice", seen[-1] == {("Teval, the Balanced Scale", "commander"): 1, ("Sol Ring", "mainboard"): 1}, seen[-1])
code, d, page = compare(card_list="Commander (1)\n1 Sol Ring\n", list_name="x")
check("a list with no commander under its heading says so", "Commander heading" in compare(card_list="Commander (1)\nSorcery (1)\n1 Victimize\n", list_name="y")[2])
code, d, page = compare(card_list="1 Sol Ring", list_commander="Nobody At All")
check("an unknown commander is refused by name", code == 400 and "Nobody At All" in d["error"], d)
code, d, page = compare(card_list="nothing here\nat all")
check("a list with no cards in it is refused", code == 400 and "card" in d["error"], d)
code, d, page = compare(moxfield_url="https://tappedout.net/mtg-decks/ripples/")
check("a link to another site asks for the list instead", code == 400 and d.get("paste") is True, d)

page = client.get("/decks").get_data(as_text=True)
check("the Decks page has the paste box", 'name="card_list"' in page and "Paste a card list instead" in page)
check("a pasted deck's tile carries its list to load again", 'data-list-id="' in page and "tappedout.net deck" in page and "Pasted list" in page, page.count("data-list-id"))

real = A.fetch_deck
A.fetch_deck = lambda *a: (_ for _ in ()).throw(AssertionError("a pasted deck has no site to ask"))
A.save_project(key, _touch=False, commander=None, list_commander="Teval, the Balanced Scale")
check("its tile's commander comes from the list", client.post("/project/commander", json={"deck_id": key}).get_json()["commander"]["name"].startswith("Teval"))
client.post("/project/bracket", json={"deck_id": key})
check("its bracket is worked out from the list", "bracket" in projects()[key])
A.fetch_deck = real

real_password, A.access.password = A.access.password, lambda: "secret"
check("a list handed over to a signed-out browser is kept through sign-in", "location.hash" in client.get("/login?next=/decks").get_data(as_text=True))
A.access.password = real_password
shutil.rmtree(tmp)

# ---- the bookmarklet: what it takes from the page you are on
from brewlist.pasted_list import PASTE_JS  # noqa: E402

grab = PASTE_JS[PASTE_JS.index("function bwGrab("):PASTE_JS.index("// end bwGrab")]
cases = [
    ["moxfield.com", "/decks/abc123", "", None],
    ["moxfield.com", "/decks/personal", "", None],
    ["tappedout.net", "/mtg-decks/ripples/", "", "About\nName R\n\nDeck\n1x Sol Ring"],
    ["example.com", "/deck", "1 Sol Ring\n1 Opt", None],
    ["example.com", "/deck", "one word", None],
]
script = grab + "const out = " + json.dumps(cases) + """.map(([host, path, picked, box]) => bwGrab(
  { title: 'My Deck (Commander / EDH MTG Deck)', getElementById: (id) => (id === 'mtga-textarea' && box ? { value: box } : null), querySelectorAll: () => [] },
  { hostname: host, pathname: path, origin: 'https://' + host }, picked));
console.log(JSON.stringify(out.map((s) => s && (s[0] === '#' ? Object.fromEntries(new URLSearchParams(s.slice(1))) : s))));"""
if shutil.which("node"):
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    check("on Moxfield it hands over the deck's address, as before", out[0] == "?deck=https%3A%2F%2Fmoxfield.com%2Fdecks%2Fabc123" and out[1] == "", out[:2])
    check("on TappedOut with no visible list it takes the page's export box", out[2] == {"list": "About\nName R\n\nDeck\n1x Sol Ring", "url": "https://tappedout.net/mtg-decks/ripples/"}, out[2])
    check("elsewhere it takes the lines you selected, named after the page", out[3] == {"list": "1 Sol Ring\n1 Opt", "name": "My Deck", "url": "https://example.com/deck"}, out[3])
    check("...and nothing when there is no list to take", out[4] == "", out[4])
    # TappedOut's visible list, which is there without an account: quantity links by board, and the commander as a picture
    page = """const attr = (o) => ({ getAttribute: (k) => o[k], tagName: 'A' });
const rows = [['6', 'Forest', 'main'], ['1', 'Sol Ring', 'main'], ['1', 'Duress', 'side'], ['1', 'Opt', 'maybe'], ['1', 'Island', 'acquire']]
  .map(([q, n, b]) => attr({ 'data-qty': q, 'data-name': n, 'data-board': b }));
const picture = attr({ 'data-name': 'Teval, the Balanced Scale' });
const next = { tagName: 'H3', nextElementSibling: null, querySelectorAll: () => [attr({ 'data-name': 'Victimize' })] };
const block = { tagName: 'DIV', nextElementSibling: next, querySelectorAll: () => [picture, picture] };
const heading = { textContent: 'Commander\u00a0(1)', nextElementSibling: block };
const doc = { title: 'My Deck (Commander / EDH MTG Deck)', getElementById: () => null,
  querySelectorAll: (q) => (q.includes('a.qty') ? rows : q.includes('h3') ? [{ textContent: 'Land (6)' }, heading] : []) };
console.log(new URLSearchParams(bwGrab(doc, { hostname: 'tappedout.net', pathname: '/mtg-decks/r/', origin: 'https://tappedout.net' }, '').slice(1)).get('list'));
console.log('--');
console.log(new URLSearchParams(bwGrab(doc, { hostname: 'tappedout.net', pathname: '/mtg-decks/r/', origin: 'https://tappedout.net' }, '').slice(1)).get('name'));"""
    listed, named = subprocess.run(["node", "-e", grab + page], capture_output=True, text=True, check=True).stdout.strip().split("\n--\n")
    got = parse_pasted_decklist(listed)
    have = {(e.name, e.section): e.quantity for e in got["entries"]}
    check("on TappedOut it reads the visible list: no account needed", have == {("Teval, the Balanced Scale", "commander"): 1, ("Forest", "mainboard"): 6,
          ("Sol Ring", "mainboard"): 1, ("Duress", "sideboard"): 1, ("Opt", "maybeboard"): 1} and not got["unresolved"], (listed, have))
    check("...named after the page", named == "My Deck", named)
else:
    print("skip the bookmarklet checks: node is not installed")

print("FAILURES:", failures or "none")
