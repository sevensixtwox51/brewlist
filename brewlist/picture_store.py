"""Settings' "Save all my card pictures": downloads, ahead of time, the pictures the /img route would otherwise fetch the first
time each card is shown. The files go in data/image_cache under the same names, so nothing else has to change to use them.

The cards are the ones you own and the ones in saved decks. After one full download "auto" is on (data/picture_save.json) and
new cards are saved on their own; Stop turns it off again."""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import uuid

SIZES = ("small", "normal", "large", "art_crop")    # every size a page asks for
BACK_SIZES = ("small", "normal", "large")           # cropped art is only ever shown of the front
FLIP_LAYOUTS = ("transform", "modal_dfc")           # cards with a second picture on the back
WORKERS = 4                                         # half of what the /img route allows, so pages being looked at still load
GIVE_UP_AFTER = 20                                  # failures in a row: offline, or the disk is full
_ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
LOG = logging.getLogger("brewlist")


def path_for(cache_dir: str, size: str, face: str, sid: str, version: str = "") -> str:
    """Where a picture is kept; each image version Scryfall reports is a file of its own."""
    base = os.path.join(cache_dir, size, face, sid)
    return f"{base}_{version}.jpg" if version else f"{base}.jpg"


def write(path: str, data: bytes) -> None:
    """Writes a picture whole or not at all (a page may ask for it at any moment). Raises OSError."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{uuid.uuid4().hex}.tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def deck_cards(project: dict) -> list[dict]:
    """The cards of one saved deck that name a printing: commander, list and maybeboard."""
    cards = [project.get("commander")] + list(project.get("cards") or []) + list(project.get("maybeboard") or [])
    return [c for c in cards if isinstance(c, dict) and c.get("scryfall_id")]


def wanted(owned: list[tuple[str, str]], projects: list[dict], layout_of) -> dict[str, bool]:
    """{printing id: whether it has a back to save too} for (name, id) pairs you own and the cards of saved decks."""
    pairs = list(owned) + [(c.get("name") or "", c["scryfall_id"]) for p in projects for c in deck_cards(p)]
    cards: dict[str, bool] = {}
    for name, sid in pairs:
        # the id becomes part of a file path, and a saved deck's ids came from the browser
        if isinstance(sid, str) and _ID_RE.match(sid) and sid not in cards:
            cards[sid] = layout_of(name) in FLIP_LAYOUTS
    return cards


class PictureSaver:
    """One download at a time, in the background. Everything it depends on is passed in:
    cache_dir(), state_path(): where the pictures and the auto setting are kept;
    gather(): ({id: has a back}, [(id, set code)]);  learn_versions(printings): look up new image versions first;
    version_of(id): the version the pages will ask for;  fetch(size, face, id, version): (bytes, type, failure or None)."""

    def __init__(self, cache_dir, state_path, gather, fetch, version_of, learn_versions):
        self._cache_dir, self._state_path = cache_dir, state_path
        self._gather, self._fetch, self._version_of, self._learn = gather, fetch, version_of, learn_versions
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._again = False
        self._thread = None
        self._job = self._fresh(running=False)

    @staticmethod
    def _fresh(running: bool) -> dict:
        return {"running": running, "done": 0, "total": 0, "failed": 0, "error": "", "stopped": False, "finished": False}

    # ---- the auto setting ----
    def _auto(self) -> bool:
        try:
            with open(self._state_path(), encoding="utf-8") as f:
                return bool(json.load(f).get("auto"))
        except (OSError, ValueError, AttributeError):
            return False

    def _set_auto(self, on: bool) -> None:
        try:
            write(self._state_path(), json.dumps({"auto": bool(on)}).encode())
        except OSError:
            LOG.warning("pictures: couldn't save the automatic setting")

    # ---- what the app calls ----
    def status(self) -> dict:
        with self._lock:
            return dict(self._job, auto=self._auto())

    def start(self) -> bool:
        """Saves whatever is missing. False when a download is already going."""
        with self._lock:
            if self._job["running"]:
                return False
            self._stop.clear()
            self._again = False
            self._job = self._fresh(running=True)
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        return True

    def top_up(self) -> bool:
        """After cards were added: save their pictures, if a full download has been done and not stopped since."""
        with self._lock:
            if not self._auto():
                return False
            if self._job["running"]:
                self._again = True      # look once more when this pass ends: it may have missed the new cards
                return True
            return self.start()

    def stop(self) -> None:
        with self._lock:
            if self._job["running"]:
                self._stop.set()
                self._set_auto(False)

    def join(self, timeout: float | None = None) -> None:
        thread = self._thread
        if thread:
            thread.join(timeout)

    # ---- the work ----
    def _run(self) -> None:
        try:
            while True:
                error = self._pass()
                with self._lock:
                    if self._again and not error and not self._stop.is_set():
                        self._again = False
                        continue
                    self._finish(error)
                    return
        except Exception:  # noqa: BLE001 -- the page must not be left saying "saving" for good
            LOG.exception("pictures: the download failed")
            with self._lock:
                self._finish("Something went wrong. The details are in data/app.log.")

    def _finish(self, error: str) -> None:
        stopped = self._stop.is_set()
        self._job.update(running=False, finished=True, error=error, stopped=stopped)
        if not error and not stopped:
            self._set_auto(True)

    def _missing(self) -> list[tuple[str, str, str, str]]:
        cards, printings = self._gather()
        try:
            self._learn(printings)
        except Exception:  # noqa: BLE001 -- without versions the pictures are still worth saving
            LOG.exception("pictures: couldn't look up image versions")
        cache = self._cache_dir()
        todo = []
        for sid, has_back in cards.items():
            version = self._version_of(sid)
            for face, sizes in (("front", SIZES), ("back", BACK_SIZES if has_back else ())):
                todo += [(size, face, sid, version) for size in sizes if not os.path.isfile(path_for(cache, size, face, sid, version))]
        return todo

    def _pass(self) -> str:
        """Downloads what is missing now; the problem that ended it early, or ""."""
        todo = self._missing()
        cache = self._cache_dir()
        with self._lock:
            self._job["total"] += len(todo)
        items = iter(todo)
        streak, problem = [0], [""]

        def work():
            while not (self._stop.is_set() or problem[0]):
                with self._lock:
                    item = next(items, None)
                if item is None:
                    return
                data, _ctype, failure = self._fetch(*item)
                trouble = "" if not failure or failure == 404 else "Couldn't reach Scryfall. Press the button again to carry on."
                if not failure:
                    try:
                        write(path_for(cache, *item), data)
                    except OSError:
                        failure = trouble = "Couldn't write to data/image_cache. Is the disk full?"
                with self._lock:
                    self._job["done"] += 1
                    if not failure:
                        streak[0] = 0
                        continue
                    self._job["failed"] += 1
                    if trouble:      # a picture that doesn't exist (404) is counted and passed over
                        streak[0] += 1
                        if streak[0] >= GIVE_UP_AFTER:
                            problem[0] = trouble

        threads = [threading.Thread(target=work, daemon=True) for _ in range(WORKERS)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        return problem[0]


# ---- the Settings panel -----------------------------------------------------------------------------------------------
SAVE_PANEL_HTML = """<div class="hint" style="margin-top:14px;margin-bottom:8px;">Brewlist keeps a copy of each picture it shows. This downloads the rest ahead of time, for every card you own and every card in your saved decks: roughly 1 GB for every 4,500 different cards. After one full download, new cards are saved on their own when you import your collection or save a deck.</div>
      <div class="btn-row" style="align-items:stretch;">
        <button type="button" class="btn ghost small" id="pictures-save-btn">&#11015; Save all my card pictures</button>
        <button type="button" class="btn ghost small" id="pictures-stop-btn" style="display:none;">Stop</button>
      </div>
      <div id="pictures-save-status" class="hint" style="margin-top:8px;"></div>"""

# Needs FORMAT_JS and JOB_PROGRESS_JS (fmt, jobBar) on the page first.
SAVE_PANEL_JS = r"""
const saveBtn = document.getElementById('pictures-save-btn');
const stopBtn = document.getElementById('pictures-stop-btn');
const saveStatus = document.getElementById('pictures-save-status');
let picturesTimer = null;
function picturesSaid(s) {
  if (s.error) return s.error;
  let said = '';
  if (s.stopped) said = 'Stopped. What was saved is kept.';
  else if (s.finished && s.failed) said = fmt(s.done - s.failed) + ' pictures saved, ' + fmt(s.failed) + ' couldn\u2019t be fetched.';
  else if (s.finished) said = s.total ? 'Saved ' + fmt(s.total) + ' pictures.' : 'Every picture is already saved.';
  if (s.auto) said += ' New cards are saved on their own.';
  return said.trim();
}
function showPictures(s) {
  clearTimeout(picturesTimer);
  saveBtn.disabled = s.running;
  stopBtn.style.display = s.running ? '' : 'none';
  if (s.running) {
    saveStatus.innerHTML = jobBar('pictures', s.total ? 'Saving card pictures' : 'Looking for pictures to save', s.done, s.total, 'pictures');
    picturesTimer = setTimeout(() => askPictures('/pictures/status'), 1000);
  } else {
    saveStatus.textContent = picturesSaid(s);
  }
}
function askPictures(url, post) {
  fetch(url, post ? { method: 'POST' } : {})
    .then((r) => r.json())
    .then(showPictures)
    .catch(() => { saveBtn.disabled = false; stopBtn.style.display = 'none'; saveStatus.textContent = 'Could not reach the server.'; });
}
saveBtn.addEventListener('click', () => { saveBtn.disabled = true; askPictures('/pictures/save', true); });
stopBtn.addEventListener('click', () => askPictures('/pictures/stop', true));
askPictures('/pictures/status');
"""
