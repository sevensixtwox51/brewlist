"""The Legalizer remembers the swaps made on a deck, per deck and per bracket, so a later load picks up where it left off."""
import os
import tempfile

import app as A
from brewlist import legalizer_work as lw

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


URL = "https://moxfield.com/decks/abc123"
swap = {"out": "Mox Opal", "inn": "Arcane Signet", "src": "buy", "price": 0.5, "store": "ManaPool", "url": "https://manapool.com/x", "why": ["A Game Changer"]}
d = lw.set_swaps({}, URL, "Krenko deck", "3", [swap])
check("swaps are saved under the deck and the bracket", d[URL]["brackets"]["3"]["swaps"][0]["inn"] == "Arcane Signet" and d[URL]["last"] == "3", d)
d2 = lw.set_swaps(d, URL, "Krenko deck", "4", [{**swap, "inn": "Mind Stone"}])
check("another bracket keeps its own swaps", d2[URL]["brackets"]["3"]["swaps"][0]["inn"] == "Arcane Signet" and d2[URL]["brackets"]["4"]["swaps"][0]["inn"] == "Mind Stone" and d2[URL]["last"] == "4")
d3 = lw.set_swaps(d2, URL, "Krenko deck", "4", [])
check("no swaps forgets that bracket and goes back to the other as the last", "4" not in d3[URL]["brackets"] and d3[URL]["last"] == "3", d3)
check("a deck with no swaps left is forgotten", lw.set_swaps(d3, URL, "x", "3", []) == {})
check("the original is not changed by saving", "4" in d2[URL]["brackets"])
check("a swap with a store link that isn't https keeps no link", lw.clean_swap({**swap, "url": "javascript:alert(1)"})["url"] == "")
check("a swap without a card is dropped", lw.clean_swap({"out": "", "inn": "x"}) is None and lw.clean_swap("x") is None)
try:
    lw.set_swaps({}, URL, "x", "9", [swap]); refused = False
except ValueError:
    refused = True
check("an unknown bracket is refused", refused)

with tempfile.TemporaryDirectory() as tmp:
    real = A.DATA_DIR
    A.DATA_DIR = tmp
    try:
        c = A.app.test_client()
        check("with nothing saved the answer is empty", c.get("/legalizer/work").get_json() == {"decks": {}})
        r = c.post("/legalizer/work", json={"url": URL, "name": "Krenko deck", "bracket": "3", "swaps": [swap]})
        check("a save is accepted", r.status_code == 200 and URL in r.get_json()["decks"], r.get_json())
        check("it is there on the next load", c.get("/legalizer/work").get_json()["decks"][URL]["brackets"]["3"]["swaps"][0]["out"] == "Mox Opal")
        check("a save with no deck link is refused", c.post("/legalizer/work", json={"url": "", "bracket": "3", "swaps": []}).status_code == 400)
        check("a link that isn't https is refused", c.post("/legalizer/work", json={"url": "file:///etc/passwd", "bracket": "3", "swaps": []}).status_code == 400)
        check("an unknown bracket is a 400", c.post("/legalizer/work", json={"url": URL, "bracket": "7", "swaps": [swap]}).status_code == 400)
        c.post("/legalizer/work", json={"url": URL, "name": "Krenko deck", "bracket": "3", "swaps": []})
        check("saving no swaps forgets them", c.get("/legalizer/work").get_json()["decks"] == {})
        path = os.path.join(tmp, "legalizer_work.json")
        with open(path, "w") as f:
            f.write("{oops")
        res = c.post("/legalizer/work", json={"url": URL, "name": "x", "bracket": "3", "swaps": [swap]})
        check("a file that can't be read is left alone, not overwritten", res.status_code == 500 and open(path).read() == "{oops", res.get_json())
    finally:
        A.DATA_DIR = real
print("FAILURES:", fails if fails else "none")
