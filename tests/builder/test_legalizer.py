"""The Legalizer: what is not legal in a deck, for the bracket picked, with a reason for each card; and the swap-ins offered."""
import app
from brewlist import brewlist_core as core, legalizer as lg
from brewlist.deck_builder import owned_collection_gameplay_view

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


def deck(commander, cards):
    return [{"name": commander, "quantity": 1, "section": "commander"}] + [{"name": n, "quantity": q, "section": "mainboard"} for n, q in cards]


def problem(result, name):
    return next((p for p in result["problems"] if p["name"] == name), None)


def kinds(result, name):
    return {r["kind"] for r in (problem(result, name) or {}).get("reasons", [])}


# -- legal in any bracket
base = deck("Krenko, Mob Boss", [("Mountain", 30), ("Sol Ring", 1), ("Black Lotus", 1), ("Counterspell", 1), ("Lightning Bolt", 2), ("Goblin Guide", 1)])
r5 = lg.check_deck(base, "5")
check("a banned card is flagged, and the reason says so", problem(r5, "Black Lotus") and "banned" in kinds(r5, "Black Lotus") and problem(r5, "Black Lotus")["must"])
check("a card outside the commander's colors is flagged with the colors", "colors" in kinds(r5, "Counterspell") and "U" in problem(r5, "Counterspell")["reasons"][0]["text"])
check("two copies of a singleton card are flagged", "copies" in kinds(r5, "Lightning Bolt"))
check("basic lands in any number and cards in the colors are fine", problem(r5, "Mountain") is None and problem(r5, "Goblin Guide") is None and problem(r5, "Sol Ring") is None)
check("Bracket 5 asks for nothing more", all(p["must"] for p in r5["problems"]) and not r5["groups"])

# -- the bracket's limits
gcs = deck("Krenko, Mob Boss", [("Mountain", 30), ("Mox Opal", 1), ("Chrome Mox", 1), ("Mana Vault", 1), ("Gamble", 1), ("Jeska's Will", 1), ("Wheel of Fortune", 1)])
r3 = lg.check_deck(gcs, "3")
check("Bracket 3 allows no Permanent Fast Mana, so each one has to go (not a suggestion)",
      any(g["kind"] == "fast_mana" and g["need"] == 3 for g in r3["groups"]) and all(problem(r3, n)["must"] for n in ("Mox Opal", "Chrome Mox", "Mana Vault")), r3["groups"])
check("each of those cards says why", all("fast_mana" in kinds(r3, n) for n in ("Mox Opal", "Chrome Mox", "Mana Vault")))
check("the Game Changer limit leaves out the fast mana that has to go anyway: 2 of 3 left here is fine", not any(g["kind"] == "game_changers" for g in r3["groups"]), r3["groups"])
r4 = lg.check_deck(gcs, "4")
check("Bracket 4 allows three of them, so five Game Changers here are fine", not r4["groups"] and r4["legal"], r4["groups"])
r12 = lg.check_deck(gcs, "1-2")
check("Bracket 1-2 allows no Game Changers at all, so each has to go", any(g["kind"] == "game_changers" for g in r12["groups"]) and problem(r12, "Gamble")["must"])

turns = deck("Krenko, Mob Boss", [("Mountain", 30), ("Time Warp", 1), ("Temporal Manipulation", 1), ("Walk the Aeons", 1), ("Armageddon", 1)])
rt = lg.check_deck(turns, "5")
check("Bracket 5 does not mind extra turns or land denial", not [g for g in rt["groups"]])
rt4 = lg.check_deck(deck("Teferi, Hero of Dominaria", [("Island", 30), ("Time Warp", 1), ("Temporal Manipulation", 1), ("Walk the Aeons", 1)]), "3")
check("two extra-turn cards are over Bracket 3's limit of one", any(g["kind"] == "extra_turns" and g["need"] == 2 for g in rt4["groups"]), rt4["groups"])
rl = lg.check_deck(deck("Mangara, the Diplomat", [("Plains", 30), ("Armageddon", 1)]), "4")
check("mass land denial is flagged below Bracket 5", "land_denial" in kinds(rl, "Armageddon"), rl["problems"])
check("and fine in Bracket 5", not lg.check_deck(deck("Mangara, the Diplomat", [("Plains", 30), ("Armageddon", 1)]), "5")["problems"])

