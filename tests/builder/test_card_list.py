"""The Legalizer's card list: cards picked to obtain, saved, marked off, and exported as lines a store reads."""
import os
import tempfile

import app as A
from brewlist import card_list as cl

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


# -- the list itself
items, new = cl.add([], [{"name": "Sol Ring", "quantity": 1}, {"name": "Arcane Signet", "quantity": 2}], "Krenko", "https://moxfield.com/decks/x")
check("cards are added as still to get, for a deck", new == 2 and all(x["status"] == "need" and x["deck"] == "Krenko" for x in items), items)
ids = {x["name"]: x["id"] for x in items}
items = cl.set_status(items, [ids["Sol Ring"]], "obtained")
again, new2 = cl.add(items, [{"name": "sol ring", "quantity": 1}], "Krenko")
check("adding a card already listed keeps its mark and adds nothing", new2 == 0 and next(x for x in again if x["name"] == "Sol Ring")["status"] == "obtained", again)
more, _ = cl.add(items, [{"name": "Sol Ring", "quantity": 3}], "Krenko")
check("asking for more copies raises the count", next(x for x in more if x["name"] == "Sol Ring")["quantity"] == 3)
other, new3 = cl.add(items, [{"name": "Sol Ring", "quantity": 1}], "Atraxa")
check("the same card for another deck is an entry of its own", new3 == 1 and len(other) == 3)
check("the counts add up the copies by status", cl.counts(other) == {"need": 3, "obtained": 1}, cl.counts(other))
try:
    cl.set_status(items, [], "lost"); refused = False
except ValueError:
    refused = True
check("a status that isn't one of the two is refused", refused)

rep, _ = cl.add([], [{"name": "Arcane Signet", "quantity": 1, "replaces": "Mox Opal"}], "Krenko")
check("an entry remembers the card it replaces", rep[0]["replaces"] == "Mox Opal", rep)
rep2, _ = cl.add(rep, [{"name": "Arcane Signet", "quantity": 1, "replaces": "Chrome Mox"}], "Krenko")
check("adding it again does not change what it replaces", rep2[0]["replaces"] == "Mox Opal")
plain, _ = cl.add([{"id": "a", "name": "Sol Ring", "quantity": 1, "deck": "Krenko", "deck_url": "", "replaces": "", "status": "need", "added": ""}], [{"name": "Sol Ring", "replaces": "Mana Vault"}], "Krenko")
check("a card listed without one picks it up when added as a swap", plain[0]["replaces"] == "Mana Vault")
check("a list saved before this field loads with none", cl.add([], [{"name": "X"}], "")[0][0]["replaces"] == "")

# -- export
text = cl.export_text(cl.shown(other, "need"))
check("an export is one 'quantity name' line each, still to get only", text == "2 Arcane Signet\n1 Sol Ring", text)
check("everything adds the copies of one card across decks", cl.export_text(cl.shown(other, "all")) == "2 Arcane Signet\n2 Sol Ring", cl.export_text(cl.shown(other, "all")))
check("one deck can be exported on its own", cl.export_text(cl.shown(other, "all", "Atraxa")) == "1 Sol Ring")
dfc = [{"name": "Delver of Secrets // Insectile Aberration", "quantity": 1, "deck": "", "status": "need"}, {"name": "Fire // Ice", "quantity": 1, "deck": "", "status": "need"}]
check("a two-faced card is written as its front, a split card whole", cl.export_text(dfc, {"fire // ice"}) == "1 Delver of Secrets\n1 Fire // Ice", cl.export_text(dfc, {"fire // ice"}))
check("pasted lines are read with or without a count and set code",
      cl.parse_lines("2 Sol Ring\n3x Arcane Signet\nCounterspell\n1 Lightning Bolt (2XM) 141\n// comment\n\n") ==
      [{"name": "Sol Ring", "quantity": 2}, {"name": "Arcane Signet", "quantity": 3}, {"name": "Counterspell", "quantity": 1}, {"name": "Lightning Bolt", "quantity": 1}],
      cl.parse_lines("2 Sol Ring\n3x Arcane Signet\nCounterspell\n1 Lightning Bolt (2XM) 141"))

