"""Every page carries the not-affiliated note, with Wizards' Fan Content sentence word for word."""
import app

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else got)
    if not ok:
        fails.append(name)


WORDS = ("Brewlist is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards. "
         "Portions of the materials used are property of Wizards of the Coast. &copy;Wizards of the Coast LLC.")
from brewlist.sitenav import LEGAL_WORDS
check("the words are Wizards' own, unchanged", LEGAL_WORDS == WORDS, LEGAL_WORDS)
client = app.app.test_client()
for path in ("/", "/setup", "/decks", "/builder", "/collection", "/research", "/fastest", "/legalizer"):
    page = client.get(path).get_data(as_text=True)
    check(f"{path} has the note once", page.count(WORDS) == 1, page.count(WORDS))
    check(f"{path} styles it small", ".legal-note {" in page)

with open(app.core.__file__ if hasattr(app, "core") else "brewlist/brewlist_core.py", encoding="utf-8") as f:
    check("the comparison report has it too", "{legal_words}" in f.read())

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
