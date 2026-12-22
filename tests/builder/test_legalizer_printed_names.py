"""A card printed under another name (Secret Lair's "Kratos' Rage" is Pyrohemia) has to be named that way in the Legalizer: the deck
site lists it by the printed name, so "swap out Pyrohemia" sent its owner looking for a card they could not find."""
import tempfile

import app as A
from brewlist import card_list as cl

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


URL = "https://moxfield.com/decks/abc123"
card = lambda name, sid, kind="Enchantment": {"quantity": 1, "card": {"name": name, "scryfall_id": sid, "type_line": kind}}
DECK = {"name": "Slug", "format": "commander", "publicUrl": URL,
        "commanders": {"Valgavoth, Harrower of Souls": card("Valgavoth, Harrower of Souls", "v-1", "Legendary Creature")},
        "mainboard": {"Pyrohemia": card("Pyrohemia", "kratos-1"), "Sol Ring": card("Sol Ring", "ring-1", "Artifact")}}

real = (A.DATA_DIR, A.fetch_deck, A.ensure_printing_info, A.flavor_names_in_cache)
with tempfile.TemporaryDirectory() as tmp:
    A.DATA_DIR = tmp
    A.fetch_deck = lambda source, deck_id: DECK
    A.ensure_printing_info = lambda ids, **kw: 0
    A.flavor_names_in_cache = lambda: {"kratos-1": "Kratos' Rage"}
    try:
        # a swap saved before printed names were kept, and one for another deck with the same card
        items, _ = cl.add([], [{"name": "Seismic Rupture", "replaces": "Pyrohemia"}], "Slug", URL)
        items, _ = cl.add(items, [{"name": "Seismic Rupture", "replaces": "Pyrohemia"}], "Other", "https://moxfield.com/decks/other")
        cl.save(A._card_list_path(), items)

        client = A.app.test_client()
        got = client.post("/legalizer/load", json={"url": URL}).get_json()
        by = {c["name"]: c for c in got["cards"]}
        check("the loaded deck says what this copy is called", by["Pyrohemia"].get("printed") == "Kratos' Rage", by["Pyrohemia"])
        check("and which printing it is, for its picture", by["Pyrohemia"].get("scryfall_id") == "kratos-1", by["Pyrohemia"])
        check("a card under its own name has no printed name", by["Sol Ring"].get("printed") == "", by["Sol Ring"])

        saved = {x["deck"]: x for x in cl.load(A._card_list_path())}
        check("an entry already on the card list learns the name when its deck is loaded", saved["Slug"].get("replaces_as") == "Kratos' Rage", saved["Slug"])
        check("another deck's entry is left alone", saved["Other"].get("replaces_as") == "", saved["Other"])

        added = client.post("/legalizer/list", json={"action": "add", "cards": [{"name": "Arcane Signet", "replaces": "Pyrohemia", "replaces_as": "Kratos' Rage"}],
                                                     "deck": "Slug", "deck_url": URL}).get_json()
        entry = next((x for x in added.get("items", []) if x["name"] == "Arcane Signet"), {})
        check("a swap added now keeps the printed name", entry.get("replaces_as") == "Kratos' Rage", added)

        page = client.get("/legalizer").get_data(as_text=True)
        check("the page names a card as this deck's copy is printed", "const called = (name)" in page and "esc(called(p.name))" in page)
        check("the card list does too", "x.replaces_as" in page)
    finally:
        A.DATA_DIR, A.fetch_deck, A.ensure_printing_info, A.flavor_names_in_cache = real

print("FAILURES:", fails if fails else "none")
