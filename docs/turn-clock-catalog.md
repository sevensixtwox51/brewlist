# Turn Clock catalog: what the engine has been taught

The Turn Clock (`brewlist/turn_clock.py`) is **rule-based, not trained**. Nothing learns from games. Everything it knows
about a card is a pattern that reads the card's rules text, plus the code that acts on what was read. This page is the
index of those readings, so a new one can be added without rediscovering the old ones.

`tests/turn_clock/test_catalog.py` reads the tables below. It fails when an example card stops being read, or when the
code gains a field that isn't listed here.

## How a card is read

1. `_profile(entry, info, stats)` turns one card's text into a profile: a dict of what it adds to the clock. The card's
   own name becomes `~`, reminder text is dropped, and sentences that only apply in a case the clock doesn't follow are
   removed first. A "choose one" card (also "choose two", "one or both", "one or more") keeps only its best modes by
   `_pick_modes`: damage to opponents scores highest, then bodies, cards, mana, counters. The audit marks the modes it
   dropped as alternatives, not gaps.
2. `_effects_in(text)` reads what a single trigger or ability does. Its results sit inside the profile (`on_cast`,
   `on_attack`, `death`, `etb_special`, `activated` and so on).
3. `_prepare(entries, combos)` adds what belongs to the card rather than the board: tutors, reanimation, rituals,
   flashback, prepared spells, back faces.
4. `_game()` plays the turns and acts on all of it.

A field that is read but never used in `_game()` does nothing, and a field missing from `_useful()` can make a card
with only that ability vanish from the game.

## Adding a family

1. Collect the family, not the card: search the card index for the wording and read several, including the odd ones.
2. Follow the whole ability: condition, price, timing, which creatures it names, drawback. If part can't be followed,
   leave that part under-read (never free) and add it to the gaps below.
3. Add the pattern and the field in `_profile` (default in the profile dict, name in `_useful`), then the behaviour in
   `_game`.
4. Add a test with a made-up deck in `tests/turn_clock/`, and a row here.
5. Check what moved:

   ```bash
   python3 tests/run.py
   ```

   ```bash
   python3 tests/clock_check.py changed
   ```

   ```bash
   python3 tests/clock_check.py decks
   ```

   `changed` should list only the cards you meant to touch.
6. After a Fastest table kill search, read the cards it swapped in against their text. The search hunts for the cards
   the engine overrates, so it finds misreadings faster than anything else:

   ```bash
   python3 tests/clock_check.py search
   ```

To see how one card is read: `python3 tests/clock_check.py read "Card Name"`.

## Abilities read from the card

Examples are separated by `;`. "Tests" names the files in `tests/turn_clock/` (without `test_`) that use an example;
"none yet" means the reading has no test of its own.

### Damage and life loss

