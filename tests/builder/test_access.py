"""The optional password: off by default, and when BREWLIST_PASSWORD is set every page and request needs it, a wrong guess is slowed
and then locked out, and the debug console is never on while other devices can reach the server."""
import os
import tempfile

import app as A
from brewlist import access

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


# --- the pure parts
check("loopback hosts are loopback, 0.0.0.0 and a LAN address are not",
      all(access.is_loopback(h) for h in ("127.0.0.1", "localhost", "::1")) and not access.is_loopback("0.0.0.0") and not access.is_loopback("192.168.1.5"))
check("safe_next keeps local paths", access.safe_next("/decks?x=1") == "/decks?x=1" and access.safe_next(None) == "/")
check("safe_next refuses other sites", all(access.safe_next(t) == "/" for t in ("https://evil.example", "//evil.example", "/\\evil.example", "evil", "/a\nb")))
check("a token matches only its own password and salt", access.cookie_ok(access.token("s", "pw"), "s", "pw") and not access.cookie_ok(access.token("s", "pw"), "s", "other")
      and not access.cookie_ok(access.token("s", "pw"), "t", "pw") and not access.cookie_ok(None, "s", "pw") and not access.cookie_ok("x", "s", ""))
now = [0.0]
th = access.Throttle(clock=lambda: now[0])
for _ in range(access.MAX_FAILS - 1):
    th.fail("a")
check("a few wrong guesses do not lock", not th.locked("a"))
th.fail("a")
check("too many lock that address only", th.locked("a") and not th.locked("b"))
now[0] += access.WINDOW + 1
check("the lock ends once the guesses have aged out", not th.locked("a"))
th.fail("a"); th.clear("a")
check("a right password clears the count", not th.locked("a") and not th._fails.get("a"))

# --- the app, with a temporary data folder so no real salt is made
with tempfile.TemporaryDirectory() as tmp:
    real_dir, real_sleep = A.DATA_DIR, A.time.sleep
    A.DATA_DIR = tmp
    A.time.sleep = lambda s: None
    old = os.environ.pop("BREWLIST_PASSWORD", None)
    try:
        c = A.app.test_client()
        check("with no password everything is open", c.get("/", headers={"Accept": "text/html"}).status_code == 200 and c.get("/legalizer/work").status_code == 200)
        check("/login with no password just goes on", c.get("/login").status_code == 302)
        check("no salt file is made while there is no password", not os.path.exists(os.path.join(tmp, "auth_salt")))

        os.environ["BREWLIST_PASSWORD"] = "correct horse"
        c = A.app.test_client()
        page = c.get("/decks?deck=x", headers={"Accept": "text/html,application/xhtml+xml"})
        check("a page request is sent to the sign-in page, remembering where it was going",
              page.status_code == 302 and page.headers["Location"].startswith("/login?next=%2Fdecks%3Fdeck%3Dx"), page.headers.get("Location"))
        api = c.get("/legalizer/work", headers={"Accept": "*/*"})
        check("a data request without it gets a 401 and nothing", api.status_code == 401 and "decks" not in api.get_data(as_text=True))
        check("a POST without it is refused", c.post("/legalizer/work", json={"url": "https://x", "bracket": "3", "swaps": []}).status_code == 401)
        check("a card picture without it is refused", c.get("/img/small/front/a/b/ab.jpg").status_code in (401, 302))
        check("the shutdown route is behind it too", c.post("/shutdown").status_code == 401)
        check("the sign-in page and the logo are open", c.get("/login").status_code == 200 and c.get("/static/logo.svg").status_code == 200)

        bad = c.post("/login", data={"password": "nope", "next": "/decks"})
        check("a wrong password is refused and says so", bad.status_code == 401 and "isn&#x27;t right" in bad.get_data(as_text=True) or "isn't right" in bad.get_data(as_text=True))
        check("and gives no cookie", "brewlist_auth" not in bad.headers.get("Set-Cookie", ""))
        evil = c.post("/login", data={"password": "correct horse", "next": "https://evil.example"})
        check("the right password goes on to a local page only", evil.status_code == 302 and evil.headers["Location"] == "/", evil.headers.get("Location"))
        check("it sets an http-only cookie", "brewlist_auth=" in evil.headers["Set-Cookie"] and "HttpOnly" in evil.headers["Set-Cookie"])
        check("signed in, pages and data work", c.get("/", headers={"Accept": "text/html"}).status_code == 200 and c.get("/legalizer/work").status_code == 200)
        check("the home page offers Sign out", 'href="/logout"' in c.get("/", headers={"Accept": "text/html"}).get_data(as_text=True))
        out = c.get("/logout")
        check("signing out goes back to the sign-in page", out.status_code == 302 and out.headers["Location"] == "/login")
        check("and the data is shut again", c.get("/legalizer/work").status_code == 401)

        os.environ["BREWLIST_PASSWORD"] = "a different one"
        check("changing the password signs a saved cookie out", A.app.test_client().get("/legalizer/work").status_code == 401)
        c2 = A.app.test_client()
        c2.post("/login", data={"password": "a different one"})
        check("and the new one signs in", c2.get("/legalizer/work").status_code == 200)
        os.environ["BREWLIST_PASSWORD"] = "correct horse"
        check("the old cookie is no good for the new password", c2.get("/legalizer/work").status_code == 401)

        c3 = A.app.test_client()
        for _ in range(access.MAX_FAILS):
            c3.post("/login", data={"password": "wrong"})
        locked = c3.post("/login", data={"password": "correct horse"})
        check("after a run of wrong guesses even the right one is turned away for a while", locked.status_code == 429)
        A._LOGIN_THROTTLE.clear("127.0.0.1")
        salt_path = os.path.join(tmp, "auth_salt")
        check("the salt is kept private to this user", os.path.isfile(salt_path) and oct(os.stat(salt_path).st_mode & 0o777) == "0o600")
    finally:
        A.DATA_DIR, A.time.sleep = real_dir, real_sleep
        os.environ.pop("BREWLIST_PASSWORD", None)
        if old is not None:
            os.environ["BREWLIST_PASSWORD"] = old

# --- the launcher's wait for the server: "sign in first" is an answer too, so the browser still opens
import io
import urllib.error
opened, real_open, real_urlopen = [], A.webbrowser.open, A.urllib.request.urlopen


def refused(url, timeout=None):
    raise urllib.error.HTTPError(url, 401, "Sign in required", {}, io.BytesIO())


A.webbrowser.open, A.urllib.request.urlopen = opened.append, refused
try:
    A._open_browser_when_ready("http://127.0.0.1:5050", timeout=1.0)
finally:
    A.webbrowser.open, A.urllib.request.urlopen = real_open, real_urlopen
check("with a password on, the browser still opens", opened == ["http://127.0.0.1:5050"], opened)

# --- the debug console
src = open(os.path.join(os.path.dirname(A.__file__), "app.py"), encoding="utf-8").read()
check("the debugger follows the host: on only for loopback", "debug=access.is_loopback(host)" in src and "debug=True, use_reloader" not in src)
print("FAILURES:", fails if fails else "none")