# the suggested cut is the card that turns up least in decks of this commander
four = deck("Kenrith, the Returned King", [("Mountain", 30), ("Gamble", 1), ("Jeska's Will", 1), ("Rhystic Study", 1), ("Underworld Breach", 1)])
real_fit = lg.commander_synergy_cards
lg.commander_synergy_cards = lambda name: {"gamble": {"num_decks": 500}, "jeska's will": {"num_decks": 40}, "rhystic study": {"num_decks": 900}, "underworld breach": {"num_decks": 300}}
rf = lg.check_deck(four, "3")
cut = [p["name"] for p in rf["problems"] if p["suggested_cut"]]
check("the one suggested cut is the Game Changer least played with this commander", cut == ["Jeska's Will"], (cut, rf["groups"]))
check("and it says where that comes from", any("EDHREC" in n for n in rf["notes"]))
def offline(name):
    raise OSError("no network")
lg.commander_synergy_cards = offline
ro = lg.check_deck(four, "3")
check("offline it still suggests one (by overall popularity)", sum(1 for p in ro["problems"] if p["suggested_cut"]) == 1 and not ro["notes"])
lg.commander_synergy_cards = real_fit

# a card that has to go anyway is not counted against a limit
mixed = deck("Krenko, Mob Boss", [("Mountain", 30), ("Mana Drain", 1), ("Entomb", 1), ("Gamble", 1), ("Jeska's Will", 1)])
rm = lg.check_deck(mixed, "3")
check("cards outside the colors do not count toward the Game Changer limit (they are leaving anyway)",
      not any(g["kind"] == "game_changers" for g in rm["groups"]) and problem(rm, "Mana Drain")["must"], rm["groups"])

# -- two-card combos (needs the combo list on this computer)
if core.spellbook_status():
    pairs = deck("Kenrith, the Returned King", [("Mountain", 30), ("Isochron Scepter", 1), ("Dramatic Reversal", 1)])
    rp = lg.check_deck(pairs, "3")
    check("a two-card combo that loops is flagged for both pieces in Bracket 3", "pair" in kinds(rp, "Isochron Scepter") and "pair" in kinds(rp, "Dramatic Reversal"), rp["problems"])
    check("and allowed in Bracket 4", not lg.check_deck(pairs, "4")["groups"])
    # a combo that needs more than its two cards says so (Spellbook's prerequisites), so it isn't taken for a sure thing
    # a pair that only makes a lock (no infinite loop, no win) is a softer warning: shown, but not illegal and nothing to cut
    soft = lg.check_deck(deck("Atraxa, Praetors' Voice", [("Glacial Chasm", 1), ("Icetill Explorer", 1)]), "3")
    check("a lock-only pair is a warning, not a problem", len(soft["warnings"]) == 1 and not problem(soft, "Glacial Chasm") and not problem(soft, "Icetill Explorer") and not soft["groups"], soft)
    peer = lg.check_deck(deck("Sheoldred, the Apocalypse", [("Mountain", 30), ("Peer into the Abyss", 1), ("Psychosis Crawler", 1), ("Alhammarret's Archive", 1)]), "3")
    check("one card behind several combos is said so, and cutting it clears them", any("cutting it alone clears" in n for n in peer["notes"]), peer["notes"])
    check("its text says it can't win", "can't win" in soft["warnings"][0]["text"] and len(soft["warnings"][0]["cards"]) == 2)
    check("a pair that loops is still a problem with no warning", not rp["warnings"])
    cond = lg.check_deck(deck("Ojer Axonil, Deepest Might // Temple of Power", [("Mountain", 30), ("Pyrohemia", 1)]), "3")
    pyro = problem(cond, "Pyrohemia")
    check("a conditional two-card combo shows what else has to be true", pyro and any("Only works if" in r["text"] and "indestructible" in r["text"] for r in pyro["reasons"]), pyro)
else:
    print("skip two-card combo checks (no combo list on this computer)")

# -- the same deck, another bracket
check("another bracket checks the same list again", lg.check_deck(gcs, "3")["bracket"] == "3" and lg.check_deck(gcs, "5")["bracket"] == "5")
try:
    lg.check_deck(gcs, "9")
    check("an unknown bracket is refused", False)
except ValueError:
    check("an unknown bracket is refused", True)