# -- saving
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "card_list.json")
    check("no file is an empty list", cl.load(path) == [])
    cl.save(path, other)
    check("what is saved loads back the same", cl.load(path) == other)
    with open(path, "w") as f:
        f.write("{not json")
    try:
        cl.load(path); unreadable = False
    except ValueError:
        unreadable = True
    check("a file that can't be read is an error, not an empty list", unreadable)
    cl.save(path, [{**other[0], "status": "printed"}, {**other[1], "status": "bought"}, {**other[2], "status": "need"}])
    check("cards marked printed or bought before load as obtained", [x["status"] for x in cl.load(path)] == ["obtained", "obtained", "need"], cl.load(path))

    # -- the routes, on a temporary data folder (never the real one)
    real = A.DATA_DIR
    A.DATA_DIR = tmp
    os.remove(path)
    try:
        client = A.app.test_client()
        post = lambda body: client.post("/legalizer/list", json=body)
        r = post({"action": "add", "cards": [{"name": "Sol Ring", "quantity": 1}, {"name": "No Such Card Anywhere", "quantity": 1}], "deck": "Krenko"}).get_json()
        check("a real card is added and an unknown name is reported", [x["name"] for x in r["items"]] == ["Sol Ring"] and r["unknown"] == ["No Such Card Anywhere"], r)
        r = post({"action": "add", "cards": [{"name": "Talisman of Impulse", "quantity": 1, "replaces": "mox opal"}], "deck": "Krenko"}).get_json()
        check("what it replaces is saved under the card's real name", next(x for x in r["items"] if x["name"] == "Talisman of Impulse")["replaces"] == "Mox Opal", r["items"])
        post({"action": "remove", "ids": [next(x["id"] for x in r["items"] if x["name"] == "Talisman of Impulse")]})
        check("each entry carries what the page needs to draw it", r["items"][0]["scryfall_id"] and "layout" in r["items"][0], r["items"][0])
        r = post({"action": "add", "text": "2 Arcane Signet\nDelver of Secrets", "deck": "Krenko"}).get_json()
        check("a pasted list is added, a two-faced card found by its front", {x["name"] for x in r["items"]} >= {"Arcane Signet", "Delver of Secrets"}, [x["name"] for x in r["items"]])
        bad = post({"action": "add", "cards": [{"name": "Zzzz Nothing"}]})
        check("adding only unknown cards says so and changes nothing", bad.status_code == 400 and len(client.get("/legalizer/list").get_json()["items"]) == 3, bad.get_json())
        sol = next(x for x in r["items"] if x["name"] == "Sol Ring")["id"]
        r = post({"action": "status", "ids": [sol], "status": "obtained"}).get_json()
        check("a card can be marked obtained, and it stays marked on reload", next(x for x in client.get("/legalizer/list").get_json()["items"] if x["id"] == sol)["status"] == "obtained" and r["counts"]["obtained"] == 1, r["counts"])
        ex = client.get("/legalizer/list/export?status=need&deck=*").get_json()
        check("the export leaves out what is already done", "Sol Ring" not in ex["text"] and "2 Arcane Signet" in ex["text"] and "1 Delver of Secrets" in ex["text"], ex)
        check("a status that is not one of them is a 400", post({"action": "status", "ids": [sol], "status": "x"}).status_code == 400 and client.get("/legalizer/list/export?status=zzz").status_code == 400)
        r = post({"action": "quantity", "id": sol, "quantity": 4}).get_json()
        check("the number of copies can change", next(x for x in r["items"] if x["id"] == sol)["quantity"] == 4)
        r = post({"action": "clear", "status": "obtained"}).get_json()
        check("what is done can be cleared in one go", all(x["id"] != sol for x in r["items"]) and len(r["items"]) == 2, r["counts"])
        r = post({"action": "remove", "ids": [x["id"] for x in r["items"]]}).get_json()
        check("entries can be removed", r["items"] == [])
        with open(os.path.join(tmp, "card_list.json"), "w") as f:
            f.write("[1, 2")
        keep = open(os.path.join(tmp, "card_list.json")).read()
        res = post({"action": "add", "cards": [{"name": "Sol Ring"}]})
        check("a list file that can't be read is left alone, not overwritten", res.status_code == 500 and open(os.path.join(tmp, "card_list.json")).read() == keep, res.get_json())
    finally:
        A.DATA_DIR = real
print("FAILURES:", fails if fails else "none")
