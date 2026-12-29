"""Settings' "Save all my card pictures": every picture of the cards you own and of the cards in saved decks is downloaded into
data/image_cache under the names the /img route reads, both faces of a two-faced card. After one full download new cards are
saved on their own (a collection import, a saved deck); Stop turns that off."""
import io
import json
import os
import sys
import tempfile
import threading

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


from brewlist import picture_store as P

ONE = "11111111-1111-1111-1111-111111111111"
TWO = "22222222-2222-2222-2222-222222222222"     # two-faced
NEW = "33333333-3333-3333-3333-333333333333"
tmp = tempfile.mkdtemp()
cache, state = os.path.join(tmp, "image_cache"), os.path.join(tmp, "picture_save.json")

# ---- which cards ------------------------------------------------------------------------------------------------------
gameplay = {"delver": {"layout": "transform"}, "bolt": {"layout": "normal"}, "fire": {"layout": "split"}}
owned = [("Bolt", ONE)]
decks = [{"commander": {"name": "Delver // Aberration", "scryfall_id": TWO},
          "cards": [{"name": "Bolt", "scryfall_id": ONE}, {"name": "Forest"}],
          "maybeboard": [{"name": "Fire // Ice", "scryfall_id": NEW}]}]
cards = P.wanted(owned, decks, lambda name: (gameplay.get(name.split(" //")[0].lower()) or {}).get("layout", ""))
check("owned cards and saved decks' cards, once each", set(cards) == {ONE, TWO, NEW}, cards)
check("only a card with a real second face gets a back", cards == {ONE: False, TWO: True, NEW: False}, cards)

# ---- the download -----------------------------------------------------------------------------------------------------
asked, answer, versions = [], {"failure": None}, {}
want = {ONE: False, TWO: True}
gate = threading.Event()
gate.set()


def fetch(size, face, sid, version):
    gate.wait(5)
    asked.append((size, face, sid, version))
    if answer["failure"]:
        return b"", "", answer["failure"]
    return b"jpg-" + size.encode(), "image/jpeg", None


def saver():
    return P.PictureSaver(cache_dir=lambda: cache, state_path=lambda: state, gather=lambda: (dict(want), []), fetch=fetch,
                          version_of=lambda sid: versions.get(sid, ""), learn_versions=lambda printings: None)


s = saver()
check("nothing downloads on its own before the button was ever pressed", s.top_up() is False and not asked, asked)
s.start()
s.join(10)
want_files = {("small", "front", ONE), ("normal", "front", ONE), ("large", "front", ONE), ("art_crop", "front", ONE),
              ("small", "front", TWO), ("normal", "front", TWO), ("large", "front", TWO), ("art_crop", "front", TWO),
              ("small", "back", TWO), ("normal", "back", TWO), ("large", "back", TWO)}
check("every size of every card, and the back of the two-faced one", {a[:3] for a in asked} == want_files, asked)
check("saved where /img looks", os.path.isfile(os.path.join(cache, "large", "back", TWO + ".jpg")))
st = s.status()
check("says how far it got", st["done"] == st["total"] == 11 and not st["running"] and st["failed"] == 0, st)
check("a full download turns automatic saving on, and it stays on after a restart", st["auto"] and saver().status()["auto"], st)

asked.clear()
s.start()
s.join(10)
check("a second press downloads nothing again", not asked and s.status()["total"] == 0, asked)

want[NEW] = False
check("a new card is saved on its own", s.top_up() is True)
s.join(10)
check("only the new card", {a[2] for a in asked} == {NEW} and len(asked) == 4, asked)

# a recently changed picture is kept under its version, as the /img route keeps it
asked.clear()
versions[ONE] = "1796805556"
s.start()
s.join(10)
check("a picture with a new version is fetched as that version", {a[3] for a in asked} == {"1796805556"} and len(asked) == 4, asked)
check("and saved under it", os.path.isfile(os.path.join(cache, "small", "front", ONE + "_1796805556.jpg")))
versions.clear()

# ---- Stop -------------------------------------------------------------------------------------------------------------
import shutil
shutil.rmtree(cache)
asked.clear()
gate.clear()
s.start()
for _ in range(200):
    if s.status()["total"]:
        break
    threading.Event().wait(0.01)
check("running while it works", s.status()["running"], s.status())
check("a second press while running starts nothing", s.start() is False)
s.stop()
gate.set()
s.join(10)
st = s.status()
check("Stop ends it early", not st["running"] and st["done"] < st["total"] and st["stopped"], st)
check("Stop turns automatic saving off", not st["auto"], st)