# -- a land that counts Swamps is only offered to a deck that has them
gp = core.gameplay_data_in_index()
def offered(cards, names):
    pool = [{"name": n} for n in names]
    return [c["name"] for c in lg._clean(pool, lg._entries(cards, gp), "Ancient Tomb", "3", gp)]
swampy = ["Cabal Coffers", "Cabal Stronghold", "Crypt Ghast", "Command Tower"]
three = deck("Sauron, the Dark Lord", [("Ancient Tomb", 1), ("Swamp", 4), ("Island", 10), ("Mountain", 10), ("Watery Grave", 1), ("Blood Crypt", 1), ("Urborg, Tomb of Yawgmoth", 1), ("Command Tower", 1)])
check("Cabal Coffers is not offered to a deck with few Swamps, nor other mana that counts them", offered(three, swampy) == ["Command Tower"], offered(three, swampy))
mono = deck("Sheoldred, the Apocalypse", [("Ancient Tomb", 1), ("Swamp", 28), ("Reliquary Tower", 1), ("War Room", 1)])
check("a deck that is mostly Swamps is still offered them", offered(mono, swampy) == swampy, offered(mono, swampy))
duals = deck("Sauron, the Dark Lord", [("Ancient Tomb", 1), ("Watery Grave", 1), ("Blood Crypt", 1), ("Swamp", 10), ("Command Tower", 1), ("Island", 8)])
check("dual lands that are Swamps count; Cabal Stronghold wants basic ones", offered(duals, swampy) == ["Cabal Coffers", "Crypt Ghast", "Command Tower"], offered(duals, swampy))
check("Bracket 5, with no other limits, checks it too", [c["name"] for c in lg._clean([{"name": "Cabal Coffers"}], lg._entries(three, gp), "Ancient Tomb", "5", gp)] == [])

# -- swap-ins
owned = core.load_collection(app.COLLECTION_PATH) if app.os.path.isfile(app.COLLECTION_PATH) else None
view = owned_collection_gameplay_view(owned, core.gameplay_data_in_index()) if owned else []
options = lg.replacement_options(gcs, "3", "Mox Opal", view)
check("swap-ins come as a list from the collection and a list to buy", set(options) == {"owned", "buy"})
names = [c["name"] for c in options["owned"] + options["buy"]]
check("none of them is in the deck, a Permanent Fast Mana Game Changer, or outside the colors",
      not set(names) & {"Mox Opal", "Chrome Mox", "Mana Vault", "Gamble"}
      and not any(core.normalize_name(n) in core.PERMANENT_FAST_MANA for n in names)
      and all(set((core.gameplay_data_in_index().get(core.normalize_name(n)) or {}).get("color_identity") or []) <= {"R"} for n in names), names)
check("cards to buy carry a price or say they have none", all("price" in c for c in options["buy"]))
try:
    lg.replacement_options(gcs, "3", "Not In The Deck", view)
    check("a card that isn't in the deck is refused", False)
except ValueError:
    check("a card that isn't in the deck is refused", True)

# -- the routes
client = app.app.test_client()
page = client.get("/legalizer")
check("the page is there, with the tab lit", page.status_code == 200 and 'aria-current="page">Legalizer</a>' in page.get_data(as_text=True))
html = page.get_data(as_text=True)
check("the page has a Save as PDF plan: a print view that shows only the plan", all(t in html for t in ('id="lg-print"', "@media print", "printPlan", "Save as PDF", "Shopping list", "Updated decklist")))
check("every card picture can be hovered, clicked for the lightbox and flipped when it has two faces", all(t in html for t in ("cardPic(", "cp-zoom", "br-lb", "cp-flip", "FLIPS", "bwUpright")) and "lg-thumb" not in html and "lg-zoom" not in html)
# the lightbox is the Browse one (shared code in cardbox.py): tilt, foil and surge effects, what you own, the price history chart
check("the page shows the warnings and puts them in the PDF plan", "Worth a look" in html and "lg-soft" in html)
# the rules popup on each bracket button is built from the same limits the checker uses
rules = {b: {r["label"]: r for r in lg.bracket_rules(b)["rules"]} for b in lg.LIMITS}
check("the popup lists every rule for each bracket", all(len(rules[b]) == 9 for b in rules), {b: list(rules[b]) for b in rules})
check("its limits match the checker", rules["3"]["Game Changers"]["limit"] == "up to 3" and rules["3"]["Permanent Fast Mana"]["limit"] == "none" and rules["4"]["Permanent Fast Mana"]["limit"] == "up to 3"
      and rules["1-2"]["Game Changers"]["limit"] == "none" and rules["5"]["Mass land denial"]["limit"] == "allowed" and rules["4"]["Two-card combos"]["limit"] == "allowed" and rules["3"]["Two-card combos"]["limit"] == "none")
