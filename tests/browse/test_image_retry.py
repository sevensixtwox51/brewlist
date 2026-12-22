"""Card pictures: one dropped request to Scryfall doesn't leave a blank tile (it is asked a second time), and a picture that
still can't be had leaves its reason in the log."""
import io
import logging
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


class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


capture = Capture()
log = logging.getLogger("brewlist")
log.handlers = [capture]   # the made-up failures below stay out of the real data/app.log


class FakeResponse(io.BytesIO):
    headers = {"Content-Type": "image/jpeg"}
    def __enter__(self): return self
    def __exit__(self, *a): return False


def answering(*answers):
    """urlopen that gives these answers in turn (an exception is raised); the last one repeats."""
    calls = []

    def urlopen(req, timeout=None):
        answer = answers[min(len(calls), len(answers) - 1)]
        calls.append(req.full_url)
        if isinstance(answer, Exception):
            raise answer
        return FakeResponse(answer)
    return urlopen, calls


dropped = A.urllib.error.URLError("connection reset by peer")
missing = A.urllib.error.HTTPError("u", 404, "Not Found", {}, None)
sid = "98c6c15b-6267-4c5b-a61d-50a49b4cb906"
path = f"/img/art_crop/front/9/8/{sid}.jpg"
real = (A.urllib.request.urlopen, A.IMAGE_CACHE_DIR, A.cached_image_version)


def ask(*answers):
    capture.lines.clear()
    with tempfile.TemporaryDirectory() as tmp:
        A.IMAGE_CACHE_DIR = tmp
        A.urllib.request.urlopen, calls = answering(*answers)
        A.cached_image_version = lambda s: ""
        try:
            resp = A.app.test_client().get(path)
            resp.get_data()
        finally:
            A.urllib.request.urlopen, A.IMAGE_CACHE_DIR, A.cached_image_version = real
    return resp, calls


resp, calls = ask(dropped, b"\xff\xd8 the picture")
check("a picture that fails once is asked for again and served", resp.status_code == 200 and len(calls) == 2, (resp.status_code, len(calls)))
check("...and the log says what the first try ran into", any("connection reset by peer" in x for x in capture.lines), capture.lines)

resp, calls = ask(dropped)
check("one that keeps failing is tried twice, no more", resp.status_code == 502 and len(calls) == 2, (resp.status_code, len(calls)))
check("...and the log says why", any("connection reset by peer" in x and sid in x for x in capture.lines), capture.lines)

resp, calls = ask(missing)
check("a picture Scryfall doesn't have is not asked for twice", resp.status_code == 404 and len(calls) == 1, (resp.status_code, len(calls)))

print("FAILURES:", failures or "none")
