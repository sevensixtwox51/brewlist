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

# a collection whose copy of a replacement is a renamed printing
OWNED = ("Name,Set code,Set name,Collector number,Foil,Rarity,Quantity,Scryfall ID\n"
         "Seismic Rupture,SLD,Secret Lair Drop,1,normal,uncommon,1,quake-1\n"
         "Arcane Signet,CMR,Commander Legends,297,normal,common,1,signet-1\n")

real = (A.DATA_DIR, A.fetch_deck, A.ensure_printing_info, A.flavor_names_in_cache, A.COLLECTION_PATH, A.replacement_options)
with tempfile.TemporaryDirectory() as tmp:
    A.DATA_DIR = tmp
    A.fetch_deck = lambda source, deck_id: DECK
    A.ensure_printing_info = lambda ids, **kw: 0
    A.flavor_names_in_cache = lambda: {"kratos-1": "Kratos' Rage", "quake-1": "The Big One"}
    A.COLLECTION_PATH = f"{tmp}/collection.csv"
    with open(A.COLLECTION_PATH, "w", encoding="utf-8") as f:
        f.write(OWNED)
    offer = lambda name, sid: {"name": name, "scryfall_id": sid}
    A.replacement_options = lambda *a, **kw: {"owned": [offer("Seismic Rupture", "quake-1"), offer("Arcane Signet", "signet-1")], "buy": []}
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

        # your own copies, offered as replacements
        check("a loaded deck comes with the names your own cards are printed with", got.get("yours", {}).get("Seismic Rupture") == {"printed": "The Big One", "id": "quake-1"}, got.get("yours"))
        check("a card under its own name is not among them", "Arcane Signet" not in got.get("yours", {"Arcane Signet": 1}))
        offered = client.post("/legalizer/options", json={"cards": got["cards"], "bracket": "3", "name": "Pyrohemia"}).get_json()
        mine = {c["name"]: c for c in offered["owned"]}
        check("a replacement from your collection says what your copy is called", mine["Seismic Rupture"].get("printed") == "The Big One", mine)
        check("one under its own name does not", mine["Arcane Signet"].get("printed") == "", mine)
        listed = {(x["name"], x["deck"]): x for x in client.get("/legalizer/list").get_json()["items"]}
        row = listed[("Seismic Rupture", "Slug")]
        check("the card list names your copy, with its picture", row.get("name_as") == "The Big One" and row.get("scryfall_id") == "quake-1", row)
        check("a card under its own name is listed as it is", listed[("Arcane Signet", "Slug")].get("name_as") == "", listed[("Arcane Signet", "Slug")])
        export = client.get("/legalizer/list/export?status=need").get_data(as_text=True)
        check("an export keeps the real names, which stores search by", "Seismic Rupture" in export and "The Big One" not in export, export)

        page = client.get("/legalizer").get_data(as_text=True)
        check("the page names a card as this deck's copy is printed", "const called = (name)" in page and "esc(called(p.name))" in page)
        check("the card list does too", "x.replaces_as" in page and "x.name_as" in page)
        check("a replacement offered is named that way", "esc(called(c.name))" in page)
    finally:
        A.DATA_DIR, A.fetch_deck, A.ensure_printing_info, A.flavor_names_in_cache, A.COLLECTION_PATH, A.replacement_options = real

print("FAILURES:", fails if fails else "none")