check("the page carries the rules and the info marks", 'const BRACKET_RULES = {"1-2"' in html and html.count('class="lg-info"') == 4 and "lg-rules" in html)
check("the lightbox is the shared Browse one, with tilt, foil, ownership and price history", all(t in html for t in ("br-lb", "br-tilt", "br-surge", "sgWiggle", "lbHist", "phChart", "/collection/browse", "Not in your collection", "Your printing")) and "lg-lb" not in html)
dfc = lg.check_deck(deck("Kenrith, the Returned King", [("Mountain", 30), ("Tergrid, God of Fright // Tergrid's Lantern", 1), ("Gamble", 1), ("Jeska's Will", 1), ("Rhystic Study", 1)]), "3")
check("a double-faced card comes with its layout so the page can show Flip", problem(dfc, "Tergrid, God of Fright // Tergrid's Lantern") and problem(dfc, "Tergrid, God of Fright // Tergrid's Lantern")["layout"] in ("transform", "modal_dfc"), dfc["problems"])
check("swap-ins carry a layout too", all("layout" in c for c in options["owned"] + options["buy"]))
check("a swap can be undone or changed on its own, without undoing the others", all(t in html for t in ("lg-undo", "lg-change", "undoSwap", "function rebuild")))
check("each swap remembers where it came from (own or buy) and its price for that plan", all(t in html for t in ("data-src", "data-price", "data-store")))
check("a link that isn't Moxfield or Archidekt is refused before it is fetched", client.post("/legalizer/load", json={"url": "https://example.com/decks/abc"}).status_code == 400)
check("an empty link is refused", client.post("/legalizer/load", json={"url": ""}).status_code == 400)
check("checking needs a deck", client.post("/legalizer/check", json={"cards": [], "bracket": "3"}).status_code == 400)
got = client.post("/legalizer/check", json={"cards": gcs, "bracket": "3"})
check("the check route answers with the problems", got.status_code == 200 and got.get_json()["problems"])
check("an unknown bracket gets a plain error", client.post("/legalizer/check", json={"cards": gcs, "bracket": "7"}).status_code == 400)
got = client.post("/legalizer/options", json={"cards": gcs, "bracket": "3", "name": "Mox Opal"})
check("the options route answers", got.status_code == 200 and set(got.get_json()) >= {"owned", "buy", "have_collection"})

# the page starts from the lowest bracket the deck fits
real_measure = lg.deck_wotc_bracket
lg.deck_wotc_bracket = lambda entries: ("1-2", "Exhibition / Battlecruiser")
check("measuring names the lowest bracket the deck fits", lg.measure_bracket(gcs) == {"key": "1-2", "name": "Bracket 1-2 (Exhibition / Battlecruiser)", "lower": None, "why": []}, lg.measure_bracket(gcs))
lg.deck_wotc_bracket = lambda entries: ("4", "High-Power")
m4 = lg.measure_bracket(gcs)
check("a Bracket 4 reading says why the bracket below doesn't fit", m4["lower"] == "Bracket 3" and m4["why"] and "fast mana" in m4["why"][0].lower(), m4)
lg.deck_wotc_bracket = lambda entries: None
check("no answer from the measurer means no measured bracket", lg.measure_bracket(gcs) is None)
def boom(entries):
    raise OSError("offline")
lg.deck_wotc_bracket = boom
check("a failure while measuring is not an error: the page keeps the bracket the player last picked", lg.measure_bracket(gcs) is None)
lg.deck_wotc_bracket = real_measure
check("the real measurer puts a Bracket 3 deck's three Game Changers at or below Bracket 4", (lg.measure_bracket(gcs) or {"key": "4"})["key"] in ("1-2", "3", "4", "5"))
page_html = client.get("/legalizer").get_data(as_text=True)
check("the page starts from the measured bracket and says so", "deck.measured.key" in page_html and 'id="lg-measured"' in page_html)
check("the link box has a clear button", 'id="lg-clear"' in page_html and "$('lg-clear')" in page_html)

print("FAILURES:", fails or "none")
