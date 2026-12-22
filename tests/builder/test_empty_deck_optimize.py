"""With every card cleared, Optimize Deck (and its "New cards" comparison) has nothing to work on: the button hides, Clear All
empties the old results, and the New cards check says so instead of listing cards that "beat nothing"."""
import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


page = A.render_builder_page()
check("the Optimize Deck button is hidden while the deck has no cards",
      "document.getElementById('optimize-btn').style.display = brew.cards.length ? '' : 'none';" in page)
clear = page.split("document.getElementById('clear-cards-btn').addEventListener('click'", 1)[1].split("}});", 1)[0]
check("Clear All Cards empties the results of an earlier Optimize / New cards run",
      "document.getElementById('suggestions-panel').innerHTML = '';" in clear and clear.index("brew.cards = [];") < clear.index("suggestions-panel"), clear)
check("the New cards check refuses to run on an empty deck", "if (!brew.cards.length) {" in page.split("function checkNewCards", 1)[1][:900])
print("FAILURES:", fails if fails else "none")
