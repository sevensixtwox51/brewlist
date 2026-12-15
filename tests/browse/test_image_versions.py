"""Card pictures: a replaced picture is fetched again (the version Scryfall reports selects the cached file), and a card from a
recent Secret Lair drop is watched for replacement even though the set itself is dated 2019."""
import datetime as dt
import io
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


import app as A
from brewlist import brewlist_core as core

# ---- which printings are looked up for a new picture ----
today = dt.date.today()
NEW, OLD, UNKNOWN, NORMAL_SET = ("1" * 8 + "-1111-1111-1111-" + "1" * 12, "2" * 8 + "-2222-2222-2222-" + "2" * 12,
                                 "3" * 8 + "-3333-3333-3333-" + "3" * 12, "4" * 8 + "-4444-4444-4444-" + "4" * 12)
asked = []
real = (core.sets_data_in_index, core._read_printing_info, core._fetch_image_versions, core._refresh_image_versions_async)
core.sets_data_in_index = lambda *a, **k: {"SLD": {"release_date": "2019-12-02"}, "FDN": {"release_date": (today - dt.timedelta(days=20)).isoformat()}}
core._read_printing_info = lambda: {NEW: {"rel": (today - dt.timedelta(days=15)).isoformat()}, OLD: {"rel": "2022-05-01"}}
core._fetch_image_versions = lambda ids, path, budget=None: asked.extend(ids) or []
core._refresh_image_versions_async = lambda ids, path: None
try:
    with tempfile.TemporaryDirectory() as tmp:
        core.scryfall_image_versions([(NEW, "SLD"), (OLD, "SLD"), (UNKNOWN, "SLD"), (NORMAL_SET, "FDN")], path=os.path.join(tmp, "v.json"))
finally:
    core.sets_data_in_index, core._read_printing_info, core._fetch_image_versions, core._refresh_image_versions_async = real
check("a Secret Lair card released this month is looked up", NEW in asked, asked)
check("an older Secret Lair card is not", OLD not in asked, asked)
check("one whose release date isn't known yet isn't, until it is (the set says 2019)", UNKNOWN not in asked, asked)
check("a card from a recently released set still is", NORMAL_SET in asked, asked)

# ---- the card's own release date is kept, and asked for only when a caller wants it ----
check("a printing cached before dates were kept is fetched again for them", core._printing_info_missing({NEW: {"fn": ""}}, NEW, need_rel=True))
check("...but not otherwise", not core._printing_info_missing({NEW: {"fn": ""}}, NEW))
check("one with its date is complete", not core._printing_info_missing({NEW: {"fn": "", "rel": "2026-11-30"}}, NEW, need_rel=True))

# ---- the picture route: the version selects the cached file ----
class FakeResponse(io.BytesIO):
    headers = {"Content-Type": "image/jpeg"}
    def __enter__(self): return self
    def __exit__(self, *a): return False

urls = []
def fake_urlopen(req, timeout=None):
    urls.append(req.full_url)
    return FakeResponse(b"\xff\xd8 picture for " + req.full_url.encode())

real_open, real_dir = A.urllib.request.urlopen, A.IMAGE_CACHE_DIR
sid = "98c6c15b-6267-4c5b-a61d-50a49b4cb906"
path = f"/img/small/front/9/8/{sid}.jpg"
with tempfile.TemporaryDirectory() as tmp:
    A.IMAGE_CACHE_DIR = tmp
    A.urllib.request.urlopen = fake_urlopen
    real_known = A.cached_image_version
    A.cached_image_version = lambda s: ""   # no version known for it (the real file would say, for this printing)
    try:
        client = A.app.test_client()
        a = client.get(path)
        b = client.get(path + "?1796805556")
        c = client.get(path + "?1796805556&r=1")
        d = client.get(path + "?1799999999")
        e = client.get(path + "?v=1796805556")
        bad = client.get(path + "?12ab")
        files = sorted(os.listdir(os.path.join(tmp, "small", "front")))
    finally:
        A.cached_image_version = real_known
        A.urllib.request.urlopen, A.IMAGE_CACHE_DIR = real_open, real_dir
check("all of them are served", [r.status_code for r in (a, b, c, d, e)] == [200] * 5, [r.status_code for r in (a, b, c, d, e)])
check("each version is a file of its own", files == [f"{sid}.jpg", f"{sid}_1796805556.jpg", f"{sid}_1799999999.jpg"], files)
check("a version is asked of Scryfall too", urls == [f"https://cards.scryfall.io/small/front/9/8/{sid}.jpg", f"https://cards.scryfall.io/small/front/9/8/{sid}.jpg?1796805556", f"https://cards.scryfall.io/small/front/9/8/{sid}.jpg?1799999999"], urls)
check("the address with ?v= and the bare one share a file", e.data == b.data)
check("a bare version served with ?r=1 is the same picture", c.data == b.data)
check("anything else after the ? is not a version", bad.status_code == 200 and len(urls) == 3)

# ---- a page that doesn't send a version still gets the current picture ----
def failing_urlopen(req, timeout=None):
    raise A.urllib.error.URLError("offline")

real_version = A.cached_image_version
with tempfile.TemporaryDirectory() as tmp:
    A.IMAGE_CACHE_DIR = tmp
    A.urllib.request.urlopen = fake_urlopen
    urls.clear()
    try:
        client = A.app.test_client()
        A.cached_image_version = lambda s: ""
        plain_untracked = client.get(path)                      # nothing known: as always, kept for a month
        A.cached_image_version = lambda s: "555"
        plain_tracked = client.get(path)                         # a version is known: that file, checked back on
        explicit = client.get(path + "?555")                     # the page asked for it: kept for a month
        A.cached_image_version = lambda s: "666"
        A.urllib.request.urlopen = failing_urlopen               # the new version can't be fetched (offline)
        fallback = client.get(path)
        files = sorted(os.listdir(os.path.join(tmp, "small", "front")))
    finally:
        A.cached_image_version = real_version
        A.urllib.request.urlopen, A.IMAGE_CACHE_DIR = real_open, real_dir
