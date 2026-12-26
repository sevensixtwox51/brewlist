"""A deck marked Built holds its cards: they are labelled where they show, and Suggest and friends leave them alone."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


import app as A  # noqa: E402
from brewlist import built_decks as B  # noqa: E402

GAMEPLAY = {"sol ring": {"name": "Sol Ring", "type_line": "Artifact"}, "island": {"name": "Island", "type_line": "Basic Land — Island"},
            "arcane signet": {"name": "Arcane Signet", "type_line": "Artifact"}, "sink into stupor // soporific springs": {"name": "Sink into Stupor // Soporific Springs", "type_line": "Instant // Land"},
            "sonic the hedgehog": {"name": "Sonic the Hedgehog", "type_line": "Legendary Creature — Hedgehog"}}
OWNED = {name: SimpleNamespace(total=n) for name, n in {"sol ring": 1, "island": 10, "arcane signet": 2, "sink into stupor // soporific springs": 1, "sonic the hedgehog": 1}.items()}


def brew(deck_id, name, cards, built=True, commander="Sonic the Hedgehog"):
    return {"deck_id": deck_id, "type": "brew", "deck_name": name, "built": built, "commander": {"name": commander} if commander else None,
            "cards": [{"name": n, "quantity": q} for n, q in cards]}


sonic = brew("brew-1", "Sonic", [("Sol Ring", 1), ("Island", 4), ("Arcane Signet", 1), ("Sink into Stupor", 1)])
check("nothing is taken while no deck is built", B.taken([dict(sonic, built=False)], OWNED, GAMEPLAY) == {})
got = B.taken([sonic], OWNED, GAMEPLAY)
check("a card whose only copy is in a built deck is taken", got.get("sol ring") == ["Sonic"], got)
check("so is a two-faced card listed by its front face", got.get("sink into stupor // soporific springs") == ["Sonic"], got)
check("and the commander", got.get("sonic the hedgehog") == ["Sonic"], got)
check("basic lands are never counted", "island" not in got, got)
check("a card with a spare copy is not taken", "arcane signet" not in got, got)
two = B.taken([sonic, brew("brew-2", "Untitled brew", [("Arcane Signet", 1)], commander="Teval, the Balanced Scale")], OWNED, GAMEPLAY)
check("two built decks using both copies take it, and both are named", two.get("arcane signet") == ["Sonic", "Teval"], two)
check("a deck never counts against itself", B.taken([sonic], OWNED, GAMEPLAY, exclude="brew-1") == {})
pasted = {"deck_id": "list-1", "deck_name": "Ripples", "built": True, "built_cards": [{"name": "Sol Ring", "quantity": 1}]}
check("a compared deck counts the card list it kept", B.taken([pasted], OWNED, GAMEPLAY) == {"sol ring": ["Ripples"]})

tmp = tempfile.mkdtemp()
try:
    A.PROJECTS_DIR = os.path.join(tmp, "projects")
    os.makedirs(A.PROJECTS_DIR)
    A.COLLECTION_PATH = os.path.join(tmp, "collection.csv")
    open(A.COLLECTION_PATH, "w").close()
    A.BUILT_PREFS_PATH = os.path.join(tmp, "built_prefs.json")
    A.load_collection = lambda path: OWNED
    A.gameplay_data_in_index = lambda: GAMEPLAY
    for p in (dict(sonic, built=False, updated="2026-01-01T00:00:00"),
              {"deck_id": "list-2", "deck_name": "Pasted", "list_text": "1 Sol Ring\n1 Arcane Signet\n", "updated": "2026-01-02T00:00:00"}):
        with open(os.path.join(A.PROJECTS_DIR, p["deck_id"] + ".json"), "w") as f:
            json.dump(p, f)
    client = A.app.test_client()

    r = client.post("/project/built", json={"deck_id": "brew-1", "built": True})
    saved = A.load_project("brew-1")
    check("the checkbox is saved with the deck", r.status_code == 200 and saved.get("built") is True, (r.status_code, saved.get("built")))
    check("without moving the deck up the list", saved.get("updated") == "2026-01-01T00:00:00", saved.get("updated"))
    check("an unknown deck is refused", client.post("/project/built", json={"deck_id": "nope", "built": True}).status_code == 404)
    r = client.post("/project/built", json={"deck_id": "list-2", "built": True})
    kept = sorted((c["name"], c["quantity"]) for c in A.load_project("list-2").get("built_cards") or [])
    check("a compared deck keeps its card list when marked built", r.status_code == 200 and kept == [("Arcane Signet", 1), ("Sol Ring", 1)], (r.status_code, kept))

    d = client.get("/built/taken").get_json()
    check("the pages are told where each taken card is", d["cards"].get("sol ring") == ["Pasted", "Sonic"] and d["cards"].get("sink into stupor") == ["Sonic"], d)
    check("and that something is built, with suggestions skipping it", d["any_built"] is True and d["use_built"] is False, d)
    d = client.get("/built/taken?deck=brew-1").get_json()
    check("a deck's own page leaves its own cards out", d["cards"].get("sol ring") == ["Pasted"] and "sonic the hedgehog" not in d["cards"], d["cards"])

    out = A._excluded_card_names({"excluded_card_names": ["Opt"]})
    check("Suggest leaves taken cards out, with the ones you said never to suggest", {"opt", "sol ring", "arcane signet"} <= (out or set()), out)
    check("but not the cards of the deck being built", "sonic the hedgehog" not in (A._excluded_card_names({"deck_id": "brew-1"}) or set()))
    client.post("/built/use", json={"use_built": True})
    check("unless you say to use cards from built decks", A._excluded_card_names({}) is None and client.get("/built/taken").get_json()["use_built"] is True)
    client.post("/built/use", json={"use_built": False})

    page = client.get("/decks").get_data(as_text=True)
    tiles = page.split('<li class="deck-tile ')[1:]
    deck_tiles = [t for t in tiles if not t.startswith("new-deck")]
    check("every deck tile has a Built checkbox, ticked for built decks", deck_tiles and all('class="built-box"' in t and " checked" in t.split('class="built-box"')[1].split(">")[0] for t in deck_tiles), deck_tiles[:1])
    check("it sits outside the link, so ticking it doesn't open the deck", all(t.index("</a>") < t.index('class="built-box"') for t in deck_tiles))
    check("the date is on its own small line", all('class="deck-date"' in t for t in deck_tiles), deck_tiles[:1])
    client.post("/project/built", json={"deck_id": "brew-1", "built": False})
    check("unticking frees the cards", client.get("/built/taken").get_json()["cards"].get("sonic the hedgehog") is None)

    for path in ("/decks", "/builder", "/collection", "/research", "/legalizer", "/fastest"):
        text = client.get(path).get_data(as_text=True)
        check(f"{path} carries the built-deck labels once", text.count("window.bwBuiltStarted = true") == 1, text.count("window.bwBuiltStarted = true"))
    check("the builder has the switch for using them", 'id="bw-use-built"' in client.get("/builder").get_data(as_text=True))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

from brewlist.report_lightbox import REPORT_LIGHTBOX_JS  # noqa: E402
check("the compare report carries them too", "window.bwBuiltStarted = true" in REPORT_LIGHTBOX_JS)
# a label only shows where its selector matches something a page really draws
import glob  # noqa: E402
import re  # noqa: E402

markup = "".join(open(f, encoding="utf-8").read() for f in [os.path.join(ROOT, "app.py"), *glob.glob(os.path.join(ROOT, "brewlist", "*.py"))] if not f.endswith("built_decks.py"))
places = B.BUILT_JS.split("const PLACES = [")[1].split("];")[0]
for selector in [m for line in re.findall(r"\['([^']*)',", places) for m in re.findall(r"\.([a-z][a-z-]*)", line)]:
    drawn = re.search(r"""(?:class(?:Name)?\s*=\s*\{?['"`]|class="[^"]* )%s(?![\w-])""" % selector, markup)
    check(f"the pages draw .{selector}", bool(drawn))

node = shutil.which("node")
if node:
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "b.js")
        with open(path, "w") as f:
            f.write(B.BUILT_JS)
        done = subprocess.run([node, "--check", path], capture_output=True, text=True)
    check("the labels' script has no syntax error", done.returncode == 0, done.stderr[:300])

print("FAILURES:", failures or "none")
raise SystemExit(1 if failures else 0)
