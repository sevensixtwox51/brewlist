"""The Deck Builder's dice: the card lightbox on a random commander you own, with "make it mine" and "roll again"."""
import json
import shutil
import subprocess

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


page = A.render_builder_page()
check("a dice button sits with the Suggest buttons, and one in the empty commander box", page.count("data-random-commander") >= 3)
check("it is the card lightbox, after the script it builds on", A.RANDOM_COMMANDER_JS in page
      and page.index(A.RANDOM_COMMANDER_JS) > page.index("function lbOpen("))
js = A.RANDOM_COMMANDER_JS
check("banned cards and the commander already picked are never rolled",
      "legalityFor(c) !== 'Banned'" in js and "brew.commander.name === c.name" in js)
check("closing it turns the lightbox back into an ordinary one", "new MutationObserver" in js and "classList.remove('rc', 'rc-solo')" in js)

check("the first roll says it is loading your printings (not 'no price')", 'content:"Loading your printings and prices\u2026";' in page)
check("the buttons sit outside the box the card's tilt is worked out from", "rcCol.append(rcArt, rcActions);" in js and ".br-lb-art').appendChild" not in js)
check("a foil commander shows its foil, from the first roll and when you own the printing both ways",
      "BR.rows[0].foil = !!card.foil" in js and "BR.surge.add(card.scryfall_id)" in js and js.count("showFoil();") == 2)
check("the whole card (foil layers too) lands, not just the picture", ".br-lb.rc .br-tilt.rc-in {" in page)
check("a roll flicks other commanders past before the pick lands", "rcTumble(faces, land)" in js and "const RC_STEPS" in js)
check("nothing about the pick shows while it rolls (card, name, flip button)",
      ".br-tilt > :not(.rc-shuffle), .br-lb.rc.rc-rolling .br-lb-info, .br-lb.rc.rc-rolling .br-lb-art .flip { visibility:hidden; }" in page)
check("the first open is just the card: no panel, details, buttons or X",
      ".br-lb.rc.rc-solo .br-lb-info { display:none; }" in page and ".br-lb.rc.rc-solo .rc-actions, .br-lb.rc.rc-solo .br-lb-close { visibility:hidden; }" in page)
check("only the first open, and it opens out after the card lands",
      "classList.toggle('rc-solo', first)" in js and "rcExpandWhenReady(collectionRead)" in js)
check("it opens only once your printings and the price chart are there, and never stays stuck",
      "#br-lb-hist .load-bar" in js and "waited > 10000" in js)
check("your collection is fetched as a hand goes to the dice, not on every visit; the next pictures wait a moment",
      "[data-random-commander]')) loadBrowse()" in js and "setTimeout(loadBrowse, 1200)" not in js and "rcAhead = setTimeout(" in js)
check("closing before it opens out leaves nothing behind", "box.classList.remove('rc', 'rc-solo'); rcStop();" in js)
check("the server reads the collection as it starts, so the first roll after a restart doesn't wait",
      "target=_read_collection_ahead" in open("app.py").read())
check("no tumbling with reduced motion, and closing mid-roll stops it", "if (noMotion) land(); else" in js and "rcStop(); rcCard = null;" in js)
node = shutil.which("node")
if node:
    bag = js[js.index("function rcDraw(pool)"):js.index("function rcRoll()")]
    prog = "let rcBag = [];\n" + bag + """
const pool = ['a','b','c','d','e'].map(n => ({name: n}));
const first = [0,1,2,3,4].map(() => rcDraw(pool).name), second = [0,1,2,3,4].map(() => rcDraw(pool).name);
rcBag = ['a','b']; const only = [rcDraw([{name:'a'}]).name];
console.log(JSON.stringify({first, second, only}));"""
    got = json.loads(subprocess.run([node, "-e", prog], capture_output=True, text=True, check=True).stdout)
    check("every commander comes up once before any repeats", sorted(got["first"]) == list("abcde") and sorted(got["second"]) == list("abcde"), got)
    check("a card that has left the pool is not rolled from the bag", got["only"] == ["a"], got)
print("FAILURES:", fails if fails else "none")
