"""The small saved files (the card list, the Legalizer's work): read back carefully, written safely."""
import os
import tempfile

from brewlist import card_list, legalizer, legalizer_work
from brewlist.jsonstore import load_wrapped, save_wrapped

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else got)
    if not ok:
        fails.append(name)


def raises(call):
    try:
        call()
    except ValueError as e:
        return str(e)
    return ""


with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "sub", "x.json")
    check("no file is an empty one of the kind asked for", load_wrapped(path, "items", list, "a list") == [] and load_wrapped(path, "decks", dict, "work") == {})
    save_wrapped(path, "items", [{"a": 1}])
    check("what is saved reads back, and no temporary file is left", load_wrapped(path, "items", list, "a list") == [{"a": 1}] and not os.path.exists(path + ".tmp"))
    check("a file holding something else is said so, by the name given", "is not a card list" in raises(lambda: load_wrapped(path, "decks", dict, "a card list")), raises(lambda: load_wrapped(path, "decks", dict, "a card list")))
    open(path, "w").write("{not json")
    check("a file that can't be read is said so", "can't be read" in raises(lambda: load_wrapped(path, "items", list, "a list")))
    check("both modules use it", card_list.load(os.path.join(tmp, "none.json")) == [] and legalizer_work.load(os.path.join(tmp, "none.json")) == {})
check("the Legalizer's saved work uses the Legalizer's own bracket list", legalizer_work.BRACKETS is legalizer.BRACKETS)
print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
