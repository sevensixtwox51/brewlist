"""Find a commander hands out its matches a page at a time and says how many there are, so the page can load more."""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
import app as A  # noqa: E402

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


cards = [{"name": f"Commander {i:03}", "id": str(i), "owned": i % 2 == 0} for i in range(100)]
real = A.search_commanders, A.printings.commanders_by_artist, A.painted_commanders, A._owned_print_ids
A.search_commanders = lambda query, owned_ids, limit=24, window="2years": cards[:limit]
A.printings.commanders_by_artist = lambda *a, **k: {}
A.painted_commanders = lambda painted, owned_ids, window: cards[:90]
A._owned_print_ids = lambda: {}
client = A.app.test_client()


def get(extra=""):
    d = client.get("/research/search?q=" + extra).get_json()
    return [c["name"] for c in d["results"]], d.get("total")


try:
    names, total = get()
    check("the first page is 24, and says how many there are", len(names) == 24 and total == 100, (len(names), total))
    names, total = get("&offset=24")
    check("the next page carries on where it stopped", names[:1] == ["Commander 024"] and len(names) == 24, names[:2])
    names, total = get("&offset=96")
    check("the last page is what is left", len(names) == 4 and total == 100, (len(names), total))
    names, total = get("&scope=owned&offset=24")
    check("the count and the pages follow the owned filter", total == 50 and names[:1] == ["Commander 048"], (total, names[:2]))
    names, total = get("ortiz&by=artist&offset=48")
    check("an artist's commanders page too, 48 at a time", total == 90 and len(names) == 42, (total, len(names)))
    names, total = get("&offset=nonsense")
    check("an offset that is not a number starts from the top", names[:1] == ["Commander 000"], names[:1])
    page = client.get("/research").get_data(as_text=True)
    check("the page offers to show more", "not shown" in page)
    # Eight across on a wide window, and fewer only in counts that 24 and 48 fill exactly, so a page of results ends on a full row.
    across = [int(n) for n in re.findall(r"\.rs-results \{[^}]*?repeat\((\d+), minmax\(0, ?1fr\)\)", page)]
    check("the commanders are 8 across", across[:1] == [8], across)
    check("and narrower windows keep rows full", len(across) == 5 and all(24 % n == 0 for n in across) and across == sorted(across, reverse=True), across)
    step = re.search(r"const SHOWN = (\d+);", page)
    check("a filtered list loads whole rows too", step and int(step.group(1)) % 24 == 0, step and step.group(0))
finally:
    A.search_commanders, A.printings.commanders_by_artist, A.painted_commanders, A._owned_print_ids = real

print("FAILURES:", failures or "none")