check("with no version known the plain address is kept for a month", "max-age=2592000" in plain_untracked.headers["Cache-Control"], plain_untracked.headers["Cache-Control"])
check("with one known, the plain address gets that version's file", f"{sid}_555.jpg" in files and urls[-1].endswith("?555"), (files, urls))
check("...and the browser is told to check back", plain_tracked.headers["Cache-Control"] == "no-cache", plain_tracked.headers["Cache-Control"])
check("a page that sent the version still keeps it for a month", "max-age=2592000" in explicit.headers["Cache-Control"], explicit.headers["Cache-Control"])
check("the same picture either way", plain_tracked.data == explicit.data)
check("offline, the picture from before the version was known beats none", fallback.status_code == 200 and fallback.data == plain_untracked.data, fallback.status_code)

# ---- fetching a printing's info keeps its release date (into a file of the test's own, never the real cache) ----
import json
class ScryfallReply(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False
card = {"id": NEW, "border_color": "borderless", "full_art": False, "frame_effects": ["inverted"], "lang": "en", "promo_types": ["sldbonus"], "released_at": "2026-11-30"}
real_path, real_urlopen, real_sleep = core.PRINTING_INFO_PATH, core.urllib.request.urlopen, core.time.sleep if hasattr(core, "time") else None
with tempfile.TemporaryDirectory() as tmp:
    core.PRINTING_INFO_PATH = os.path.join(tmp, "printing_info.json")
    core._printing_info_cache.update(mtime=None, data={})
    core.urllib.request.urlopen = lambda req, timeout=None: ScryfallReply(json.dumps({"data": [card]}).encode())
    try:
        core.ensure_printing_info([NEW])
        stored = json.load(open(core.PRINTING_INFO_PATH))
    finally:
        core.PRINTING_INFO_PATH, core.urllib.request.urlopen = real_path, real_urlopen
        core._printing_info_cache.update(mtime=None, data={})
check("a fetched printing keeps its own release date", stored.get(NEW, {}).get("rel") == "2026-11-30", stored)
# ---- the "check for new card pictures" button: the daily check, now ----
OTHER = "5" * 8 + "-5555-5555-5555-" + "5" * 12
with tempfile.TemporaryDirectory() as tmp:
    vpath = os.path.join(tmp, "v.json")
    json.dump({NEW: {"v": "100", "t": 1}, OTHER: {"v": "200", "t": 1}}, open(vpath, "w"))
    def fake_fetch(ids, path, budget=None):   # Scryfall now reports a new version for NEW and the same one for OTHER
        cache = json.load(open(path))
        cache.update({NEW: {"v": "101", "t": 2}, OTHER: {"v": "200", "t": 2}})
        json.dump(cache, open(path, "w"))
        return []
    real = (core.sets_data_in_index, core._read_printing_info, core._fetch_image_versions)
    core.sets_data_in_index = lambda *a, **k: {"FDN": {"release_date": (today - dt.timedelta(days=20)).isoformat()}}
    core._read_printing_info = lambda: {NEW: {"rel": (today - dt.timedelta(days=15)).isoformat()}}
    core._fetch_image_versions = fake_fetch
    try:
        result = core.check_image_versions([(NEW, "SLD"), (OTHER, "FDN"), (OLD, "SLD")], path=vpath)
        core._fetch_image_versions = lambda ids, path, budget=None: ids   # Scryfall doesn't answer
        offline = core.check_image_versions([(NEW, "SLD")], path=vpath)
    finally:
        core.sets_data_in_index, core._read_printing_info, core._fetch_image_versions = real
check("it looks up the recent printings and no others", result["checked"] == 2, result)
check("it says which pictures Scryfall has replaced", result["changed"] == [NEW], result)
check("it says when Scryfall couldn't be reached", offline == {"checked": 0, "changed": [], "offline": True}, offline)

# the endpoint's words
from brewlist.brewlist_core import OwnedCard, OwnedPrinting
owned = {"endless sands": OwnedCard(total=1, printings=[OwnedPrinting(scryfall_id=NEW, foil=True, etched=False, quantity=1, set_code="SLD")])}
real = (A.COLLECTION_PATH, A.load_collection, A.check_image_versions)
with tempfile.NamedTemporaryFile(suffix=".csv") as fh:
    A.COLLECTION_PATH, A.load_collection = fh.name, lambda path: owned
    try:
        client = A.app.test_client()
        A.check_image_versions = lambda printings: {"checked": 3, "changed": [NEW], "offline": False}
        changed = client.post("/images/check").get_json()
        A.check_image_versions = lambda printings: {"checked": 3, "changed": [], "offline": False}
        same = client.post("/images/check").get_json()
        A.check_image_versions = lambda printings: {"checked": 0, "changed": [], "offline": True}
        down = client.post("/images/check").get_json()
    finally:
        A.COLLECTION_PATH, A.load_collection, A.check_image_versions = real
check("a replaced picture is named", "Checked 3" in changed["text"] and "New picture on Scryfall for 1" in changed["text"] and changed["changed"], changed)
check("nothing new says so", "No new pictures" in same["text"], same)
check("no connection says so", "Couldn't reach Scryfall" in down["text"], down)
print("FAILURES:", failures or "none")
