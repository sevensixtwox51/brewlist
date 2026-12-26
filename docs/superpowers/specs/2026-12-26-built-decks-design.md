# Built decks: which cards are already sitting in a deck

**Why.** A saved deck is only an idea until it is built. Once it is, its cards can't go in another deck, and the app had no way
to know that.

**What.**
- A **Built** checkbox on every deck tile of the Decks page. It takes the date's place; the date moves to a small line below.
- A card is **taken** when the built decks hold as many copies as are owned. Basic lands are never counted. The deck being
  looked at never counts against itself.
- A taken card still shows, labelled **In <deck>**, wherever the app says it is owned.
- Suggest, Optimize, Replace, New cards and the land-swap tips skip taken cards, unless **Use cards from built decks** is on.
- A compared deck (link or pasted list) keeps a copy of its card list while it is Built, refreshed when it is compared again.

**Not in this version.** Which printing is in which deck. Decks that aren't saved in the app.

**Approaches considered.** (1) Mark whole decks as built: nothing to tick card by card. (2) Tick cards one at a time, like the
compare report's "Need another copy": precise, but far too much work across a collection. (1) was picked.
