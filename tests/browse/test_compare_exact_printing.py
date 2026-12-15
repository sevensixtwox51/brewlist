"""Compare: a card you own exactly as the deck lists it (same printing, same finish) is the printing the report shows and counts."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


from brewlist.brewlist_core import OwnedCard, OwnedPrinting, select_used_printings

P = lambda sid, foil=False, q=1: OwnedPrinting(scryfall_id=sid, foil=foil, etched=False, quantity=q)
card = OwnedCard(total=4, printings=[P("aaa"), P("bbb"), P("ccc"), P("ddd", True)])

picks, rest = select_used_printings(card, 1, prefer_foil=False, want_id="ccc")
check("the printing the deck names comes first when you own it", picks[0][0].scryfall_id == "ccc", picks)
picks, rest = select_used_printings(card, 1, prefer_foil=False)
check("without a printing to match, the pick is as before (finish, then art)", picks[0][0].scryfall_id in ("aaa", "bbb", "ccc") and not picks[0][0].foil)
picks, rest = select_used_printings(card, 1, prefer_foil=False, want_id="ddd")
check("the right printing in the wrong finish is not an exact match", not picks[0][0].foil, picks)
picks, rest = select_used_printings(card, 1, prefer_foil=False, want_id="zzz")
check("a printing you don't own changes nothing", not picks[0][0].foil)
picks, rest = select_used_printings(card, 2, prefer_foil=False, want_id="ccc")
check("with copies to spare, the exact one is used first and the rest follow", [p.scryfall_id for p, _ in picks][0] == "ccc" and sum(q for _, q in picks) == 2, picks)
picks, rest = select_used_printings(OwnedCard(total=2, printings=[P("aaa", True), P("bbb", True)]), 1, prefer_foil=True, want_id="bbb")
check("a foil the deck lists as foil matches too", picks[0][0].scryfall_id == "bbb", picks)
print("FAILURES:", failures or "none")