# ---- offline ----------------------------------------------------------------------------------------------------------
shutil.rmtree(cache, ignore_errors=True)
asked.clear()
want.clear()
want.update({f"{i:08d}-0000-0000-0000-000000000000": False for i in range(40)})
s = saver()
s._set_auto(True)
answer["failure"] = 502
s.start()
s.join(10)
st = s.status()
check("gives up when Scryfall can't be reached", len(asked) < 40 and "Scryfall" in st["error"] and not st["running"], (len(asked), st))
check("being offline doesn't change the automatic setting", st["auto"], st)
answer["failure"] = 404      # a picture that simply doesn't exist is counted and passed over
want.clear()
want.update({f"{i:08d}-0000-0000-0000-000000000000": False for i in range(8)})
s.start()
s.join(10)
st = s.status()
check("pictures that don't exist don't stop the rest", st["done"] == 32 and st["failed"] == 32 and not st["error"], st)

# ---- in the app -------------------------------------------------------------------------------------------------------
import logging

import app as A

logging.getLogger("brewlist").handlers = []      # keep the made-up failures out of the real data/app.log
work = tempfile.mkdtemp()
A.IMAGE_CACHE_DIR = os.path.join(work, "image_cache")
A.PICTURE_SAVE_PATH = os.path.join(work, "picture_save.json")
A.PROJECTS_DIR = os.path.join(work, "projects")
A.COLLECTION_PATH = os.path.join(work, "collection.csv")
A.COLLECTION_META_PATH = os.path.join(work, "collection_meta.json")
os.makedirs(A.PROJECTS_DIR)
A.cached_image_version = lambda sid: ""
A.learn_image_versions = lambda printings: None
A.gameplay_data_in_index = lambda: {"delver of secrets": {"layout": "transform"}}
calls = []


class FakeResponse(io.BytesIO):
    headers = {"Content-Type": "image/jpeg"}
    def __enter__(self): return self
    def __exit__(self, *a): return False


def urlopen(req, timeout=None):
    calls.append(req.full_url)
    return FakeResponse(b"jpg")


A.urllib.request.urlopen = urlopen
client = A.app.test_client()
page = client.get("/setup").get_data(as_text=True)
check("Settings has the button", "Save all my card pictures" in page and 'id="pictures-save-btn"' in page)
check("with the Collection page's count, bar and time left", "function jobBar(" in page and ".ph-progress" in page)

csv_text = ("Name,Set code,Collector number,Foil,Quantity,Scryfall ID\n" f"Delver of Secrets,isd,51,normal,1,{TWO}\n")
up = client.post("/collection/upload", data={"manabox_csv": (io.BytesIO(csv_text.encode()), "c.csv")}, content_type="multipart/form-data")
A.PICTURES.join(10)
check("an import before the first download fetches nothing", up.status_code == 200 and not calls, (up.status_code, calls))

started = client.post("/pictures/save")
A.PICTURES.join(10)
status = client.get("/pictures/status").get_json()
check("the button downloads them", started.status_code == 200 and status["done"] == status["total"] == 7 and status["auto"], status)
calls.clear()
got = client.get(f"/img/large/back/{TWO[0]}/{TWO[1]}/{TWO}.jpg")
check("and /img serves them without asking Scryfall", got.status_code == 200 and got.data == b"jpg" and not calls, calls)

saved = client.post("/builder/save", json={"cards": [{"name": "Bolt", "scryfall_id": ONE, "quantity": 1}]})
A.PICTURES.join(10)
check("saving a deck then saves its new cards", saved.status_code == 200 and len(calls) == 4 and all(ONE in c for c in calls), calls)

calls.clear()
client.post("/collection/upload", content_type="multipart/form-data",
            data={"manabox_csv": (io.BytesIO((csv_text + f"Shock,m21,159,normal,1,{NEW}\n").encode()), "c.csv")})
A.PICTURES.join(10)
check("importing a collection then saves its new cards", len(calls) == 4 and all(NEW in c for c in calls), calls)

gate_app = threading.Event()
A.urllib.request.urlopen = lambda req, timeout=None: (gate_app.wait(5), FakeResponse(b"jpg"))[1]
shutil.rmtree(A.IMAGE_CACHE_DIR)
client.post("/pictures/save")
for _ in range(200):
    if A.PICTURES.status()["total"]:
        break
    threading.Event().wait(0.01)
check("Shut Down says pictures are still downloading", any("card pictures" in w for w in A._running_work()), A._running_work())
client.post("/pictures/stop")
gate_app.set()
A.PICTURES.join(10)
check("the Stop button stops it", client.get("/pictures/status").get_json()["stopped"])

print("FAILURES:", ", ".join(failures) if failures else "none")
sys.exit(1 if failures else 0)
