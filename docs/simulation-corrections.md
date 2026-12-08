# Simulation corrections (to fix in one pass)

Running list from the 2026-12-07 review of the goldfish (`brewlist/mana_sim.py`, `brewlist/turn_clock.py`).
Add to it as we talk; fix everything together, then re-measure the saved Fastest decks.

## STATUS (updated 2026-12-07)

Done and pushed: items 1 (hand size, no maximum, +/- rules, discards to the graveyard), 2 (conditional tapped lands), 3 (Evolving Wilds,
Terramorphic, Fabled Passage), 4 (Phyrexian mana), 5 (Temple scry, cycling and landcycling; pain-land life still not charged), 6
(extra land drops), 8 (Icetill: two drops), 9 (Land Tax with opponent land counts), 10 (self cost reductions, affinity, delve, convoke,
improvise; emerge still open), 12 (land profiles, Eye of Ugin, Cloud Key / Urza's Incubator by chosen type, first-spell discounts).
Also done from the audit: Vehicles (crew), Spacecraft (station), scry/surveil, X spells, "draws when it deals combat damage".

Still open from this list:
- Item 7: aura ramp, devotion and count lands (Cabal Coffers, Gaea's Cradle, Nykthos), mana doubling.
- Item 11: free spells (Omniscience, Through the Breach, Breaching Dragonstorm, Mizzix's Mastery, Zaffai, ...).
- Item 12: "historic", Wisdom of Ages, Jin-Gitaxias (opponent hand size) in the Duel.
- Item 13: what the audit still shows. `python3 -m brewlist.coverage --gaps` lists every unread wording, and the Collection Insights
  page shows the same with the cards behind each. Main families left: Kicker, Warp, Teamwork, Storied, Unleash, Increment, Foretell,
  Overload, Disguise, Harmonize, Encore, Ninjutsu, Cipher, "enters with X counters" on non-X cards, Changeling, count-based sizes
  ("power equal to the number of lands"), mana sinks that pump the team, and about 1,900 cards with one or two card-specific lines.

## Checked and correct (no change)

- Draws are random: each game reshuffles; seed fixed so runs repeat. Turn 1 draws (no skipped first draw).
- Opening hand: free first mulligan, then London; keeps 2-5 lands (`mana_sim._opening_hand`).
- Unconditional tap lands ("This land enters tapped.") enter tapped, including gain lands (life is gained).
- Shock lands enter untapped and pay 2 life. (They never choose tapped to save life; fine for a goldfish.)
- Bond lands ("unless you have two or more opponents") count untapped: right for Commander.

## To fix

### 1. Maximum hand size at cleanup (biggest) -- not modeled
- The hand just grows. Top Kefka deck, 400 games, share of games starting a turn with more than 7 cards:
  turn 3 6%, turn 5 14%, turn 6 30%, turn 7 44%, turn 10 85%.
- Combo pieces and tutor targets that a real game would have discarded stay in hand, which favors draw-heavy decks
  (the ones the search picks).
- Fix: at end of turn discard down to 7 (extra lands past need first, then highest-cost spells that can't be cast yet;
  never combo pieces or tutors). Exception: "no maximum hand size" cards (Reliquary Tower, Thought Vessel, Spellbook,
  Library of Leng, ...). Discarded cards go to the graveyard (matters for recursion, delirium-style counts).
- Nothing in the code reads hand-size text today (grepped). Owned cards that touch it: Reliquary Tower (land) and
  Thought Vessel (rock) "no maximum hand size" while out; Wisdom of Ages (spell) "no maximum hand size for the rest of
  the game"; Doctor Octopus, Master Planner "your maximum hand size is eight"; Jin-Gitaxias, Core Augur "each
  opponent's maximum hand size is reduced by seven" (only the Duel has opponent hands: their limit would be 0).
- Read it from oracle text, not a name list: "no maximum hand size", "maximum hand size is increased by N",
  "maximum hand size is N", "is reduced by N" (opponents). 85 cards in the index mention hand size, 7 owned.

### 2. Conditional "enters tapped unless" lands -- always counted untapped
`mana_sim._CONDITIONAL_TAPPED_RE` treats every conditional land as untapped.
- Fast lands ("unless you control two or fewer other lands": Blackcleave Cliffs; Starting Town: untapped only on
  turns 1-3) should enter tapped from about the fourth land on.
- "Unless you control two or more other lands" (Deserted Beach, Shipwreck Marsh) and "two or more basic lands"
  (Smoldering Marsh) are the slow kind: tapped on the first land or two, untapped after.
- Rule for all of them: read the condition and check it against the battlefield (and turn) instead of a blanket
  "untapped".
- Check lands (Dragonskull Summit, Clifftop Retreat): untapped only if a land of the named type is out.
- Reveal lands ("if you reveal"): untapped only if the hand holds a matching card.
- Mystic Sanctuary-style ("three or more other Islands") are mostly tapped.
- Keep bond lands untapped.

### 3. Evolving Wilds / Terramorphic Expanse / Fabled Passage -- modeled as an untapped land
- Real: sacrifice (and the land taps itself away) and the fetched basic enters tapped, so no mana from it that turn.
  Currently they give mana at once, about a turn fast. Fabled Passage fetches untapped only with four or more lands.
- Bloodstained Mire-style fetches (untapped fetch, pay 1 life) are right.
- Also: fetched basics never leave the library (no thinning); minor.

### 4. Phyrexian mana on non-commander cards -- always paid with mana
- `deck_builder._color_pips` counts `{B/P}` as a full colored pip, and the card's mana value includes it.
- Only the commander (`castable_cost`) pays life. Owned cards affected: Dismember, Gitaxian Probe, Noxious Revival
  (K'rrik is already handled). Low priority.
- Fix when we do it: let a spell with Phyrexian symbols pay 2 life per symbol when short of mana, within the life budget.

### 5. Smaller land details (low priority)
- Temples: the scry 1 isn't modeled.
- Canyon Slough-style cycling lands: cycling isn't modeled.
- Pain lands / Mana Confluence: the life lost per tap isn't charged (only matters where life is read).

### 6. Extra land drops -- not modeled (one land per turn, always)
- `mana_sim.Table.begin_turn` plays exactly one land. Nothing reads "you may play an additional land".
- Cards (owned ones in bold): **Icetill Explorer**, **Exploration Broodship** (station 3+; Spacecraft/station isn't
  modeled at all, profile is None), Azusa, Oracle of Mul Daya, Exploration, Burgeoning, Explore, Growth Spiral,
  Thalia and the Gitrog Monster, Ka-Zar, Mole Man... (11 owned cards match "additional land" / lands-from-graveyard
  text). Read the text, don't name-list.
- Effects: more lands in play sooner; the land a draw-heavy hand would otherwise sit on gets played.

### 7. Ramp that isn't modeled (checked against real cards)
- Modeled: rocks and dorks of mana value 3 or less (`_classify`), bigger mana permanents through the permanent profile
  (Thran Dynamo, Gilded Lotus, Sol Ring), land-fetch spells up to mana value 4 (Cultivate, Rampant Growth, Sakura-Tribe
  Elder, Three Visits), Treasure and Eldrazi Spawn makers.
- Not modeled: one-shot rituals (Dark Ritual, Lotus Petal, Jeweled Lotus), aura ramp (Wild Growth, Utopia Sprawl),
  Explore / Growth Spiral (the extra land drop), Smothering Tithe, devotion/count lands (Cabal Coffers, Gaea's
  Cradle, Nykthos: counted as a plain one-mana land or not at all), mana-doubling effects.
- Dockside Extortionist: confirm its Treasure count (the profile has no mana; Treasures come from ETB effects).

### 8. Lands from the graveyard (Icetill Explorer, Ramunap Excavator, Crucible of Worlds) -- modeled, thin
- Modeled: one land per turn from the graveyard, only when no land came from hand that turn
  (`turn_clock.py` near the "a land drop from the graveyard" comment).
- **Icetill Explorer is wrong today**: it says "You may play an additional land on each of your turns" AND "play lands
  from your graveyard", so it should play up to two lands a turn (hand + graveyard, or two of either). The sim's
  `if not entered and ...yard_lands` check only plays a graveyard land when no hand land was played. Ramunap and
  Crucible are right to be one drop; Icetill is not.
- Gaps: it doesn't pick the better of hand vs graveyard land; the yard only fills from spells, milled cards and
  destroyed permanents (a sacrificed fetch land and discards from the hand limit should land there). Icetill's
  landfall mill (mill a card per land entering) should feed it too.

### 9. "If an opponent controls more lands than you" cards -- do nothing (no opponent land counts)
- **Land Tax** (owned): "At the beginning of your upkeep, if an opponent controls more lands than you, you may search
  for up to three basic lands and put them into your hand." The sim gives it no profile; it is a plain enchantment.
- Same family, not owned: Weathered Wayfarer, Archaeomancer's Map, Gift of Estates-style cards.
- Needs a decision on opponent land counts (see open points). The three basics go to the hand, so they interact with
  the hand-size discard (item 1).

### 10. Cost reduction -- only two shapes modeled
- Modeled (`cost_of` in turn_clock): "[type/color/Goblin] spells you cast cost {N} less" permanents (Foundry Inspector,
  Eye of Ugin, medallions), the same from the command zone (eminence), "this costs {1} less for each creature"
  (Blasphemous Act), and life for black pips (K'rrik).
- Not modeled (grep finds no code for any): affinity (owned: Gate Colossus, Refurbished Familiar, Thrumming Hivepool,
  Cantankerous Keepers, Salt Road Packbeast, Pearl-Ear, Urza Chief Artificer, Borg Cube), delve (owned: Treasure
  Cruise, Dig Through Time, Afterlife from the Loam: sim pays full cost, so draw is undercounted), convoke (Bloodline
  Bidding, Return to the Ranks, Vote Out, Winter), improvise (Arc Reactor, Ironheart), emerge (Abundant Maw), undaunted,
  and "costs {X} less where X is ..." (Ghalta-style: total power; Fungal Colossus-style counts).
- Ramp spells cast in `Table.begin_turn` use full mana value, so a cost reducer never discounts a rock or dork.

### 11. Free spells -- cascade, Ur-Sphinx and two emblems only
- Modeled: cascade / discover (`cascade()`), "cascade, cascade" (Zhulodok), Ur-Sphinx's free cast, Tamiyo and Chandra
  emblems, Kaalia-style "put a creature from hand onto the battlefield tapped and attacking".
- Not modeled: Omniscience (cast from hand free), Through the Breach, Breaching Dragonstorm, Mizzix's Mastery, Terminal
  Velocity-style cheats ("put a permanent card from your hand onto the battlefield" that isn't tapped and attacking:
  check The Ur-Dragon), alternate costs (evoke, pitch, sacrifice-a-land), suspend / "cast without paying" from other
  zones. Read the text rather than name-listing.

### 12. Cost reducer details (checked card by card)
- CORRECTION: Eye of Ugin does NOT work. `_prepare` keeps a profile only for spells (`card["profile"] = profile if kind == "spell"`),
  so any land with an ability beyond mana loses it: Eye of Ugin's discount, Nykthos, Cabal Coffers, Field of the Dead...
  Found by the coverage audit (`python3 -m brewlist.coverage --card "Eye of Ugin"`).
- Fine: Foundry Inspector, The Fire / Water / Wind Crystal (color spells {1} less), medallions, Helm of
  Awakening, Goblin Warchief, Etherium Sculptor, Bontu's Monument. Their other abilities were not checked.
- Eye of Ugin: "Colorless Eldrazi spells" is read as "Eldrazi spells" (the word Colorless can't match a type line), so a
  colored Eldrazi would be discounted too. Rare.
- Choose-a-type reducers do nothing (profile is None): **Cloud Key**, **Urza's Incubator** (owned), Herald's Horn.
  Fix: choose the type the deck has the most spells of (Incubator / Herald's Horn: the creature type with the most
  creatures), then discount it as above.
- "First [legendary creature] spell each turn costs {2} less" (**Serah Farron**) is not read (no discount).
- Historic (Jhoira's Familiar): parsed but never applies; "Historic" isn't a word in any type line. Needs artifact /
  legendary / Saga.
- `cost_of` only lowers generic mana (never a colored pip), which is right.

### 13. Found by the coverage audit (`python3 -m brewlist.coverage --gaps`)
- Lands drop their profile (above). Lands with "enters tapped" plus another condition (Command Bridge, Field of the Dead,
  Maze's End) count untapped. Top families of unread lines are in `data/coverage.md`: Equip, Station/Crew, Warp, Kicker,
  Temple scry, surveil, cycling, Devoid, Changeling, "look at the top card any time".
- Four tests (`tests/turn_clock/test_coverage.py`) name cards that are gaps today; change them when a gap is taught.

## After fixing
- Add tests (hand discard; fast land tapped late; Evolving Wilds tapped; Phyrexian paid with life).
- Re-measure saved decks (`python3 -m brewlist.fastest` re-measure / `--how`), since scores shift.
- Rerun bracket 4+ search with the corrected rules (~3.5-4 h).
- Update README / Turn Clock about text if the "what it ignores" list changes.

## Open discussion points
- DECIDED (2026-12-07, option 3): model opponent land counts for Land Tax and friends: each opponent makes a land drop
  about 85% of turns, your seat random per game; Land Tax fires when the best opponent has more lands than you.