| What is read | Fields | Example cards | Tests |
|---|---|---|---|
| A mana sink that pumps the whole team until end of turn ("{4}{W}: Creatures you control get +1/+1"): paid as often as the spare mana allows before blocks | `team_pump` | Dawnwing Marshal; Dwarven Provisioner | triggers |
| A creature whose power and toughness are the lands you control, or the cards in your hand (counted when it fights, after the spells are cast) | `cda` | Harmonious Grovestrider; Lumra, Bellow of the Woods; Psychosis Crawler | triggers |
| "At the beginning of each end step, each opponent loses life equal to the life that player lost this turn": the turn's damage and life loss, dealt again at your end step | `end_double` | Archfiend of Despair | triggers |
| A creature that grows for each thing you control, or while a condition holds (lands, Mountains, artifacts, a creature type, your life, spells cast this turn, equipment attached, two or more creature or instant/sorcery cards in your graveyard) | `self_boost` | Desert Were-Worm; Gigantoad; Boneclub Berserker; Angel of Vitality; Killmonger, Scourge of Wakanda | triggers |
| A creature that pumps itself when it attacks (for each other creature or each of a kind you control, or while you control a creature with power 4 or greater); counted only on turns it swings | `self_boost` | Eagle of the Great Shelf; Bag End Porter; Courageous Goblin; Ruby, Daring Tracker | triggers |
| "At the beginning of combat on your turn" it pumps a creature (+N/+0, up to two, or +its power), or puts counters equal to its power on another creature (that creature gains haste, so a new body can swing at once) | `combat_pump`, `combat_counters` | Haradrim Spearmaster; Markov Waltzer; War Machine, Legacy of Iron; Halana and Alena, Partners | triggers |
| An end-step payoff when the turn went a certain way (gained life, drew three, a player lost 4, cast nothing, you attacked (Raid), a creature died (Morbid), the creature is tapped at the second main phase (Survival)); the same at the beginning of combat on your turn (a creature with power 4, total power 8, two spells cast, two cards drawn: a counter on itself, a card, +3/+0 for one attacker) | `end_if` | Lyra, Tolarian Archangel; Ob Nixilis, the Ascended; Edgar, Moonlit Sovereign; Midnight Snack; Needletooth Pack; Cautious Survivor; Nasty Little Rabbit; Eshki Dragonclaw; Lake-town Toymaker | triggers |
| A creature that regenerates for mana: it attacks into blockers it would lose to, and survives one when the mana is left | `regenerate` | Trestle Troll; Grim Roustabout; Rakdos Ringleader | triggers |
| An ability paid by sacrificing the permanent itself, `self_sac` inside the ability (draw, a token, a Treasure): used with the mana left, and the permanent goes to the graveyard | `activated` | Centaur's Herald; Futurist Forge; Illvoi Galeblade | triggers |
| "Target player draws" (Cost of Brilliance) and "two target players each draw" (Gleaming Splendor) are a card for you; the second target is an opponent | `activated` | Gleaming Splendor | target_player_draw |
| The same on a land or a mana artifact the table runs (Cryptic Caves, Hedron Archive, Throne of the High City): tapping it for the ability spends its own mana, giving it up removes the mana, and "activate only if you control five or more lands" (`min_lands` inside the ability) waits for the lands; "activate only if you control a creature with toughness 4 or greater" (`min_toughness`) waits for one | `activated` | Cryptic Caves; Hedron Archive; Throne of the High City | land_sacrifice |
| A card that pays mana to come back from the graveyard (to the battlefield or the hand), with leftover mana | `yard_return` | Reassembling Skeleton; Teacher's Pest; Blessed Ghoul | triggers |
| "{T}, Discard a card: Draw a card": used when there is a spare land or a crowded hand (`rummage` inside the ability) | `activated` | Ro Laren, Double Agent; Hallway Heckler | triggers |
| A spell with {X} in its cost: cast last with the mana that is left (X of 1 for a creature, 2 otherwise), and X is the damage, the life each opponent loses, the life you gain, the number of tokens, the counters it enters with, or the size of one Fractal token made with X counters | `x_use` | Ghitu Fire; Exsanguinate; Secure the Wastes; Hangarback Walker; Wild Hypothesis | x_spells |
| A creature that draws when it deals combat damage to a player (and discards after, if it loots) | `hit_draw` | Illvoi Infiltrator; Gateway Sneak | triggers |
| A permanent that draws when your creatures connect ("whenever a creature you control [with a counter on it] deals combat damage to a player, draw a card": one card each; "one or more creatures ... with +1/+1 counters on them": one card) | `team_hit_draw` | Bident of Thassa; Phlox, Unorthodox Doctor; Haliya, Ascendant Cadet | triggers |
| "Whenever one or more [creature] cards leave your graveyard [during your turn]": a counter, a pump, a card, a token, a drain, once each turn when it says so (the graveyard tells the game each time a card is taken out of it) | `yard_leave` | Spirit Mascot; Attuned Hunter; Fang, Fearless l'Cie; Teval, the Balanced Scale; Soul Enervation | triggers |
| A Spacecraft: charged by tapping creatures (new arrivals for free, attackers only to finish it when it is worth about two turns of their damage), then a creature for good; what its "N+" lines grant isn't counted | `station` | Exploration Broodship; Debris Field Crusher | vehicles |
| A Vehicle: not a creature (and not in any count of your creatures) until crewed; crewed by creatures that just arrived for free, then the weakest attackers, when it deals more than they would | `crew` | Smuggler's Copter; Cargo Ship | vehicles |
| A spell burns a player or "any target" | `burn`, `burn_any`, `burn_red` | Lightning Strike | basics, duel |
| A spell that only burns creatures (used for reflection) | `creature_burn` | Thunder Magic | basics, damage_routes |
| Each opponent loses life or takes damage, once | `drain`, `drain_red` | Blood for the Blood God! | none yet |
| The same every turn | `each_turn_drain` | Subversion | none yet |
| Damage that counts the board (devotion, creatures, power) | `scaling`, `scaling_red`, `scaling_one`, `scaling_gain` | Gray Merchant of Asphodel; Eternal Flame | doublers, mana |
| A scaling drain each turn | `each_turn_scaling` | The Scarab God | commander_returns |
| A ping whenever your creature attacks | `ping`, `ping_red` | Hellrider | none yet |
| A ping whenever your creature enters (and, for "creature or artifact", a noncreature artifact: `art_ping`) | `etb_ping`, `etb_red`, `art_ping` | Impact Tremors; Weftstalker Ardent | none yet |
| A creature that gets a +1/+1 counter whenever an artifact enters under your control ("another" leaves out its own arrival) | `art_grow` | Machinesmith Automaton; Tidus, Blitzball Star | none yet |
| Something happens when a token of yours enters (a card, a counter, tokens, life, one of theirs tapped): "a token" counts each, "one or more tokens" the batch; creature tokens only where it says so | `token_arrivals` | Mister Fantastic, Reed Richards; Wildwood Mentor; Anointer Priest; Junk Winder | token_arrivals |
| Harness ("{6}{B}, {T}, exile a creature you control: harness ~", then a creature card returns from your graveyard at every upkeep): done with seven mana left over and a small creature to give up; the best creature in the graveyard comes back each turn | `harness` | The Soul Stone | none yet |
| "Exile all the cards from your hand, then draw that many cards" (Hex Magic): drawn for you alone, so it stays when shared wheels are removed; the exiled cards are left in hand, which overstates them by a turn at most | `etb_special` | Hex Magic | none yet |
| "If artifact tokens would be created, that many 5/5 flying Dragons instead": Treasures, Food and Clues from any source are Dragon tokens | `artifact_dragons` | Draconic Visitor | none yet |
| "If you would create a Clue, Food, or Treasure token, instead create one of each": every Treasure, Food or Clue made brings the other two kinds as well | `artifact_trio` | Academy Manufactor | none yet |
| "Whenever you activate a loyalty ability, create a 2/2 token": a token for every planeswalker ability used (Ajani Unrelenting's Cadet); a walker with it is worth casting for the tokens alone | `loyalty_tokens` | Ajani Unrelenting | none yet |
| Necropotence: no draw step (nor what triggers in it), four cards at the end step for four life while thirty life over a game lasts and one a turn after that, and discarded cards are exiled instead of reaching the graveyard | `skip_draw`, `life_draw`, `exile_discards` | Necropotence | none yet |
| Playing lands and casting spells off the top of the library for life equal to their mana value (Bolas's Citadel): the goldfish sets aside 20 life over a game | `top_play` | Bolas's Citadel | citadel |
| "Whenever you create or sacrifice a token, each opponent loses 1 life" (Mirkwood Bats): each token made, and each Treasure the table spends | `token_drain` | Mirkwood Bats | token_triggers |
| "Whenever you create one or more creature tokens, put a story counter on ~" (Staff of the Storyteller), spent on its own {W}, {T} draw | `story` | Staff of the Storyteller | token_triggers |
| "You can't play lands" with "Sacrifice a land: draw two cards" (Aggressive Mining): cast only once seven lands are down, no land drops after it, and a land given up each turn the table keeps five or the dearest card in hand | `no_lands` | Aggressive Mining | land_sacrifice |
| "If you would gain life, you gain that much life plus 1" (Angel of Vitality, Leyline of Hope) and "twice that much" (Alhammarret's Archive): every gain is changed before it counts, the plus first | `gain_plus`, `gain_twice` | Angel of Vitality; Alhammarret's Archive | cheap_batch |
| "As long as you have at least 7 life more than your starting life total, creatures you control get +2/+2" (Leyline of Hope): the bonus is on once life is 47 or more | `life_anthem` | Leyline of Hope | cheap_batch |
| "Lands you control enter untapped" (The Wandering Minstrel, Warp Speed): every land, fetched or ramped, is ready the turn it lands | `lands_untapped` | The Wandering Minstrel; Warp Speed | cheap_batch |
| "If you would draw a card except the first one you draw in each of your draw steps, draw two cards instead" (Alhammarret's Archive, Bard): every draw but the first of the draw step is doubled | `double_draws` | Alhammarret's Archive; Bard, King of Dale | cheap_batch |
| "Whenever a creature (you control) dies, put a charge counter on ~" with "at the beginning of your first main phase, add {B} for each charge counter" (Black Market, Gardenize): the goldfish only sees its own creatures die | `charge_count`, `charge_mana` | Black Market; Gardenize | cheap_batch |
| "~ can't be blocked if you've cast a historic spell this turn" (Relic Runner): unblockable for the turn an artifact, legendary or Saga spell is cast; other conditional "can't be blocked" lines stay unread | `evade_historic` | Relic Runner | play_check |
| "Whenever ~ becomes tapped to pay a teamwork cost, ..." (Agent Maria Hill): the effect goes off when a teamwork spell taps her, not when she attacks | `teamwork_tap` | Agent Maria Hill | play_check |
| The Ozolith: the counters on a creature that leaves the battlefield wait on it, and at the beginning of combat all of them go onto the best attacker | `ozolith`, `ozolith_move` | The Ozolith | ozolith |
| "{T}, Sacrifice ten nonland permanents: each opponent loses 10 life" (Bolas's Citadel), used only when every opponent is at or under 10 and there are ten permanents to give up | `sac_ten`, `sac_ten_cost` | Bolas's Citadel | citadel |
| "As long as this card is in your graveyard and you control a Mountain, creatures you control have haste" (Anger): checked whenever a creature arrives | `yard_haste` | Anger | none yet |
| "At the beginning of your end step, you may sacrifice a permanent: each opponent may sacrifice one sharing a type, or loses 2 life and you draw a card" (Braids): the goldfish's opponents have nothing to sacrifice in its place, so a Food, a one-power token or a spare ninth land goes each end step for the card and the life | `braids` | Braids, Arisen Nightmare | none yet |
| "At the beginning of your upkeep, you may sacrifice another creature: a +1/+1 counter on ~ and exile the top card, play it this turn" (Redcap Gutter-Dweller): a one-power token goes each upkeep for the counter and a card | `sac_grow` | Redcap Gutter-Dweller | none yet |
| "Creatures you control of the chosen color get +1/+0" (Heraldic Banner): the color most of the deck's creatures are | `color_anthem` | Heraldic Banner | color_anthem |
| A token that "gains haste until end of turn" in the sentence after it is made (Windcrag Siege's Jeskai Goblin, which the goldfish chooses over Mardu's doubled attack triggers) comes in able to attack | `each_turn_tokens` | Windcrag Siege | hasty_tokens |
| Life paid for cards ("whenever you gain life, you may pay that much life; draw that many cards"): a card for each life gained, the life not counted | `gain_draw` | Niv-Mizzet, Ghost Counsel | none yet |
| Which turn-trigger damage is red (for a damage floor) | `each_turn_red` | Quakebringer | none yet |
| A damage floor for red sources | `floor` | Ojer Axonil, Deepest Might // Temple of Power | basics, commander_returns, mana, prepare |
| Damage when a creature attacks | `attack_hits` | Raid Bombardment | damage_routes |
| Damage when a creature becomes tapped | `tap_hits` | Hawkeye's Bow | damage_routes |
| Entering creatures hit with their own power | `enter_bite` | Terror of the Peaks; Scourge of Valkas | damage_routes, card_readings |
| An Aura that makes its creature hit as it lands | `aura_bite` | Pain for All | damage_routes |
| Damage to your creature is dealt on to an opponent | `reflect` | Pain for All | damage_routes |
| A sweeper, cast when reflection pays for it | `sweep`, `per_creature_less` | Blasphemous Act | damage_routes |
| Throwing a creature to finish a player | `fling` | Hellhole Flailer | damage_routes |
| Drain tied to equipped creatures | `gear_drain` | Whiplash, Vengeful Engineer | damage_routes |
| An opponent takes damage to remove the creature | `punisher` | Vexing Devil | card_readings |
| Opponents' upkeep damage | `opp_upkeep`, `opp_upkeep_red` | Sulfuric Vortex | none yet |
| Payoffs when an opponent loses life | `opp_lost` | Valgavoth, Harrower of Souls | life |
| Damage or life loss for cards opponents draw | `draw_punish` | Nekusar, the Mindrazer; Underworld Dreams | wheels, life |
| Extra draws for everyone (kept only with a draw punisher) | `extra_draws` | Howling Mine | wheels |

### Creatures, combat and tokens

| What is read | Fields | Example cards | Tests |
|---|---|---|---|
| Haste and double strike printed on a creature | `haste`, `double_strike` | Raging Goblin; Jawbone Duelist | card_readings, keywords |
| Flash (the Duel casts it at instant speed) | `flash` | Orcish Bowmasters | wheels |
| Counters put on a target creature, spread over up to three targets ("distribute three +1/+1 counters among one, two, or three target creatures you control"), or on a target creature of a type you control | `etb_special` | Armament Dragon | counters |
| At the beginning of your upkeep or end step, a scry, surveil, explore, investigate or connive every turn; or a payoff worded "draw a card if you've gained 3 or more life this turn" (read as the condition first) | `end_if` | Uurg, Spawn of Turg; Haliya, Guided by Light | triggers |
| Whenever you cast an Aura, Equipment, or Vehicle spell (or any list of card types or subtypes: "a creature or Spacecraft spell"); "a creature spell" with X as its mana value (counters on a creature you control) | `on_cast` | Sram, Senior Edificer; Captain Jean-Luc Picard; Dancing from Dark to Dawn | triggers |
| Whenever you cast a colorless, multicolored or historic (artifact, legendary or Saga) spell | `on_cast` | Glaring Fleshraker; Mage Tower Referee; Serra Disciple | cast_kinds |
| An upkeep life loss for each burden counter on it | `burden_lose` | The One Ring | triggers |
| A landfall trigger that needs seven or more lands with different names (Field of the Dead: a 2/2 Zombie) | `landfall` | Field of the Dead | landfall |
| Whenever one or more creatures of a type you control (Ninja or Rogue, Heroes, Halflings, "a creature with deathtouch") attack or deal combat damage to a player: a Treasure, counters on itself, a token, or poison counters for the player hit (once, or for each creature when worded "a creature") | `team_hits` | Prosperous Thief; The Thing, Ben Grimm; Fynn, the Fangbearer; Meriadoc Brandybuck | triggers |
| A creature of yours dealing combat damage draws a card for each point ("draw that many cards") | `team_hits` | Starwinder | hit_draw_damage |
| Tokens made when cast or when it enters | `tokens` | Raise the Alarm | counters, sacrifice_outlets |
| A 0/0 token that gets its +1/+1 counters at once ("create a 0/0 Fractal token. Put three +1/+1 counters on it"): a creature of that size | `tokens` | Additive Evolution | counters |
| Tokens every turn | `each_turn_tokens` | Skrelv's Hive | none yet |
| A card every upkeep (reveal the top card and put it in your hand; the life it costs does not matter to the clock) | `confidant` | Dark Confidant | every_turn_payoffs |
| Mana added at the beginning of your first main phase | `main_mana` | Hulking Raptor | every_turn_payoffs |
| A 0/0 Construct each end step that gets +1/+1 for each artifact you control (the token carries a `cda:artifacts` marker the game turns into a size) | `each_turn_tokens` | Urza, Chief Artificer | construct_tokens |
| A boost for all your creatures | `anthem`, `anthem_other` | Glorious Anthem; It That Heralds the End | card_readings |
| A boost for a named color, type or kind | `type_anthem` | Tempered Steel; Goblin Chieftain | card_readings |
| A second kind boosted by the same card (green and white) | `type_anthem_more` | Wilt-Leaf Liege | card_readings |
| "Other Vampires you control get" | `tribe_anthem` | Imperious Perfect | none yet |
| Comes in tapped: no attack the turn it arrives, haste or not, and team haste doesn't wake it | `enters_tapped` | Gutterbones; Crooked Custodian | enters_tapped |
| Each stun counter costs one more untap step; "doesn't untap" means tapped again after each attack until it is paid for | `stun` | Tonberry; Baloth Prime; Leviathan | enters_tapped |
| The price of untapping it: a small creature or token to give up (Grimgrin), or Islands (Leviathan's upkeep ones) | `untap_by` | Grimgrin, Corpse-Born; Leviathan | enters_tapped |
| Islands given up to attack | `attack_lands` | Leviathan | enters_tapped |
| "Whenever ~ attacks, ... put a +1/+1 counter on ~" | `attack_counter` | Grimgrin, Corpse-Born | enters_tapped |
| Haste for only the creatures named (a tribe: Saheeli's Thopters; the flying ones that arrive: Dragon Tempest) | `haste_who` | Goblin Chieftain; Saheeli, Jewel of Avishkar; Dragon Tempest | card_readings, dragon_tempest |
| Haste for all your creatures, a card that does nothing else included; what came in earlier that turn can attack too | `global_haste` | Fervor; Hammer of Purphoros; Rising of the Day | team_haste, card_readings |
| "All creatures have haste": in the Duel the other side's creatures get it too | `all_haste` | Mass Hysteria; Concordant Crossroads | team_haste |
| Lifelink for all your creatures | `global_lifelink` | True Conviction | none yet |
| Keywords for the whole team (used by the Duel) | `team_kw` | Ghalta the Unstoppable | none yet |
| A one-turn pump cast on the attack | `pump` | Overrun | none yet |
| Whenever it attacks | `on_attack` | Smaug the Magnificent; Bomber Corps | card_readings |
| Extra combat phases | `extra_combat` | Aurelia, the Warleader | none yet |
| Mobilize | `mobilize` | Voice of Victory | keywords |
| Toxic | `toxic` | Jawbone Duelist | keywords |
| Annihilator | `annihilator` | Ulamog's Crusher | more_commanders |
| Creatures with defender may attack: all, Walls, or modified ones | `walls_attack` | High Alert; Rolling Stones; Guardians of Oboro | defenders |
| A defender that may attack once its own condition holds | `own_attack` | Drowsing Tyrannodon; Demon Wall | defenders |
| Mana that lets defenders attack for a turn, paid at combat | `unwall` | Wakestone Gargoyle; Assault Formation; Walking Wall | defenders |
| Combat damage equal to toughness (Equipment and Auras carry it to their wearer) | `toughness_hits` | High Alert; Arcades, the Strategist; Doran, the Siege Tower | defenders |
| An anthem that raises power and toughness by different amounts | `anthem_gap` | Battleground Geist | none yet |
| When a creature with defender enters | `wall_enters` | Arcades, the Strategist; Wingmantle Chaplain | defenders |
| A God that is a creature only with enough devotion | `devotion_gate` | Purphoros, God of the Forge | none yet |
| Gone at end of turn | `fleeting` | Ball Lightning | none yet |
| Enters with -1/-1 counters | `shrunk` | Heirloom Auntie | none yet |
| Cheating a creature in attacking | `cheat` | Kaalia of the Vast | none yet |
| Equipment, including one that attaches itself to a creature when it enters (Baseball Bat), or doubles its wearer's triggered abilities (Wizard's Staff: the goldfish puts it on an attacker that has an attack trigger) | `equipment` | Short Sword; Lightning Greaves; Baseball Bat; Wizard's Staff | equipment, commander_returns, equipment_enters, trigger_double |
| Equipment that fires when its bearer connects ("whenever equipped creature deals combat damage to a player, ... 2 damage to any target and you draw a card", a Treasure, a card) or attacks (a basic land onto the battlefield; "attacks alone, defending player loses 2 life and you gain 2") | `equipment` | Sword of Fire and Ice; Sword of Wealth and Power; Buster Sword; Sword of the Animist; Reaper's Talisman | gear |
| Aura bonuses | `aura` | Shiny Impetus | duel |

### Casting, lands, triggers and engines

| What is read | Fields | Example cards | Tests |
|---|---|---|---|
| Whenever you cast a spell; X as the spell's mana value (counters, a Shark token, an Army, +X/+0, a card at four), a floor on the spell's mana value, Opus (five mana makes a bigger result or no discard), "untap ~" for another ping | `on_cast` | Guttersnipe; Edgar Markov; Shark Typhoon; Saruman, the White Hand; Tackle Artist; Thermo-Alchemist | basics, damage_routes, counters |
| "Mana spent" wordings (Opus, Muse Seeker, "at least N mana was spent", "X is the amount of mana spent"): the mana the payment took, so nothing for a free cast, less with a cost reducer, more with {X} | `on_cast`, `cast_crews` | Sahagin; Manaform Hellkite; The Prima Vista | spent_mana |
| Opus, on top of the everyday effect, when five or more mana was spent: a full token copy of the creature (doubled by token doublers), double strike until end of turn, the top card of the library exiled and playable through your next turn (not a draw), or {R} equal to its power for the spells cast after it | `on_cast` | Colorstorm Stallion; Expressive Firedancer; Elemental Mascot; Molten-Core Maestro | opus_bonus |
| Cast triggers on the second spell each turn, on a spell with mana value N or greater, or on a noncreature spell that took N mana (a `min_mv`); a team pump "creatures you control get +1/+0 until end of turn" | `on_cast` | Illvoi Operative; Lurking Lizards; Sahagin; Winter, Team Player | basics, damage_routes, counters |
| A creature that does something when it connects (a Treasure, a clue, a counter on itself or another creature, life and a card) | `hit_effects` | Stromkirk Noble; Undercover Crocodelf; Snooping Page | basics, damage_routes, counters |
| "Whenever you draw a card" / "your second card each turn" payoffs (a counter, a drain, tokens): fire at the start of combat for the cards drawn since it came in, the second-card kind once | `draw_trigger` | Clinquant Skymage; Psychosis Crawler; Knights of Dol Amroth | profile |
| "At the beginning of each opponent's draw step, you draw a card": a card for each opponent that is still standing, every turn after our first | `their_draw_step` | The Theorist, Jace Beleren | profile |
| "When you cast ~, ..." (a drain, a token, a card for each one the hand is short of): goes off as the card is cast, before it resolves | `cast_self` | Abundant Maw; Desolation Twin; Kozilek, the Great Distortion | profile |
| A creature that does something when it gets a +1/+1 counter ("whenever one or more +1/+1 counters are put on ~, create a Spawn") | `on_self_counters` | Basking Broodscale | profile |
| Something happens when a creature of yours enters (draw a card when one with power 4 or greater arrives) (power 2 or less too) | `creature_arrivals` | Temur Ascendancy; Garruk's Uprising; Wispdrinker Vampire; Vicious Clown | basics, damage_routes, counters |
| Something happens when an enchantment of yours enters, itself included where it says so (Constellation and the like; Eerie also as a Room is fully unlocked): any effect, or one of its own (becomes a creature, a copy, a land put in, a card back) | `enchant_arrivals` | Ghostly Dancers; Eidolon of Blossoms; Daxos's Torment; Composer of Spring | cheap_batch, enchantment_arrivals |
| Something happens whenever you scry or surveil (a counter, a pump, a Thopter; some once a turn) | `on_scry` | Chance-Met Elves; Saheeli, Consul of Oversight; Prudent Fateseer | cheap_batch |
| Something happens when another artifact of yours enters (a Robot, a loot; some once a turn) | `art_arrivals` | Mechan Assembler; Rook Turret | cheap_batch |
| "Whenever you attack": a team pump, a pump or counter on one attacker (+X for the attackers), tokens, amass (or a lone attacker: +1/+1, double strike) | `you_attack` | Lionheart Glimmer; Marshal of the Lost; Misty Mountains Raider; Araña, Heart of the Spider; Agents of S.H.I.E.L.D.; Squall, SeeD Mercenary | basics, damage_routes, counters |
| Landfall | `landfall` | Spitfire Lagac | basics |
| Enter-the-battlefield and spell effects | `etb_special` | The Borg Queen | commander_rules |
| Creatures dying | `death` | Blood Artist | commander_rules, doublers |
| Whose creature died (your own, an opponent's, or anyone's); only a duel has the other side's | `death` | Blood Artist; Zulaport Cutthroat; Yahenni, Undying Partisan; Massacre Wurm | death_both_sides |
| A death trigger limited to a subtype, a creature that had a counter, one with flash or haste, or a power; or hitting for the dead creature's power | `death` | Boggart Mischief; Meltstrider Eulogist; Shadow the Hedgehog; Deathknell Berserker; Infernal Phantom | death_families |
| "One or more creatures die": one trigger per death, and only once each turn when it says so | `death` | Morbid Opportunist | death_effects |
| Equipment that draws when its wearer dies, and a -1 toughness that kills a 1-toughness creature the turn it is put on | `clamp` | Skullclamp | death_effects |
| Your creature dies, each opponent sacrifices one (duel only) | `pact` | Dictate of Erebos; Grave Pact | death_both_sides |
| Sacrifice outlets | `outlet` | Viscera Seer | sacrifice_outlets |
| Sacrificing on a trigger | `sacrifice`, `attack_sacrifice` | Wilhelt, the Rotcleaver; Sephiroth, Fabled SOLDIER // Sephiroth, One-Winged Angel | commander_rules, more_commanders |
| Abilities paid with spare mana | `activated` | Shivan Dragon | commander_returns, damage_routes |
| Planeswalker abilities | `loyalty` | Elspeth, Sun's Champion | commander_returns, commander_rules |
| Saga chapters, one a turn | `chapters` | Oath of the Grey Host | card_readings |
| A Saga that gives itself up for a hoard | `hoard_saga` | The Misty Mountains Cold | card_readings |
| Trigger doublers | `doubles` | Isshin, Two Heavens as One; Panharmonicon | doublers |
| Another creature's triggers go off an additional time when it is of the chosen type (the type most of the deck's creatures share): the trigger repeats as often as that share of the deck's creatures, an estimate | `chosen_doubles` | Roaming Throne | none yet |
| "Other creatures you control of the chosen type get +1/+1" (the creature type most of the deck's creatures share) and being that type itself | `chosen_anthem`, `is_chosen_type` | Adaptive Automaton | etb_library |
| "Permanents entering don't cause abilities (of your opponents' permanents) to trigger" — no enters, landfall or creature-arrival triggers on that side; in a duel it also keeps an enters-removal creature from removing anything | `stifle` | Elesh Norn, Mother of Machines; Torpor Orb | stifle |
| Discarding every turn | `each_turn_discard` | Ultimate Green Goblin | card_readings |
| Treasure every turn, or on combat damage | `each_turn_treasure`, `connect_treasure` | Smaug the Magnificent; Professional Face-Breaker | card_readings, treasure_ring_cascade |
| Cascade printed on a card, and "cascade, cascade" | `has_cascade`, `cascade` | Bloodbraid Elf; Zhulodok, Void Gorger | treasure_ring_cascade, more_commanders |
| Storm and extort | `storm`, `extort` | Grapeshot; Syndic of Tithes | keywords |
| The Ring tempts you | `on_tempt`, `each_turn_tempt` | Nazgûl; Call of the Ring | treasure_ring_cascade |
| A card for life when a Ring-bearer is chosen (needs a creature) | `ring_draw` | Call of the Ring | free_things |
| Cards the first time an opponent is hit, and the creature goes back into the library | `connect_draw` | Fblthp, Impossibly Lost | free_things |

### Counters, life and mana

| What is read | Fields | Example cards | Tests |
|---|---|---|---|
| Enters with +1/+1 counters | `enters_counters` | Iron Apprentice | counters |
| Enters with +1/+1 counters for each color of mana spent (Converge: counted from the colors the lands make, at most one per mana paid) or for each other creature and/or artifact you control | `enters_scaled` | Springmantle Cleric; Glinting Creeper; Luxknight Breacher | counters |
| Counters every turn | `each_turn_counters` | Atraxa, Praetors' Voice | counters |
| Counters when a creature enters | `creature_enters` | Cathars' Crusade | counters |
| Counter and token doublers | `counter_boost`, `token_boost` | Doubling Season; Parallel Lives | counters |
| "Whenever you put counters on" | `on_counters` | The Great Goblin | counters |
| Lifelink printed on a creature | `lifelink` | Vampire Nighthawk | counters, mana |
| Gaining and losing life when cast or entering | `gain`, `lose` | Archon of Cruelty; Grim Servant | damage_routes |
| Life when a creature enters, or every turn | `creature_gain`, `each_turn_gain` | Lunarch Veteran // Luminous Phantom; Nyx-Fleece Ram | none yet |
| Life you lose at the start of every turn | `each_turn_lose` | Deadpool, Trading Card | none yet |
| A trick: "Target creature gets +N/+N until end of turn" cast last, with the bonus on the attacker that hits hardest | `pump_one` | Mammoth Growth; Might of Murasa | keywords2 |
| Evolve: a +1/+1 counter whenever a creature with more power or toughness enters | `evolve` | Crocanura; Clinging Anemones | evolve |
| Increment: a +1/+1 counter whenever a spell costs more mana than this creature's power or toughness (Unleash enters with its counter; a changeling is every creature type) | `increment`, `enters_counters`, `subtypes` | Hungry Graffalon; Rakdos Cackler; Guardian Gladewalker | keywords2 |
| "Whenever you gain life" | `on_gain` | Sanguine Bond | life |
| Life at your end step | `end_step_life` | Betor, Ancestor's Voice | life |
| A card's own mana | `mana` | Mind Stone | card_readings, damage_routes |
| Cost reducers | `discount` | Goblin Warchief | mana |
| Life paid for mana | `life_pips` | K'rrik, Son of Yawgmoth | counters, mana |

### Graveyard, library and single commanders

| What is read | Fields | Example cards | Tests |
|---|---|---|---|
| Milling yourself | `mill`, `each_turn_mill` | HYDRA Troopers; Stillness in Motion | card_readings |
| Recasting from the graveyard, lands included | `recast`, `yard_lands` | Muldrotha, the Gravetide; Crucible of Worlds | commander_rules |
| Extra land drops every turn | `extra_drops` | Exploration; Azusa, Lost but Seeking; Icetill Explorer | lands |
| The maximum hand size (none, a number, more) | `hand_size` | Reliquary Tower; Thought Vessel; Doctor Octopus, Master Planner | lands |
| Land Tax and cards that look at the opponents' lands | `land_tax`, `behind_fetch` | Land Tax; Loyal Warhound | lands |
| What makes spells cheaper for the whole table (first creature spell, chosen type, from the graveyard) | `discounts` | Cloud Key; Urza's Incubator; Conduit of Ruin | costs |
| Returning all lands | `return_lands` | Lumra, Bellow of the Woods | none yet |
| Growing with the graveyard, casting what was milled | `self_scaling`, `cast_milled` | Coram, the Undertaker | commander_rules |
| Milling and casting on a tribe's attack | `tribe_mill_cast` | The Ur-Sphinx | more_commanders, mana |
| Turning into the back face, including a werewolf that turns over at the upkeep after a turn with no spells (the goldfish's opponents cast none, so the next one) | `transform`, `back` | The Emperor of Palamecia // The Lord Master of Hell; Huntmaster of the Fells // Ravager of the Fells | commander_rules, mana, werewolves |
| Replacing creatures from the library | `mass_polymorph` | Mass Polymorph | commander_rules |
| Coming back after death (to the hand, the battlefield as a land, or the library third from the top when it dies or is exiled: God-Eternal Bontu) | `dies_to`, `turns_back` | The Scarab God; Ojer Axonil, Deepest Might // Temple of Power; God-Eternal Bontu | commander_returns, prepare |
| A creature coming back by itself: persist (-1/-1 counter), undying (+1/+1), Hellcat, Unstoppable Slasher (tapped, two stun counters), Nine-Lives Familiar (next end step, up to eight times). It returns after its own death trigger, once unless it comes back clean. Afterlife N is read as a death trigger that makes N Spirits | `revive` | Obstinate Gargoyle; Hellcat, Undying Vigilante; Unstoppable Slasher; Nine-Lives Familiar | revive |
| Returning dead creatures at end step | `returns_dead` | Avacyn, Angel of Horror | commander_returns |
| Copying arriving Dragons | `copies` | Miirym, Sentinel Wyrm | commander_returns |
| Picking up an Equipment | `attach_equipment` | Cloud, Ex-SOLDIER | commander_returns |
| A card in the graveyard exiled for its effect ("{4}{B}{B}, Exile this card from your graveyard: ...") | `yard_use` | Suspicious Shambler; Seasoned Cryomancer | triggers |
| Page counters: Mazemind Tome leaves after four, Tome of Legends gains them from the commander | `pages` | Mazemind Tome; Tome of Legends | triggers |
| Token copies of itself on entering | `copy_self` | The Notary Hobbits | triggers |
| Gain what opponents lose; endless with Sanguine Bond or Vito | `blood` | Exquisite Blood; Bloodthirsty Conqueror | triggers |
| A "Plan" enchantment's count and payoff | `plan` | Death to Our Enemies; Robot Domination | triggers |
| Creature cards put into your graveyard from anywhere | `yard_arrive` | Robot Domination | triggers |
| Pay 4 life at the end step for a Vampire for each card drawn | `drawn_army` | Elenda and Azor | triggers |
| Attacking creatures of a type get double strike | `attack_ds` | Atarka, World Render | triggers |
| A dead creature without flying returns with flying | `winged_return` | Luminous Broodmoth | triggers |
| Lend the artifact type for a turn | `art_lender` | Liquimetal Torque | triggers |
| An artifact attacks as a 2/2 flyer each combat | `art_flyer` | Synthesizer Labship | triggers |
| A spare artifact copies an artifact creature | `art_mimic` | Shuri, Wakandan Inventor | triggers |
| Creatures with counters are artifacts, others shrink | `flesh` | The Flesh Is Weak | triggers |
| A big noncreature spell wakes the Vehicle | `cast_crews` | The Prima Vista | triggers |
| Sacrifice artifacts as Food for damage | `food_ping` | Ragost, Deft Gastronaut | triggers |
| Pay and sacrifice a Food: damage each opponent | `food_burn` | Ragost, Deft Gastronaut | triggers |
| Untaps at the end step after life gain | `food_untap` | Ragost, Deft Gastronaut | triggers |
| Nonartifact creatures get -1/-1 | `flesh_weak` | The Flesh Is Weak | triggers |
| A collective of artifact creatures: shared keywords, charge counters, quests, replicate (a copy arrives as the artifact does: mana, land search, body, enters and death abilities), undaunted | `hive` | Ambulatory Reactor; Hugh, First of Many; Maturation Chamber; Door of Destinies | triggers |
| Pay to copy each nontoken artifact that enters | `art_copy` | Ultron, Artificial Malevolence | triggers |
| Spells from hand cost nothing | `free_spells` | Omniscience | triggers |
| Any mana casts creature spells | `any_creature_mana` | Vizier of the Menagerie | triggers |
| Creatures of a type enter with a counter | `enter_counter` | Dragonstorm Globe | triggers |
| An extra land drop while another of a type is out | `tribe_drop` | Thranduil's Company | triggers |
| A card the first time each turn a creature's ability is used | `ability_draw` | Elrond, Moon-Reader | triggers |
| Discarding a land makes a Treasure | `discard_land` | Green Goblin, Nemesis | triggers |
| Discarding another card grows a creature of a type | `discard_other` | Green Goblin, Nemesis | triggers |
| Tokens that come with entering only if another creature of a type is already out | `etb_gate` | Dwynen's Elite | triggers |
| Amassing when opponents cast, the Ring's wheel | `opp_cast`, `army_tempts`, `tempt_wheel` | Sauron, the Dark Lord | more_commanders |
| Drawing for life opponents lost | `draw_on_loss` | Kefka, Ruler of Ruin | none yet |
| An emblem given on turning over | `emblem` | Sephiroth, Fabled SOLDIER // Sephiroth, One-Winged Angel | more_commanders, emblems |
| A planeswalker that charges itself | `loyalty_gain` | Ajani Resolute; Tezzeret, Cruel Captain | emblems |
| Prepared spells (prepared on entering, at upkeep, on landfall, after gaining life, at the end step after two creatures died, or after three at any end step; a creature can have several) | `prepare`, `prepare_when`, `copy_prepared` | Studious First-Year // Rampant Growth; Codie, Ravenous Codex | prepare |
| Empower and what it grants | `empower`, `grants` | Academic Ascent; Sanctum Lurker | none yet |

## Effects inside a trigger or ability

What `_effects_in` can find in the text of one ability. Several are skipped when the text has an "if" or "unless".

| What is read | Fields | Example cards | Tests |
|---|---|---|---|
| "Draw a card for each artifact (creature, land, multicolored permanent, Gate ...) you control", and "create a token for each multicolored permanent" (`token_scale`): the count follows the board when it goes off, by card type, subtype, or colors | `draw_per`, `token_scale` | Memnarch, the Warden; Infinite Guideline Station | draw_per |
| The whole team gets +X/+0 until end of turn, X counting your artifacts | `team_temp` | Craterclaw Colossus | etb_library |
| A creature put from the library into the graveyard on entering (kept for a reanimation spell in hand) | `entomb_one` | Corpse Connoisseur | etb_library |
| A basic land put on top of the library (the next draw) | `land_top` | Old Thrush | etb_library |
| "Put target creature card from your graveyard on top of your library" when a land enters untapped: the best creature there becomes the next draw (nothing if it entered tapped or the graveyard has no creature) | `yard_top` | Witch's Cottage | none yet |
| "Sacrifice any number of other permanents, then draw that many cards": the Food, Clues and one-power tokens, a card each | `sac_draw` | God-Eternal Bontu | none yet |
| "Become a copy of any creature on the battlefield until end of turn, except it has haste" (Cursed Mirror): a hasty copy of the strongest creature attacks, and what that creature does on entering happens again | `mirror` | Cursed Mirror | none yet |
| "Look at the top N cards, you may take a [type] card" or "mill N, put one [type] card into your hand": the best fitting card goes to the hand, the rest to the bottom (the graveyard when milled); "if you don't, put a +1/+1 counter on ~" grows it when nothing fits | `dig` | Rosecot Knight; Ainok Wayfarer | none yet |
| "Exile a creature you control, then return it" (a blink), as a cast trigger, an enters trigger or at the end step: the permanent with the most to repeat (tokens, drain, damage, cards, a count it reads) does what it does on entering again | `blink` | Displacer Kitten; Restoration Angel; Conjurer's Closet | none yet |
| Tokens, life lost by each opponent or by one, cards drawn | `tokens`, `each`, `each_damage`, `one`, `one_damage`, `draw` | Guttersnipe; Inferno Titan; Blood Artist; Siege-Gang Commander; Pelakka Wurm; Elspeth, Sun's Champion | basics, commander_rules, mana |
| A pump on itself, or an emblem (see below) | `pump`, `emblem` | Shivan Dragon; Elspeth, Sun's Champion | commander_returns, emblems |
| Self-mill and counters | `mill`, `counters` | Stitcher's Supplier; Edgar Markov | counters |
| A creature cheated from the library, or assimilated | `polymorph`, `assimilate` | Jace, Multiverse Architect; The Borg Queen | commander_rules |
| Everyone draws or wheels | `group_draw` | Wheel of Fortune | wheels |
| Treasure, the Ring, discover | `treasure`, `tempt`, `discover` | Big Score; Nazgûl; Trumpeting Carnosaur | treasure_ring_cascade |
| A creature (mana value 5 and up, so not table ramp) that fetches a land onto the battlefield tapped | `land_fetch` | Spider-Man, Brooklyn Visionary; Gladiolus Amicitia | treasure_ring_cascade |
| A creature that tutors a card of a kind (creature of mana value 6+, a Goblin, an Equipment, an instant or sorcery of exactly mana value 1, any card) into the hand when it enters | `tutor_hand` | Fierce Empath; Goblin Matron | treasure_ring_cascade |
| Basic lands searched into the hand (a land drop or two ahead), on entering or as a spell | `land_hand` | Sultai Monument; Seek the Horizon | triggers |
| "Reveal the top card of your library. If it's a land card, put it onto the battlefield. Otherwise, put that card into your hand": a land played for free (landfall included) or a card drawn | `reveal_top` | Coiling Oracle | triggers |
| A tutor that then discards a card at random (the card it fetched can be the one that goes) | `discard_random` | Curse-Marred Demon | triggers |
| "Roll a d20. You create a number of Treasure tokens equal to the result" counts as ten Treasures (the average is 10.5) | `treasure` | Ancient Copper Dragon | triggers |
| "They lose half their life, rounded up" on a combat hit: the life left on the table is halved (rounded up) | `halve` | Unstoppable Slasher | triggers |
| "If you have fewer than seven cards in hand, draw cards equal to the difference": the hand is filled up to that number | `fill_hand` | Kozilek, the Great Distortion | triggers |
| "Another target creature you control gets +2/+2 until end of turn" (landfall, a cast, entering, attacking; "up to two target creatures each get..."): the creatures that will hit hardest; "double the number of +1/+1 counters on ~" or "on each creature you control" (every creature doubles) | `target_pump`, `target_pump_n`, `double_counters` | Gladiolus Amicitia; Mossborn Hydra; Kalonian Hydra; Rampart Hunter; Karfell Kennel-Master | triggers |
| "Earthbend 2" (entering, at combat, at the end step, on a cast, as a spell; X from cards in hand, Forests or big creatures): a land becomes a creature with haste and that many +1/+1 counters and stays one, a new land each time while there is one | `earthbend` | Badgermole; Toph, the First Metalbender; Avatar Kyoshi, Earthbender | enters |
| "Create a token that's a copy of target creature you control", with haste, gone at the end step (The Jolly Balloon Man's is a 1/1 flier): the best creature that is not legendary | `copy_haste` | Chandra, Flameshaper; The Jolly Balloon Man | abilities |
| "Exile the top four cards of your library. Put all permanent cards exiled this way onto the battlefield" | `top_put` | Deep Space 9 | enters |
| A land or card back from your graveyard into your hand when the ability goes off ("return target land card from your graveyard to your hand"; "permanent card with mana value 3 or less" keeps the cap): the dearest fitting card | `regrow` | Carnivorous Cultivator // Enroot | triggers |
| Food, Blood, Lander, Shard tokens: nothing to cash in, but they are artifacts | `junk` | Bill the Pony; Cat Collector | treasure_ring_cascade |
| How many of those were Blood (Glass-Cast Heart asks for thirteen) | `blood_made` | Voldaren Epicure; Glass-Cast Heart | cheap_batch |
| One creature grows by the cards in hand and gets through (Kang Dynasty III) | `hand_pump` | Kang Dynasty | cheap_batch |
| Some of their creatures can't block this turn (Summon: Kujata I and II) | `no_block` | Summon: Kujata | cheap_batch |
| What an ability does to the other side's creatures (destroy, exile, damage, shrink, tap with or without a stun counter, bounce, sacrifice, gain control for good: a duel moves a body of the same size to the other side; control for a turn or only while a source stays is not read yet): a duel plays it on their real board; the goldfish has none | `foe_hit` | Constrictor Sage | catalog |
| What an ability makes the other side throw away from hand (a card they choose, a random one, half their hand; "unless" and "may" versions left out): a duel takes the cards out of their real hand, keeping their removal; the goldfish has no opponent hand | `foe_discard` | Ravenous Rats | catalog |
| Discard, draw two, and the discarded card's mana value as damage (Summon: Kujata III) | `fire` | Summon: Kujata | cheap_batch |
| Artifact spells cost {1} less this turn (Armor Wars II) | `art_discount` | Armor Wars | cheap_batch |
| 2 damage to each opponent and each non-Villain creature (Avengers: Under Siege II) | `siege` | Avengers: Under Siege | cheap_batch |
| A Treasure for each Villain (Avengers: Under Siege III) | `villain_loot` | Avengers: Under Siege | cheap_batch |
| A chapter that adds {R} | `add_red` | Burn, Burn, Tree and Fern | cheap_batch |
| One mana of any color (a landfall trigger) | `add_any` | Lotus Cobra | every_turn_payoffs |
| "Put a +1/+1 counter on it, then create a number of 1/1 Goblin tokens equal to its power": the counter first, then as many tokens as the new power | `token_power` | Krenko, Tin Street Kingpin | attack_triggers |
| "Each creature you control with power 4 or greater gets +1/+1 until end of turn": the big creatures, counted when the trigger goes off | `big_pump` | Goreclaw, Terror of Qal Sisma | attack_triggers |
| "Whenever ~ deals combat damage to a player, create a token that's a copy of ~": a token copy of the creature that hit, which does it again next turn | `hit_copy` | Giant Adephage; Mist-Syndicate Naga | more_payoffs2 |
| "Double ~'s power until end of turn" (landfall) and "double the power of target creature you control": the creature itself, or the one that hits hardest | `double_power` | Tifa Lockhart; Mightform Harmonizer | more_payoffs2 |
| "Deals 2 damage to any target. If you're the monarch, it deals 7 damage instead" (upkeep): seven with the crown, two without | `monarch_burn` | Court of Ire | more_payoffs2 |
| "Whenever ~ attacks, each opponent loses X life, where X is the number of other attacking creatures" | `loss_other_attackers` | Commissar Severina Raine | more_payoffs2 |
| "Each opponent loses life equal to the number of tapped creatures you control" at the end step: the creatures that attacked this turn | `loss_tapped` | Throne of the God-Pharaoh | more_payoffs3 |
| Each opponent loses life for the creature cards in your graveyard | `drain_yard` | Grist, the Hunger Tide | cheap_batch |
| A token that repeats when the card milled is an Insect | `swarm` | Grist, the Hunger Tide | cheap_batch |
| Artifact creatures gain deathtouch for the turn, and a counter each (Age of Ultron III) | `art_deathtouch` | Age of Ultron | cheap_batch |
| Eldrazi Spawn: a 0/1 creature that is also one colorless mana (from the next turn); spending the mana gives the creature up, and one that dies takes its mana | `spawn` | Pawn of Ulamog; Nest Invader | death_effects |
| Life gained or lost by you | `gain`, `lose` | Archon of Cruelty; Dark Prophecy | damage_routes |
| The One Ring: a burden counter, then a card for each counter on it (one, two, three... on the turns it is tapped) | `burden` | The One Ring | keywords |
| "Target creature can't be blocked this turn" (a land or a creature: one attacker, or only one with small power) | `evade` | Rogue's Passage; Elvenking's Harper; Eardrum Rattler | blocks |
| Create X tokens, where X is the number of a creature type you control ("{T}: Create X 1/1 Goblin tokens ..."): as many as the board has of that type, doubling each use | `token_scale` | Krenko, Mob Boss; Horn of Gondor | tokens |
| Monarch, extra turn, poison | `monarch`, `extra_turn`, `poison` | Palace Jailer; Time Warp; Infectious Bite | keywords |
| Poison counters for the one player a creature just hit ("that player gets two poison counters") | `hit_poison` | Fynn, the Fangbearer | keywords |
| Investigate, connive, explore | `investigate`, `connive`, `explore` | Thraben Inspector; Raffine's Informant; Merfolk Branchwalker | keywords |
| A connive aimed at a creature of a type (only works while one is out) | `connive_type` | Villainous Hideout | keywords |
| Adapt: +1/+1 counters, only while it has none | `adapt` | Basking Broodscale | keywords |
| A land from the hand onto the battlefield, outside the land drop | `put_land` | Llanowar Scout | keywords |
| An upkeep, combat or end-step line with its own moves (filibuster, flips, Helm of the Host copies) | `special` | Azor's Elocutors; Helm of the Host | keywords |
| Returns itself to hand when a Dragon enters, to be cast again | `bounce_self` | Breaching Dragonstorm; Corroding Dragonstorm | keywords |
| The others of a type get +X/+X, X the attacker's toughness | `tribe_temp` | Captain America, Wings of Freedom | keywords |
| Attacking: spare mana becomes cards | `x_draw` | Elenda and Azor | keywords |
| Sacrifice a spare artifact or small token to draw | `trade` | Swarm Culler; Benthic Criminologists | keywords |
| Life for each other creature or attacking Elf | `gain_per` | Aragorn and Arwen, Wed; Dwynen, Gilt-Leaf Daen | keywords |
| Damage equal to the equipped creatures | `equipped_hit` | Barret Wallace | keywords |
| A token only while you have none of that name | `only_without` | Rufus Shinra | keywords |
| A dying creature's counters move to another | `move_counters` | Dockworker Drone; Graft Surgeon | keywords |
| Scry and surveil on entering or as a spell resolves (a land stays only while the deck wants one, a spell too dear for the lands out goes to the bottom or the graveyard) | `scry`, `surveil` | Cloudreader Sphinx; A.I.M. Synthoids | scry |
| Heartwood tokens | `heartwood` | Aerid Konstrari | more_commanders |
| Cards that go straight back | `discard` | Dreadwing Scavenger; Relic of Sauron | free_things |
| Cards exiled to be played, gone after this turn or next | `until` | The Great Goblin | free_things |
| Recruit: draw, discard, a Soldier if a nonland card went | `recruit` | Bard's Company | free_things |

## Emblems

`brewlist/emblems.py` splits an emblem off the ability that gives it, so its words don't happen on the spot. What a
permanent could also say ("creatures you control get +2/+2", "whenever you cast a spell ... deals 5 damage") is read like
any card, on something nothing can remove. Doublers leave it alone. The rest has its own rule. Tests: `emblems`.

| Kind | Read as | Examples |
|---|---|---|
| Anthems and team keywords, haste and double strike included | ordinary reading | Elspeth, Sun's Champion; Domri Rade; Vivien Reid; Kaito, Bane of Nightmares |
| Rewards for casting spells | ordinary reading, `cast_poison`, `cast_mana_damage`, `cast_fetch` | Chandra, Torch of Defiance; Ral, Izzet Viceroy; Ajani, Sleeper Agent; Chandra, Dressed to Kill |
| Spells copied, with storm, or free | `copies`, `storm_spells`, `free_spells` | Jaya, Fiery Negotiator; Ral, Crackling Wit; Tamiyo, Field Researcher; Chandra, Pride of Avishkar |
| On opponents' upkeeps and draws | `opp_upkeep`, `foe_draw_loses`, `edict` (duel), draw punishers | Chandra, Awakened Inferno; Ob Nixilis Reignited; Sorin, Solemn Visitor; Inzerva, Master of Insights |
| Tokens or a search each end step | `end_tokens`, `each_end_tokens`, `end_zombies`, `end_fetch` | Kiora, the Crashing Wave; Domri, Chaos Bringer; Liliana, the Last Hope; Garruk, Unleashed |
| At combat | `combat_counters`, `combat_animate`, `combat_reanimate`, `extra_solo` | Tezzeret, Cruel Captain; Tezzeret the Schemer; Liliana, Waker of the Dead; Zariel, Archduke of Avernus |
| On combat damage, or attacking | `connect_kills`, `connect_up_to`, `connect_fetch`, `foe_attacked_pump` | Vraska, Golgari Queen; Lolth, Spider Queen; Kaito Shizuki; Garruk, Apex Predator |
| Things entering | ordinary reading, `creature_draw`, `artifact_damage`, `mountain_damage` | Lukka, Wayward Bonder; Huatli, Radiant Champion; Chandra, Spark Hunter; Koth, Fire of Resistance |
| Mana, cards and idle permanents | `swamp_mana`, `creature_mana`, `draw_step`, `discard_hand`, `their_draw_step`, `tap_artifacts`, `tap_mountains` | Liliana of the Dark Realms; Wrenn and One; Sarkhan, the Dragonspeaker; Karn, Living Legacy |
| The type most of your creatures share | `chosen_type` | Oko, Shadowmoor Scion |

## Card-level readings

Added by `_prepare`, not part of the board profile.

| What is read | Fields | Example cards | Tests |
|---|---|---|---|
| Glacial Chasm: sacrifices a land as it enters (itself, for the graveyard, when the shield isn't wanted), cumulative upkeep (let die unless it is saving you and nothing could attack), your creatures can't attack while it is out, all damage to you prevented. Against opponents who fight back it is played after combat, or returned mid-attack (Teval), only when their creatures are a real threat | `haven` | Glacial Chasm | glacial_chasm |
| Card draw spells, with what they cost: "draw X" takes the mana left over, a sacrifice needs something to give up, a buff needs a creature. Only a card's arrival or your own upkeep, draw step or end step counts | `draw` | Divination; Village Rites; Finale of Revelation | draw_prices, free_things |
| A permanent whose arrival draws only while you control a creature with power N or greater ("ferocious") | `draw_if` | Garruk's Uprising | conditional_draw |
| Cycling with an X (Shark Typhoon: "when you cycle this card, create an X/X flying Shark"): cycled at the end step when the mana left over makes a Shark of 2 or more, all of it spent | `cycling` | Shark Typhoon | cycle_token |
| A loot ("draw a card, then discard a card", on entering or as a spell): cast with spare mana only when the hand has lands to throw away, and the spare land goes | `draw` | Faithless Looting; Cloistered Telepath | loots |
| A rummage ("discard a card, then draw a card", "discard up to two cards, then draw that many", "you may discard a card. If you do, draw a card"): the discard comes first, so the drawn card can't be the one thrown away | `draw` | Fear of Missing Out; Viashino Racketeer | loots |
| A land card put into the hand from the library ("search for a basic land card ... put it into your hand") | `draw` | Pilgrim's Eye; Changeling Wayfinder | loots |
| A card back from the graveyard ("return target creature / permanent / instant or sorcery card from your graveyard to your hand"): the dearest spell that does something comes first | `draw` | Eternal Witness; Elvish Regrower; Zealous Lorecaster | loots |
| A look at the top few cards that puts the best fitting one or two into the hand, as a spell or when a creature enters ("look at the top four ... put one of them into your hand and the rest on the bottom", "you may reveal a creature or land card from among them", "reveal the top four cards. You may put a land card from among them into your hand. Put the rest into your graveyard", "put all land cards revealed this way into your hand"): a land while the deck still wants one, then the dearest spell it can cast soon; the rest go to the bottom or the graveyard (Expressive Iteration keeps two of three: one in hand, one exiled to play this turn) | `draw` | Impulse; Expressive Iteration; Forbidden Alchemy; Boughside Wanderers; Satyr Wayfinder; Mulch | loots |
| Costs on top of the mana cost: a creature sacrificed, or mana paid instead of behold, a discard or tapping | `toll` | Arbiter of Woe; Silvergill Mentor | free_things |
| Can't be cast until the graveyard has seven cards | `needs_yard` | Proft, Sinister Mastermind | free_things |
| Tutors (nearest combo piece, else best damage card), plus an artifact's activation cost | `tutor` | Demonic Tutor; Wishclaw Talisman; Diabolic Intent | draw_prices |
| Flashback and escape | `again` | Think Twice | keywords |
| Retrace: cast again from the graveyard for its normal cost by discarding a land from the hand, once the table has five lands | `again` | Throes of Chaos | cheap_batch |
| Rebound: the spell is exiled as it resolves and cast again for free at the next upkeep (a land fetch brings the land back too) | `rebound` | Terramorph; Ephemerate | cheap_batch |
| "If this card is in your opening hand, you may begin the game with it on the battlefield" (a Leyline): it starts on turn one, free | `opening_free` | Leyline of Hope | cheap_batch |
| A cantrip that scries or surveils first | `look` | Consider; Opt | scry |
| Reanimation (used by the resilience runs); Reanimate also costs the creature's mana value in life, Victimize brings two back for a creature of yours (`two`), Animate Dead brings it back a point weaker, Living Death swaps the board for the graveyard (`swap`, only when the graveyard has 4 more power than the board), Breach the Multiverse mills ten of the library first (`reanimate_mill`) | `reanimate`, `reanimate_cost`, `reanimate_weaker`, `reanimate_mill` | Reanimate; Victimize; Animate Dead; Living Death; Breach the Multiverse; Afterlife from the Loam | reanimation |
| The life a spell gains besides its main effect ("Return target creature card ... You gain 3 life"): gained as it is cast | `spell_gain` | Emerge from the Cocoon; Pull from the Grave | spell_gain |
| A tutor that puts the best creatures of the library into the graveyard (one card for Entomb, up to three creatures for Buried Alive), cast only with a reanimation spell in hand | `entomb` | Entomb; Buried Alive | entomb |
| A creature the mana table casts as a mana source or land fetch (Solemn Simulacrum): its body and its other triggers, with the land fetch left to the table | `body_profile` | Solemn Simulacrum | mana_body |
| A land that starts on the battlefield from the opening hand when you go second (a card exiled for it; the luck counter makes any color) | `opening_start` | Gemstone Caverns | opening_start |
| Kicker, Teamwork and Warp: a second version of the card read from its text once the cost is paid (Burst Lightning's 4 damage, Baloth Gorger's counters). Kicked when the mana is there and no cheaper play loses its mana; teamwork taps creatures that couldn't attack anyway; warp is cast with the mana the full-price plays left, leaves at the end step and comes back to hand for its full price (Timeline Culler also from the graveyard, paying 2 life). Evoke is cast for its price on a turn the full price can't be paid: what it does on entering, then it is sacrificed. Encore exiles a creature card from the graveyard for its price: a hasty copy for each opponent, each doing its entering effect, sacrificed at the end step. Unearth does the same with the card itself, once: back from the graveyard with haste, exiled at the end step | `variants`, `warp_yard` | Burst Lightning; Baloth Gorger; Nova Hellkite; Timeline Culler; Mulldrifter; Elvish Dreadlord; Corpse Connoisseur | variants, evoke, encore, unearth |
| A land that enters tapped unless a player has 13 or less life, or unless your opponents control eight or more lands: read against what the goldfish has dealt and the lands it gives each opponent | `tapped_rule` | Bleeding Woods; Turbulent Crater | life_lands |
| Mana that can only be spent on some spells or abilities (instants and sorceries, artifacts, legendary spells, an ability): paid first for what it allows, never for anything else; a source that makes {C} for anything and any color for a legendary spell (Delighted Halfling) | `only`, `upgrade` | Hydro-Channeler; Automated Artificer; Delighted Halfling | restricted_mana |
| A pain land or horizon land costs life when a colored pip had to be paid with it | `pain` | Battlefield Forge; Underground River | pain_lands |
| A creature land ("{1}: This land becomes a 2/2 ... creature until end of turn"): animated with mana the spells left over, keeping back its own mana since it taps to attack; never the turn it came in; Restless Prairie gives the others +1/+1; a block that kills it takes the land; Hall of Echoes copies the strongest creature there is for {5} | `manland` | Mishra's Factory; Needle Spires; Restless Prairie; Hall of Echoes | manlands |
| A land that taps for two or three colorless (Ancient Tomb's {C}{C} and the 2 damage to you) | `amount`, `pain` | Ancient Tomb | pain_lands |
| A land that makes a color for each land of a type you control (Cabal Coffers: Swamps less the {2}); a one-time rock (Basalt Monolith) | `scale`, `once` | Cabal Coffers; Basalt Monolith | pain_lands |
| A land that pays {2} to make mana of the color you are most devoted to (net of the {2}; it taps for {C} when that is no better) | `devotion_mana` | Nykthos, Shrine to Nyx | none yet |
| A rock that makes one mana of a color among the legendary creatures and planeswalkers in play (the commander counts): no mana while none is out, and a legend that arrives later in a turn counts from the next | `legend_mox` | Mox Amber | none yet |
| A land that turns mana into permanent +1/+1 counters on itself and becomes a creature of that size ("{4}: put two +1/+1 counters on it, then it becomes a 0/0 creature"): each {4} left over, repeated, then it attacks | `grow_land` | Crawling Barrens | none yet |
| A mana rock that sacrifices itself for cards ("{1}, {T}, Sacrifice: Draw a card"): cashed in once six lands are out and the mana would go unused, losing its own tap that turn. Rocks above mana value 3 are not in the mana table | `cash` | Mind Stone; Commander's Sphere | cash_in |
| A multikicker rock ({T}: add {C} for each charge counter): cast once kicked, for {2}, as a rock making one mana | `paid_mv` | Everflowing Chalice | none yet |
| "At the beginning of your first main phase, add {U}{R}" (with or without "Spend this mana only to cast instant and sorcery spells"): a rock that pays from the turn after it arrives, with no tapping | `only` | Abstract Paintmage | pain_lands |
| A land that makes any color the deck needs ("the chosen color", "a land an opponent controls could produce") or whatever the other lands make (Reflecting Pool) | `reflect` | Reflecting Pool | pain_lands |
| "Lands you control have \"{T}: Add one mana of any color\"": once the rock is out, every land pays any color | `lands_any` | Chromatic Lantern | pain_lands |
| "Each land is a Swamp in addition to its other land types" (Urborg; Yavimaya): once it is out, every land you control also pays that color | `lands_are` | Urborg, Tomb of Yawgmoth | pain_lands |
| Cavern of Souls: any color for a creature spell of the chosen type (read as the creature type most of the deck shares) | `chosen_type_mana` | Cavern of Souls | pain_lands |
| Paradigm: once it has resolved it is exiled, and a free copy is cast at the beginning of each of your first main phases (draws, and loses life, again each turn) | `paradigm` | Decorum Dissertation | draw_spells |
| Urza's Saga: a land that taps for {C} from chapter I, makes a Construct (as big as your artifacts) for {2} and itself on the turn of chapter II, and on chapter III finds an artifact with mana cost {0} or {1} (Sol Ring) before it is sacrificed | `saga` | Urza's Saga | pain_lands |
| A land that is sacrificed on entering unless you tap another permanent (nothing else on the battlefield: gone) | `taxed` | Command Bridge | taxed_land |
| Protection spells (used by the resilience runs) | `protect` | Heroic Intervention | none yet |
| One-shot mana | `ritual` | Dark Ritual; Jeska's Will | damage_routes |
| Land ramp, only when casting the card (and paying its own cost, a Lander's {2} included) puts a land down; mana permanents and their other {T} abilities share one tap | `kind` | Cultivate; Sami's Curiosity; Relic of Sauron | ramp |

Bookkeeping fields that aren't abilities: `creature`, `power`, `toughness`, `subtypes`, `keywords`, `red`, `estimated`.

## Auditing the whole collection

`python3 -m brewlist.coverage` reads every card you own, line by line, and says which lines change the card the
simulations play with (`turn_clock._prepare`, which includes the mana table). Take a line away, build the card again; if
nothing changed, the line is not read. Cards come out as **verified** (every line read or ignorable, and a test or this
page names the card), **read** (every line read, never named) or **gaps** (an unread line). It writes `data/coverage.json`
and `data/coverage.md` (your collection stays out of the repository), keeps results per card, and only re-reads cards
whose text changed or after the reading code changes, so a new card is picked up on the next run.

```bash
python3 -m brewlist.coverage --new           # cards added or changed since the last run
python3 -m brewlist.coverage --card "Cloud Key"
python3 -m brewlist.coverage --gaps          # unread wordings, most cards first: pick a family to teach
```

"Read" means a pattern matched and changed the card, not that the whole sentence was followed; the gaps below are those.
Lines that can't matter in a goldfish (ward, hexproof, counter target spell, destroy target creature) are marked ignored,
and the Insights panel lists them by reason. An ignored keyword is checked against the card first: flying, trample,
menace, deathtouch and the like are read by the combat rules (the opponents block), so they count as read.

### The play check

"Read" says a pattern matched, not that the numbers are right. `python3 -m brewlist.coverage --measure` plays every read card
in the probe deck twice, as printed and as a plain card of its type, with the opponents blocking and without, and writes the
damage and spells cast of both to `data/coverage_play.json`. A card far above or below the rest is where a misreading hides.
Reading the extremes against the oracle text found: a conditional "can't be blocked" played as always true (Relic Runner), a
trigger meant for another card's teamwork cost firing on every attack (Agent Maria Hill), counterspells cast for their
cantrip (Arcane Denial), cards drawn for what the opponents control (Scroll of Isildur), the other player's draw counted as
yours (Prophesied End), a rider for an attacker that never comes (Desculpting Blast), removal cast for its surveil, and a
creature evoked just to be sacrificed (Shriekmaw). Run it after a change to the reading code and look at the top and bottom.
Tests in `tests/turn_clock/test_coverage.py` name a few cards that are gaps today (Cloud Key, Land Tax, Omniscience, Eye of
Ugin); when one is taught, change that test.

## Known gaps

These are under-read or wrong today. Fix by family.

**Wrong or half-read**

- **Coming back as something else** (Old-Growth Troll, Enduring Tenacity, Tom, Bert, and William) and Thunderbolts Conspiracy's villains are not read; they stay dead. A commander with persist still goes to the command zone.
- **Annihilator from an Aura** (Eldrazi Conscription) goes to the creature's keywords as `annihilator 2`, which only the Duel uses;
  an Aura that grants only annihilator, with no size bonus, is not read as an Aura.
- **Skullclamp** is used only on creatures it kills (toughness 1); it is never put on a bigger one, and a wearer that dies another way
  does not draw.
- **Annihilator's** effect on the other side's permanents only exists in the Duel; Spawn mana is colorless and is made the turn after.
- **Old tribal wording** "Other Goblins get +1/+1", without "you control" (Goblin King), is not read.
- **X counters** on entering (Walking Ballista) are not read.
- **Haste for only some creatures** (`haste_who`, Goblin Chieftain) reaches only creatures that arrive after it, and
  "All Sliver creatures have haste" is not read.

**Not modeled**

- **Mana creatures with one-time or no body effects.** A mana dork or land-fetching creature the mana table plays now arrives as a creature too (it attacks, dies, takes its mana with it when it dies, and its death and every-turn triggers are read). What is still missing: tap abilities that are not mana (Dockside-style extras), and a creature the table cast being a target of the tutor and cheat rules before it is cast.
- **A card exiled by combat damage, cast "until end of turn"** (Ragavan) is never cast: the game casts its spells before combat, so only the Treasure is read.
- **The One Ring's protection** (until your next turn) is not read; the goldfish has nobody to protect against and the Duel does not give the player a turn of safety.
- Defenders whose condition the game can't check stay home (graveyard counts, scrying, Gates, an artifact entering,
  a spell of one color), as do abilities paid with energy, lands or Merfolk, Dark Maze, and The Kingpin of Crime's,
  Bill the Pony's and Plagon's toughness damage.
- Under a toughness rule, a "+X/+0 until end of turn" adds nothing, and so does a "+X/+X" one (an Overrun).
- Draws that need something first give nothing: "when this enters, if ...", the bigger "instead" version, one mode of a
  repeating trigger (Gollum, Riddle Master), drawing for permanents sacrificed or for damage dealt (God-Eternal Bontu,
  Knollspine Dragon), and X on a permanent.
- A flashback that also costs a card or a permanent is not cast again. Neither is an artifact's search paid with a card
  or a creature. Wishclaw Talisman going to an opponent is ignored.
- Opponents don't remove or interact (the Duel and the resilience runs cover part of this). They block, but with made-up creatures: from turn 4 the player attacked has plain creatures (one on turn 4, two on 6, three on 8, four from 10; a third of them can stop flyers), 2/2 growing to 4/4 and replaced each turn, that block the biggest attackers first. A blocked creature without trample deals nothing to the player, and dies if the blocker can kill it. Creatures that would only die stay home unless the swing is lethal or every attacker pings and the one lost is a token or small. First strike, indestructible, trample, menace and flying are read; deathtouch blockers, removal on blockers and blockers that die are not. `BREWLIST_BLOCKS=0` (or `turn_clock.BLOCKS = False`) gives the older behaviour where everything connects.
- Mana that depends on opponents' boards (Mana Geyser, Dragon's Desire) or may only be spent on some spells.
- Jeska's Will assumes the opponent holds four cards.
- A Class's haste for all your creatures from an upper level (Barbarian Class), as levels are not paid for. Temur
  Ascendancy's draw and Hammer of Purphoros's Golems are not read. A Duel's mana creatures and tap abilities don't
  borrow the other side's "All creatures have haste"; only its attacks do.
- Emblems: casting from a graveyard (Wrenn and Realmbreaker, Wrenn and Six, Jaya Ballard, Kaya the Inexorable), taking or
  exiling their permanents (Venser, Dack Fayden, Teferi, Hero of Dominaria), copies you pay for or of activated abilities
  (Rowan), Mu Yanling's and Tezzeret, Betrayer of Flesh's draws, Liliana, Defiant Necromancer's returns, Daretti, Teferi,
  Temporal Archmage, and protection only. Opponents' spells never count (Kaito's Ninjas come from your casts only), and
  Arlinn's ping and Ellywick's dungeon bonus are left out.
- Minus-X loyalty abilities are taken as 3 and mostly not read; Pyromancer's Goggles copying a spell.
- Your own sweepers, unless reflected damage makes them worth casting.
- Bonuses that apply only on a flashback are not applied on the flashback either.
- "Whenever you attack" token makers (War Effort).
- Tokens put onto the battlefield attacking deal damage but set off no "attacks" triggers, as in the rules.
- Draws off other triggers (dying, leaving, attacking another way) give nothing unless a row above reads them.
- Removal that also draws is cast for the card even with nothing of the opponents' to hit.
- Color- or type-restricted one-turn pumps (except "non-X").
- Dethrone counters.
- Land searches that wait for an attack, a death or a condition, or only trade land for land, give nothing.
- Deaths: Skullclamp, "whenever one or more creatures die" (Morbid Opportunist) and triggers with a condition on the
  creature (a color, a counter, flying, "dealt damage by") give nothing.
- A Case's solved ability, and abilities had only while you control something, are never switched on.
- A poison counter given partway through a sentence (Vraska's Fall).

**Other**

- The "Not counted" box on a deck covers only the commander, not the other 99 cards.
- Two runs of the same code can differ by a few tenths of a percent.
