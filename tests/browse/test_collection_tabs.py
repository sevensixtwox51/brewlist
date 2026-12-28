"""The Collection tab opens on Browse cards: it is the first of the two views and the one a plain /collection link lands on.
Insights keeps its own address, and what it draws while hidden still has to come out at the right size."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from brewlist import collection_page as P  # noqa: E402

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


body = P.COLLECTION_BODY
source = open(P.__file__, encoding="utf-8").read()
tabs = re.findall(r'<button type="button" data-view="(\w+)"([^>]*)>', body)
check("Browse cards is the first tab", [t[0] for t in tabs] == ["browse", "insights"], tabs)
check("and the one lit up as the page arrives", 'class="on"' in tabs[0][1] and 'class="on"' not in tabs[1][1], tabs)
check("Browse shows and Insights waits, before any script runs", '<div id="insights" hidden>' in body and '<div id="browse">' in body)
check("a plain link lands on Browse, #insights on Insights", "setView(location.hash === '#insights' ? 'insights' : 'browse');" in source)
check("the address says which view it is: #insights, or the plain one for Browse", "v === 'insights' ? '#insights' : location.pathname" in source)
check("the value chart measures the page, not its own hidden box", "tot.clientWidth || brEl('insights').parentElement.clientWidth" in source)
check("with no collection, Browse offers Setup as Insights does", source.count('href="/setup">Go to Setup</a>') == 2)
print("FAILURES:", failures or "none")
