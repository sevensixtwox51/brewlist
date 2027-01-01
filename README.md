# Brewlist

<p align="center"><img src="static/logo.svg" width="120" alt="Brewlist logo: a cauldron with five colored gems lettered W U B R G, rising out"></p>

<p align="center">
  <a href="https://ko-fi.com/imtotallymeh"><img src="https://ko-fi.com/img/githubbutton_sm.svg" alt="ko-fi"></a>
</p>

Brewlist builds Commander decks from the cards you already own,
and checks any [Moxfield](https://moxfield.com) or
[Archidekt](https://archidekt.com) decklist against your
[ManaBox](https://manabox.app) collection.

- **Build a deck** with the **Deck Builder**: pick a commander from your
  collection and Brewlist fills in the rest from what you own, using real
  EDHREC deck data, Scryfall Oracle Tags and Commander Spellbook combos. Then
  analyze it (mana curve, mana and turn-clock simulation, bracket estimate)
  and export it back to Moxfield or Archidekt.
- **Compare a decklist**: paste a deck URL or a card list to see what you already own,
  what's missing, and what it'll cost to finish at today's market prices,
  with budget alternatives, Game Changers, legality and combos.
- **See your collection**: a **Collection insights** page shows where your
  collection is deep and where it's thin, by color, role and theme, and a
  **Browse cards** view lists and adds up the cards you own under any filter.
- **Research a commander**: **Commander research** looks at any commander,
  owned or not: how people build it, how much of that build you own and what
  it costs to finish, and what the build is weak to.
- **Find your fastest deck**: **Fastest table kill** searches your collection
  for the deck that finishes all three opponents soonest, in the bracket you
  pick.
- **Make a deck legal**: the **Legalizer** shows what in a decklist isn't legal
  for the bracket you pick, why, and what you own or could buy to replace it.

Available two ways: a **web app** (upload a CSV, build or paste a URL, done —
no terminal needed) and the original **CLI** (menu-driven, generates
Markdown/HTML/CSV reports on disk) — the CLI only does the comparison; the
Deck Builder is web-app only.

![The home page: a tile for each part of Brewlist](screenshots/home.png)

![Deck Builder — build a Commander deck from your own collection](screenshots/deck-builder.png)

![Comparison results — pricing, Game Changers, Commander legality, deck completion](screenshots/results.png)

## The Decks page

The **Decks** page is home base for both tools: a **Compare** panel on top
(paste a decklist URL) and your saved decks as art tiles below, badged **Brew**
or **Comparison**, with a filter, a **Brew something new** tile, and a small
&times; to delete one. The search box beside **Your decks** narrows the tiles
by commander or deck name as you type, older decks behind **Show more**
included; its &times; (or Esc) clears it. Each Commander deck's tile shows its
estimated bracket (hover for how it was worked out, and your intended bracket
if it differs). The first visit fills these in one at a time (from the
[downloaded combo list](#combo-list) when you have it, otherwise by sending each
deck's card names to Commander Spellbook); after that they're remembered, and
worked out again when you change a deck or after a month. Brewlist itself opens on a home page of big tiles, one for each part of it; the glow and the
tiles follow your cursor. Past it, every page has the same row of tabs under the title:
**Decks**, **Collection**, **Commander Research**, **Fastest Table Kill** and **Legalizer**, with the
page you are on lit, and a gear at the right end that goes to Setup (the
collection and settings). The Brewlist name at the top goes back to the home page.
The app follows your computer's light or dark setting; the sun or moon button at the
top of each page switches it, and that browser remembers the choice.

**Themes.** Under the gear, **Theme** changes the whole look, not only the
colors, and shows a picture of each one. **Classic** is the default. Five are the
colors of the game: **Sun Citadel** (white), **Tide Archive** (blue), **Mire**
(black), **Wildfire** (red) and **Overgrowth** (green). The rest are **Outrun**,
**Stained Glass**, **8-bit Quest** and **Drafting Table**. Each has a light and a
dark side. The choice is saved on the computer running Brewlist, so your phone
gets the same one. No theme tints or filters card art, and only Classic shows the
commander's art behind the Deck Builder and the card report.

![Decks page: Compare panel, Brew and Comparison tiles](screenshots/decks.png)

**Built decks.** Tick **Built** on a tile once the deck exists on your table.
When the built decks hold every copy of a card you own, it is marked **In
&lt;deck&gt;** wherever the app shows it, and Suggest, Optimize, Replace, New cards
and the land-swap tips leave it out. Tick **Use cards from built decks** in the
Deck Builder to have them suggested anyway. Basic lands are never counted, a
deck's own cards don't count against itself, and which printing is in which deck
isn't tracked.

## Deck Builder

Build a deck from what you own at `/builder` (or the **Brew something new**
tile). A saved brew can be run through the same report a compared deck gets.

Can't decide who leads? **🎲 Random commander** shuffles through the ones you
own and lands on one, full size, with **Make this my commander** and **Roll
again**. Nothing repeats until every
commander you own has come up.

### Find cards

- Filter by name, type, color or set. Colors go beyond WUBRG to every named
  guild, shard and wedge, with an **Exact colors** option; the color pips cycle
  **allowed**, **required**, off (the colorless pip adds colorless cards, **×**
  clears them all). The **Set** filter is a multiselect, newest first, showing
  how many cards you own of each set. Every dropdown shows live counts
- **Search by tag** uses Scryfall's Oracle Tags (the data behind `otag:`):
  try "sacrifice outlet" or "landfall". The 🏷 button on a tile lists its
  tags. The search box also matches a card's flavor or crossover name
  (type "Chekov" and you get Tatyova)
- **Sort** by name or set (like a binder), or for commanders by popularity or
  completeness. **View** switches between Cards, Gallery and Compact

![The three views side by side: Cards, Gallery and Compact](screenshots/view-modes.png)

- The 🔗 button opens **Works with...**: owned cards that complement it
  (sacrifice outlets with death payoffs, landfall with land ramp...) plus
  cards that share its rarer tags

![Works with: owned sacrifice outlets for a death-payoff creature](screenshots/works-with.png)

### Build the deck

- A new deck starts on the list of commanders you own; **★** sets one, and the
  grid goes back to every card. **+** adds a card, and you can drag a tile into
  the deck panel (drop a commander on the banner to set it). Clearing the
  commander brings the list back
- Banners show a strip of the commander's art, framed where a face usually is.
  If yours is cut off, **Adjust art** on the commander banner shows the whole
  picture: click the face and every banner and tile for that card centers there.
  **Use automatic** undoes it. The points stay on your computer, in
  `data/art_focus.json`

![Dragging a card over the deck panel](screenshots/drag-to-add.png)

- **Score completeness** scores every commander you own by how much of its
  EDHREC deck your collection can fill (slot filler and signature cards show on
  hover), for its most common EDHREC deck type. Sort by **Most complete first**
  to see what you can build best today. Nothing is scored until you click it

![Commanders sorted by completeness](screenshots/commander-ratings.png)

- **Suggest cards** is a guided five-step flow: pick an EDHREC **deck type** for
  your commander, then review Synergy, Ramp, Draw, Interaction and Lands one
  step at a time, with a reason on each pick and a **Slot filler** tag where it
  applies. **Quick suggest** takes the whole list at once. Picks are ranked by combos you're one card from finishing
  (Commander Spellbook), then EDHREC synergy scores and Oracle Tags, then
  whatever the deck's shape (default 38 lands / 10 ramp / 10 draw / 11
  interaction / 30 synergy) still needs. No API key or per-build cost, and
  nothing is added until you approve it
- **Only your cards go in the deck.** When you run out of cards for one job,
  others of yours fill its slots, marked **Slot filler**. A slot nothing of
  yours fits stays empty, and the page offers cards to buy for it

![Suggest cards: step 1 of 5, Creatures & Synergy, with the Deck type picker](screenshots/suggest.png)

- **Engine commanders** (Teysa and Aristocrats, Kwia and Lifegain) get a
  plan-aware build that ranks enablers and payoffs first, and the standard
  shape is kept if the plan version's goldfish odds are clearly worse
- Options: a **Preferred theme** (Voltron, Reanimator, Stax, ...), **Set
  Selection** to limit which sets Suggest may use, **Intended bracket** to
  avoid too many Game Changers, and **Deck mix targets**
- **Price limit** (off until you fill it in, saved with the deck): the most for
  one card, the most for the whole deck, or both, with a choice of whether the
  commander counts. Suggest cards, Quick suggest, Optimize and **⇄** stay inside
  it at today's prices, never what you paid: a card you own counts as your copy
  (a cheaper copy of yours is used if that is what fits), one you don't as the
  cheapest to buy. The 500 most played cards in Commander (Sign in Blood, The
  One Ring) are never counted as slot filler
- **+ New deck**, beside Save, starts an empty one, asking first if this one
  has unsaved changes
- **⇄** on a deck card, or its **Slot filler** tag, opens a swap box: cards of
  yours on one side, popular cards you don't own on the other, with a price pill
  for each of your stores.
  **Optimize Deck** looks for owned one-card-away combos and proposes swaps
  to complete them. For a saved brew it also has a **New cards** section: it
  looks at what you have added to your collection since the brew was last saved
  (or a date you pick) and proposes swaps where a new card clearly beats one in
  the deck, judged by how many of EDHREC's decks for that commander play each
  card.

### Analyze, save and export

- **Analyze Deck** shows a **Rule 0 summary** (colors, bracket, Game Changers,
  mass land denial, extra turns; a one-time ultimate like Liliana, Dreadhorde
  General's isn't counted as land denial), combos, the mana curve and a sample hand,
  colored sources against Karsten's numbers, a **mana simulation**, a **Turn
  Clock** (how fast the deck kills opponents who block a little, and all three
  of them; 21 commander damage counts against each separately), a
  **Resilience** check, and **Synergy Packages**. When the simulations finish, a
  first-person **pitch** for the table is written from what they found (how the
  deck wins and around which turn); change it to make it yours. **Print Battle
  Card** makes a one-page summary for the table. The Turn Clock reads card text by patterns,
  so a **Not counted** box quotes any of your commander's abilities it played
  the games without. It covers, among much else, cast, landfall, attack and
  tap triggers, damage reflected off your own creature (Pain for All with
  burn or Blasphemous Act) and rituals. The opponents have no board in it, so
  mana or damage that counts their cards (Mana Geyser) is left out
- **Duel** (in Analyze) plays your deck against a real one: another of your
  saved decks, or EDHREC's typical deck for any commander. Both sides cast,
  attack and block, use their targeted removal and board wipes, and may answer
  with a protection spell. A bar counts the games as they are played. It reports
  who gets there first, how often nobody
  does, what the opponent costs you compared with an empty table, and how your
  creatures were lost. It is a stress test rather than a win rate: the choices
  follow simple rules, it is one opponent rather than a pod, and counterspells,
  combat tricks, planeswalker removal and the opponent's combos are not played
- **Tokens You May Need** (in Analyze, and in the report's deck analysis) lists
  every token, emblem and game card (the Monarch, the Initiative) the deck's
  cards can make, as pictures with the cards that make each, so you can set
  them out before the game. Scryfall says which cards make which tokens; each
  card is looked up once and saved in `data/token_cache.json`. Each token
  links to the stores you picked, with the cheapest price across every
  printing of that token (from the same card database download as the card
  prices): ManaPool and TCGplayer go to the cheapest printing, and Card
  Kingdom (and TCGplayer for the few tokens it has no product for) is a
  search for the token
- **Matchups** (in Analyze) says what the deck is weak to and strong against.
  It reads what the deck and its commander depend on (death triggers, enter
  triggers, tokens, the graveyard, artifacts and so on), names the cards that
  punish each one and whether you already hold an answer, and lists commanders
  that go after it. A deck whose commander needs creatures to die, for
  example, is flagged for exile and bounce removal. It also rates the deck
  against common deck types, naming popular commanders of each kind (ones the
  build should handle, and ones that tend to give it trouble; click one to
  research it). These are rules of thumb from the deck's own cards, not a
  simulation, and it all works offline. Cards you already own are marked with
  a check, and the rest show the price of the printing shown

![Matchups: what a Teysa Karlov build is weak to, with the cards that punish it and the ones to answer them (shown on the Commander research page, where the same panel runs on a typical list)](screenshots/matchups.png)

![Analyze Deck: deck shape, synergy packages, and the tokens the deck can make with store prices](screenshots/analyze.png)

- **Save** keeps it on the Decks page. The button shows whether the deck on
  screen is what is on disk: a pulsing dot and **Save changes** when it differs,
  a quiet **Saved** once it matches. Leaving with unsaved changes asks first:
  the Decks link opens a dialog with **Save and leave**, **Leave without
  saving** and **Stay**, and Back, reload or closing the tab get the browser's
  own prompt (a browser prompt cannot have a third button). **View full report** runs it through the
  compare report. **Copy Decklist** (your exact printings) pastes into Moxfield
  or Archidekt, and **Export CSV** gives a binder-ordered list for pulling the
  cards

## Compare a decklist

Paste a Moxfield or Archidekt link on the Decks page. (Or drag **Compare this
deck** from that panel to your bookmarks bar once, and click it on any deck page
at either site to bring the deck over.)

**Other sites.** Use **Paste a card list instead** with one card a line, the way
a site copies or exports it: counts, set codes, foil marks and headings
(`Commander`, `Sideboard`, `Maybeboard`) are read, and any line that is not a card
is listed on the report. On a TappedOut deck the same bookmark takes the list off
the page you are looking at; on any other site, select the card list first and
then click it. Some sites show the commander only as a picture, so a copy leaves
it out: type it in the **Commander** box.

- The report is laid out like the rest of the app, with the filters in a panel
  that stays on screen as you scroll: name, color gems (one click allows a
  color, a second requires it, a third clears it, plus **Exact colors**), only
  missing, foil prices, price to buy, and Cards, Gallery or Compact views
- See what you own and what's missing, with prices at today's market. Owned
  cards are priced by the *exact printing you have*, missing ones by the
  cheapest printing across the stores you pick (TCGPlayer, Card Kingdom and
  ManaPool; Cardmarket is an opt-in extra, shown separately in EUR), with a foil
  toggle and ▲/▼ trend arrows from MTGJSON's 90-day history. The **Prices from**
  picker on the Compare panel saves as soon as you tick a box, and the same
  choice sets the prices everywhere else: Deck Builder suggestions, Commander
  research, Matchups and Collection insights (so "ManaPool only" means
  ManaPool prices throughout; a card that store doesn't list shows no price)
- Under **To complete**, one more number: what finishing the deck would cost
  using the already-owned stand-ins suggested on the missing cards' tiles. An
  info bubble beside it explains how it's worked out and lists the swaps and
  the saving
- Prices come from a local MTGJSON index (a one-time ~325MB download,
  refreshed weekly or on demand), so lookups are instant
- For missing cards over $20, **budget alternatives** from Scryfall's Oracle
  Tags (or the one you already own), no AI guesses. A stand-in for a dual land or
  a colored mana source has to make at least the same colors

![Budget-alternative suggestions on a card tile](screenshots/budget-alternatives.png)

- **Game Changers** and banned/not-legal cards are badged, with header counts
- A **Combos** panel lists combos you have and ones you're one card from
  (Commander Spellbook), and an **Estimated Bracket** follows WotC's published
  rules (Bracket 1-2, 3, 4 or 5, updated for WotC's December 14, 2026 Brackets
  Beta Update)

![Combos panel](screenshots/combos.png)

- A **Deck Analysis** section laid out like the builder's Analyze (collapsed until
  you open it; for a deck with a commander the checks then fill in by themselves):
  a Rule 0 summary and bracket across the top, then two columns of panels: deck
  shape against typical targets with Karsten's land formula and colored sources,
  synergy packages, a mana simulation with a land-count table, the Turn Clock,
  Resilience, Matchups, Tokens, the mana curve and colors, and a sample opening hand. It
  uses the same checks as the builder, so the numbers match. It runs in the app,
  so a report saved as a plain file shows the curve, colors and sample hand and
  says to open it from the app for the rest
- Deck value, a
  **Shopping List**, an **In-Store CSV** grouped like a store's binders, lowest and
  highest price boxes, and per-card "reserved for another deck" overrides that are
  remembered
- The same **View** menu and flavor-name search as the builder, and a blurred
  commander-art backdrop

## Collection insights

The **Collection** tab opens on **Browse cards** (described below). Beside it,
**Insights** (`/collection#insights`) is a
read-only look at what you own that stays out of the builder and the compare
flow. Everything is worked out on your computer from your collection, the local
card database and Scryfall's Oracle Tags.

- **Snapshot and colors:** unique cards, copies, market value, foils, sets, and
  your unique nonland cards by color identity
- **Collection health:** a score out of 100 for whether you own enough variety
  to build a range of Commander decks. It starts from the commander ratings the
  Deck Builder keeps (how much of EDHREC's deck for each commander your
  collection can fill, and how many of its 40 signature cards you own) and calls
  a commander *viable* at 75% of the deck and a quarter of the signature cards.
  Four parts make the score: how many viable commanders you own, how many of the
  32 color combinations have one (shown as a grid; click a combination for every
  commander you own there, viable ones first, then the most played in those
  colors, each with its rank as a commander, how much of its EDHREC deck your
  collection could fill and how many signature cards you own; both lists load
  more), how many different EDHREC deck
  types they play, and whether their colors have enough ramp, card draw and
  interaction. A short list says what would help most, such as the color
  combination with no viable commander and the closest one you own, and a
  **Cheap fixes for thin spots** block shows popular cards (EDHREC rank 10,000 or
  better) under $3 that you don't own for each thin ramp, card draw or
  interaction spot, with that printing's cheapest listing from the stores picked on the
  Decks page. If your
  commanders have not been rated yet, or your collection has changed since, the
  card offers to rate them. The score itself treats each commander on its own;
  a separate **Decks you could build at the same time** block, worked out on
  request (a minute or two), goes through your viable commanders best first,
  builds each from the cards the earlier decks left, and counts how many still
  fill 75% of their EDHREC deck. It is a floor (a different mix might fit a
  deck or two more) and is kept apart from the score

![Collection health: the score and its four parts, decks you could build at once, the 32 color combinations, plans and cheap fixes](screenshots/collection-health.png)

![Clicking a color combination: your commanders in those colors, then the most played ones, each with its rank, how much of its deck you could fill and the signature cards you own](screenshots/collection-commander-ideas.png)

- **Bracket staples:** how many Game Changers, tutors and fast mana you own,
  using the same tutor and fast-mana definitions as Analyze's Rule 0 line (a
  "Partner with" creature that can only fetch its partner is not counted as a
  tutor). Click one to see what you own, or the most popular ones you don't

![Bracket staples: Game Changers, tutors and fast mana you own](screenshots/collection-staples.png)

- **Roles by color:** a grid of ramp, card draw, spot removal, board wipes,
  counterspells, tutors, land search (landcycling, Cultivate and the like, kept
  out of Tutors), recursion, sacrifice outlets, token makers and lifegain
  against each color. Each cell shows your count and the share of all
  such cards that exist in that color. Every row is shaded from red (your
  lowest color for that job) to green (your highest), and a toggle switches the
  shading to the share you own instead of the count

![Collection insights: snapshot, value over time and the collection health score (the colors and the role-by-color grid are further down the page)](screenshots/collection-insights.png)

- **Hover for a quick look, click for the cards:** hovering a number shows its
  count, the most-played cards and their art; clicking a role cell, a theme, a color, a card
  type, a curve bar or a creature type opens a card view of exactly those
  cards (hover a card to enlarge it; double-faced cards have a flip button), with a filter box (click the white tutors cell and you get your white
  tutors)

![Clicking a cell shows the cards behind it](screenshots/collection-cards.png)

- **Popular cards to add:** the same card view has a **Popular to add** tab with
  the most popular Commander-legal cards like these that you don't own (by EDHREC
  rank), each with the cheapest nonfoil price of the printing shown (its set code is
  on the price) and a link to that listing, so a thin
  spot comes with suggestions for filling it (a cell with none owned opens on
  that tab). Sixty show at a time, with **Show 60 more** for the rest, and the
  filter box searches the whole list

![Popular to add: the most popular green ramp you don't own, with prices](screenshots/collection-popular.png)

- **Price history:** the Insights tab has a **Value over time** chart: what the
  cards you own today were worth on each of the last 90 days (TCGplayer market
  price), the change over 7, 30 and 90 days, and your biggest risers and fallers
  this month. In Browse, sort by 7-day or 30-day price change (and, from the purchase prices in your export, by gain or loss against what you paid, with a total on the summary row), and the lightbox
  shows a price chart for the printing you are looking at (hover any chart for
  the price on that day). The first time, press **Get price history**: it reads
  MTGJSON's price data once (a few hundred MB, about a minute) and keeps the
  daily prices of your own printings in `data/price_history.json`. Refreshing the
  card database adds to it, so it keeps growing past 90 days; **Update now** under
  the chart does that refresh, so prices change everywhere. Prices from before a set's
  release date are left out (they are preorder prices and skew the real cost),
  and the changes only count cards that were already out. It is a history of
  today's cards' prices, not of what you owned on each day.
  The lightbox chart also marks when you added each copy and what you paid, from
  the Added date and Purchase price in your ManaBox export: a dashed line at each
  price paid, a flag on the day you added it, and a "vs. what you paid" figure.
  (ManaBox often fills the purchase price in with that day's market price unless
  you edited it, so it is only as real as what you entered there.)
- **Search like Scryfall** in the builder's card search and in Browse: plain words match the name or the
  artist, `a:"john avon"` searches artists alone (any printing you own counts), and
  `t:elf` (type or creature type), `o:"draw a card"` (rules text), `mv<=2` (mana value), `c:rg` (colors),
  `id:wub` (color identity), `s:mh3` (set), `is:commander`, `-t:land` (not) and `t:elf or t:goblin` all work and
  combine. The **?** in the box lists examples and types one in when you click it
- **Browse cards:** the view the Collection tab opens on lists every card you own (lands
  included) and lets you filter it by name or type, card type, color (click a
  color to allow it, again to require it, with an exact-colors toggle like the
  builder's), sets, price of a copy (judged by the priciest copy you own of a
  card), foils, whether it can be a commander (the builder's own rule), and the roles and themes above. Cards start sorted by priciest copy; you can also sort by name,
  date added (newest first, from your export's Added times; a card counts from
  the last time you added a copy, and shows that printing and its date), total
  value, mana value, popularity or copies. The totals follow the
  filters: unique cards, copies, total value, average per card and the
  priciest copy. It shows pictures or a compact list, with hover to enlarge and
  flip buttons. Click a card for a lightbox with a big picture and every
  printing of it you own (set, foil or not, copies and price; click one to see
  that art), and step through the list with the arrow keys. Foil printings
  get the same hover shimmer as the compare report's foil tiles, and in the
  lightbox the card tilts toward your pointer as if you were holding it, with a
  glare that sweeps across it (and a rainbow band for a foil). The compare
  report and the Deck Builder open this same lightbox (arrow keys, the printings
  you own, the price history, the cheapest store price for a card you'd have to
  buy). Surge foils are labeled as such
  and drawn with their own look in Browse: fine colored streaks slanting up to the
  right that stay put while three bands of light slide across them at different
  angles and speeds, so patches of streaks glow and fade. In the lightbox, wiggle
  the card and the bands follow your pointer: one way plays them forward, the
  other way backward, and when you let go they carry on by themselves (the
  streak pattern is `static/surge_strokes.png`, remade by
  `scripts/make_surge_strokes.py`; the idea of a streak texture used as a mask comes
  from the phase-rs/phase project)
  (found from Scryfall's promo types; your foil printings are looked up once,
  the first time you open Browse, which takes a few seconds and needs the
  internet, and saved). Value is the
  market price of the exact printing you own, the same prices the Market
  value tile adds up

![Browse cards: green creatures worth at least $1, sorted by total value, with the totals above](screenshots/collection-browse.png)

- **Themes:** graveyard, sacrifice, tokens, +1/+1 counters, landfall,
  spellslinger and more, each showing how much of that plan's cards you own
  next to your other plans (Oracle Tags are crowd-made, so read it as "roughly
  how deep")

![Collection insights: how deep each theme is](screenshots/collection-themes.png)

- **Types, curve and tribes:** card types, the mana curve, and your deepest
  creature types

## Commander research

The **Commander research** link on the Decks page opens `/research`. Pick any
Commander-legal commander, one you own or one you're thinking of buying, and it
shows (the list is sorted by how popular each commander is as a commander on
EDHREC, with the same past 2 years / month / week choice the builder has).
The search box takes a name or an artist, and the same codes as the builder's
search (`t:elf`, `o:"draw a card"`, `id:wub`, `mv<=3`, `-t:human`, `or`, and the
rest; the **?** in the box lists them), over every commander, owned or not.
`a:ortiz` and `s:mh3` show the printing that artist painted or that set has.
Artists and sets are asked of Scryfall, so those need the internet.

A second row narrows the list, together with the search box:

- **Color gems:** as in the Collection's **Browse cards**: one click allows a
  color, a second requires it, a third clears it. **Exact colors** keeps only
  commanders of exactly the allowed colors, and the colorless gem adds colorless
  ones.
- **Price to buy:** a lowest and highest price at your cheapest chosen store.
  With either set, commanders you own and ones with no price are left out. Every
  one you don't own shows its store pills.
- **Can build:** 50% or 80% and up of its EDHREC deck fillable from your
  collection. It covers commanders you own that the Deck Builder's **Score
  completeness** button has scored.

- **How people build it:** EDHREC's deck types for that commander, most played
  first, each with its share of all the commander's tags (the Deck Builder shows
  the same). Decks with no tag are left out, and only the top types are listed,
  so the ones shown add up to less than 100%.
- **What you own of the typical build:** for the deck type you pick, the cards
  most often included (a consensus of what people play, not one real decklist),
  how many you own, the price of each one you're missing (for the printing shown) with a pill linking to
  each of your chosen stores (cheapest highlighted), the total to complete it, whether you own the commander (with the
  same pills to buy one), and the same "buildable from
  your collection" percentage the builder shows on commander tiles.
- **What that build is weak to:** the Matchups analysis from Analyze, run on
  the typical list, with a check mark on the answers you already own. Handy
  when someone keeps beating you with a commander and you want to know what to
  add to one of your decks, or when you're deciding what to build.

A commander's EDHREC data is fetched the first time you look at it and saved,
so only the first look at one that isn't saved yet needs the internet.

![Commander research: Teysa Karlov's deck types, what you own of the typical Aristocrats build and what it costs to finish](screenshots/commander-research.png)

## Fastest table kill

![Fastest table kill: a bracket's ten fastest decks built from your cards](screenshots/fastest.png)

On the **Fastest Table Kill** tab, pick a bracket (1-2, 3, 4, or 5 with no
limits) and it searches for the deck you can
build from your own cards that finishes all three opponents soonest on the
Turn Clock. It searches twice, and shows the two side by side:

- **Budget**, on the left: every deck costs at most $100 (type another amount
  in the box above that side), counting your cheapest copy of each card at
  today's prices, commander included. A card with no price is left out. Each
  amount keeps its own results, and a deck saved from this side has the
  builder's price limit already on.
- **Unrestricted**, on the right: any card you own.

Each result says what its 100 cards cost today. For each side:

1. every commander you own gets the deck Suggest would build, and a short
   goldfish;
2. the best 40 are rebuilt with the combos you own the pieces for and played
   again;
3. the best ten are listed as Suggest builds them, which takes minutes.

**Make this one faster** on a deck then swaps cards in that one deck, using
every core; press **Try for more swaps** for another round. (From a terminal,
`python3 -m brewlist.fastest 3 data --full` still swaps all ten, which takes
hours; add `--budget=100` for the budget side.) In that full search:

3. in the best ten, cards are swapped for others you own for as long as the
   kill keeps coming sooner (a card only takes the place of one with the same
   role, so each deck keeps Suggest's shape of lands, ramp, card draw and
   interaction), one pass over your collection each, then checked
   against the bracket (anything that pushed a deck over it is left out and the
   deck redone) and measured on new shuffles;
4. the fastest four of those are gone over again and again until a full pass
   makes them no faster, and then once more from there with the cards listed in
   another order (the practice games are shuffled by that order, so it is a
   fresh set of them and often turns up swaps the first set missed). Only the
   leaders get this, to save time, so a deck ranked fifth or lower might still
   have more in it.

In brackets 4 and 5 each of the ten is also taken by way of its bracket 3 deck:
swapped as a bracket 3 search would, then carried on with the higher bracket's
cards, and whichever route ends up faster is the one shown. Swapping only finds
the best deck near where it starts, and without this a deck could come out
slower than the same commander's bracket 3 deck, which is also allowed.

**Run all brackets** searches 1-2, 3, 4 and 5 one after another, budget and
unrestricted, for leaving overnight, and can swap cards in all ten decks of each while it's at it. The
queue runs on the server, so the page can be closed. One bracket failing
doesn't stop the rest, **Stop all** ends the whole run, and on a Mac the
computer is kept from idle sleep while a search is running.

In brackets 4 and 5 the **Allow two-card combos** box starts ticked; untick it
to search only decks without them. Each bracket and choice keeps its own saved
results, and you can look at those while another one is searching.

Opponents block, with made-up creatures: from turn 4 the player being attacked has plain
creatures (one on turn 4, up to four from turn 10) that block the biggest attackers.
A blocked creature that has no trample deals nothing to the player and dies if the
blocker can kill it, so creatures that would only die stay home unless the swing is
lethal or every attacker pings. Flyers and unblockable creatures mostly get past. This
makes wide ground decks look much slower than they used to. Untick **Opponents block**
on the page (or run `BREWLIST_BLOCKS=0 python3 -m brewlist.fastest 3 data --open`) for the
older search where every attacker connects; its results are kept in a separate file.

Decks are scored half with no interaction and half against removal: from turn 3 each
turn has a 40% chance that an opponent removes a creature, and if one of the deck's combo
pieces is on the battlefield they take that, before the biggest creature (a combo that is
waiting a turn for its creatures to act is broken up too, and has to be put together
again). This is what rewards counterspells, protection and a second way to win, and what
stops a deck that rests on one unprotected piece from ranking first. The commander's
removal and board wipes are only shown, not scored.

Each result shows how often the whole table is dead by turns 8 and 10 (with no
interaction, and again against removal), the typical turn, what was swapped and what the deck did before swapping, and how
it holds up against a board wipe and removal. **Save as a deck and open it**
puts it in your saved decks. Each card also says how the deck wins: by a
combo, by attacking, by damage and life loss without attacking, by commander
damage, or by poison, as a share of games. With several hundred commanders on an 8-core Mac the budget side of one
bracket takes about 30 minutes and the unrestricted side about 20, and swapping all ten decks as well takes hours.
Expect longer on battery or in a low power mode. A search uses all but one processor core, up to eight (four with less
than 16 GB of memory; `BREWLIST_WORKERS` sets the number), and a few GB of memory; results are kept per bracket until you search again, with a note when
your collection has changed since. Searching again with the same collection and
card data should give the same answer.
Each of the ten decks shows its own progress while it is being worked on. You
can move to other pages meanwhile, but stopping the app stops the search, so
**Shut Down** says so before it asks.

Combos and brackets come from Commander Spellbook. With the
[combo list](#combo-list) downloaded the search works them out on your computer.
Without it, it asks their server, which turns away bursts of questions and
sometimes errors, so the search asks at a gentle pace and retries; if it still
can't be asked, the results say so, and a deck marked "Bracket not checked" may
be over the bracket you picked.

Read "fastest" literally. Half the score is with opponents who remove nothing, and the
removal they have is one creature a turn at 40%, so draw, removal and protection that
don't bring a kill sooner can still be swapped out. It searches
a lot of decks, not all of them: the 40 that get a second look are chosen
before combos are counted, so a deck that only wins by combo can be missed.
And the simulator reads card text by patterns: if a result leans on a card in
a way that looks wrong, it may well be.

## Legalizer

The **Legalizer** tab takes a Moxfield or Archidekt link, like Compare does, and
a bracket (1-2, 3, 4 or 5), and lists what in the deck isn't legal, with the reason
on each card. When a deck loads, the Legalizer measures it first and starts on the lowest
bracket the deck fits (and says so, with what keeps it out of the bracket below); pick another bracket to see what it would take:

- **Has to go:** banned or not legal in Commander, outside the commander's
  colors, more copies than the format allows, and anything the bracket allows
  none of (Permanent Fast Mana in Bracket 3, every Game Changer in Bracket 1-2).
- **Over the bracket's limits:** too many Game Changers, Permanent Fast Mana
  Game Changers, more than one extra-turn card, mass land denial, or a two-card
  combo that loops, locks or wins. For the limits that are counts you choose which
  cards go, and the ones that turn up least in decks of your commander on EDHREC
  are marked as the suggested cuts. A card
  that has to go anyway isn't counted against a limit.

Each flagged card has **Find replacements**: cards you own that do the same job
and fit the commander and the bracket, and popular cards to buy with the price and
store link. Swaps are ranked by what the card does: a tutor for a tutor, a board wipe for a board
wipe, a mana rock for a mana rock come first, and the reason says which job they share. The swaps follow the way your deck is built: the Legalizer works out which of the
ways EDHREC lists your commander being played (Wheels, Lifegain, Group Slug...) your cards
belong to, and ranks cards that fit that build, and share tags with your other cards, first. The reason says in plain words what
they share ("makes opponents lose life (19 of your cards)"); Scryfall's own tag names are translated where their
meaning is certain (`brewlist/tag_wording.py`) and otherwise shown as they are.
The first look at a commander fetches those pages from EDHREC (kept after that); if EDHREC
can't be reached the swaps come from the commander's most common build. Hover any card picture to enlarge it, click it for the same lightbox as Browse (the card follows your pointer, foil and surge-foil effects, the printings you own with what each is worth, and the price history with what you paid), and
use the flip button on a double-faced card. A card you don't own says so and shows the cheapest store price instead. Each bracket button has an ⓘ that opens a popup that lays all five brackets side by side like Wizards' one-page graphic (what players expect, then each rule's limit per bracket), built from the same limits the checker uses, with the bracket you opened it from highlighted; click a heading to highlight another. A pair of cards that only makes a lock (no infinite loop, no win) shows under **Worth a look** as a softer warning: it isn't counted as illegal and nothing has to be cut. **Swap in** puts one into the list and checks again; each swap in the list has its
own **Undo** and **Change** (take that swap back and pick another card), so the
others stay; **Copy updated
decklist** gives you the text to paste back into Moxfield or Archidekt, and
**Save as PDF** opens your browser's print window on a plan of the deck: the
deck, commander and bracket, each swap (what comes out and why, what goes in,
whether you own it or must buy it, with price and store), a shopping list with a
total, anything still not legal, and the updated decklist. Choose "Save as PDF"
there. Picking
another bracket checks the same deck again from the original list, so you don't
have to paste the link twice. The checks run on this computer (the card database
and the combo list from Setup), so changing the bracket is instant.

![Legalizer: a deck checked against a bracket, with what is not legal and why](screenshots/legalizer.png)

**Check several decks at once** takes a list of deck links and checks them all
against one bracket; the **Send decks to Brewlist** bookmark brings in every
deck on a Moxfield or Archidekt folder page. Swaps are remembered for each deck
and bracket, so loading a deck again picks up where you left off. The **Card
list** panel keeps the cards you want to obtain, from any deck (the
+ on a replacement, or paste a list): mark each one off as you obtain it, and
copy or download the rest.

## Requirements

- Python 3.9+ (developed and tested on 3.14)
- pip
- git (needed to install and to check for updates -- see below)

## Install

```bash
git clone https://github.com/sevensixtwox51/brewlist.git
cd brewlist
pip3 install -r requirements.txt
```

If your Python install is "externally managed" (common on macOS with
Homebrew Python) and `pip3 install` refuses to run, add
`--break-system-packages`:

```bash
pip3 install --break-system-packages -r requirements.txt
```

On Windows, use `pip` and `python` instead of `pip3`/`python3` if those
aren't recognized (depends on how Python was installed).

## Updating

Both the web app and the CLI check for updates when they launch and only say
something if there is one (a banner on the Setup or Decks page, or a line in
the terminal). To check on demand, use the **Check for Updates** button on the
Setup page, or:

```bash
python3 brewlist_cli.py --update
```

Either one runs a plain `git pull`, so it only works if you installed with
`git clone` (not a downloaded ZIP). Restart the app afterward to run the new
code.

## Usage: web app (recommended)

Launch it:

- **macOS:** double-click `Brewlist.command`. If macOS says it can't be opened
  because it's from an unidentified developer (it does that when the file came
  from a ZIP download rather than `git clone`), right-click it and choose
  **Open**, or run `xattr -dr com.apple.quarantine Brewlist.command` once
- **Windows:** double-click `Brewlist.bat`
- **Linux:** run `./brewlist.sh` from a terminal
- **Any OS:** `python3 app.py`

It picks a free port (starting at 5050, since macOS's AirPlay Receiver often
uses 5000) and opens your browser. Close the terminal or use **Shut Down** to
stop it. If something long is still running (the fastest-deck search, rating
your commanders, a database refresh, a comparison and so on), **Shut Down**
lists it and what stopping would lose before you confirm; closing the terminal
doesn't ask. If the server stops answering, a banner says so and points you to Copy
Decklist so an open deck isn't lost. It also **quits by itself after 4 hours of
no use** (a tab left open doesn't count, and it never stops mid-job). Set
`BREWLIST_IDLE_EXIT_MINUTES` to change that (minimum 2, or `0` to turn it off;
it's off in Docker). `PORT`, `HOST` and `NO_BROWSER=1` are also available.

**From another device** (a phone, a tablet, another computer on your Wi-Fi): by default the server
answers only the computer it runs on. On a Mac, double-click `Brewlist (other devices).command`
instead: it asks for a password to require (Enter for none), opens Brewlist here as usual, and prints
the addresses to type on the other device (`http://<this computer's address>:<port>`, and
`http://<its name>.local:<port>` on a Mac). On any system, the same thing is
`HOST=0.0.0.0 BREWLIST_PASSWORD=something python3 app.py`. Anyone on the network can use Brewlist while
it is open, so set a password unless the network is yours alone: it is asked for once per device, then
remembered for 30 days, and five wrong tries lock that device out for a minute. While open to the
network, Flask's debug console is switched off. To skip the question, put `BREWLIST_PASSWORD=...` in a
file called `brewlist.local.env` next to the launcher (it is kept out of git).

At a plain `http://` address like that, the other device's browser hides its clipboard from the page and
will not offer to install Brewlist as an app (both need `https`). Copy buttons still work: where the browser
refuses, the deck list opens in a box with **Select all** to copy from by hand. To install it as an app
(Chrome on Android: menu, **Install app**, or the **Install app** button in a page's top bar) the page must be
served over `https`, for example with [Tailscale Serve](https://tailscale.com/kb/1312/serve), which gives the
computer a real certificate on your own private network.

The first time, the home page points you to **Setup**: upload your ManaBox collection export (`.csv`;
drag it onto the drop zone or click to choose it), then go back and pick a tile.
The collection is remembered, so you only return to Setup (the **⚙** gear, or **Settings**
on the home page) to replace it.

**To build a deck**

1. On the **Decks** page, click **Brew something new**
2. Pick a commander: a new deck starts on the commanders you own (**Score
   completeness** shows which you can build best); hit **★** on one
3. Hit **Suggest cards** and review the picks (or **Quick suggest**), then add or
   swap cards by hand
4. **Analyze Deck**, then **Save**, **Copy Decklist** or **View full report**

**To compare a decklist**

1. On the **Decks** page, paste a Moxfield or Archidekt deck URL, or **Paste a card list instead**
2. Hit **Compare**

Both tools use a local card database (prices, legality, Game Changers, Oracle
Tags). The first run downloads about 325MB from MTGJSON, which takes under a
minute, and then it's refreshed weekly or from the Setup page's **Refresh
Database** button. Each deck is remembered as a "project": a brew picks up where
you left off, and a compared deck recalls its saved overrides and options the
next time you paste the same URL.

## Combo list

**Download Combos** on the Setup page saves
[Commander Spellbook](https://commanderspellbook.com)'s published combo list
(about 34MB to download, about 85MB on disk) so that combos and bracket
estimates no longer depend on their server being up, and your card names aren't
sent there for them. Combos are looked up the way their site does it: the cards
you hold or are one short of, inside your commander's colors. Press **Update
Combos** now and then for newer ones; nothing downloads it by itself.

The two things a bracket also needs, mass land denial and extra turns, come with
the card database, from the same Scryfall tags Commander Spellbook uses. A
database built before this feature needs one **Refresh Database**.

One thing still asks their server: the Spellbook power rating badge (Core,
Spicy and so on) in Analyze and compare reports. If they're down it is left off.

## Usage: Docker

A `Dockerfile` and `docker-compose.yml` are included for the web app (the
CLI isn't containerized). There's no published image — Docker builds it
from source, so you still need the repo on your machine first:

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/)
   (macOS/Windows) or Docker Engine + the Compose plugin (Linux), and make
   sure it's running.
2. Clone the repo (same as the [Install](#install) step above — no need
   for the `pip3 install` part, the container handles its own
   dependencies):
   ```bash
   git clone https://github.com/sevensixtwox51/brewlist.git
   cd brewlist
   ```
3. Build and start it:
   ```bash
   docker compose up -d
   ```

Then open `http://localhost:5050`. Your ManaBox collection, saved
decks/brews, and the local MTGJSON price index live in a named Docker
volume (`brewlist-data`), so they survive `docker compose down` and
rebuilds — remove that volume if you ever want a clean slate.

To use a different host port, edit the `ports:` line in
`docker-compose.yml` (e.g. `"6000:5050"`), or without Compose:

```bash
docker build -t brewlist .
docker run -p 5050:5050 -v brewlist-data:/app/data brewlist
```

The in-app **Check for Updates** button can't pull updates from inside the
container itself (there's no git checkout in there to pull), so clicking
it just tells you to update from the host instead — same two commands
either way:

```bash
git pull
docker compose up -d --build
```

## Usage: CLI

```bash
python3 brewlist_cli.py
```

Menu-driven — it'll ask for the deck URL, look for a ManaBox export in
`~/Downloads` (or wherever you point it), and let you choose which report
formats to generate (HTML / Markdown / CSV, or all three).

Or scripted, for automation — `--open` generates the HTML report and opens
it in your browser:

```bash
python3 brewlist_cli.py https://moxfield.com/decks/... --open
```

(An Archidekt URL works the same way: `https://archidekt.com/decks/... --open`.)

Every card is priced from its cheapest printing using the local card
database described above (downloads automatically the first time, then
instant). Use `--refresh-price-index` on its own to force-update that
database sooner than its automatic weekly refresh.

Run this for the full flag list:

```bash
python3 brewlist_cli.py --help
```

## Where your data lives

Everything the app remembers — your uploaded collection, any saved
per-deck overrides, your store-pricing preference, and the local card
database (see above) — is stored locally under `data/`, which is
excluded from version control (`.gitignore`). Nothing leaves your
machine except the calls to Moxfield's, Archidekt's, Scryfall's,
MTGJSON's, EDHREC's, and (for Commander decks) Commander Spellbook's
public APIs/pages needed to fetch decklists, prices, combos, and
commander popularity/synergy data. Without the [combo list](#combo-list),
Commander Spellbook is sent the card names of decks it is asked about, including
Fastest table kill's candidates; with it, only for the rating badge.

## Sideways cards

Split cards, Rooms and the front of Battles are printed sideways. Scryfall serves
them as a portrait picture turned on its side, so Brewlist turns them back for the
big views: the hover preview, the zoom in Collection insights and Browse, Commander
research, and every lightbox show them horizontally and larger. (Small thumbnails
stay as Scryfall serves them.) Which cards are sideways comes from the card
database, your collection, or a one-time Scryfall lookup that is remembered.

## Without internet

Brewlist keeps working from what it has stored: the builder, Suggest and
Optimize, Analyze, the goldfish sims and Collection insights all run
locally, using the card database, prices and EDHREC data from the last
time you were online. Card images are saved under `data/image_cache/` the
first time you see them, so cards you've already looked at still show;
ones you haven't are blank until you're back online (or save them all ahead of
time, below). Things that need the
internet say so instead of failing quietly: pasting a Moxfield or Archidekt
link, Check for Updates, and refreshing the card database. The tokens list needs
the internet the first time it sees a card (offline it says which cards it
could not check). Combos and
bracket estimates work offline with the [combo list](#combo-list); without it,
Analyze shows "combo lookup unavailable" rather than "0 combos" when Commander
Spellbook can't be reached. The image cache grows as you browse (roughly
15 KB per small card image, 100 KB per full-size one); delete the
`data/image_cache/` folder any time to clear it.

**Save all my card pictures** on the Setup page downloads the pictures ahead of
time, for every card you own and every card in your saved decks (roughly 1 GB
for every 4,500 different cards). It shows how far it has got and can be
stopped and picked up later. After one full download, new cards are saved on
their own when you import your collection or save a deck; Stop turns that off
until you press the button again.

Scryfall sometimes replaces a new card's picture (a photo of a foil Secret Lair
card swapped for a cleaner scan). Brewlist looks for that once a day on its own
for cards released in the last 60 days, and **Check for new card pictures** on
the Setup page does it right away and names the cards whose picture changed.

## The log

Brewlist keeps a small log at `data/app.log` (about 1 MB, the last three
files kept) so a problem can be looked at after the fact instead of lost
when the terminal window closes. It records server errors with their full
traceback, one line per page or data request with how long it took (slow
ones, over 3 seconds, are marked `SLOW`), failed requests, start and stop
with the version, the card database rebuild, and errors the browser itself
saw (a script that threw, a request that failed or took over 8 seconds).
It never records card names, deck names, your collection, search text or
anything in a web address after the `?`, and it is never sent anywhere;
the `data/` folder is not part of the repository. Delete the file any time.

## Uninstalling

**Non-Docker:** stop the app (the **Shut Down** button, or close the
terminal window), then delete the folder you cloned into. Everything
Brewlist stores — your collection, saved decks, the price index — lives
inside that same folder under `data/`, so deleting it removes everything
in one step. The `flask`/`rich`/`pyfiglet` packages `pip3 install`d
earlier are small, shared Python libraries other tools may also use, so
there's no need to remove them separately unless you want to
(`pip3 uninstall flask rich pyfiglet`).

**Docker:**

```bash
docker compose down --rmi all -v
```

Stops and removes the container, the image Docker built, and the
`brewlist-data` volume (your collection, price index, saved decks) in one
step. Then delete the cloned folder the same way as above.

## Support

Brewlist is a free, personal project — if it's saved you time or money
building your next deck, consider [buying me a coffee on
Ko-fi](https://ko-fi.com/imtotallymeh). Not required, but always
appreciated!

### About the store links

Wherever MTGJSON supplies one, Brewlist uses **MTGJSON's own affiliate links**
for the TCGplayer, Card Kingdom and Cardmarket buy buttons (they go through
`mtgjson.com/links/...` and then on to the store). Those clicks support
[MTGJSON](https://mtgjson.com), which provides the card and price data this
whole app runs on, and it costs you nothing extra. The other links, such as
ManaPool's, are built by Brewlist and are plain links to the store. Brewlist
itself earns nothing from any of them; the Ko-fi button above is the only
thing in the app that does.

The enlarged card can also list the printings you don't own with their market
prices. That list is asked of Scryfall when you open it, and its TCGplayer
links are Scryfall's own affiliate links.

## Legal

The Stained Glass theme uses [Grenze Gotisch](https://github.com/Omnibus-Type/Grenze-Gotisch), under the SIL Open
Font License ([copy](static/fonts/GrenzeGotisch-OFL.txt)).

Brewlist is unofficial Fan Content permitted under the
[Fan Content Policy](https://company.wizards.com/en/legal/fancontentpolicy).
Not approved/endorsed by Wizards. Portions of the materials used are property of
Wizards of the Coast. ©Wizards of the Coast LLC.

**Where things come from:** card images and Oracle Tags from
[Scryfall](https://scryfall.com), card and price data from
[MTGJSON](https://mtgjson.com), combos from
[Commander Spellbook](https://commanderspellbook.com), and commander popularity
and synergy from [EDHREC](https://edhrec.com). Brewlist is not affiliated with,
endorsed by or sponsored by any of them, or by Moxfield, Archidekt, ManaBox,
TCGplayer, Card Kingdom, ManaPool or Cardmarket. Their names and trademarks
belong to their owners.

**Symbols:** costs and colors are shown with Brewlist's own letters on colored
gems, not Wizards' mana symbols. The lettering is
[Cinzel](https://github.com/NDISCOVER/Cinzel) by The Cinzel Project Authors,
under the [SIL Open Font License](brewlist/symbol_font_OFL.txt).

**Card art:** where a picture is cropped to the art alone, the artist's name and
the copyright line are shown in its corner.

**Licence:** Brewlist's own code is under the [MIT License](LICENSE). That
doesn't cover what belongs to others: card images, names and text, and the data
from the sources above.

**No warranty:** prices, legality, bracket estimates and simulation results can
be wrong or out of date. Check before you buy, sell or rely on them.

## Project layout

The two entry points (`app.py`, `brewlist_cli.py`), the launchers, `static/` and `data/` sit in the project folder. Everything they share lives in the `brewlist/` package next to them.

| File | Purpose |
| --- | --- |
| `brewlist/brewlist_core.py` | Shared logic: Moxfield/Archidekt/Scryfall/MTGJSON fetching, ManaBox parsing, price comparison, HTML report rendering. No UI dependencies — imported by both entry points below. |
| `brewlist/deck_builder.py` | Deck Builder logic: owned-collection browsing data, the fill-the-gaps Suggest heuristic (now synergy-weighted, see `brewlist/edhrec_data.py`), the Optimize combo-completion pass, brew-to-report conversion. No UI dependencies — imported by `app.py` only (the Deck Builder is web-app only). |
| `brewlist/edhrec_data.py` | EDHREC commander-popularity ranks and per-commander card synergy scores — the real, non-AI data source behind the Deck Builder picker's popularity badges and Suggest/Optimize's synergy weighting. No UI dependencies — imported by `brewlist/deck_builder.py`/`app.py`. |
| `brewlist/looks.py`, `static/looks/` | The themes picked in Settings: the list and picker, one stylesheet each, and `common.css` which keeps theme colour off card art. `scripts/make_color_scenes.py` and `make_glass_window.py` draw their artwork; `make_look_previews.py` takes the pictures in Settings. |
| `brewlist/built_decks.py` | Decks marked Built: which cards they are holding, and the "In &lt;deck&gt;" label every page draws. |
| `brewlist/synergy.py` | Deck-plan recognition: what an engine commander wants (sacrifice, tokens, counters, ...), used by the autobuilder and the plan guard. |
| `brewlist/tag_synergy.py` | Scryfall Oracle Tags from the local card database: tag search, "Works with…" and similar-card suggestions. |
| `brewlist/mana_sim.py`, `brewlist/turn_clock.py` | Goldfish simulations behind the Analyze panel's Mana Sim and Turn Clock. |
| `brewlist/duel.py` | The Duel section of Analyze: two decks play the Turn Clock engine against each other, with this module as referee (attacks, blocks, removal, wipes). |
| `brewlist/index_worker.py` | Runs Refresh Database and Download Combos in their own process so the web app stays responsive while they download and rebuild. |
| `brewlist/spellbook.py` | The saved copy of Commander Spellbook's combo list: downloads it and looks up a deck's combos. |
| `brewlist/collection_insights.py`, `brewlist/collection_page.py` | The Collection insights page: the calculations (read-only, nothing from the builder or compare code) and its page. |
| `brewlist/collection_health.py` | The collection health score on that page: reads the saved commander ratings and the roles-by-color counts, and blends them into one number. |
| `brewlist/matchups.py` | The Matchups section of Analyze: what a deck is weak to and strong against (read-only, local data). |
| `brewlist/research.py`, `brewlist/research_page.py` | The Commander research page: the calculations (read-only, built on EDHREC's saved data and the Matchups analysis) and its page. |
| `brewlist/sitenav.py` | The row of tabs along the top of every page past the launch screen. |
| `brewlist/fastest.py`, `brewlist/fastest_page.py` | Fastest table kill: the search (run as its own process, on several cores) and its page. |
| `brewlist/cardbox.py` | The Browse card lightbox (held-in-hand tilt, foil and surge-foil effects, the printings you own, the price history chart), shared by Browse, the Legalizer, the compare report and the Deck Builder. |
| `brewlist/thumb_lightbox.py` | The glue between a card picture and that lightbox on the compare report and the Deck Builder: stepping through a section, opening on the printing and face shown, your collection from `/collection/browse`. |
| `brewlist/report_lightbox.py` | What the compare report's tiles tell the lightbox (name, type line, price at the cheapest store, the section). |
| `brewlist/legalizer.py`, `brewlist/legalizer_page.py` | The Legalizer: what in a deck isn't legal for a bracket and what could replace it, and its page. |
| `brewlist/pasted_list.py` | Comparing from a pasted card list, and the "Compare this deck" bookmark, for sites Brewlist can't read. |
| `brewlist/price_history.py` | Keeps the daily price history of the printings you own (from MTGJSON) and works out the value-over-time series and card price changes. |
| `brewlist/searchsyntax.py` | The Scryfall-style search language (`t:`, `o:`, `mv`, `c:`, `id:`, `s:`, `is:`, `-`, `or`) and the **?** examples popover shared by the builder and Browse. |
| `brewlist/clearable.py` | The × inside the search boxes (builder, Browse, Research) that clears what was typed. |
| `brewlist/cardpic.py` | The shared card picture for the Legalizer, Fastest table kill and Commander research: hover to enlarge, a Flip button on two-faced cards, a click that opens the Browse lightbox, the foil star, shimmer and a surge foil's moving bands (from `/collection/finishes`). |
| `brewlist/formatjs.py` | `esc`, `fmt` and `money` ($1,234.56) written once for every page script. |
| `brewlist/analysis_ui.py` | The full analysis in the compare report: draws the builder's Analyze checks (from the same `/builder/*` endpoints) for the compared deck. |
| `brewlist/applog.py` | The local log (`data/app.log`): server errors, request timings, and errors the browser reports. |
| `brewlist/focal.py` | Frames commander art in banners and deck tiles: a quarter of the way down, sideways on the part that stands out, or wherever you clicked with Adjust art. |
| `brewlist/tokens.py`, `brewlist/tokens_ui.py` | The Tokens You May Need panel: which tokens a deck's cards make (Scryfall, saved per card) and the panel shared by Analyze and the report. |
| `brewlist/picture_store.py` | **Save all my card pictures** on Setup: downloads into `data/image_cache/` the pictures of your cards and your saved decks' cards, and tops them up after an import or a saved deck. |
| `brewlist/matchups_ui.py` | The Matchups panel's look and HTML, shared by Analyze and Commander research. |
| `app.py` | Flask web app, including the Deck Builder (`/builder`). The `static/` folder next to it holds the logo and the cost and color symbols. |
| `brewlist_cli.py` | Terminal CLI (interactive menu or scriptable flags). |
| `Brewlist.command` | macOS double-click launcher for the web app. |
| `Brewlist (other devices).command` | The same, open to other devices on your network (asks for a password to require). |
| `Brewlist.bat` | Windows double-click launcher for the web app. |
| `brewlist.sh` | Linux/other-POSIX launcher for the web app (run from a terminal). |

## AI disclosure

This project is built almost entirely by AI (Claude Code) — see
[AI-DECLARATION.md](AI-DECLARATION.md) for what that means in practice.
That's about the *code*, though — every feature the app itself runs
(pricing, legality, budget alternatives, Suggest, Optimize, commander
popularity/synergy) is a deterministic heuristic over real data
(Scryfall Oracle Tags, MTGJSON, Commander Spellbook, EDHREC), explicitly
*not* an AI guess. The app makes no AI calls at runtime.

<p align="center">
  <a href="AI-DECLARATION.md"><img src="https://img.shields.io/badge/%E4%B7%BC%20AI--DECLARATION-auto-ede9fe?labelColor=ede9fe" alt="AI-DECLARATION: auto" height="28"></a>
  <a href="https://www.realgoodai.org/real-rating"><img src="https://images.squarespace-cdn.com/content/v1/677c1269fe60517a0976d6fc/fbf2122d-5b3f-474d-8466-bc18298c15e2/5+REAL+rating%404x.png" alt="REAL Rating: Level 5, Full AI" height="28"></a>
</p>
