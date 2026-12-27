"""Deck builder: build a brand-new deck (Commander singleton, or generic
60-card constructed) using only cards already in the ManaBox collection.

Complements brewlist_core.py's compare-a-decklist-against-a-collection
flow with the opposite direction -- start from nothing and pick owned
cards. Reuses brewlist_core's CardEntry/categorize/pricing/legality/
combo machinery throughout rather than duplicating any of it: a finished
brew is just converted into a list[CardEntry] and run through the exact
same build_comparison()/render_html() pipeline a compared deck uses (see
brew_to_card_entries), so it gets the same rich report for free.

No UI dependencies -- imported by app.py, same relationship brewlist_core
has to app.py/brewlist_cli.py.
"""

from __future__ import annotations

import collections
import math
import re

from .brewlist_core import (
    CardEntry,
    OwnedCard,
    PERMANENT_FAST_MANA,
    WOTC_BRACKET_FAST_MANA_MAX,
    WOTC_BRACKET_GAME_CHANGER_MAX,
    best_printing,
    budget_alt_data_in_index,
    categorize,
    is_typed_land,
    colors_produced,
    counts_as_two_card_combo,
    find_deck_combos,
    pair_partners,
    game_changers_in_index,
    gameplay_data_in_index,
    normalize_name,
    best_offer,
    pictured_offer,
    prices_data_in_index,
    scryfall_prices_in_index,
)
from .brewlist_core import BUDGET_ALT_PREFERRED_TAGS
from .tag_wording import is_noise, plain_tag
from .edhrec_data import commander_data_problem, commander_profile, commander_synergy_cards, commander_theme_page

# WOTC_BRACKET_GAME_CHANGER_MAX is keyed 1-4 (brackets 1 and 2 share a cap of 0 per WotC's own rules; 5 has no cap at
# all -- see its definition in brewlist_core.py). The intended bracket is "1-2", "3", "4" or "5" (an older saved "4+"
# means no limits, the same as "5"). Brackets 3 and 4 also cap how many of those Game Changers are Permanent Fast Mana.
_INTENDED_BRACKET_GC_CAP = {"1-2": WOTC_BRACKET_GAME_CHANGER_MAX[2], "3": WOTC_BRACKET_GAME_CHANGER_MAX[3], "4": WOTC_BRACKET_GAME_CHANGER_MAX[4]}
_INTENDED_BRACKET_FAST_MANA_CAP = {"1-2": WOTC_BRACKET_FAST_MANA_MAX[2], "3": WOTC_BRACKET_FAST_MANA_MAX[3], "4": WOTC_BRACKET_FAST_MANA_MAX[4]}


def draws_the_game(combo: dict) -> bool:
    """A loop nothing can stop: assembling it ends the game in a draw (Ganax, Astral Hunter with Draconic Visitor, say)."""
    return "Draw the game" in (combo.get("produces") or [])


def _bars_pair_combo(combo: dict, intended_bracket: str | None) -> bool:
    """Whether a pick must not finish this combo. In every bracket, one that draws the game. In Brackets 1-2 and 3, also a
    two-card combo that loops, locks or wins, which those brackets don't allow. Other three-card combos, and combos that only
    make a lock, are fine."""
    return draws_the_game(combo) or intended_bracket in ("1-2", "3") and counts_as_two_card_combo(combo)


def _pair_completers(wip_entries: list[CardEntry], intended_bracket: str | None) -> set[str]:
    """Normalized names of the cards that, added to this deck, would finish a combo `_bars_pair_combo` bars: the cards to keep
    out of every pick. Empty when the combo list isn't available."""
    if not wip_entries:
        return set()
    try:
        combos = find_deck_combos(wip_entries, max_almost=1_000_000)   # every one-card-away combo, not just the 8 most popular
    except Exception:  # noqa: BLE001 -- no Commander Spellbook data: nothing to filter on
        return set()
    out: set[str] = set()
    for combo in (combos or {}).get("almost_included") or []:
        if _bars_pair_combo(combo, intended_bracket):
            out.update(normalize_name(n) for n in combo.get("missing") or [])
    return out


class _PairGuard:
    """Keeps one batch of picks from adding both halves of a two-card combo `_bars_pair_combo` bars: `blocked(card)` says
    whether taking it would pair up with a card already taken this batch; `took(card)` records a pick. Cards already in the deck
    are handled by _pair_completers; this is for cards that are both new, which no deck-based lookup can see."""

    def __init__(self, wip_entries: list[CardEntry], intended_bracket: str | None, enabled: bool = True):
        self.entries = wip_entries
        self.on, self.bracket = enabled, intended_bracket
        self.taken: set[str] = set()
        self._partners: dict[str, set[str]] = {}

    @staticmethod
    def _key(name: str) -> str:
        return normalize_name(name.split(" // ")[0])

    def blocked(self, card: dict) -> bool:
        if not self.on or not self.taken:
            return False
        key = self._key(card["name"])
        if key not in self._partners:
            try:
                self._partners[key] = {self._key(n) for n in pair_partners(card["name"], self.entries, lambda c: _bars_pair_combo(c, self.bracket))}
            except Exception:  # noqa: BLE001 -- no combo data: nothing to guard against
                self._partners[key] = set()
        return bool(self._partners[key] & self.taken)

    def took(self, card: dict) -> None:
        if self.on:
            self.taken.add(self._key(card["name"]))


def _without_pair_completers(candidates: list[dict], barred: set[str]) -> list[dict]:
    if not barred:
        return candidates
    return [c for c in candidates if normalize_name(c["name"]) not in barred and normalize_name(c["name"].split(" // ")[0]) not in barred]


def _fast_mana_game_changer(name: str, game_changers: set[str]) -> bool:
    key = normalize_name(name)
    return key in PERMANENT_FAST_MANA and key in game_changers

# Rough target shape used only to steer which category the fill-the-gaps
# suggester reaches for next -- not a hard rule, just a heuristic so
# suggestions don't pile up entirely in one category.
CONSTRUCTED_LAND_FRACTION = 0.40

# Named EDH archetypes/themes (Voltron, Stax, Reanimator, ...) mapped to
# the underlying Scryfall Oracle Tags label(s) that represent them, per
# card the user picked (https://commandertheory.com/post/94098579282/
# archetypes-and-themes) and cross-checked against EDHREC's own theme
# list (edhrec.com/themes) -- both use a much broader vocabulary than
# this covers (EDHREC alone lists 250+), but these are the names that are
# both genuinely well-known EDH deckbuilding identities *and* have a
# real, verified Oracle Tags match in this app's own tag universe (see
# budget_alt_data_in_index) -- every label below was checked against the
# live tag set before being added, not guessed (a few obvious names from
# that article -- Aggro, Control, Combo, Chaos, Goodstuff -- have no
# entry here on purpose: those describe what a *whole 100-card deck* is
# trying to do, not something any single card can be tagged with, so
# there's no way to steer Suggest toward them the way a per-card theme
# tag lets it steer toward, say, Reanimator). "Ramp" is deliberately
# excluded even though the tag exists -- it's already its own dedicated
# Deck mix targets role, not a flavor theme, so listing it here too would
# just be a confusing duplicate control for the same thing.
#
# This is a curated *shortcut* layer on top of the full raw Oracle Tags
# list list_theme_options() already offered (every tag with 2+ owned
# candidates) -- not a replacement for it. A card whose own representative
# tag isn't covered by any curated theme below still shows up under its
# raw tag label, same as before.
CURATED_THEMES: dict[str, list[str]] = {
    # "affinity for auras" doesn't exist in Scryfall's tag set (checked --
    # unlike equipment/artifacts/tokens, there's no dedicated "auras
    # matter" tag; "affinity for enchantments" is the nearest real one but
    # is too broad, catching general enchantment synergy that has nothing
    # to do with stacking auras onto a creature) -- Voltron is genuinely
    # equipment-only coverage here, not the gap it looks like.
    "Voltron": ["affinity for equipment"],
    "Stax": ["tax", "tax attack"],
    "Sacrifice / Aristocrats": [
        "free sacrifice outlet", "mutual sacrifice", "opponent sacrifice matters", "opponent sacrifices",
    ],
    # The reanimate-* family is where the real reanimation spells live
    # (reanimate-creature alone has ~500 cards; plain "reanimate" is tiny).
    # reanimate-self (a creature that recurs itself) and reanimate-cast
    # (cast from the graveyard) are different jobs, left out on purpose.
    "Reanimator": [
        "reanimate", "reanimate matters", "mass reanimation", "hunger reanimation",
        "reanimate-creature", "reanimate-artifact-creature", "reanimate-from-opponent",
        "reanimate-permanent", "reanimate-nonland", "reanimate-from-any",
    ],
    "Tokens": [
        "affinity for tokens", "repeatable creature tokens", "repeatable artifact tokens",
        "repeatable enchantment tokens", "repeatable noncreature tokens",
    ],
    "Group Hug": ["group hug", "selective group hug"],
    "Group Slug": ["group slug"],
    "Artifacts": ["affinity for artifacts", "artifact matters"],
    "Enchantress": ["creature type enchantress"],
    "Mass Land Denial": ["mass land denial"],
    "Blink / Flicker": [
        "flicker", "flicker-creature", "flicker-artifact", "flicker-enchantment",
        "flicker-land", "flicker-nonenchantment",
    ],
    "Wheels": ["wheel", "wheel-symmetrical", "wheel-symmetrical-optional", "wheel-one-sided", "miniwheel"],
    "Extra Turns": ["extra turn"],
    "Landfall": ["landfall", "landfall other"],
    "Lifegain": ["lifegain", "lifegain matters", "lifegain increaser"],
    "Storm": ["storm-like", "gives storm", "storm count matters"],
    "Mill": ["mill-any", "mill-each", "mill-opponent", "mill-self"],
    "Discard": ["discard", "discard matters"],
    "Proliferate": ["repeatable-proliferate", "synergy-proliferate", "pseudo-proliferate"],
}

# The default Lands/Ramp/Draw/Interaction/Synergy shape used to both build
# (suggest_builder_cards) and judge (the Deck Shape breakdown in Analyze)
# a Commander deck -- see commander_deck_shape_targets, below. User-
# overridable per brew (see suggest_builder_cards's mix_targets param and
# the builder UI). These two consumers used to carry separate, silently-
# drifted numbers (Suggest's own old default targeted 11 Interaction while
# Analyze displayed a 15 target) -- confirmed via role_counts on 4 real
# built decks, every one landing at 11-13 Interaction, "light on
# interaction" by the app's own displayed standard even though Suggest was
# hitting the number it was actually told to hit. Unified on one function
# so a future change to the ratio can't silently split the two again.

# Maps each non-land role bucket to the Oracle Tag label(s) that indicate
# it. Checked against real cards, not guessed -- and deliberately checked
# via each tag's FULL membership list (_role_member_names, below), not a
# card's single tag_by_name "representative" pick: a card can genuinely
# belong to several Oracle Tags at once, but tag_by_name only ever records
# one of them (whichever the underlying selection logic happened to
# prefer), which is very often NOT the role-relevant one. Confirmed live,
# a real bug this fixes -- these are each real staples' own tag_by_name
# pick, none of which match ANY label below even though every one of them
# is a genuine member of one of these tags' full list: Sign in Blood /
# Night's Whisper / Read the Bones -> "life for cards"; Rhystic Study ->
# "cast tax"; Phyrexian Arena -> "deal with the devil"; Arcane Signet ->
# "commander identity matters"; Mind Stone -> "utility mana rock";
# Cultivate -> "tutor-to-hand"; Rampant Growth -> "tutor-land-to-
# battlefield"; Birds of Paradise -> "real life animal name". "draw" and
# "spot removal" (the two tags this set used before) turned out to not
# be real, populated tags at all -- 0 members each -- explaining why
# "Draw" was silently *always* empty for every commander, not just a
# color-sparse one; "pure draw" (also previously listed) is a real tag
# ID but likewise has 0 members in the current data. Anything not
# matching one of these buckets falls into "Synergy" -- the deck's
# actual engine pieces/win-cons.
_ROLE_TAG_LABELS = {
    "Ramp": {
        "ramp", "mana rock", "utility mana rock", "mana rock with set's mechanic",
        "mana dork", "mana dork egg", "land ramp", "multi land ramp",
        "tutor-land-to-battlefield", "ramp with set's mechanic",
    },
    "Draw": {
        "burst draw", "life for cards", "deal with the devil", "repeatable draw",
        "drawlink", "gives drawlink", "impulsive draw", "repeatable impulsive draw",
        "long term impulsive draw",
    },
    "Interaction": {
        "removal-exile", "sweeper", "sweeper-one-sided", "sweeper-graveyard",
        "counterspell", "counterspell-soft", "counterspell-reusable",
        "multi removal", "removal-artifact", "removal-bounce", "removal-enchantment",
        "removal-land", "removal-nonland", "removal-permanent", "removal-planeswalker",
        "removal-sacrifice", "removal-tuck",
        # Added after a real, live-confirmed bug: these are each real,
        # heavily-populated tags (burn creature alone has 1018 members)
        # that were previously falling through to "Synergy" entirely,
        # silently starving Interaction's quota across every commander --
        # confirmed via role_counts on 4 real saved decks, all landing at
        # 11-13 against a 15 target despite every other role hitting its
        # number. "removal-toughness"/"burn *"/"*-fight" are -X/-X and
        # damage-based removal; the rest are counterspell subtypes (only
        # 3 of ~18 real ones were previously listed).
        "removal-toughness", "removal-fight", "one-sided fight", "removal-aura",
        "removal-battle", "removal-equipment", "removal-vehicle", "removal-spacecraft",
        "swap removal", "burn creature", "burn any", "burn planeswalker",
        "counterspell-ability", "counterspell-artifact", "counterspell-automatic",
        "counterspell-bounce", "counterspell-creature", "counterspell-enchantment",
        "counterspell-exile", "counterspell-free", "counterspell-instant",
        "counterspell-noncreature", "counterspell-planeswalker", "counterspell-sacrifice",
        "counterspell-sorcery", "counterspell-sweeper", "counterspell with set mechanic",
    },
}

# Maps each real basic land type name to the WUBRG letter it produces --
# used only by _dead_fetch_land_colors below.
_BASIC_LAND_TYPE_COLORS = {"Plains": "W", "Island": "U", "Swamp": "B", "Mountain": "R", "Forest": "G"}
_BASIC_FETCH_RE = re.compile(r"search your library for (?:a|an|up to \w+) basic ", re.I)  # a land or spell that fetches basic lands
_FETCH_LAND_RE = re.compile(r"[Ss]earch your library for an?\s+([^.]*?)\s+card")

# Supertypes that belong to a separate special deck (Planechase/Archenemy/
# Vanguard), never a normal 100-card Commander library -- see
# _filter_candidates' own usage for the real bug this closes. Word-
# boundaried so "Plane" doesn't also match "Planeswalker".
_NON_LIBRARY_TYPE_RE = re.compile(r"\b(?:Plane|Phenomenon|Scheme|Vanguard)\b")


def _dead_fetch_land_colors(oracle_text: str, colors_allowed: set[str]) -> bool:
    """True if oracle_text is a classic fetchland ("Search your library
    for a Mountain or Plains card, ...") whose named basic land types are
    ALL outside colors_allowed -- a real, user-caught bug: a card's own
    color_identity is empty for a fetchland like this (it has no colored
    mana symbols itself), so it passes the ordinary color-identity filter
    in ANY deck regardless of what it can actually find, even one with no
    matching basics at all. Confirmed live: for Zhulodok, Void Gorger
    (colorless, color_identity []), Suggest offered Arid Mesa (Mountain
    or Plains) alongside 6 other single-pair-colored fetches, none able
    to ever find a target in a deck that would run Wastes, not a colored
    basic -- 7 of 37 suggested lands were simply dead cards.

    An UNCOLORED fetch ("search your library for a basic land card", no
    specific type named -- Evolving Wilds/Terramorphic Expanse/Fabled
    Passage) doesn't match _FETCH_LAND_RE's named-type check and is
    always left alone here, since it can find any basic regardless of
    color (Wastes included)."""
    m = _FETCH_LAND_RE.search(oracle_text or "")
    if not m:
        return False
    named_colors = {color for name, color in _BASIC_LAND_TYPE_COLORS.items() if name in m.group(1)}
    if not named_colors:
        return False  # names something else (e.g. a specific nonbasic), not a plain basic-type fetch
    return not (named_colors & colors_allowed)


def _one_color_fetch(oracle_text: str, colors_allowed: set[str]) -> bool:
    """True if oracle_text is a basic-type fetchland ("Search your library for a Swamp or Forest card") that can reach at most
    ONE of the deck's colors. In that deck it is only a Swamp that costs a life: no fixing, so being on EDHREC's list (people
    run them in every color for thinning or to trigger landfall) is not a reason to give it a land slot. A fetch that reaches two
    of the deck's colors is real fixing and is left alone, as is any fetch for a basic of any type (Evolving Wilds)."""
    m = _FETCH_LAND_RE.search(oracle_text or "")
    if not m:
        return False
    named_colors = {color for name, color in _BASIC_LAND_TYPE_COLORS.items() if name in m.group(1)}
    return bool(named_colors) and len(named_colors & colors_allowed) <= 1


_COMMANDER_IDENTITY_MANA_RE = re.compile(r"[Aa]dd (?:one mana of )?any color in your commander'?s color identity")
_PLAIN_COLORLESS_MANA_RE = re.compile(r"\{T\}[^.\n]*:\s*Add \{C\}")


def _dead_commander_identity_mana(oracle_text: str, colors_allowed: set[str]) -> bool:
    """True if oracle_text's ONLY mana ability is the templated "Add one
    mana of any color in your commander's color identity" (Arcane Signet,
    Commander's Sphere, Command Tower, Hidden Hideout, Path of Ancestry,
    and a handful of others all share this exact wording) and
    colors_allowed -- the commander's actual color identity -- is empty,
    meaning "any color in your commander's color identity" is asking for
    one of zero colors: the ability produces nothing at all. Real,
    user-caught bug, same shape as _dead_fetch_land_colors above:
    confirmed live for Zhulodok, Void Gorger (colorless) -- Command
    Tower, one of the most automatic includes in Commander, was being
    suggested as a land despite being completely nonfunctional for this
    specific commander.

    Never excludes a card that ALSO has an unconditional colorless
    ability elsewhere in its text (Opal Palace's own separate "{T}: Add
    {C}." keeps it useful even though its bonus color-identity-gated
    ability is equally dead here) -- only the cards whose color-identity
    ability is their sole means of producing mana at all."""
    if colors_allowed:
        return False  # a real commander color exists, so "any color in identity" produces something
    if not _COMMANDER_IDENTITY_MANA_RE.search(oracle_text or ""):
        return False
    return not _PLAIN_COLORLESS_MANA_RE.search(oracle_text or "")


_LAND_TYPE_GRANT_RE = re.compile(r"is an?\s+(Plains|Island|Swamp|Mountain|Forest)\b")


def _useless_type_granting_land(oracle_text: str, colors_allowed: set[str]) -> bool:
    """True if oracle_text's only effect is granting a single basic land
    type (Urborg, Tomb of Yawgmoth: "Each land is a Swamp in addition to
    its other land types.") whose color isn't in colors_allowed, and the
    land has no other guaranteed mana ability of its own.

    A real, user-caught distinction from the two checks above: this
    doesn't add any mana a land wouldn't already have -- it only changes
    what color is available (Urborg itself has no mana ability printed on
    it at all; its only output is the {T}: Add {B} it gains BY becoming a
    Swamp). For a deck that can never spend that color -- confirmed for
    Zhulodok, Void Gorger (colorless): black mana can pay a generic cost
    but never Zhulodok's own {C} pip, so trading a land's natural output
    for Urborg's black is pure downside, never a reason to include it --
    this is exactly as useless in practice as a land with no ability at
    all, even though it technically still taps for something.

    Note Urborg's own color_identity is empty (the grant is plain English,
    "is a Swamp", not a printed {B} symbol), so it passes the ordinary
    color-identity filter in ANY deck regardless of whether that deck can
    use black -- the same gap _dead_fetch_land_colors closes for
    fetchlands, here for a type-granting land instead."""
    m = _LAND_TYPE_GRANT_RE.search(oracle_text or "")
    if not m:
        return False
    color = _BASIC_LAND_TYPE_COLORS.get(m.group(1))
    if not color or color in colors_allowed:
        return False
    return not _PLAIN_COLORLESS_MANA_RE.search(oracle_text or "")


# Deliberately matches only a bare "any color"/"any one color"/"the chosen
# color" ability -- NOT "...in your commander's color identity" (that's
# _dead_commander_identity_mana's own, differently-gated case) and NOT
# "...of any TYPE a land you control could produce" (Reflecting Pool: real
# MTG rules distinguish "type" -- which includes colorless -- from "color",
# which never does, so that one genuinely can mirror a {C} source and stays
# fine). The negative lookahead keeps the two functions' concerns separate.
_ARBITRARY_COLOR_MANA_RE = re.compile(
    r"[Aa]dd [a-z]+ mana of (?:any one color|any color|the chosen color)\b(?! in your commander)"
)


def _useless_arbitrary_color_mana(oracle_text: str, colors_allowed: set[str]) -> bool:
    """True if oracle_text's mana ability only ever produces a real WUBRG
    color -- player-chosen (Gilded Lotus, Command Bridge, Crossroads
    Village, Room of Refuge) or dependent on what a land you/an opponent
    controls could produce (Fellwar Stone, Exotic Orchard) -- with no
    colorless fallback of its own, and colors_allowed is empty.

    This is explicitly NOT the same as the two checks above: a card like
    this is excellent, completely normal fixing for any real colored
    commander (that IS exactly the flexible mana such a deck wants), so
    this only ever excludes it for a colorless commander specifically --
    where "any color" can never include the one thing the deck actually
    needs ({C}), and every other mana source already suggested covers
    both generic costs AND {C} costs, making this strictly the worse
    pick regardless of which specific color it happens to produce."""
    if colors_allowed:
        return False
    if not _ARBITRARY_COLOR_MANA_RE.search(oracle_text or ""):
        return False
    return not _PLAIN_COLORLESS_MANA_RE.search(oracle_text or "")


# Interaction tags that, on a *permanent*, describe incidental damage rather
# than removal: Terror of the Peaks, Orcish Bowmasters, Siege-Gang Commander
# and Sword of Fire and Ice are all tagged "burn any" but are threats/
# engines, not the answers the Interaction slots are budgeted for (user-
# reported: Terror of the Peaks counted as Interaction). Instants/sorceries
# with these tags (Lightning Bolt) are real interaction and keep the role.
_INCIDENTAL_BURN_LABELS = {"burn any", "burn with set's mechanic"}
_INCIDENTAL_BURN_KEY = "_incidental_burn"
_PERMANENT_CATEGORIES = ("Creatures", "Artifacts", "Enchantments")



# Text evidence per role. The Oracle Tags behind the roles say a card CAN do
# something ("land ramp", "removal-sacrifice"), and several tags are broader than
# the role they feed: Sun Titan, Agent of Treachery and Tergrid carry land-ramp
# tags (they can return/steal a land) and were picked as Ramp, Ugin as Ramp,
# Mabel as Interaction. A card stays in Ramp/Draw/Interaction only if its rules
# text actually does that job. Multi-face cards are exempt: the card database
# holds only the front face's text for them (Smaug's removal is on its back).
_RAMP_EVIDENCE_RE = re.compile(
    r"\badds? [^.]*mana|\badds? \{|\badds? an (?:amount|additional)|treasure"
    r"|search (?:your|their) library for [^.]*(?:land|forest|island|swamp|mountain|plains)"
    r"|(?:put|return)s? [^.]*\b(?:lands?|forest|island|swamp|mountain|plains)\b[^.]*(?:onto|to) the battlefield"
    r"|\b(?:lands?|forest|island|swamp|mountain|plains)\b[^.]*\bput[s]? [^.]*onto the battlefield"
    r"|until you reveal an? (?:basic )?land card|creates? [^.]*\blands?\b|(?:are|is) (?:an? )?(?:forest|island|swamp|mountain|plains|lands?)\b[^.]*in addition"
    r"|additional lands?|untaps? [^.]*\b(?:lands?|forest|island|swamp|mountain|plains|artifacts?)\b|untap target permanent|untaps? up to \w+ target permanents"
    r"|less to cast|landfall|mana abilit|lands? you control (?:have|gain)|you don't lose [^.]*mana"
    r"|\{t\}: untap another target"
)
_DRAW_EVIDENCE_RE = re.compile(
    r"\bdraws?\b|exile[sd]? the top|look at the top [^.]*hand|reveal the top [^.]*hand"
    r"|you may (?:play|cast) (?:those|that|the|it|them|cards|lands)|put [^.]*into your hand"
)
_INTERACTION_EVIDENCE_RE = re.compile(
    r"destroy|exile|counter target|counter (?:it|that|the|each)|deals? [^.]*damage|gets? [+−-]?x?/[−-]"
    r"|gets? [−-]|[−-]x/[−-]x|[−-]\d/[−-]\d counters?|sacrifices the rest|counter all|put all [^.]*librar|controller sacrifices|return[s]? [^.]*to (?:its|their) owner|puts? it (?:into|on) [^.]*library|owner of target [^.]*puts"
    r"|sacrifices? [^.]*(?:creatures?|permanents?|artifacts?|enchantments?|lands?)|annihilator|tap target|doesn.t untap"
    r"|phase[s]? out|fights?|bite|can.t (?:attack|block)|put [^.]* (?:on (?:the )?(?:top|bottom) of|into) (?:its|their|your|a) [^.]*library"
    r"|shuffles? it into|loses? all abilities|becomes? a|(?:is|are) a (?:colorless )?(?:\w+ )?(?:land|creature)|base power and toughness"
    r"|can.t be (?:cast|activated)|target (?:spell|ability)|gain control|goad|stun|detain"
)
_ROLE_EVIDENCE = {"Ramp": _RAMP_EVIDENCE_RE, "Draw": _DRAW_EVIDENCE_RE, "Interaction": _INTERACTION_EVIDENCE_RE}
_ROLE_EVIDENCE_ENABLED = True

_OTHER_PLAYER_SEARCH_RE = re.compile(r"(?:its controller|its owner|that player|target player|that creature's controller|defending player) may search")
_OWN_RAMP_RE = re.compile(r"\byou may search\b|search your library|each player may search|add \{|mana of any|\btreasure\b")


def _role_member_names(groups: dict, tag_labels: dict) -> dict[str, frozenset[str]]:
    """{role: {normalized_card_name, ...}} -- the real, full membership of
    every _ROLE_TAG_LABELS tag for each role, from budget_alt_data_in_
    index()'s `groups` (every card tagged with a given Oracle Tag, not
    just each card's own single "representative" pick -- see
    _ROLE_TAG_LABELS' own docstring for why that distinction is the whole
    fix). `groups[tag_id]` entries are `[normalized_name, display_name,
    ...]`; only the normalized name (index 0) is needed here."""
    label_to_id = {label: tag_id for tag_id, label in tag_labels.items()}
    result: dict[str, frozenset[str]] = {}
    for role, labels in _ROLE_TAG_LABELS.items():
        names: set[str] = set()
        for label in labels:
            tag_id = label_to_id.get(label)
            if not tag_id:
                continue
            for entry in groups.get(tag_id) or []:
                if entry:
                    names.add(entry[0])
        result[role] = frozenset(names)
    # Cards whose ONLY Interaction tags are the incidental-burn ones above
    # (anything also tagged with a real removal/sweeper/counter label stays
    # Interaction even as a permanent -- e.g. Goblin Cratermaker).
    soft: set[str] = set()
    hard: set[str] = set()
    for label in _ROLE_TAG_LABELS["Interaction"]:
        tag_id = label_to_id.get(label)
        if not tag_id:
            continue
        target = soft if label in _INCIDENTAL_BURN_LABELS else hard
        for entry in groups.get(tag_id) or []:
            if entry:
                target.add(entry[0])
    result[_INCIDENTAL_BURN_KEY] = frozenset(soft - hard)
    # "End the turn" cards (Sundial of the Infinite, Time Stop, ...) carry
    # counterspell-exile because they exile the stack, but Sundial can only be
    # activated on your own turn, so it answers nothing an opponent does and was
    # being picked as Interaction filler. Without a real removal/sweeper tag they
    # are not Interaction.
    end_turn = {e[0] for e in (groups.get(label_to_id.get("end turn")) or []) if e}
    if end_turn:
        real = set()
        for label in _ROLE_TAG_LABELS["Interaction"]:
            if label.startswith(("removal", "sweeper", "burn", "multi removal", "swap removal", "one-sided fight")):
                real |= {e[0] for e in (groups.get(label_to_id.get(label)) or []) if e}
        result["Interaction"] = frozenset(result["Interaction"] - (end_turn - real))
    # "deal with the devil" is "pay life for a benefit", not "draws cards": of the
    # 35 cards whose only Draw tag it is, 26 draw nothing (Dreadhorde Invasion,
    # Bitterblossom, the Form of the ... enchantments) and were being picked to
    # complete the Draw role. Keep such a card as Draw only if its text actually
    # draws or impulse-draws.
    gameplay = gameplay_data_in_index()
    dwd_id = label_to_id.get("deal with the devil")
    if dwd_id:
        dwd = {e[0] for e in (groups.get(dwd_id) or []) if e}
        other_draw: set[str] = set()
        for label in _ROLE_TAG_LABELS["Draw"] - {"deal with the devil"}:
            other_draw |= {e[0] for e in (groups.get(label_to_id.get(label)) or []) if e}
        not_draw = {
            nm for nm in dwd - other_draw
            if _net_cards_drawn({"oracle_text": (gameplay.get(nm) or {}).get("oracle_text", ""), "type_line": (gameplay.get(nm) or {}).get("type_line", "")}) is None
        }
        if not_draw:
            result["Draw"] = frozenset(result["Draw"] - not_draw)
    # Land-fetch removal that gives the land to the OTHER player (Path to Exile:
    # "its controller may search their library for a basic land") carries the land
    # ramp tags but ramps you not at all -- it sat in a Kaalia deck as one of the
    # ten Ramp cards. A card is only dropped when the text names someone else as
    # the searcher and gives you no search or mana of your own.
    elsewhere = {
        nm for nm in result["Ramp"]
        if _OTHER_PLAYER_SEARCH_RE.search((gameplay.get(nm) or {}).get("oracle_text", "").lower())
        and not _OWN_RAMP_RE.search((gameplay.get(nm) or {}).get("oracle_text", "").lower())
    }
    if elsewhere:
        result["Ramp"] = frozenset(result["Ramp"] - elsewhere)
    if _ROLE_EVIDENCE_ENABLED:
        multi_face = {
            normalize_name(face) for key in gameplay if "//" in key for face in key.split("//") if face.strip()
        } | {key for key in gameplay if "//" in key}
        for role, rx in _ROLE_EVIDENCE.items():
            unproven = set()
            for nm in result[role]:
                card = gameplay.get(nm)
                text = ((card or {}).get("oracle_text") or "").lower()
                # a two-faced card's other face isn't in the index, so its evidence can't be checked
                if card and text and nm not in multi_face and not rx.search(text):
                    unproven.add(nm)
            if unproven:
                result[role] = frozenset(result[role] - unproven)
        # A draw spell that also makes Treasure is a draw spell (Deadly Dispute, Big Score), and an Aura that
        # turns a creature into a land (Imprisoned in the Moon) is removal, not ramp.
        # Two-faced cards whose text can't be checked (see above) and are tagged wrongly: reanimating what an
        # opponent sacrifices or discards isn't mana.
        not_ramp, now_draw = {"tergrid, god of fright", "tergrid, god of fright // tergrid's lantern"}, set()
        for nm in result["Ramp"]:
            card = gameplay.get(nm) or {}
            text, type_line = (card.get("oracle_text") or "").lower(), card.get("type_line") or ""
            if ("Instant" in type_line or "Sorcery" in type_line) and "treasure" in text and re.search(r"\bdraws? (?:two|three|x|a) cards?", text) \
                    and not re.search(r"\badd \{|search your library|land card|lands? onto the battlefield", text):
                not_ramp.add(nm)
                now_draw.add(nm)
            elif "Aura" in type_line and "enchant creature" in text:
                not_ramp.add(nm)
        if not_ramp:
            result["Ramp"] = frozenset(result["Ramp"] - not_ramp)
        if now_draw:
            result["Draw"] = frozenset(result["Draw"] | now_draw)
    return result


def _card_role(name: str, category: str, role_members: dict[str, frozenset[str]]) -> str:
    """Buckets a card into the standard EDH deck-shape roles (Lands/Ramp/
    Draw/Interaction, else "Synergy" for everything else -- creatures,
    other spells, win conditions, theme pieces). Not a full archetype
    classifier, just enough to keep Suggest roughly on-shape for
    commander_deck_shape_targets. `role_members` -- see _role_member_names
    -- checks a card's full real Oracle Tag membership per role, not just
    its single tag_by_name pick."""
    if category in ("Lands", "Basic Lands"):
        return "Lands"
    nm = normalize_name(name)
    incidental_burn = role_members.get(_INCIDENTAL_BURN_KEY) or frozenset()
    for role, names in role_members.items():
        if role == _INCIDENTAL_BURN_KEY:
            continue
        if nm in names:
            if role == "Interaction" and category in _PERMANENT_CATEGORIES and nm in incidental_burn:
                continue
            return role
    return "Synergy"


# Below this, an EDHREC synergy score is noise (see _synergy_reason): the card
# is simply played everywhere, not distinctively with this commander.
_MEANINGFUL_SYNERGY = 0.08
# A card played in at least this share of the commander's decks (for the chosen
# deck type) is a staple of that build (Sol Ring and Arcane Signet in 97-99% of
# Sauron decks). EDHREC's synergy score rates how DISTINCTIVE a card is to the
# commander, so staples score ~0 and were ranked below far more niche cards --
# the autobuild left Sol Ring and Arcane Signet out of a Sauron deck whose
# owner runs both. Staples rank first, most-played first.
_STAPLE_INCLUSION = 0.6
# A card among this many most played in Commander (EDHREC's overall rank) is a staple everywhere: never slot filler, whatever
# EDHREC's list for the commander says (The One Ring, Sign in Blood, Night's Whisper).
_COMMON_STAPLE_RANK = 500


def is_common_staple(card: dict | None) -> bool:
    return ((card or {}).get("edhrec_rank") or 10**9) <= _COMMON_STAPLE_RANK
# A card with no real backing for this commander (not on EDHREC's list for the
# deck type, no combo/theme link) and an overall popularity worse than this is
# too obscure to count as one of a deck's Draw/Interaction/Ramp cards. Without
# a floor the ranking only ORDERED the leftovers: Bold Biochemist (#26,647)
# filled the Draw slot of four different decks, and Superior Foes of Spider-Man
# (a creature whose impulse draw needs a 4+ cost spell, #15,216) another. The
# slot becomes a purchase suggestion instead; the card stays in the options.
_FILLER_RANK_FLOOR = 10000


def _synergy_reason(score: float | None, deck_label: str | None = None) -> str | None:
    """Wording for an EDHREC synergy score, tiered so the label never
    overstates a weak number -- real, user-reported bug: Sol Ring (a
    universal staple played regardless of commander, so its synergy with
    any *specific* one is naturally near zero) was showing up as "high
    synergy with your commander (per EDHREC, 1%)", which reads as a
    contradiction -- 1% isn't "high" by any reasonable standard, it's
    just barely positive. Calibrated against real observed scores (a
    genuine standout pick for a commander is typically >=20%; the ~5-15%
    range is a real but modest edge; anything under that is closer to
    noise -- a card that's simply fine everywhere, not on the commander's
    own theme). None below the noise floor -- callers fall through to
    their own next-best reason (a role/tag match, or a generic fallback)
    rather than mentioning EDHREC at all for a score this weak."""
    if score is None or score < _MEANINGFUL_SYNERGY:
        return None
    whose = f"your commander's {deck_label} decks" if deck_label else "your commander"
    if score >= 0.20:
        return f"high synergy with {whose} (per EDHREC, {score:.0%})"
    return f"synergizes with {whose} (per EDHREC, {score:.0%})"


def role_counts_for_entries(
    entries: list[CardEntry],
    role_members: dict[str, frozenset[str]] | None = None,
    exclude_commander: bool = True,
) -> dict[str, int]:
    """Buckets a decklist into the standard EDH deck-shape roles (see
    _card_role) and sums quantities per role -- {"Lands", "Ramp", "Draw",
    "Interaction", "Synergy"}, always all 5 keys even if a role has 0.
    Backs the Deck Builder's Analyze modal (showing the finished deck's
    shape against commander_deck_shape_targets, below).

    `role_members` (from _role_member_names) can be passed in by a caller
    already holding it, to avoid re-reading the price index file on every
    call; a one-off caller (a single Analyze click) can omit it and this
    loads it fresh."""
    if role_members is None:
        budget_alt = budget_alt_data_in_index()
        role_members = _role_member_names(budget_alt["groups"], budget_alt["tag_labels"])
    counts = {"Lands": 0, "Ramp": 0, "Draw": 0, "Interaction": 0, "Synergy": 0}
    for e in entries:
        if exclude_commander and e.section == "commander":
            continue
        role = _card_role(e.name, categorize(e.type_line), role_members)
        counts[role] = counts.get(role, 0) + e.quantity
    return counts


def commander_deck_shape_targets(deck_format: str, target_size: int) -> dict[str, int | None]:
    """Rough per-role target counts for a deck of this size/format -- the
    single shared source both suggest_builder_cards (what Suggest actually
    builds toward) and the Deck Shape breakdown in Analyze (what a built
    deck is judged against) use, so the two can't drift apart again --
    they silently did for a while (Suggest targeting an old, separate
    11-Interaction default while Analyze displayed 15), which is exactly
    why every auto-built deck looked "light on interaction": Suggest was
    hitting the number it was told to hit, just not the number shown next
    to it. For a 100-card Commander deck the default is the Command Zone
    template: 38 lands (Karsten's formula lands at 36-40 for typical average
    mana values), 10 ramp, 12 card draw, 18 interaction (targeted removal +
    mass disruption), and the rest as win conditions/synergy -- scaled
    proportionally for a different target size. Non-Commander just gets a
    lands target (CONSTRUCTED_LAND_FRACTION) -- constructed archetypes
    vary too much for a single generic ramp/draw/interaction split to mean
    anything."""
    if deck_format == "commander":
        f = TEMPLATE_FRACTIONS["commandzone"]
        lands, ramp, draw, interaction = (round(target_size * f[r]) for r in ("Lands", "Ramp", "Draw", "Interaction"))
        return {"Lands": lands, "Ramp": ramp, "Draw": draw, "Interaction": interaction, "Synergy": target_size - lands - ramp - draw - interaction}
    lands = round(target_size * CONSTRUCTED_LAND_FRACTION)
    return {"Lands": lands, "Ramp": None, "Draw": None, "Interaction": None, "Synergy": target_size - lands}


# Named presets for the Deck mix targets box. "commandzone" IS the default
# (commander_deck_shape_targets); "standard" is the previous default (37/10/10/15).
# The others come
# from two public deck-building walkthroughs that agree on the big numbers
# (38 lands; 10-12 ramp; 12+ real card advantage) and differ on the rest.
# Counts are for a 100-card deck; Synergy is always the remainder of the 99.
#   commanderchallenge -- the Commander Challenge YouTube channel's seven-step
#                  process (a value/sacrifice-style build): 38 lands, 12 ramp,
#                  13 card advantage, 12 interaction, leaving 24 theme cards.
#   commandzone -- the Command Zone podcast's template: 38 lands, 10 ramp,
#                  12 card advantage, 12 targeted + 6 mass disruption = 18. It
#                  budgets 30 "plan" cards by letting cards count in two roles
#                  (108 minus overlap); our roles are disjoint, so the plan
#                  share here is simply what's left.
# How many candidates past a curve-capped card the role loop will look at for
# one in an open mana-value bucket before settling for the capped card.
_CURVE_LOOKAHEAD = 60

# A colour with at least this many cards in the deck gets a minimum share of
# land sources (see the basics allocation) however few of its pips there are.
_TAPPED_LAND_CAP = 8  # lands that enter tapped the autobuild accepts while fixing colors
_MIN_CARDS_FOR_SOURCE_FLOOR = 6

TEMPLATE_FRACTIONS = {
    # The old default (37/10/10/15), kept as a preset now that Command Zone is the default.
    "standard": {"Lands": 0.37, "Ramp": 0.10, "Draw": 0.10, "Interaction": 0.15},
    "commanderchallenge": {"Lands": 0.38, "Ramp": 0.12, "Draw": 0.13, "Interaction": 0.12},
    "commandzone": {"Lands": 0.38, "Ramp": 0.10, "Draw": 0.12, "Interaction": 0.18},
    # Built from a real Edgar Markov Vampires list: 33 cards at MV 1-2, 4 ramp,
    # 6 draw, 10 interaction, most of the deck being creatures and enablers.
    "lowcurveaggro": {"Lands": 0.36, "Ramp": 0.06, "Draw": 0.08, "Interaction": 0.10},
}


def deck_templates(target_size: int = 100) -> dict[str, dict[str, int]]:
    """{template_key: {"Lands","Ramp","Draw","Interaction"}} for the mix-targets
    preset menu. Synergy is always the remainder."""
    templates = {}
    for key, fractions in TEMPLATE_FRACTIONS.items():
        templates[key] = {role: round(target_size * frac) for role, frac in fractions.items()}
    return templates


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def deck_archetype(signals: dict, combos: int = 0, alt_win: int = 0) -> tuple[str, str]:
    """(label, why): Aggro, Midrange, Control, Combo or Ramp, from the counts the pitch already has (the five classes phase.rs's
    deck profile uses, read from the same kind of composition ratios). The first that fits wins, in this order: a deck with a
    way to win without combat and the tutors or fast mana to get there is Combo; one that is mostly mana development with a
    heavy curve is Ramp; a cheap creature deck is Aggro; a deck of answers with few bodies is Control; the rest are Midrange."""
    avg_mv, creatures = signals["avg_mv"], signals["creature_share"]
    if (combos or alt_win) and (signals["tutors"] >= 3 or signals["fast_mana"] >= 3):
        return "Combo", f"{combos or alt_win} way to win outside combat with {signals['tutors']} tutors and {signals['fast_mana']} fast mana"
    if signals["ramp"] >= 12 and avg_mv >= 3.0:
        return "Ramp", f"{signals['ramp']} ramp spells and an average mana value of {avg_mv:.1f}"
    if creatures >= 0.42 and (avg_mv < 2.7 or signals["cheap_share"] >= 0.4):
        return "Aggro", f"{round(creatures * 100)}% creatures on a curve averaging {avg_mv:.1f}"
    answers = signals["counterspells"] + signals["wipes"]
    if (creatures < 0.25 and answers >= 6) or (creatures < 0.2 and signals["interaction"] >= 14):  # 15 removal is the builder's own default mix
        return "Control", f"{signals['interaction']} removal and counter spells, {signals['wipes']} wipes, {round(creatures * 100)}% creatures"
    return "Midrange", f"{round(creatures * 100)}% creatures, average mana value {avg_mv:.1f}"


_WIN_WORDS = {"combo": "a combo", "combat": "combat damage", "drain": "incremental life drain",
              "commander": "commander damage", "poison": "poison"}


def _simulated_wins(clock: dict) -> list[tuple[str, float]]:
    """How the Turn Clock's table kills came about, as (words, share of them), biggest first. Empty when it finishes the table too
    seldom to say, and a way that is under a tenth of the wins is left out as a fluke."""
    table = clock.get("table_kill_rate") or 0
    if table < 25:
        return []
    how = dict(clock.get("how_won") or {})
    how["combo"] = (how.get("combo") or 0) + (how.pop("combo_one", 0) or 0)
    ways = [(_WIN_WORDS[k], v / table) for k, v in how.items() if k in _WIN_WORDS and v and v / table >= 0.1]
    return sorted(ways, key=lambda w: -w[1])


def _either(words: list[str], last: str) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + f" {last} " + words[-1]


def _clock_sentences(clock: dict, fight: dict) -> list[str]:
    """When the deck gets there, from the simulations: alone, then against opponents who fight back."""
    if not clock:
        return []
    last = clock.get("max_turn")
    if (clock.get("kill_rate") or 0) < 60 or not clock.get("median_turn"):
        return [f"Left alone, it takes out an opponent in only {clock.get('kill_rate', 0)}% of games by turn {last}."]
    median, fast, table = clock["median_turn"], clock.get("fast_turn"), clock.get("table_median_turn")
    said = f"Left alone, it usually takes out its first opponent around turn {median}"
    if fast and fast < median:
        said += f" (turn {fast} on a fast draw)"
    if table:
        said += f" and the whole table around turn {table}"
    elif clock.get("table_kill_rate") is not None:
        said += f", and the whole table in {clock['table_kill_rate']}% of games by turn {last}"
    out = [said + "."]
    if fight:
        rarely = f"{fight.get('table_kill_rate', 0)}% of games by turn {fight.get('max_turn', last)}"
        if fight.get("table_median_turn"):
            out.append(f"Against opponents who fight back, the table usually falls around turn {fight['table_median_turn']}.")
        elif fight.get("median_turn"):
            out.append(f"Against opponents who fight back, its first opponent usually falls around turn {fight['median_turn']} "
                       f"and the whole table in only {rarely}.")
        else:
            out.append(f"Against opponents who fight back, it finishes the whole table in only {rarely}.")
    return out


def deck_pitch_draft(
    entries: list[CardEntry], commander_name: str | None, commander_type_line: str | None,
    deck_label: str | None, facts: dict, role_members: dict[str, frozenset[str]] | None = None,
) -> dict | None:
    """A first-person Rule 0 pitch for a finished or partial Commander deck, assembled from
    what the cards show (no AI, no guessing): pace and style from the curve and the creature
    share, the theme from EDHREC's deck type for the commander, a sub-theme from card types and
    mechanics, then how and when it wins (from the Turn Clock and fight-back simulations where they are given, otherwise from the
    creature share, drain cards and known combos), then the interaction/ramp/draw counts and the bracket facts. Returns {"text", "signals"} or None for
    an empty deck. It is a draft: intent can't be inferred, so the player edits it.
    `facts`: clock, fight (the simulations' results), combos_included, wotc_bracket ((n, label) or None), game_changers, mass_land_denial,
    extra_turn_count."""
    budget_alt = budget_alt_data_in_index()
    if role_members is None:
        role_members = _role_member_names(budget_alt["groups"], budget_alt["tag_labels"])
    tags_by_name, _ = _card_tag_index(budget_alt["groups"])
    labels = budget_alt["tag_labels"]
    spells = [e for e in entries if e.section != "commander" and categorize(e.type_line) not in ("Lands", "Basic Lands")]
    total = sum(e.quantity for e in spells)
    if not total:
        return None
    avg_mv = sum((e.cmc or 0) * e.quantity for e in spells) / total
    cheap_share = sum(e.quantity for e in spells if (e.cmc or 0) <= 2) / total
    creatures = sum(e.quantity for e in spells if "Creature" in e.type_line)
    creature_share = creatures / total

    def share(word: str) -> float:
        return sum(e.quantity for e in spells if word in e.type_line) / total

    roles = collections.Counter()
    tag_counts = collections.Counter()  # copies of cards carrying each tag
    # A card often carries several tags of one kind (Swan Song has three "counterspell-..." ones), so these count cards
    counters = sacrifice = theft = 0
    # Interaction is counted as spells (removal, counters, wipes you cast) apart from bodies
    # (creatures whose attached removal is a bonus, like Massacre Wurm): a table reads "12
    # removal spells" very differently from "12 interaction pieces" when half are creatures.
    interaction_spells = interaction_bodies = wipes = 0
    for e in spells:
        role = _card_role(e.name, categorize(e.type_line), role_members)
        roles[role] += e.quantity
        is_body = "Creature" in e.type_line
        if role == "Interaction":
            if is_body:
                interaction_bodies += e.quantity
            else:
                interaction_spells += e.quantity
        here = {labels.get(t, t) for t in tags_by_name.get(normalize_name(e.name), ())}
        for label in here:
            tag_counts[label] += e.quantity
        if not is_body and here & {"sweeper", "sweeper-one-sided"}:
            wipes += e.quantity  # a creature's board-clearing ETB isn't a wipe you cast
        counters += e.quantity if any(label.startswith("counterspell") for label in here) else 0
        sacrifice += e.quantity if any(label.startswith("sacrifice outlet") for label in here) else 0
        theft += e.quantity if any(label.startswith("theft-") for label in here) else 0
    drain = tag_counts["opponent loses life"]
    instants_sorceries = share("Instant") + share("Sorcery")

    pace = "fast" if avg_mv < 2.7 else ("midrange" if avg_mv < 3.3 else "top-heavy")
    if creature_share >= 0.42:
        style = "creature-based"
    elif counters >= 4 or wipes >= 5:
        style = "control-leaning"
    elif instants_sorceries >= 0.4:
        style = "spell-heavy"
    else:
        style = "value"
    theme = f"{deck_label} deck" if deck_label else (f"deck built around {commander_name}" if commander_name else "deck")
    subs = []
    if share("Artifact") >= 0.25:
        subs.append("artifacts")
    if share("Enchantment") >= 0.2:
        subs.append("enchantments")
    if sacrifice >= 6:
        subs.append("sacrifice")
    sub = f", with {subs[0]} as a sub-theme" if subs else ""

    combos = int(facts.get("combos_included") or 0)
    alt_win = tag_counts["alternate win condition"]
    # With a simulation behind it, how the deck wins is what the simulation did; what it can't see (an alternate win, milling)
    # comes from the cards. Without one, the cards are all there is to go on, and they can't show commander damage.
    clock = facts.get("clock") or {}
    wins = _simulated_wins(clock)
    also = []
    if tag_counts["mill-opponent"] >= 4:
        also.append("milling opponents")
    if alt_win:
        also.append("an alternate win condition")
    if combos:
        also.append(f"{_plural(combos, 'known combo')} that can close the game early")
    routes = []
    if creature_share >= 0.3:
        routes.append("combat damage")
    if drain >= 6:
        routes.append("incremental life drain")
    routes += also
    if not routes:
        routes.append("steady value and board presence")
    routes_text = _either(routes, "and")

    # Speed signals the Rule 0 guides ask for: how many tutors and how much fast mana.
    game_changers = game_changers_in_index()
    gp_all = gameplay_data_in_index()
    tutors = fast_mana = 0
    # Urza's Saga is a land that also tutors, so typed lands are read here too
    for e in spells + [e for e in entries if e.section != "commander" and is_typed_land(e.type_line)]:
        nm = normalize_name(e.name)
        tag_labels_here = {labels.get(t, t) for t in tags_by_name.get(nm, ())}
        if is_speed_tutor(tag_labels_here, e.name, (gp_all.get(nm) or {}).get("oracle_text")):
            tutors += e.quantity
        if is_fast_mana_spell(tag_labels_here, e.cmc, e.type_line):
            fast_mana += e.quantity
    for e in entries:  # fast-mana lands (Ancient Tomb, Mishra's Workshop...) are on the Game Changers list, but not every Game Changer land is one
        if e.section != "commander" and categorize(e.type_line) in ("Lands", "Basic Lands") and normalize_name(e.name) in game_changers:
            if is_fast_mana_land((gp_all.get(normalize_name(e.name)) or {}).get("oracle_text")):
                fast_mana += e.quantity
    # A rough turn window, from how fast the curve is and whether it can combo or tutor to it.
    if (tutors >= 5 or (combos and not clock)) and pace != "top-heavy":  # the clock reads combos but not tutors
        window = "4-7"
    elif clock.get("kill_rate", 0) >= 60 and clock.get("median_turn"):
        # the Turn Clock goldfish (turn_clock.py): from the fast tenth to the typical kill turn
        fast = min(clock.get("fast_turn") or clock["median_turn"], clock["median_turn"])
        window = str(fast) if fast == clock["median_turn"] else f"{fast}-{clock['median_turn']}"
    else:
        window = {"fast": "5-8", "midrange": "7-10", "top-heavy": "9-12"}[pace]
    interaction_n = interaction_spells
    level = "light" if interaction_n < 8 else ("moderate" if interaction_n < 14 else "heavy")

    parts = [f"Today I'm bringing a {pace} {style} {theme}{sub}."]
    if wins:
        words = [w for w, _ in wins]
        if len(words) == 1:
            parts.append(f"In simulated games it wins by {words[0]}.")
        elif wins[0][1] >= 0.6:
            parts.append(f"In simulated games it mostly wins by {words[0]}, sometimes by {_either(words[1:], 'or')}.")
        else:
            parts.append(f"In simulated games it wins by {_either(words, 'or')}.")
        if also:
            parts.append(f"It also has {_either(also, 'and')}.")
        parts += _clock_sentences(clock, facts.get("fight") or {})
    elif clock:
        parts.append(f"It looks to win through {routes_text}.")
        parts += _clock_sentences(clock, facts.get("fight") or {})
    else:
        parts.append(f"It looks to win through {routes_text}, usually threatening it around turns {window}.")
    if clock and tutors >= 5:
        parts.append("Its tutors can make that faster than the simulations show.")
    inter = f"Interaction is {level}: {interaction_n} removal and counter {'spell' if interaction_n == 1 else 'spells'}"
    extras = []
    if wipes:
        extras.append(_plural(wipes, "board wipe"))
    if counters:
        extras.append(_plural(counters, "counterspell"))
    if extras:
        inter += " (including " + " and ".join(extras) + ")"
    if interaction_bodies:
        inter += f", plus {_plural(interaction_bodies, 'creature')} with removal attached"
    parts.append(f"{inter}.")
    parts.append(f"It also runs {roles['Ramp']} ramp and {roles['Draw']} card draw, at an average mana value of {avg_mv:.1f}.")
    parts.append(f"It runs {_plural(tutors, 'tutor') if tutors else 'no tutors'} and {_plural(fast_mana, 'piece') + ' of fast mana' if fast_mana else 'no fast mana'}.")
    xt = int(facts.get("extra_turn_count") or 0)
    flags = []
    if facts.get("mass_land_denial"):
        flags.append("mass land denial")
    if xt:
        flags.append(_plural(xt, "extra-turn effect"))
    if theft >= 2:
        flags.append(_plural(theft, "steal effect"))
    if alt_win:
        flags.append("an alternate win condition")
    if combos:
        flags.append(f"{_plural(combos, 'combo')} already assembled")
    parts.append(
        "Cards that might bother a table: " + ", ".join(flags) + "." if flags
        else "No mass land denial, extra turns or steal effects."
    )
    bracket = facts.get("wotc_bracket")
    power = []
    if bracket:
        power.append(f"Estimated Bracket {bracket[0]} ({bracket[1]})")
    gc = int(facts.get("game_changers") or 0)
    power.append(f"{_plural(gc, 'Game Changer')}" if gc else "no Game Changers")
    power_text = ", ".join(power)
    parts.append(power_text[0].upper() + power_text[1:] + ".")
    signals = {
        "avg_mv": round(avg_mv, 2), "cheap_share": round(cheap_share, 2), "creature_share": round(creature_share, 2),
        "interaction": interaction_spells, "interaction_bodies": interaction_bodies, "ramp": roles["Ramp"], "draw": roles["Draw"], "wipes": wipes,
        "counterspells": counters, "drain": drain, "sacrifice": sacrifice, "pace": pace, "style": style,
        "tutors": tutors, "fast_mana": fast_mana, "window": window, "interaction_level": level, "theft": theft,
    }
    signals["archetype"], signals["archetype_why"] = deck_archetype(signals, combos, alt_win)
    return {"text": " ".join(parts), "signals": signals}


# Frank Karsten's Commander land formula: lands = 31.42 + 3.13 x (average mana
# value of the nonland cards) - 0.28 x (number of cheap -- MV 2 or less -- mana
# ramp and card draw spells). The mix can't know the finished deck's numbers up
# front, so the Auto preset estimates them (EDHREC's average mana value for the
# deck type; ~43% of the Ramp+Draw slots cheap, measured on 13 real builds,
# where the estimate lands within ~1 land on average) and Analyze later checks
# the real deck against the same formula.
KARSTEN_BASE, KARSTEN_PER_MV, KARSTEN_PER_CHEAP = 31.42, 3.13, 0.28
CHEAP_SHARE_OF_RAMP_DRAW = 0.43
AUTO_LANDS_MIN, AUTO_LANDS_MAX = 34, 41
LANDS_MATTER_TYPES = {"lands matter", "landfall", "lands", "land"}


def karsten_lands(avg_mv: float, cheap_count: float) -> float:
    return KARSTEN_BASE + KARSTEN_PER_MV * avg_mv - KARSTEN_PER_CHEAP * cheap_count


def deck_karsten(entries: list[CardEntry], role_members: dict[str, frozenset[str]] | None = None) -> dict | None:
    """Karsten's number for a finished (or partial) commander deck, from its real
    average mana value and cheap ramp/draw count: {lands_formula, avg_mv, cheap,
    lands_actual}. None when the deck has no nonland cards."""
    if role_members is None:
        budget_alt = budget_alt_data_in_index()
        role_members = _role_member_names(budget_alt["groups"], budget_alt["tag_labels"])
    total = mv_sum = cheap = lands = 0
    for e in entries:
        if e.section == "commander":
            continue
        category = categorize(e.type_line)
        if category in ("Lands", "Basic Lands"):
            lands += e.quantity
            continue
        total += e.quantity
        mv_sum += (e.cmc or 0) * e.quantity
        if (e.cmc or 0) <= 2 and _card_role(e.name, category, role_members) in ("Ramp", "Draw"):
            cheap += e.quantity
    if not total:
        return None
    avg_mv = mv_sum / total
    return {"lands_formula": round(karsten_lands(avg_mv, cheap), 1), "avg_mv": round(avg_mv, 2), "cheap": cheap, "lands_actual": lands}


# Karsten's colored-source requirements ("How Many Sources Do You Need to Consistently Cast
# Your Spells?"): enough sources of a color to cast a spell with N pips of it on the turn
# equal to its mana value, with probability (89 + MV)% (90% for a 1-drop up to 96% for 7+).
# His published 99-card column isn't reachable here, so this recomputes it: the chance of
# at least N sources among the cards seen by then (7 + that many draws), plus 2 extra cards
# standing in for his free first mulligan. Fitted to his two published anchor values (19
# sources for one pip on turn 1, 30 for two pips on turn 2: this gives 20 and 31).
SOURCE_MULLIGAN_CARDS = 2
_SOURCE_CHECK_LIBRARY = 99


def _p_at_least(library: int, sources: int, seen: int, need: int) -> float:
    return sum(
        math.comb(sources, i) * math.comb(library - sources, seen - i)
        for i in range(need, min(sources, seen) + 1)
    ) / math.comb(library, seen)


def karsten_sources_needed(pips: int, mana_value: int) -> int:
    """Colored sources a 99-card deck needs for a spell with `pips` pips of one color at
    `mana_value`, cast on curve."""
    turn = max(1, int(mana_value))
    seen = 7 + turn + SOURCE_MULLIGAN_CARDS
    target = (89 + min(turn, 7)) / 100
    for sources in range(pips, _SOURCE_CHECK_LIBRARY):
        if _p_at_least(_SOURCE_CHECK_LIBRARY, sources, seen, pips) >= target:
            return sources
    return _SOURCE_CHECK_LIBRARY


def source_needs_for_cards(cards: list[tuple[int, str]]) -> dict[str, int]:
    """Karsten's colored-source requirement per color for a set of spells given as (mana value, mana cost): the number
    that covers 80% of that color's spells cast on curve, so one far-off 7-drop doesn't set the bar. Colors with no
    pips are left out. deck_color_sources reports the same numbers for a finished deck."""
    needs: dict[str, list[int]] = {}
    for mv, cost in cards:
        for col, pips in _color_pips(cost).items():
            needs.setdefault(col, []).append(karsten_sources_needed(max(1, math.ceil(pips)), mv))
    result = {}
    for col, values in needs.items():
        values.sort()
        result[col] = values[min(len(values) - 1, math.ceil(len(values) * 0.8) - 1)]
    return result


def deck_color_sources(entries: list[CardEntry]) -> list[dict] | None:
    """Per-color check of a Commander deck's mana sources against Karsten's requirement.
    For each color the deck has pips in: `have` (lands that make it, plus mana rocks and
    dorks of MV 2 or less), `need` (the requirement of the color's more demanding spells:
    80% of them are covered by it, so one far-off 7-drop doesn't set the bar) and
    `hardest` (the single most demanding spell). The commander counts as a spell.
    None for a deck with no colored pips."""
    gameplay = gameplay_data_in_index()
    spells: dict[str, list[tuple[int, int, str]]] = {col: [] for col in _BASIC_FOR_COLOR}
    have = {col: 0 for col in _BASIC_FOR_COLOR}
    basic_colors = {col for e in entries if "Basic" in (e.type_line or "") and "Land" in e.type_line
                    for sub, col in _BASIC_SUBTYPE_COLOR.items() if sub in e.type_line}
    for e in entries:
        category = categorize(e.type_line)
        info = gameplay.get(normalize_name(e.name)) or {}
        if category in ("Lands", "Basic Lands"):
            if e.section == "commander":
                continue
            text = info.get("oracle_text") or ""
            made = _land_produces({"type_line": e.type_line, "oracle_text": text})
            sought = _basic_colors_sought(text)
            if sought:   # what it taps for itself, plus what it can fetch: only basics that are there to be found
                taps_for = _land_produces({"type_line": e.type_line, "oracle_text": re.sub(r"(?i)search your library for [^.]*", "", text)})
                made = taps_for | (made & sought & basic_colors)
            for col in made:
                have[col] += e.quantity
            continue
        mv = int(e.cmc or 0)
        if mv <= 2 and category in ("Artifacts", "Creatures") and e.section != "commander":
            text = info.get("oracle_text") or ""
            if re.search(r"\{T\}[^.\n]*: Add ", text):
                for col in _land_produces({"type_line": "", "oracle_text": text}):
                    have[col] += e.quantity
        for col, pips in _color_pips(e.mana_cost or info.get("mana_cost")).items():
            spells[col].extend([(max(1, math.ceil(pips)), mv, e.name)] * (1 if e.section == "commander" else e.quantity))
    result = []
    for col in _BASIC_FOR_COLOR:
        cards = spells[col]
        if not cards:
            continue
        needs = sorted((karsten_sources_needed(p, mv), name) for p, mv, name in cards)
        covered = needs[min(len(needs) - 1, math.ceil(len(needs) * 0.8) - 1)][0]
        result.append({
            "color": col, "name": _COLOR_NAME[col], "have": have[col], "need": covered,
            "hardest": {"card": needs[-1][1], "need": needs[-1][0]}, "cards": len(cards),
        })
    return result or None


_CONDITIONAL_LINE_RE = re.compile(r"unless|if you control|if you don't|you may pay|if an opponent|if you have|if you reveal|if a player")


def _deck_words(rows) -> collections.Counter:
    """How many cards of a deck carry each word of their type lines (basic, plains, planeswalker, vehicle, jace...), from
    (type_line, quantity) pairs."""
    out: collections.Counter = collections.Counter()
    for type_line, quantity in rows:
        for word in set(re.findall(r"[a-z]+", (type_line or "").lower())):
            out[word] += quantity
    return out


def _never_untaps(text: str, deck: collections.Counter) -> bool:
    """A land that enters tapped unless you control (reveal, behold) something no card in the deck is: a planeswalker, a Mount
    or Vehicle, an Equipment... It always enters tapped there. Conditions about the game itself (opponents, life, turns, other
    lands) are not judged, and neither is a legendary creature: the commander is one."""
    low = (text or "").lower().replace("this land", "~")
    if not re.search(r"enters(?: the battlefield)? tapped", low):
        return False
    if m := re.search(r"tapped unless you control (?:two|three) or more (basic lands|other [a-z]+?s)\b", low):
        word = "basic" if m.group(1) == "basic lands" else m.group(1)[len("other "):-1]
        return word != "land" and deck[word] < (2 if word == "basic" else 4)
    m = (re.search(r"tapped unless you control an? ([^.]+)\.", low)
         or re.search(r"you may reveal an? ([^.]+?) card from your hand", low)
         or re.search(r"you may behold an? ([a-z]+)\. if you don't", low))
    if not m:
        return False
    words = set(re.findall(r"[a-z]+", m.group(1))) - {"or", "a", "an", "land"}
    if not words or words & {"legendary", "permanent"}:
        return False
    return not any(deck[word] for word in words)


def _only_mana(text: str) -> bool:
    """A land with nothing to it but its mana and the condition it enters untapped on."""
    lines = [re.sub(r"\(.*?\)", "", line).strip() for line in (text or "").lower().split("\n")]
    return all(not line or line.startswith("{t}: add") or re.search(r"enters(?: the battlefield)? tapped", line) for line in lines)


def _reliable_land(row: dict, deck: collections.Counter | None = None) -> tuple[set[str], bool]:
    """(colors it makes dependably, enters tapped): colors from its basic land types, from "{T}: Add ..." lines
    with no extra cost or condition, and from fetchlands that sacrifice for a basic. Filter-style lands
    ("{1}, {T}: Add any color"), opponent-dependent lands (Exotic Orchard) and restricted mana don't count
    -- they aren't the fixing a mana base can lean on."""
    type_line, text = row.get("type_line") or "", (row.get("oracle_text") or "")
    low_text = text.lower()
    # Not dependable mana: the back face of a double-faced card (not a land you can put in a deck), a land that can
    # sacrifice itself (Glimmervoid, Thran Quarry) and one that gives you poison counters.
    if "transforms from" in low_text or "if you control no" in low_text or "poison counter" in low_text:
        return set(), False
    colors = {col for sub, col in _BASIC_SUBTYPE_COLOR.items() if sub in type_line}
    tapped = False
    for line in text.lower().split("\n"):
        line = re.sub(r"\(.*?\)", "", line).strip()
        if re.search(r"enters(?: the battlefield)? tapped", line) and not _CONDITIONAL_LINE_RE.search(line):
            tapped = True
        if "sacrifice it unless you return" in line:  # a bounce land: fixes well but costs a land drop, so count it as slow
            tapped = True
        if line.startswith("{t}: add") and "opponent" not in line and "spend this mana only" not in line and " only " not in line:
            if "any color" in line or "any one color" in line:
                if re.match(r"\{t\}: add one mana of any (?:one )?color(?: in your commander's color identity)?\.?(?: when that mana is spent.*)?$", line) and "instead" not in line:
                    colors |= set(_BASIC_FOR_COLOR)
            else:
                colors |= {col for col in _BASIC_FOR_COLOR if "{" + col.lower() + "}" in line}
        elif line.startswith("{t},") and "sacrifice" in line and "search your library for" in line and "basic" in line and not re.search(r"\{\d+\},", line):
            named = {col for sub, col in _BASIC_SUBTYPE_COLOR.items() if sub.lower() in line}
            colors |= named or set(_BASIC_FOR_COLOR)
            tapped = tapped or "tapped" in line
    if deck is not None and _never_untaps(text, deck):
        tapped = True
    return colors, tapped


def mana_fixes(
    entries: list[CardEntry], owned_lands: list[dict], color_sources: list[dict] | None,
    commander_identity: set[str], max_swaps: int = 6,
) -> list[dict]:
    """Land swaps that close the colored-source gaps deck_color_sources reports: trade a basic the deck
    doesn't need for an owned dual/tri/fetch land (in the commander's colors) that makes the short colors.
    Greedy, one swap at a time, taking the swap that cuts the total shortfall the most and preferring lands
    that enter untapped. `owned_lands`: owned_collection_gameplay_view rows for lands. Returns
    [{"add": row, "remove": basic name, "makes": [colors], "tapped": bool}]."""
    if not color_sources:
        return []
    need = {r["color"]: r["need"] for r in color_sources}
    have = {r["color"]: r["have"] for r in color_sources}
    if not any(need[c] > have[c] for c in need):
        return []
    in_deck = {normalize_name(e.name) for e in entries}
    basics: dict[str, dict] = {}  # color -> {"name", "qty"}
    for e in entries:
        if e.section != "commander" and "Basic" in e.type_line and "Land" in e.type_line:
            for col in _land_produces({"type_line": e.type_line, "oracle_text": ""}):
                slot = basics.setdefault(col, {"name": e.name, "qty": 0})
                slot["qty"] += e.quantity
    gameplay = gameplay_data_in_index()
    sought = set().union(set(), *(_basic_colors_sought((gameplay.get(normalize_name(e.name)) or {}).get("oracle_text"))
                                  for e in entries if "Land" in e.type_line))
    deck_words = _deck_words((e.type_line, e.quantity) for e in entries)
    candidates = []
    for row in owned_lands:
        if normalize_name(row["name"]) in in_deck or not set(row.get("color_identity") or []) <= commander_identity:
            continue
        if _never_untaps(row.get("oracle_text"), deck_words) and _only_mana(row.get("oracle_text")):
            continue
        reliable, tapped = _reliable_land(row, deck_words)
        makes = reliable & set(need)
        fetches = _basic_colors_sought(row.get("oracle_text"))
        if fetches:
            makes -= {col for col in fetches if col not in basics}   # nothing of that color to find
        if len(makes) < 2:
            continue
        candidates.append({"row": row, "makes": makes, "tapped": tapped})

    def shortfall(h: dict[str, int]) -> int:
        return sum(max(0, need[c] - h[c]) for c in need)

    swaps = []
    while len(swaps) < max_swaps and shortfall(have) > 0:
        best = None
        for cand in candidates:
            for color, slot in basics.items():
                if slot["qty"] <= (1 if color in sought else 0) or color not in need:
                    continue
                after = dict(have)
                for col in cand["makes"]:
                    after[col] += 1
                after[color] -= 1
                gain = shortfall(have) - shortfall(after) - (0.3 if cand["tapped"] else 0)
                if gain >= 1 and (best is None or gain > best[0]):
                    best = (gain, cand, color, after)
        if best is None:
            break
        _, cand, color, after = best
        candidates.remove(cand)
        basics[color]["qty"] -= 1
        have = after
        swaps.append({"add": cand["row"], "remove": basics[color]["name"], "makes": sorted(cand["makes"]), "tapped": cand["tapped"]})
    return swaps


def _cards_fitting_themes(entries: list[CardEntry], view: dict, budget_alt: dict, role_members: dict) -> set[str]:
    """Normalized names of the deck's Synergy-role cards that fit one of the commander's EDHREC themes: carrying the
    theme's Oracle Tags, or belonging to its tribe. The same two tests Suggest uses to give a card the "fits this
    commander's theme" standing (so it is not slot filler even when EDHREC's per-commander list doesn't reach it)."""
    gameplay = gameplay_data_in_index()
    candidates = []
    for e in entries:
        if e.section == "commander":
            continue
        g = gameplay.get(normalize_name(e.name)) or {}
        candidates.append({"name": e.name, "type_line": e.type_line, "oracle_text": g.get("oracle_text") or "", "category": categorize(e.type_line)})
    profile = view.get("profile") or {}
    fits: set[str] = set()

    def _is_synergy(c: dict) -> bool:
        return _card_role(c["name"], c["category"], role_members) == "Synergy"

    groups, tag_labels = budget_alt.get("groups") or {}, budget_alt.get("tag_labels") or {}
    label_to_id = {label: tag_id for tag_id, label in tag_labels.items()}
    for theme in _edhrec_theme_names(profile):
        theme_names = {entry[0] for label in CURATED_THEMES.get(theme, []) for entry in (groups.get(label_to_id.get(label)) or []) if entry}
        fits |= {normalize_name(c["name"]) for c in candidates if normalize_name(c["name"]) in theme_names and _is_synergy(c)}

    subtypes = {t for c in candidates for t in ((c["type_line"].lower().split("\u2014", 1)[1].split()) if "\u2014" in c["type_line"] and "creature" in c["type_line"].lower() else [])}
    themes = profile.get("themes") or []
    biggest = (themes[0].get("count") or 0) if themes else 0
    labels = [(view.get("deck_type") or {}).get("value")] + [t.get("value") for t in themes[:3] if biggest and (t.get("count") or 0) >= biggest * 0.5]
    seen: set[str] = set()
    for label in labels:
        tribe = _tribe_for_theme(label or "", subtypes)
        if not tribe or tribe in seen:
            continue
        seen.add(tribe)
        members = _tribe_members(candidates, tribe, changelings=True)
        if 1 <= len(members) <= 80:
            fits |= {normalize_name(c["name"]) for c in candidates if normalize_name(c["name"]) in members and _is_synergy(c)}
    return fits


def karsten_correction(entries: list[CardEntry], current_lands: int, adjust: int = 0, threshold: int = 2) -> dict | None:
    """The Auto preset's second look: Karsten's formula on the deck a build actually
    produced (its real average mana value and cheap ramp/draw count). Returns
    {"Lands": n, "formula": x, "avg_mv": ..., "cheap": ...} when the corrected
    land count (with the same clamp and +adjust as the estimate) differs from
    `current_lands` by at least `threshold`; None otherwise."""
    k = deck_karsten(entries)
    if not k:
        return None
    corrected = max(AUTO_LANDS_MIN, min(AUTO_LANDS_MAX, round(k["lands_formula"] + adjust)))
    if abs(corrected - current_lands) < threshold:
        return None
    return {"Lands": corrected, "formula": k["lands_formula"], "avg_mv": k["avg_mv"], "cheap": k["cheap"]}


PLAN_SHIFT_INTERACTION, PLAN_SHIFT_DRAW = 4, 2   # slots an engine commander moves from generic roles to Synergy
PLAN_MIN_INTERACTION, PLAN_MIN_DRAW = 10, 9         # never cut a role below this


def auto_deck_mix(commander_name: str | None, commander_card: dict | None, edhrec_theme: str | None = None, target_size: int = 100,
                  plan_shift: bool = True) -> dict:
    """The "Auto" preset: the Command Zone shape with Lands from Karsten's formula
    for this commander and deck type. Returns {"mix": {Lands, Ramp, Draw,
    Interaction}, "explain": str}."""
    base = {role: round(target_size * f) for role, f in TEMPLATE_FRACTIONS["commandzone"].items()}
    draw = draw_target_for_commander(commander_card, base["Draw"], base["Draw"]) or base["Draw"]
    emv, deck_label = 3.0, None
    note = "No commander chosen yet -- using a typical 3.0 average mana value"
    if commander_name:
        view = edhrec_commander_view(commander_name, edhrec_theme)
        curve = view.get("mana_curve") or {}
        total = sum(curve.values())
        deck_label = (view.get("deck_type") or {}).get("value")
        if total:
            emv = sum(k * c for k, c in curve.items()) / total
            note = f"Estimated from EDHREC's average mana value for {deck_label or 'this commander'} decks"
        else:
            note = "EDHREC has no curve for this commander -- using a typical 3.0 average mana value"
    cheap = CHEAP_SHARE_OF_RAMP_DRAW * (base["Ramp"] + draw)
    raw = karsten_lands(emv, cheap)
    adjust, why = 0, []
    if (deck_label or "").strip().lower() in LANDS_MATTER_TYPES:
        adjust += 2
        why.append("+2 for a lands-matter deck")
    lands = max(AUTO_LANDS_MIN, min(AUTO_LANDS_MAX, round(raw + adjust)))
    explain = (
        f"Karsten: {KARSTEN_BASE} + {KARSTEN_PER_MV} x {emv:.2f} - {KARSTEN_PER_CHEAP} x {cheap:.1f} = {raw:.1f}"
        + (f" ({', '.join(why)})" if why else "")
        + f" -> {lands} lands. {note}; about {round(CHEAP_SHARE_OF_RAMP_DRAW * 100)}% of Ramp and Draw assumed cheap. "
        "Analyze checks the finished deck against the same formula."
    )
    mix = {"Lands": lands, "Ramp": base["Ramp"], "Draw": base["Draw"], "Interaction": base["Interaction"]}
    plan_note = None
    if plan_shift and commander_name and commander_card:
        from . import synergy  # imported here: synergy itself imports this module
        plan = synergy.engine_plan(commander_name, (commander_card.get("oracle_text") or ""), deck_label)
        if plan:
            # An engine commander wants its slots for the engine: the generic removal and draw that fill out a standard shape
            # (a lot of it slot filler) give some up, and the Synergy remainder grows by the same number.
            cut_interaction = min(PLAN_SHIFT_INTERACTION, max(0, mix["Interaction"] - PLAN_MIN_INTERACTION))
            cut_draw = min(PLAN_SHIFT_DRAW, max(0, mix["Draw"] - PLAN_MIN_DRAW))
            mix["Interaction"] -= cut_interaction
            mix["Draw"] -= cut_draw
            if cut_interaction or cut_draw:
                plan_note = (
                    f"{commander_name.split(',')[0]} is built around {plan[0].lower()} ({deck_label} on EDHREC), so {cut_interaction + cut_draw} slots move from "
                    f"Interaction ({base['Interaction']} to {mix['Interaction']}) and Draw ({base['Draw']} to {mix['Draw']}) to Synergy, "
                    "and cards that work with that plan are ranked first."
                )
    return {
        "mix": mix,
        "plan_note": plan_note,
        "explain": explain,
        # The pieces of the sentence, so the UI can explain each number on hover.
        "formula": {
            "mv": round(emv, 2), "cheap": round(cheap, 1), "raw": round(raw, 1), "adjust": adjust, "why": why,
            "lands": lands, "mv_source": note, "estimated": True,
            "cheap_share": round(CHEAP_SHARE_OF_RAMP_DRAW * 100), "ramp_draw": base["Ramp"] + draw,
        },
    }


def draw_target_for_commander(commander_card: dict | None, current_draw: int | None, default_draw: int | None) -> int | None:
    """A commander that is itself a repeatable card-draw engine (Sauron: draw
    four whenever the Ring tempts you) needs fewer Draw slots. Only applied
    while the Draw target is still the standard default: a number the player
    edited, or a template preset, is left alone."""
    if current_draw is None or default_draw is None or current_draw != default_draw:
        return current_draw
    engine, _ = commander_draw_engine(commander_card)
    return max(MIN_DRAW_TARGET, default_draw - DRAW_ENGINE_REDUCTION) if engine else current_draw


def deck_shape_targets_with_mix(deck_format: str, target_size: int, mix_targets: dict[str, int] | None = None, commander_card: dict | None = None) -> dict[str, int | None]:
    """commander_deck_shape_targets with the player's own per-role overrides
    (the Deck mix targets box) applied and Synergy recomputed as the
    remainder -- what Suggest builds toward, so Analyze's Deck Shape can judge
    a deck against the same numbers instead of always the defaults."""
    targets = commander_deck_shape_targets(deck_format, target_size)
    default_draw = targets.get("Draw")
    if deck_format == "commander":
        for role in ("Lands", "Ramp", "Draw", "Interaction"):
            if mix_targets and mix_targets.get(role) is not None:
                targets[role] = max(0, int(mix_targets[role]))
        targets["Draw"] = draw_target_for_commander(commander_card, targets.get("Draw"), default_draw)
    if deck_format != "commander" or not (mix_targets or targets.get("Draw") != default_draw):
        return targets
    targets["Synergy"] = max(0, target_size - sum(targets[r] or 0 for r in ("Lands", "Ramp", "Draw", "Interaction")))
    return targets


def _is_basic_land(type_line: str) -> bool:
    return "Basic" in type_line and "Land" in type_line


# Oracle Tags that mark a commander as equipment/aura-based Voltron: the win
# condition is one big, protected creature, so symmetric board wipes (which
# kill that creature too) are the wrong kind of Interaction -- Voltron wants
# selective or one-sided wipes that clear the opponents' blockers instead.
# Cloud, Ex-SOLDIER is tagged synergy-equipment + quick equip.
_VOLTRON_COMMANDER_TAGS = {
    "synergy-equipment", "synergy-equipment-legendary", "affinity for equipment",
    "quick equip", "auto equip", "synergy-aura", "transferrable aura",
    "cost-reducer-equip-ability", "cost-reducer-equipment",
}


# EDHREC's theme labels (tag_counts "value", lowercased) -> the CURATED_THEMES
# entry whose Oracle Tags describe the same plan. Only themes whose names
# line up unambiguously; anything else EDHREC says is simply ignored.
_EDHREC_THEME_TO_CURATED = {
    "reanimator": "Reanimator", "tokens": "Tokens", "mill": "Mill", "artifacts": "Artifacts",
    "lifegain": "Lifegain", "landfall": "Landfall", "proliferate": "Proliferate",
    "sacrifice": "Sacrifice / Aristocrats", "aristocrats": "Sacrifice / Aristocrats",
    "blink": "Blink / Flicker", "flicker": "Blink / Flicker", "wheels": "Wheels",
    "storm": "Storm", "discard": "Discard", "extra turns": "Extra Turns", "stax": "Stax",
    "group hug": "Group Hug", "group slug": "Group Slug", "enchantress": "Enchantress",
    "voltron": "Voltron",
}


def edhrec_commander_view(commander_name: str, edhrec_theme: str | None = None) -> dict:
    """Everything EDHREC-driven about one commander, for ONE deck type.

    EDHREC lists the ways a commander is built ("tags": Nekusar -> Wheels,
    Group Slug, ...) and has a page per way, scored against only those decks.
    The general page blends them all, so recommending from it mixes plans
    (Atraxa: Planeswalkers vs Infect share 1 of their top 25 cards).

    `edhrec_theme` is a theme slug the player chose; None/unknown means "the
    commander's most common deck type". Returns {"synergy_data": {name: {...}},
    "profile": {"themes", "avg_planeswalkers"} for the wipe/theme-boost/
    planeswalker rules (an explicit choice narrows themes to just that one),
    "deck_type": {"slug", "value", "count", "auto"} or None when EDHREC has no
    page for it, in which case the general page is used}."""
    profile = commander_profile(commander_name)
    themes = profile.get("themes") or []
    by_slug = {t.get("slug"): t for t in themes}
    explicit = edhrec_theme if edhrec_theme in by_slug else None
    chosen = by_slug[explicit] if explicit else (themes[0] if themes else None)
    avg_pw = profile.get("avg_planeswalkers")
    synergy_data = None
    avg_nonbasic = None
    avg_big = None
    mana_curve = None
    if chosen:
        page = commander_theme_page(commander_name, chosen["slug"])
        if page.get("cards"):
            synergy_data = page["cards"]
            avg_nonbasic = page.get("avg_nonbasic")
            curve = page.get("mana_curve") or {}
            if curve:
                avg_big = sum(v for k, v in curve.items() if str(k).isdigit() and int(k) >= 6)
                mana_curve = {int(k): v for k, v in curve.items() if str(k).isdigit()}
            if page.get("avg_planeswalkers") is not None:
                avg_pw = page["avg_planeswalkers"]
    deck_type = None
    if synergy_data is None:
        synergy_data = commander_synergy_cards(commander_name)
    else:
        deck_type = {"slug": chosen["slug"], "value": chosen.get("value"), "count": chosen.get("count"), "auto": explicit is None}
    return {
        "synergy_data": synergy_data,
        "profile": {"themes": [chosen] if (explicit and chosen) else themes, "avg_planeswalkers": avg_pw},
        "deck_type": deck_type,
        "avg_nonbasic_lands": avg_nonbasic,
        "avg_big_cards": avg_big,
        "mana_curve": mana_curve,
        # Why EDHREC data is missing (None when it is in hand) -- shown to the player.
        "problem": None if synergy_data else commander_data_problem(commander_name),
    }


def _edhrec_theme_names(profile: dict, top: int = 3, min_share: float = 0.5) -> list[str]:
    """CURATED_THEMES names for the commander's top-`top` EDHREC themes that
    at least `min_share` as many decks play as its most-played theme
    (Teval: Reanimator 2893, Lands Matter 1696, Mill 1668 -> Reanimator,
    Mill; Y'shtola's Lifegain at 1262 vs Control's 3272 is too minor and
    would only pull in fluff)."""
    names: list[str] = []
    themes = profile.get("themes") or []
    biggest = (themes[0].get("count") or 0) if themes else 0
    for t in themes[:top]:
        if biggest and (t.get("count") or 0) < biggest * min_share:
            continue
        curated = _EDHREC_THEME_TO_CURATED.get((t.get("value") or "").strip().lower())
        if curated and curated not in names:
            names.append(curated)
    return names


# How a commander's EDHREC themes say it feels about symmetric board wipes
# (Wrath of God and friends, which hit your own board too). A theme only
# counts if it's among the commander's top 3. "friendly" wins over "averse":
# Talrand (Spellslinger, Tokens, Control) wants wipes; Cloud (Equipment,
# Voltron), Kaalia and Krenko (Aggro) don't.
_WIPE_AVERSE_THEMES = {"voltron", "aggro", "tokens", "equipment", "extra combats"}
_WIPE_FRIENDLY_THEMES = {
    "control", "spellslinger", "reanimator", "mill", "planeswalkers", "superfriends",
    "wheels", "group slug",
}
# Most symmetric wipes a deck should hold, by stance. ~3 is the usual count in
# a creature deck that still wants an emergency button; control/graveyard/
# superfriends decks run more. Averse decks run none (and rank them last).
_WIPE_CAPS = {"averse": 0, "neutral": 3, "friendly": 5}


def _edhrec_wipe_stance(profile: dict) -> str | None:
    """"averse" / "friendly" / "neutral" from EDHREC's top-3 themes for the
    commander, or None when EDHREC has no themes for it."""
    themes = profile.get("themes") or []
    if not themes:
        return None
    top = {(t.get("value") or "").strip().lower() for t in themes[:3]}
    if top & _WIPE_FRIENDLY_THEMES:
        return "friendly"
    if top & _WIPE_AVERSE_THEMES:
        return "averse"
    return "neutral"


def _wipe_policy(
    commander_name: str | None, groups: dict, tag_labels: dict, preferred_theme_label: str | None = None,
    edhrec_profile: dict | None = None,
) -> tuple[str, frozenset[str], frozenset[str]]:
    """(stance, symmetric_wipe_names, one_sided_wipe_names). stance is
    "averse" when the player explicitly picked the Voltron theme, else what
    EDHREC's themes say (_edhrec_wipe_stance), else -- only when EDHREC has
    nothing -- "averse" if the commander carries one of
    _VOLTRON_COMMANDER_TAGS and "neutral" otherwise. symmetric = tagged
    "sweeper" but not "sweeper-one-sided" (Wrath of God, Blasphemous Act);
    one_sided = "sweeper-one-sided" (Elspeth, Sun's Champion; Cyclonic
    Rift). Callers still run _hits_own_board over both, since the one-sided
    tag is loose."""
    label_to_id = {label: tag_id for tag_id, label in tag_labels.items()}

    def members(label: str) -> set[str]:
        return {e[0] for e in (groups.get(label_to_id.get(label)) or []) if e}

    one_sided = members("sweeper-one-sided")
    symmetric = members("sweeper") - one_sided
    if preferred_theme_label == "Voltron":
        stance = "averse"
    else:
        stance = _edhrec_wipe_stance(edhrec_profile or {})
        if stance is None:
            nm = normalize_name(commander_name) if commander_name else None
            voltron = bool(nm) and any(nm in members(label) for label in _VOLTRON_COMMANDER_TAGS)
            stance = "averse" if voltron else "neutral"
    return stance, frozenset(symmetric), frozenset(one_sided)


_ALL_CREATURES_RE = re.compile(r"\b(?:each|all) (?:non-?\w+ )?creatures?\b", re.I)
_OPPONENT_ONLY_RE = re.compile(
    r"you don't control|your opponents? controls?|opponents? controls?|"
    r"target (?:player|opponent) controls?|defending player controls?|attacking creatures?",
    re.I,
)


def _hits_own_board(c: dict, nm: str, symmetric: frozenset[str], one_sided: frozenset[str]) -> bool:
    """True if this wipe would also hit the player's own creatures. The
    "sweeper" tag set is the baseline, but "sweeper-one-sided" is loose
    (Desolation of Smaug -- 3 damage to each non-Dragon creature -- and
    Elspeth, Sun's Champion -- destroy all creatures with power 4 or
    greater -- both carry it), so a one-sided-tagged card whose text says
    "each/all creatures" with no opponent-only qualifier still counts."""
    if nm in symmetric:
        return True
    if nm in one_sided:
        text = c.get("oracle_text") or ""
        return bool(_ALL_CREATURES_RE.search(text)) and not _OPPONENT_ONLY_RE.search(text)
    return False


_NUM_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
_DRAW_NUM_RE = re.compile(r"\bdraws? (?:up to )?(a|an|one|two|three|four|five|six|seven|\d+) (?:additional )?cards?\b")
_DRAW_VARIABLE_RE = re.compile(r"\bdraws? (?:a card for each|cards? equal to|x cards?|that many cards?|cards? for each)")
_EXILE_PLAY_RE = re.compile(r"exile the top (a|one|two|three|four|five|x|\d+)? ?cards? of (?:your|their) library")
_DISCARD_RE = re.compile(r"discard (a|an|one|two|three|four|x|\d+) cards?\b")
_PUT_BACK_RE = re.compile(r"put (a|an|one|two|three|four|\d+) cards? from your hand (?:on top of|into) (?:your|their) library")
_LATER_DISCARD_RE = re.compile(r"^(?:then |if you do, |and )?(?:you )?discard (a|an|one|two|three|four|x|\d+) cards?\b")
_SELF_PUT_BACK_RE = re.compile(r"put [^.]*? on top of (?:its owner's|your) library")
_REPEATABLE_RE = re.compile(r"whenever|at the beginning of|\{t\}|each (?:upkeep|turn|end step)|\bdies\b|\bleaves the battlefield\b")


def _net_cards_drawn(c: dict) -> tuple[int, bool] | None:
    """(net cards this card's draw effect nets you, repeatable) from its rules
    text, or None when no draw/impulse-draw effect can be read from it -- the
    "I can't tell" case, which callers must NOT treat as weak. Net = cards
    drawn minus cards discarded/put back in the same effect, so Faithless
    Looting (draw 2, discard 2) is 0 and Brainstorm (draw 3, put back 2) is 1.
    Symmetric "each player" draws (Windfall) and "target player" are treated
    as 1: they don't reliably put YOU up cards."""
    text = (c.get("oracle_text") or "").lower()
    if not text or ("draw" not in text and "exile the top" not in text):
        return None
    is_spell = any(t in (c.get("type_line") or "") for t in ("Instant", "Sorcery"))
    best = None
    for line in text.split("\n"):
      # Repeatability is read per line, so "Whenever X, you may discard your
      # hand. If you do, draw four cards." (Sauron) counts as one repeatable
      # effect even though the draw is in a later sentence.
      line_repeatable = (not is_spell) and bool(_REPEATABLE_RE.search(line))
      sentences = re.split(r"(?<=[.])\s+", line)
      for sent_idx, sentence in enumerate(sentences):
        if "would draw" in sentence:
            continue  # replacement effect (Teferi's Ageless Insight), not card draw
        if _DRAW_VARIABLE_RE.search(sentence):
            drawn = 3  # scales with the board/hand; treat as real card advantage
        else:
            m = _DRAW_NUM_RE.search(sentence)
            if m:
                drawn = _NUM_WORDS.get(m.group(1)) or int(m.group(1))
            else:
                m = _EXILE_PLAY_RE.search(sentence)
                if not m or "play" not in text:
                    continue
                g = m.group(1) or "a"
                drawn = _NUM_WORDS.get(g) or (3 if g == "x" else (int(g) if g.isdigit() else 1))
        if re.search(r"each player|all players", sentence):
            drawn = min(drawn, 1)
        net = drawn
        put_back = False
        for rx in (_DISCARD_RE, _PUT_BACK_RE):
            dm = rx.search(sentence)
            if dm:
                put_back = put_back or rx is _PUT_BACK_RE
                g = dm.group(1)
                net -= _NUM_WORDS.get(g) or (3 if g == "x" else (int(g) if g.isdigit() else 1))
        # A discard in a LATER sentence of the same ability still belongs to the
        # draw ("Draw two cards. Then discard a card unless ..."): Chart a Course,
        # Thirst for Knowledge. Only your own discard counts -- one before the draw
        # (Sauron's "discard your hand. If you do, draw four cards") is a cost.
        for later in sentences[sent_idx + 1:]:
            lm = _LATER_DISCARD_RE.match(later)
            if lm:
                g = lm.group(1)
                net -= _NUM_WORDS.get(g) or (3 if g == "x" else (int(g) if g.isdigit() else 1))
        if not put_back and _SELF_PUT_BACK_RE.search(sentence):
            net -= 1  # e.g. Sensei's Divining Top: draws, then puts itself back on top
        # A sacrifice cost makes it a one-shot even with a {T} in it (Mind Stone:
        # "{1}, {T}, Sacrifice: Draw a card" replaces itself, nothing more).
        repeatable = line_repeatable and "sacrifice" not in sentence
        cand = (net, repeatable)
        if best is None or (cand[1], cand[0]) > (best[1], best[0]):
            best = cand
    return best


_TRIGGER_RE = re.compile(r"^(?:whenever|at the beginning of) ([^,]+),")
# How many Draw slots a commander that is itself a repeatable card-draw engine
# frees up. Real case: Sauron ("Whenever the Ring tempts you, you may discard
# your hand. If you do, draw four cards") -- the owner's list runs 4 Draw-tagged
# cards, not the template's 10, because the Ring-tempting cards (Nazgul, Call
# of the Ring, Bilbo) all refill his hand.
DRAW_ENGINE_REDUCTION = 4
MIN_DRAW_TARGET = 4


def _find_commander_card(name: str | None, owned_view: list[dict], gameplay: dict | None) -> dict | None:
    """The commander's card dict (rules text included): from the owned
    collection when present, else the full card database."""
    if not name:
        return None
    nm = normalize_name(name)
    return next((c for c in owned_view if normalize_name(c["name"]) == nm), None) or (gameplay or {}).get(nm)


def commander_draw_engine(c: dict | None) -> tuple[bool, str | None]:
    """(is_engine, trigger_phrase). True when the commander's own rules text
    draws cards repeatably and nets at least 2 cards a trigger (or 1 with no
    discard); trigger_phrase is what it triggers on ("the ring tempts you",
    "this creature attacks"), used to find cards that set the trigger off."""
    if not c:
        return False, None
    result = _net_cards_drawn(c)
    if result is None:
        return False, None
    net, repeatable = result
    if not repeatable or net < 1:
        return False, None
    phrase = None
    for line in (c.get("oracle_text") or "").lower().split("\n"):
        m = _TRIGGER_RE.match(line)
        if m and "draw" in line:
            phrase = m.group(1).strip()
            break
    # One extra card a turn (Phyrexian Arena-style, or a symmetric "each
    # player draws") is just one more Draw card, not a reason to cut four.
    return net >= 2, phrase


def _is_cantrip(c: dict) -> bool:
    """True when a card's draw effect provably does not put you up cards: a
    one-shot that nets 0-1 cards (Gitaxian Probe, Opt, Brainstorm, Faithless
    Looting, an ETB "draw a card" body). Real card advantage -- per the deck-
    building rule "it has to replace itself and draw at least one more" -- is
    a one-shot netting 2+, or a repeatable source netting 1+. Unreadable text
    is never called a cantrip."""
    result = _net_cards_drawn(c)
    if result is None:
        return False
    net, repeatable = result
    return not ((repeatable and net >= 1) or net >= 2)


def _cantrip_filler(c: dict, role: str) -> bool:
    """Draw-role card that is only a cantrip/loot/wheel -- ranked behind real
    card advantage among cards with no commander-specific signal (a card
    EDHREC rates for this commander keeps its EDHREC standing)."""
    return role == "Draw" and _is_cantrip(c)


_BASIC_FOR_COLOR = {"W": "Plains", "U": "Island", "B": "Swamp", "R": "Mountain", "G": "Forest"}
_COLOR_NAME = {"W": "white", "U": "blue", "B": "black", "R": "red", "G": "green"}
_BASIC_SUBTYPE_COLOR = {"Plains": "W", "Island": "U", "Swamp": "B", "Mountain": "R", "Forest": "G"}
_MANA_SYMBOL_RE = re.compile(r"\{([^}]+)\}")


def _is_basic_land_card(c: dict) -> bool:
    return "Basic" in (c.get("type_line") or "") and "Land" in (c.get("type_line") or "")


def _color_pips(mana_cost: str | None) -> dict[str, float]:
    """Colored mana symbols in a mana cost, hybrids split evenly ({W/U} = half
    each); generic, X, snow and Phyrexian-only symbols don't count."""
    pips: dict[str, float] = {}
    for sym in _MANA_SYMBOL_RE.findall(mana_cost or ""):
        parts = [p for p in sym.split("/") if p in _BASIC_FOR_COLOR]
        for p in parts:
            pips[p] = pips.get(p, 0.0) + 1.0 / len(parts)
    return pips


def _land_produces(c: dict) -> set[str]:
    """Colors (of W/U/B/R/G) a land can make or fetch, read from its basic land
    types and rules text: duals via type line, "Add {R}" lines, "any color",
    and fetchlands that name basic types (or any basic)."""
    tl, text = c.get("type_line") or "", c.get("oracle_text") or ""
    out = {col for sub, col in _BASIC_SUBTYPE_COLOR.items() if sub in tl}
    low = text.lower()
    if "any color" in low or "any one color" in low:
        out |= set(_BASIC_FOR_COLOR)
    for m in re.finditer(r"add ([^.\n]*)", text, re.I):
        out |= {col for col in _BASIC_FOR_COLOR if "{" + col + "}" in m.group(1)}
    if "search your library for" in low and "land" in low:
        named = {col for sub, col in _BASIC_SUBTYPE_COLOR.items() if sub.lower() in low}
        out |= named if named else (set(_BASIC_FOR_COLOR) if "basic land" in low else set())
    return out


def _basic_colors_sought(text: str) -> set[str]:
    """The colors a "search your library for ... basic ... card" looks for: those of the types it names, else all five. It only
    finds one if the deck holds that basic."""
    out: set[str] = set()
    for m in re.finditer(r"search your library for (?:a|an|up to \w+) basic ([^.]*?)cards?\b", text or "", re.I):
        named = {col for sub, col in _BASIC_SUBTYPE_COLOR.items() if sub in m.group(1)}
        out |= named or set(_BASIC_FOR_COLOR)
    return out


def _allocate_counts(n: int, weights: dict[str, float], caps: dict[str, int]) -> tuple[dict[str, int], int]:
    """Splits n units across keys in proportion to `weights` (largest-remainder
    rounding), never exceeding each key's cap, and re-spreading what a capped
    key can't take. Returns (allocation, units that fit nowhere)."""
    alloc = {k: 0 for k in weights}
    remaining = n
    active = [k for k in weights if caps.get(k, 0) > 0]
    while remaining > 0 and active:
        use = {k: weights[k] for k in active}
        tw = sum(use.values())
        if tw <= 0:
            use, tw = {k: 1.0 for k in active}, float(len(active))
        shares = {k: remaining * use[k] / tw for k in active}
        took = 0
        for k in active:
            m = min(int(shares[k]), caps[k] - alloc[k])
            alloc[k] += m
            took += m
        remaining -= took
        for k in sorted(active, key=lambda k: shares[k] - int(shares[k]), reverse=True):
            if remaining <= 0:
                break
            if alloc[k] < caps[k]:
                alloc[k] += 1
                remaining -= 1
        active = [k for k in active if alloc[k] < caps[k]]
    return alloc, remaining


_DISCOUNT_RE = re.compile(
    r"\bdelve\b|costs? (?:\{[^}]+\}|x|\d+) less|\bwarp\b|affinity for|\bconvoke\b|\bimprovise\b|\bemerge\b"
    r"|without paying (?:its|their) mana cost|you may cast this spell for",
    re.I,
)


def _is_discounted(c: dict) -> bool:
    """A big-mana-value card that usually isn't paid for in full (delve, cost
    reduction, warp, convoke, alternative costs): Cavern-Hoard Dragon (MV 9)
    and Afterlife from the Loam (MV 8) in a Sauron list."""
    return bool(_DISCOUNT_RE.search(c.get("oracle_text") or ""))


def _effective_cmc(c: dict) -> float:
    cmc = c.get("cmc") or 0
    return min(cmc, 5) if _is_discounted(c) else cmc


def _is_big(c: dict) -> bool:
    """Counts toward the top-end limit: a nonland card costing 6+ that is paid
    for in full. Discounted/cheated ones (delve, cost reduction, warp...) are
    exempt: a first version counted them and dropped Rise of the Dark Realms,
    Cavern-Hoard Dragon and Afterlife from the Loam from a Sauron list whose
    owner plays all three -- they're how his deck gets its top end cheaply."""
    return "Land" not in (c.get("type_line") or "") and (c.get("cmc") or 0) >= 6 and not _is_discounted(c)


def _costly_filler(c: dict, role: str) -> bool:
    """True for a 6+ mana card in a role that's supposed to be cheap
    support (Ramp/Draw/Interaction). Only used among cards with no
    commander-specific signal: a tiebreak on overall popularity alone
    happily fills a Draw slot with a 7-mana "draw half your library"
    sorcery (real case: Peer into the Abyss in a Kaalia deck), or an
    Interaction slot with 6-mana planeswalkers (Elspeth, Sun's Champion and
    Ugin, the Ineffable in a Cloud, Ex-SOLDIER deck, with cheaper owned
    removal left on the bench). Synergy and Lands are exempt -- big
    finishers are legitimately Synergy cards."""
    return role in ("Ramp", "Draw", "Interaction") and (c.get("cmc") or 0) >= 6


def _dfc_faces(name: str) -> list[str]:
    """Normalized face names of a double-faced card ("A // B" -> ["a", "b"]);
    empty for a single-faced one."""
    if "//" not in name:
        return []
    return [normalize_name(part) for part in name.split("//") if part.strip()]


def _alias_dfc_synergy(synergy_data: dict, names) -> dict:
    """EDHREC lists a double-faced card under its front face only (Scheming
    Silvertongue) while the collection holds the full "A // B" name, so the
    owned card never matched its own EDHREC entry -- no synergy, no
    "tracked" standing, and the EDHREC copy showed up as a purchase. Adds
    each owned DFC's full normalized name as an alias of its face's entry."""
    out = dict(synergy_data)
    for name in names:
        faces = _dfc_faces(name)
        full = normalize_name(name)
        if faces and full not in out:
            for face in faces:
                if face in synergy_data:
                    out[full] = synergy_data[face]
                    break
    return out


def _tribe_for_theme(label: str, subtypes: set[str]) -> str | None:
    """The creature type an EDHREC theme name stands for ("Vampires" ->
    "vampire", "Elves" -> "elf", "Werewolves" -> "werewolf"), or None when
    the theme isn't a tribe. `subtypes` is every creature type seen in the
    candidate pool, so "Tokens" or "Voltron" can't match by accident."""
    w = (label or "").strip().lower()
    if not w:
        return None
    forms = [w, w[:-1] if w.endswith("s") else w]
    if w.endswith("ies"):
        forms.append(w[:-3] + "y")
    if w.endswith("ves"):
        forms += [w[:-3] + "f", w[:-3] + "fe"]
    if w.endswith("es"):
        forms.append(w[:-2])
    return next((f for f in forms if f in subtypes), None)


def _tribe_members(candidates: list[dict], tribe: str, changelings: bool = False) -> set[str]:
    """Normalized names of candidates that belong to the tribe: creatures of
    that type (Changelings only when asked -- they count as every type but
    are rarely why anyone plays the tribe), plus non-creature cards that name it in their
    text ("Vampires you control get +1/+1", a Vampire token maker)."""
    plural = {"elf": "elves", "werewolf": "werewolves", "wolf": "wolves"}.get(tribe, tribe + "s")
    word = re.compile(rf"\b({re.escape(tribe)}|{re.escape(plural)})\b")
    out: set[str] = set()
    for c in candidates:
        tl = (c.get("type_line") or "").lower()
        text = (c.get("oracle_text") or "").lower()
        if "creature" in tl:
            subs = tl.split("\u2014", 1)[1].split() if "\u2014" in tl else []
            if tribe in subs or (changelings and "changeling" in text):
                out.add(normalize_name(c["name"]))
        elif word.search(text) and "land" not in tl:
            out.add(normalize_name(c["name"]))
    return out


# Gap-filler fit. When a role's EDHREC-backed cards run out, the leftover slots
# went to whichever owned cards were most popular overall, so every black deck
# got the same Midnight Reaper / God-Eternal Bontu. Fillers are now ordered by
# how many Oracle Tags they share with what the deck is already playing.
_ROLE_DEFINING_TAGS = frozenset(label for labels in _ROLE_TAG_LABELS.values() for label in labels)
_card_tag_cache: dict = {"groups_id": None, "tags": {}, "size": {}}


# Scryfall's "tutor-to-hand" / "tutor-card" / "tutor-to-top" tags are generic: they also sit on every card that only
# fetches a LAND (landcycling like Oliphaunt's mountaincycling, Cultivate, Rampant Growth, Pilgrim's Eye...). Those are
# ramp or fixing, not tutors, so the generic tags don't count for a card that only searches for lands -- known from a
# land-search tag next to them, or (when Tagger only gave the generic tag) from the card's own search text.
_GENERIC_TUTOR_LABELS = {"tutor-to-hand", "tutor-card", "tutor-to-top"}
_SEARCH_RE = re.compile(r"search (?:your|their|that player's|target player's) library for ([^.;:]*?)(?:,| and (?:put|reveal|exile)|\.|$)", re.I)
_LAND_WORD_RE = re.compile(r"\b(?:land|plains|islands?|swamps?|mountains?|forests?|gates?|deserts?|towns?|caves?|lairs?|spheres?|locus)\b", re.I)
_NONLAND_WORD_RE = re.compile(r"\b(?:creature|artifact|instant|sorcery|enchantment|planeswalker|legendary)\b|nonland", re.I)
_land_searchers_cache: dict = {}


def land_search_only(oracle_text: str) -> bool:
    """True when every "search your library for ..." in the text asks for a land (and nothing else)."""
    clauses = [re.sub(r"\(.*", "", c) for c in _SEARCH_RE.findall(oracle_text or "")]
    return bool(clauses) and all(_LAND_WORD_RE.search(c) and not _NONLAND_WORD_RE.search(c) for c in clauses)


def land_searcher_names(yours_only: bool = False) -> set[str]:
    """Normalized names (front face too) of every card whose only library search is for lands. With yours_only, drop the
    ones that hand the land to someone else (Path to Exile, Settle the Wreckage: "its controller may search their library")."""
    pool = gameplay_data_in_index()
    if _land_searchers_cache.get("id") != id(pool):
        _land_searchers_cache.clear()
        _land_searchers_cache["id"] = id(pool)
    key = "yours" if yours_only else "all"
    if key not in _land_searchers_cache:
        names: set[str] = set()
        for r in pool.values():
            text = r.get("oracle_text") or ""
            if land_search_only(text) and (not yours_only or re.search(r"search your library", text, re.I)):
                n = normalize_name(r["name"])
                names.add(n)
                names.add(n.split(" // ")[0])
        _land_searchers_cache[key] = names
    return _land_searchers_cache[key]


def real_tutor_labels(labels, tutor_labels, name: str | None = None) -> set:
    """The tutor labels in `labels` that make a card a real tutor (see _GENERIC_TUTOR_LABELS)."""
    labels = set(labels)
    found = labels & set(tutor_labels)
    if any(l.startswith("tutor-land") for l in labels) or (name and normalize_name(name) in land_searcher_names()):
        found -= _GENERIC_TUTOR_LABELS
    return found


# What counts as a tutor and as fast mana for the bracket / Rule 0 speed signals. Analyze and the Collection insights page share these.
_SPEED_TUTOR_LABELS = {"tutor-to-hand", "tutor-card", "tutor-creature", "tutor-artifact", "tutor-mv", "tutors by name", "tutor-to-top"}
_FAST_MANA_TAGS = {"mana rock", "utility mana rock", "ritual", "mana rock with set's mechanic"}


_PARTNER_WITH_RE = re.compile(r"Partner with [^\n]*\(When this creature enters, target player may put", re.I)


def is_speed_tutor(tag_labels, name: str | None = None, oracle_text: str | None = None) -> bool:
    """A real tutor for the bracket / Rule 0 count. Scryfall tags "Partner with X" creatures (Alphinaud Leveilleur, Regna, Zndrsplt...)
    as tutors because they can fetch their partner when they enter; that is one fixed companion, not a tutor, so a "Partner with"
    card whose text never says "search" does not count."""
    found = real_tutor_labels(tag_labels, _SPEED_TUTOR_LABELS, name)
    text = oracle_text or ""
    if found and _PARTNER_WITH_RE.search(text) and "search" not in text.lower():
        return False  # the only fetch is the partner's reminder text (no "search your library" anywhere)
    return bool(found)


def is_fast_mana_spell(tag_labels, cmc, type_line: str) -> bool:
    """A cheap (mana value 1 or less) non-creature mana source. Fast-mana lands (Ancient Tomb...) are counted separately, from the Game Changers list."""
    return (cmc or 0) <= 1 and "Creature" not in (type_line or "") and bool(set(tag_labels) & _FAST_MANA_TAGS)


_FAST_LAND_RE = re.compile(r"Add (?:\{[WUBRGC]\}){2,}|Add \{[WUBRGC]\} for each", re.I)


def is_fast_mana_land(oracle_text: str | None) -> bool:
    """A land that taps for more than one mana (Ancient Tomb, Mishra's Workshop, Gaea's Cradle, Serra's Sanctum). The
    Game Changers list also holds lands that make no extra mana (Field of the Dead, Glacial Chasm), so the list alone is not enough."""
    return bool(_FAST_LAND_RE.search(oracle_text or ""))


def _card_tag_index(groups: dict) -> tuple[dict[str, tuple[str, ...]], dict[str, int]]:
    """({normalized card name: tag ids it carries}, {tag id: member count}),
    rebuilt only when the (cached) groups object changes."""
    if _card_tag_cache["groups_id"] != id(groups):
        tags: dict[str, list[str]] = {}
        size: dict[str, int] = {}
        for tag_id, entries in groups.items():
            members = [e[0] for e in entries if e]
            size[tag_id] = len(members)
            for nm in members:
                tags.setdefault(nm, []).append(tag_id)
        _card_tag_cache.update(groups_id=id(groups), tags={k: tuple(v) for k, v in tags.items()}, size=size)
    return _card_tag_cache["tags"], _card_tag_cache["size"]


def _fit_weights(profile_names: list[str], commander_name: str | None, groups: dict, tag_labels: dict) -> dict[str, float]:
    """Tag weights for what the deck is about: how many of its backed cards
    carry the tag (the commander counts triple), scaled down for tags so common
    they say nothing ("mana sink", "attacking matters"). Role-defining tags
    (the Draw/Removal/Ramp ones every filler shares) are left out."""
    tags_by_name, size = _card_tag_index(groups)
    total = max(1, len(tags_by_name))
    counts: dict[str, float] = {}
    for nm in profile_names:
        for t in tags_by_name.get(nm, ()):
            counts[t] = counts.get(t, 0.0) + 1.0
    if commander_name:
        for t in tags_by_name.get(normalize_name(commander_name), ()):
            counts[t] = counts.get(t, 0.0) + 3.0
    return {
        t: c * math.log(1.0 + total / max(1, size.get(t, 1)))
        for t, c in counts.items()
        if tag_labels.get(t, t) not in _ROLE_DEFINING_TAGS
    }


def _fit_score(nm: str, weights: dict[str, float], groups: dict) -> tuple[float, list[str]]:
    """(score, strongest shared tag ids) for one card."""
    tags_by_name, _ = _card_tag_index(groups)
    tags = tags_by_name.get(nm, ())
    shared = sorted((t for t in tags if t in weights), key=lambda t: -weights[t])
    if not shared:
        return 0.0, []
    return sum(weights[t] for t in shared) / math.sqrt(len(tags)), shared[:2]


def _rank_octave(c: dict) -> int:
    """Overall popularity in bands of a factor of two (#1-1, #2-3, #4-7, ...
    #2,048-4,095 is one band). Lets the "cheaper first" tiebreak decide only
    between cards of broadly similar popularity: without bands, Vampire
    Hexmage (#9,184, 2 mana) outranked Witch of the Moors (#2,567, 5 mana) in an
    Aristocrats deck purely on cost."""
    rank = c.get("edhrec_rank")
    return int(math.log2(rank)) if rank and rank > 0 else 99


def _overall_rank(c: dict) -> int:
    """EDHREC's overall popularity rank (1 = most played), or a huge number
    when unknown so unranked cards sort after ranked ones. The last
    tiebreak before the name in the rank_keys below: with nothing
    commander-specific to go on, "cards people actually play" beats A-Z
    (which used to hand every deck whichever owned cards start with 'A',
    e.g. A.I.M. Synthoids and Abundant Maw)."""
    return c.get("edhrec_rank") or 10**9


_COPY_LIMIT_RE = re.compile(r"a deck can have (any number of|up to (\w+)) cards? named", re.I)
_COPY_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def card_copy_limit(type_line: str | None, oracle_text: str | None) -> int | None:
    """How many copies of this card a Commander deck may hold: None = any number
    (basic lands, and cards that say "A deck can have any number of cards named
    ...": Relentless Rats, Persistent Petitioners, ...), N for "up to N" (Nazgul
    9, Seven Dwarves 7), otherwise 1. Always still bounded by how many you own."""
    if "Basic" in (type_line or ""):
        return None
    m = _COPY_LIMIT_RE.search(oracle_text or "")
    if not m:
        return 1
    if m.group(1).lower().startswith("any"):
        return None
    return _COPY_WORDS.get((m.group(2) or "").lower(), 1)


def owned_collection_gameplay_view(owned: dict[str, OwnedCard], gameplay: dict[str, dict]) -> list[dict]:
    """Merges load_collection()'s owned-card/pricing data with
    gameplay_data_in_index()'s type/color/legality data into flat,
    JSON-ready dicts for the builder's collection browser: {name,
    quantity, type_line, cmc, mana_cost, color_identity, category,
    scryfall_id, set_code, collector_number, legalities, oracle_text}.
    oracle_text is carried here at no extra cost (gameplay already has
    it) since nothing currently reads it, but it's available for any
    future free-text search over the owned collection. Owned cards with
    no gameplay match (tokens, Un-cards, anything MTGJSON doesn't carry)
    are skipped -- there's nothing to build a real deck with for those
    anyway. set_code/collector_number identify the *exact* printing you
    own (from the ManaBox export itself, see OwnedPrinting) -- carried
    through so an exported decklist can request that exact printing back
    on import instead of whatever a site defaults to."""
    view = []
    _printing_prices = scryfall_prices_in_index()
    for name, owned_card in owned.items():
        gp = gameplay.get(name)
        if not gp:
            continue
        printing = best_printing(owned_card.printings, _printing_prices)
        view.append({
            "name": gp.get("name") or name,
            "quantity": owned_card.total,
            "type_line": gp.get("type_line") or "",
            "mana_cost": gp.get("mana_cost") or "",
            "cmc": gp.get("cmc") or 0,
            "color_identity": gp.get("color_identity") or [],
            "category": categorize(gp.get("type_line") or ""),
            "scryfall_id": printing.scryfall_id if printing else None,
            "set_code": printing.set_code if printing else "",
            "collector_number": printing.collector_number if printing else "",
            "legalities": gp.get("legalities") or {},
            "oracle_text": gp.get("oracle_text") or "",
            "edhrec_rank": gp.get("edhrec_rank"),
            "copy_limit": card_copy_limit(gp.get("type_line"), gp.get("oracle_text")),
            "layout": gp.get("layout") or "",
            # Whether the printing shown on the tile (and its image) is foil.
            "foil": bool(printing and (printing.foil or printing.etched)),
            # every printing owned, so a search for an artist finds the card by any of them
            "print_ids": [p.scryfall_id for p in owned_card.printings if p.scryfall_id],
            "foil_print_ids": [p.scryfall_id for p in owned_card.printings if p.scryfall_id and (p.foil or p.etched)],
        })
    view.sort(key=lambda c: c["name"])
    return view


def full_card_pool_gameplay_view(gameplay: dict[str, dict], exclude_names: set[str]) -> list[dict]:
    """Every real paper card gameplay_data_in_index() knows about (the
    full MTGJSON pool, not just owned ones), shaped identically to
    owned_collection_gameplay_view's own per-card dicts so it can be run
    through the exact same _filter_candidates legality/color-identity/
    dead-mana-source checks suggest_builder_cards already applies to
    owned cards -- see its own purchase-suggestion fallback. quantity is
    fixed at 1 (a single copy is always enough to suggest buying one);
    there's no real owned printing to report set_code/collector_number
    from. `exclude_names` (normalized) drops anything already owned --
    there's nothing to suggest buying for those."""
    view = []
    for name, gp in gameplay.items():
        if name in exclude_names:
            continue
        view.append({
            "name": gp.get("name") or name,
            "quantity": 1,
            "type_line": gp.get("type_line") or "",
            "mana_cost": gp.get("mana_cost") or "",
            "cmc": gp.get("cmc") or 0,
            "color_identity": gp.get("color_identity") or [],
            "category": categorize(gp.get("type_line") or ""),
            "scryfall_id": gp.get("scryfall_id"),
            "set_code": "",
            "collector_number": "",
            "legalities": gp.get("legalities") or {},
            "oracle_text": gp.get("oracle_text") or "",
            "edhrec_rank": gp.get("edhrec_rank"),
            "copy_limit": card_copy_limit(gp.get("type_line"), gp.get("oracle_text")),
            "layout": gp.get("layout") or "",
            "print": gp.get("print"),  # the pictured printing's set, number and listings (None in a database built before this field)
        })
    return view


def owned_set_options(owned_view: list[dict], sets_data: dict[str, dict]) -> list[dict]:
    """Every set the collection grid has a card in, counted by the set code each card is SHOWN with (the row's `set_code` from
    owned_collection_gameplay_view -- its best owned printing). That is exactly what the Set filters (the collection grid and the
    autobuilder's _filter_candidates) compare against, so a set listed here always has cards to filter and a card's set is
    always listed. (It used to count each card's first printing instead: a card shown in its nicer printing from another set,
    such as a Stardates Tatyova, left that set out of the list, and a token the grid doesn't show still added its set.)
    Labeled via sets_data_in_index and sorted by release date, newest first, defaulting to all-on. A code with
    no match in sets_data (a stale pre-this-field index, or an unrecognized code) still shows up, using the raw code as its own
    name and sorting last (empty release date)."""
    counts: dict[str, int] = {}
    for card in owned_view:
        code = (card.get("set_code") or "").upper()
        if code:
            counts[code] = counts.get(code, 0) + 1
    options = []
    for code, count in counts.items():
        info = sets_data.get(code) or {}
        options.append({
            "set_code": code,
            "set_name": info.get("name") or code,
            "release_date": info.get("release_date") or "",
            "count": count,
            # baseSetSize from MTGJSON -- None (not 0) on a stale index
            # that predates this field, so the client can tell "unknown"
            # apart from "a real 0-card set" and just omit the "/ M" part.
            "total_in_set": info.get("card_count"),
        })
    # Newest set first (names A-Z within a date); a set with no known release date goes last.
    options.sort(key=lambda o: o["set_name"])
    options.sort(key=lambda o: o["release_date"] or "", reverse=True)
    return options


def brew_to_card_entries(brew: dict) -> list[CardEntry]:
    """Converts a saved brew ({"format", "commander", "cards": [{"name",
    "quantity", "scryfall_id", "type_line", "color_identity"}, ...]}) into
    the CardEntry list every other part of the app already knows how to
    price/categorize/check-legality-on/find-combos-in."""
    entries: list[CardEntry] = []
    commander = brew.get("commander")
    if commander:
        entries.append(CardEntry(
            name=commander["name"], quantity=1, type_line=commander.get("type_line", ""),
            is_foil=False, section="commander", scryfall_id=commander.get("scryfall_id"),
            color_identity=commander.get("color_identity") or [],
            set_code=commander.get("set_code", ""), collector_number=commander.get("collector_number", ""),
        ))
    for c in brew.get("cards") or []:
        entries.append(CardEntry(
            name=c["name"], quantity=c.get("quantity", 1), type_line=c.get("type_line", ""),
            is_foil=False, section="mainboard", scryfall_id=c.get("scryfall_id"),
            color_identity=c.get("color_identity") or [],
            set_code=c.get("set_code", ""), collector_number=c.get("collector_number", ""),
        ))
    return entries


def _filter_candidates(
    wip_entries: list[CardEntry],
    owned_view: list[dict],
    deck_format: str,
    target_format: str | None,
    commander_color_identity: list[str] | None,
    intended_bracket: str | None,
    excluded_set_codes: set[str] | None = None,
    excluded_card_names: set[str] | None = None,
) -> list[dict]:
    """Owned cards that are legal, color-correct, and not already in the
    WIP deck -- the same filtering suggest_builder_cards has always done,
    pulled out so list_theme_options/suggest_replacements can compute
    their own candidate pools without duplicating the legality/color-
    identity/Game-Changer-cap/Set-Selection rules.

    `excluded_set_codes`, if given, drops any candidate whose (single,
    representative -- see owned_collection_gameplay_view) owned printing
    is from one of those sets. Empty/None means no restriction, matching
    the Set Selection filter's "everything on by default" behavior.

    `excluded_card_names` (normalized names), if given, drops any
    candidate the player has explicitly said never to suggest again for
    this brew -- the fix for a real, confirmed problem: a card with no
    EDHREC synergy data for the commander (neutral, not negative, in
    rank_key below) can still win a role purely on generic theme-overlap
    with cards already in the deck. Cutting it from the deck alone doesn't
    stop it from being re-suggested right back into the same now-open
    slot on the very next call, since nothing remembers that cut -- this
    is that memory, same "everything on by default" convention as
    excluded_set_codes."""
    used_names = {normalize_name(e.name) for e in wip_entries}
    legality_key = "commander" if deck_format == "commander" else (target_format or "")
    colors_allowed = set(commander_color_identity) if deck_format == "commander" and commander_color_identity is not None else None
    if colors_allowed is None and deck_format != "commander":
        used_colors: set[str] = set()
        for e in wip_entries:
            used_colors.update(e.color_identity or [])
        colors_allowed = used_colors or None  # no colors committed yet -> no color filter

    game_changers = game_changers_in_index() if deck_format == "commander" else set()
    gc_cap = _INTENDED_BRACKET_GC_CAP.get(intended_bracket or "")
    gc_at_cap = False
    fast_cap = _INTENDED_BRACKET_FAST_MANA_CAP.get(intended_bracket or "")
    fast_at_cap = False
    if deck_format == "commander" and gc_cap is not None:
        current_gc_count = sum(e.quantity for e in wip_entries if normalize_name(e.name) in game_changers)
        gc_at_cap = current_gc_count >= gc_cap
        fast_at_cap = sum(e.quantity for e in wip_entries if _fast_mana_game_changer(e.name, game_changers)) >= fast_cap

    candidates = []
    for c in owned_view:
        if normalize_name(c["name"]) in used_names:
            continue
        # Real, user-caught bug: a Plane card ("Artist Alley", type_line
        # "Plane — MagicCon") got suggested as a library card entirely.
        # These supertypes belong to a separate special deck (Planechase/
        # Archenemy/Vanguard), never the main 100-card Commander library,
        # but MTGJSON's bulk data carries an EMPTY legalities dict for
        # them -- not an explicit "not_legal" -- so the legality check
        # below (whose "missing = allowed" convention exists specifically
        # for ordinary untracked cards in Commander) let it straight
        # through. This is a correctness check, not a color/format one --
        # applies unconditionally, independent of colors_allowed/
        # legality_key, and would equally apply to an owned copy of one
        # of these, not just a purchase suggestion.
        if _NON_LIBRARY_TYPE_RE.search(c.get("type_line") or ""):
            continue
        if excluded_set_codes and (c.get("set_code") or "").upper() in excluded_set_codes:
            continue
        if excluded_card_names and normalize_name(c["name"]) in excluded_card_names:
            continue
        if gc_at_cap and normalize_name(c["name"]) in game_changers:
            continue
        if fast_at_cap and _fast_mana_game_changer(c["name"], game_changers):
            continue  # the intended bracket allows no more Permanent Fast Mana Game Changers
        if colors_allowed is not None and not set(c["color_identity"]).issubset(colors_allowed):
            continue
        # A classic fetchland's own color_identity is empty (no colored
        # mana symbols in its text), so it passes the check above in ANY
        # deck regardless of what it can actually find -- this catches
        # the real, user-confirmed gap that check misses: a fetch whose
        # named basic types (e.g. Arid Mesa's Mountain/Plains) don't
        # overlap this deck's colors at all can never resolve to a real
        # card, unlike an unrestricted "search for a basic land card"
        # fetch (Evolving Wilds and friends), which is left alone here.
        if colors_allowed is not None and _dead_fetch_land_colors(c.get("oracle_text") or "", colors_allowed):
            continue
        # Same empty-color_identity-but-functionally-useless gap, two more
        # shapes: a mana ability that only works for colors "in your
        # commander's color identity" (Command Tower, Arcane Signet, ...)
        # produces nothing when that identity is empty; a land that only
        # grants a single off-identity basic land type (Urborg) changes
        # what color is available rather than adding any -- see each
        # function's own docstring for the full reasoning.
        if colors_allowed is not None and _dead_commander_identity_mana(c.get("oracle_text") or "", colors_allowed):
            continue
        if colors_allowed is not None and _useless_type_granting_land(c.get("oracle_text") or "", colors_allowed):
            continue
        # A third, softer shape, only for a truly colorless commander:
        # Command Bridge/Crossroads Village/Room of Refuge/Gilded Lotus/
        # Fellwar Stone all produce a REAL, usable color -- fine fixing
        # for any colored deck -- but with no {C} fallback, so for a
        # colorless commander they can pay a generic cost and nothing
        # else, while every other suggested mana source already does
        # that AND covers {C}. User-requested exclusion, not a "legal
        # but zero function" bug like the two checks above.
        if colors_allowed is not None and _useless_arbitrary_color_mana(c.get("oracle_text") or "", colors_allowed):
            continue
        if legality_key:
            legality = (c.get("legalities") or {}).get(legality_key)
            # MTGJSON's legalities dict omits a format entirely when a card
            # was simply never printed into that format's pool (the common
            # case for e.g. Sol Ring in Standard) rather than saying "Not
            # Legal" -- so missing means "not legal" here for a *target*
            # constructed format. Commander is the exception: it's a near-
            # universal-legal format where MTGJSON does explicitly mark
            # "Legal" for essentially every real paper card, so a missing
            # entry there (some untracked oddity) shouldn't be treated as
            # banned -- same "missing = not flagged" convention already
            # used by commander_legality elsewhere in this app.
            if legality_key == "commander":
                if legality and legality != "Legal":
                    continue
            elif legality != "Legal":
                continue
        if c["quantity"] < 1:
            continue
        candidates.append(c)
    return candidates


def list_theme_options(
    wip_entries: list[CardEntry],
    owned_view: list[dict],
    deck_format: str,
    target_format: str | None,
    commander_color_identity: list[str] | None,
    excluded_set_codes: set[str] | None = None,
    excluded_card_names: set[str] | None = None,
) -> list[dict]:
    """CURATED_THEMES (named EDH archetypes like Voltron or Reanimator,
    each backed by one or more underlying Oracle Tags -- see
    budget_alt_data_in_index, the same community-curated tags used for
    budget-alternative suggestions and suggest_builder_cards's own
    theme-sharing callouts) with at least 2 owned/legal/color-correct/
    not-yet-in-deck candidates across its underlying tag(s), so every
    option is guaranteed to actually add something if chosen. Each entry:
    {"tag_ids": [...] (a theme's full underlying tag list, so the client
    and suggest_builder_cards's preferred_theme_tag_ids can just treat it
    as an opaque set to match against), "label", "count"}. Sorted by how
    many owned cards carry it, most first."""
    candidates = _filter_candidates(wip_entries, owned_view, deck_format, target_format, commander_color_identity, None, excluded_set_codes, excluded_card_names)
    budget_alt = budget_alt_data_in_index()
    tag_by_name = budget_alt.get("tag_by_name") or {}
    tag_labels = budget_alt.get("tag_labels") or {}
    label_to_tag_id = {label: tag_id for tag_id, label in tag_labels.items()}

    counts: dict[str, int] = {}
    for c in candidates:
        tag_id = tag_by_name.get(normalize_name(c["name"]))
        if tag_id:
            counts[tag_id] = counts.get(tag_id, 0) + 1

    options = []
    for theme_name, labels in CURATED_THEMES.items():
        tag_ids = [label_to_tag_id[label] for label in labels if label in label_to_tag_id]
        total = sum(counts.get(tid, 0) for tid in tag_ids)
        if total >= 2:
            options.append({"tag_ids": tag_ids, "label": theme_name, "count": total})
    options.sort(key=lambda o: (-o["count"], o["label"]))
    return options


_JOB_TAG_WEIGHT = 3.0       # a tag that names what a card is for (tutor, board wipe, mana rock...) counts this many times a plain tag
_FUNCTION_MIN_SIM = 0.25    # without a job tag in common, two cards must share this much of their tags to be called alike


def _job_tag_labels() -> frozenset[str]:
    """Tags that say what a card is for: the role tags, the app's own list of preferred ones, and every kind of tutor."""
    return _ROLE_DEFINING_TAGS | BUDGET_ALT_PREFERRED_TAGS | frozenset(("tutor-to-top", "tutor-to-battlefield", "tutor-land-to-battlefield", "tutor-to-graveyard"))


def _function_match(target: str, names: list[str], groups: dict, tag_labels: dict) -> tuple[dict[str, float], dict[str, str]]:
    """({card: 2 + closeness if it does the same job as `target`, 1 + closeness if it is much alike in the tags it carries, absent
    otherwise; closeness is 0 to 1}, {card: the job tags they share, in plain words}). Tags are weighted by how rare they are, job tags
    _JOB_TAG_WEIGHT times over, and closeness is how alike the two cards' tag lists are; the same job means sharing at least one job
    tag. A broad job tag ("ramp") is shared by many cards, which is why closeness orders the cards within a tier."""
    tags_by_name, size = _card_tag_index(groups)
    total = max(1, len(tags_by_name))
    jobs = _job_tag_labels()

    def vec(nm: str) -> dict[str, float]:
        return {t: math.log(1.0 + total / max(1, size.get(t, 1))) * (_JOB_TAG_WEIGHT if tag_labels.get(t, t) in jobs else 1.0)
                for t in tags_by_name.get(nm, ()) if not is_noise(tag_labels.get(t, t))}

    want = vec(target)
    if not want:
        return {}, {}
    norm_want = math.sqrt(sum(w * w for w in want.values()))
    tier: dict[str, float] = {}
    why: dict[str, str] = {}
    for nm in names:
        have = vec(nm)
        shared = [t for t in want if t in have]
        if not shared:
            continue
        sim = sum(want[t] * have[t] for t in shared) / (norm_want * math.sqrt(sum(w * w for w in have.values())))
        shared_jobs = sorted((t for t in shared if tag_labels.get(t, t) in jobs), key=lambda t: -want[t])
        if shared_jobs:
            tier[nm] = 2 + sim
            why[nm] = " and ".join(plain_tag(tag_labels.get(t, t)) for t in shared_jobs[:2])
        elif sim >= _FUNCTION_MIN_SIM:
            tier[nm] = 1 + min(sim, 0.99)   # stays under 2: only a shared job tag puts a card in the same-job tier
    return tier, why


_FIT_MIN_TAG_CARDS = 4      # a swap only counts as fitting the deck through a tag at least this many of the deck's cards carry
_THEME_PROBE_MAX = 6        # deck types of one commander looked at when working out which way a deck is built
_THEME_MIN_SCORE = 0.5      # how far above the average deck type a deck must sit on its best type to be called that type...
_THEME_MIN_LEAD = 0.25      # ...and by how much ahead of the next best, or it is left as "no clear theme"


def detect_deck_theme(commander_name: str, deck_names: set[str], profile: dict | None = None) -> dict | None:
    """Which of the ways EDHREC lists a commander being built this deck follows: {"slug", "value", "score"}, or None when no type
    is clearly the deck's (or EDHREC lists fewer than two). For each of the _THEME_PROBE_MAX most-played types, every card the deck
    holds counts by how much more often decks of that type play it than the average of the types looked at (its share of that
    type's decks minus the average share): a staple every type plays scores about zero everywhere, a card one type is built around
    scores high on that type only. Pages are cached, so only the first look at a commander reaches the network."""
    themes = ((profile or commander_profile(commander_name)).get("themes") or [])[:_THEME_PROBE_MAX]
    rates: dict[str, dict[str, float]] = {}
    for theme in themes:
        page = commander_theme_page(commander_name, theme.get("slug") or "") or {}
        cards = page.get("cards") or {}
        total = page.get("num_decks") or max((v.get("num_decks") or 0 for v in cards.values()), default=0)
        if total and cards:
            rates[theme["slug"]] = {n: (v.get("num_decks") or 0) / total for n, v in cards.items()}
    if len(rates) < 2:
        return None
    names = {n.split(" // ")[0] for n in deck_names} | set(deck_names)
    mean = {n: sum(r.get(n, 0.0) for r in rates.values()) / len(rates) for n in names}
    scores = sorted(((sum(r.get(n, 0.0) - mean[n] for n in names), slug) for slug, r in rates.items()), reverse=True)
    (best, slug), runner_up = scores[0], scores[1][0]
    if best < _THEME_MIN_SCORE or best - runner_up < _THEME_MIN_LEAD:
        return None
    value = next((t.get("value") for t in themes if t.get("slug") == slug), None)
    return {"slug": slug, "value": value, "score": round(best, 2)}


def suggest_replacements(
    target_name: str,
    target_category: str,
    wip_entries: list[CardEntry],
    owned_view: list[dict],
    deck_format: str,
    target_format: str | None,
    commander_color_identity: list[str] | None,
    limit: int = 6,
    excluded_set_codes: set[str] | None = None,
    excluded_card_names: set[str] | None = None,
    edhrec_theme: str | None = None,
    intended_bracket: str | None = None,
    buy: bool = False,
    match_deck_theme: bool = False,
    match_function: bool = False,
) -> list[dict]:
    """Owned, legal, color-correct cards that could swap in for
    target_name -- restricted to the same role it fills (see _card_role:
    Lands/Ramp/Draw/Interaction/Synergy for Commander, just Lands/other
    for constructed) so a land only gets replaced with lands, a removal
    spell with removal, etc. Ranked by whether the candidate shares
    target_name's own Oracle Tag first (the same "what is this card's
    actual job" signal suggest_builder_cards's theme callouts use), then
    Game Changers as a power tiebreak. Deliberately skips the live
    Commander Spellbook combo check suggest_builder_cards makes -- this
    runs from a quick per-card popup, not a full re-suggest, so it stays
    local/instant.

    `intended_bracket` keeps the picks inside that bracket's Game Changer and Permanent Fast Mana limits. `buy`: pick from
    every card there is that you do not own (`owned_view` then only says what to leave out), for a "popular, to buy" list.
    `match_deck_theme`: work out which way EDHREC lists the commander being built this deck follows (unless `edhrec_theme` names one)
    and rank swaps that share Oracle Tags with the deck's own cards above ones that only rank well for the commander in general.
    `match_function`: rank by what the card does, ahead of everything else: a swap that has the same job as `target_name` (a tutor for a
    tutor, a board wipe for a board wipe, a mana rock for a mana rock) comes first, and such cards are offered even when the broad
    role buckets would not put them together."""
    pool = owned_view
    if buy:
        gameplay = gameplay_data_in_index()
        left_out = {normalize_name(c["name"]) for c in owned_view} | {normalize_name(e.name) for e in wip_entries}
        left_out |= {f for c in owned_view for f in _dfc_faces(c["name"])}
        pool = full_card_pool_gameplay_view(gameplay, left_out)
    candidates = _filter_candidates(wip_entries, pool, deck_format, target_format, commander_color_identity, intended_bracket, excluded_set_codes, excluded_card_names)
    candidates = _without_pair_completers(candidates, _pair_completers(wip_entries, intended_bracket))   # Brackets 1-2/3: nothing that finishes a two-card combo
    if not candidates:
        return []
    budget_alt = budget_alt_data_in_index()
    tag_by_name = budget_alt.get("tag_by_name") or {}
    tag_labels = budget_alt.get("tag_labels") or {}
    role_members = _role_member_names(budget_alt.get("groups") or {}, tag_labels)
    game_changers = game_changers_in_index() if deck_format == "commander" else set()

    # Same real, per-commander EDHREC synergy signal suggest_builder_cards
    # uses -- a replacement that's independently popular with this exact
    # commander is worth ranking above one that merely shares a generic
    # role tag with the card being swapped out. edhrec_tracked_names is
    # every name EDHREC returns at all (not just the positive-synergy
    # subset in synergy_by_name) -- same fix as suggest_builder_cards's
    # own rank_key: a card EDHREC has never seen paired with this
    # commander shouldn't rank level with one 7000+ real decks play
    # alongside it just because the latter's synergy score happens to be
    # at or below zero (a strong generic staple often IS slightly
    # negative -- played everywhere, not distinctively so with THIS
    # commander -- which isn't the same thing as never played with it).
    synergy_by_name: dict[str, float] = {}
    edhrec_tracked_names: set[str] = set()
    commander_entry = next((e for e in wip_entries if e.section == "commander"), None)
    inclusion_by_name: dict[str, float] = {}
    edhrec_view = {"synergy_data": {}, "profile": {}, "deck_type": None}
    deck_theme = None
    if deck_format == "commander" and commander_entry and match_deck_theme and not edhrec_theme:
        try:
            deck_theme = detect_deck_theme(commander_entry.name, {normalize_name(e.name) for e in wip_entries if e.section != "commander"})
        except Exception:  # noqa: BLE001 -- EDHREC unreachable: the commander's usual build is used
            deck_theme = None
        edhrec_theme = (deck_theme or {}).get("slug")
    if deck_format == "commander" and commander_entry:
        edhrec_view = edhrec_commander_view(commander_entry.name, edhrec_theme)
        edhrec_view["synergy_data"] = _alias_dfc_synergy(edhrec_view["synergy_data"], (c["name"] for c in owned_view))
        synergy_data = edhrec_view["synergy_data"]
        edhrec_tracked_names = set(synergy_data.keys())
        for nm, info in synergy_data.items():
            if info["synergy"] > 0:
                synergy_by_name[nm] = info["synergy"]
        _deck_total = max((info.get("num_decks") or 0) for info in synergy_data.values()) if synergy_data else 0
        if _deck_total:
            inclusion_by_name = {nm: (info.get("num_decks") or 0) / _deck_total for nm, info in synergy_data.items()}
    staple_names = {nm for nm, r in inclusion_by_name.items() if r >= _STAPLE_INCLUSION}

    def role_of(name: str, category: str) -> str:
        if deck_format != "commander":
            return "Lands" if category in ("Lands", "Basic Lands") else "Synergy"
        return _card_role(name, category, role_members)

    target_role = role_of(target_name, target_category)
    target_tag = tag_by_name.get(normalize_name(target_name))
    same_role = [c for c in candidates if role_of(c["name"], c["category"]) == target_role]
    func_tier: dict[str, float] = {}
    func_why: dict[str, str] = {}
    if match_function and deck_format == "commander" and budget_alt.get("groups"):
        func_tier, func_why = _function_match(normalize_name(target_name), [normalize_name(c["name"]) for c in candidates],
                                              budget_alt["groups"], tag_labels)
        in_role = {id(c) for c in same_role}
        same_role += [c for c in candidates if id(c) not in in_role and func_tier.get(normalize_name(c["name"]), 0) >= 2]
    # A swap for a dual land or a colored mana source has to keep the fixing: it must make at least the colors the card
    # makes (within the deck's own colors, so Arcane Signet in a two-color deck only needs those two).
    target_info = gameplay_data_in_index().get(normalize_name(target_name)) or {}
    need_colors = colors_produced(target_info.get("type_line"), target_info.get("oracle_text"))
    if commander_color_identity:
        need_colors &= set(commander_color_identity)
    if need_colors:
        same_role = [c for c in same_role if need_colors <= colors_produced(c.get("type_line"), c.get("oracle_text"))]

    edhrec_profile = edhrec_view["profile"]
    wipe_stance, symmetric_wipes, one_sided_wipes = _wipe_policy(
        commander_entry.name if commander_entry else None,
        budget_alt.get("groups") or {}, tag_labels, None, edhrec_profile,
    ) if deck_format == "commander" else ("neutral", frozenset(), frozenset())
    voltron_commander = wipe_stance == "averse"

    # What the deck is about, read off its own cards (the card being swapped out left out, the commander counted triple).
    fit_weights: dict[str, float] = {}
    fit_groups = budget_alt.get("groups") or {}
    fit_tier: dict[str, int] = {}
    fit_why: dict[str, str] = {}
    tag_cards: dict[str, int] = {}   # how many of the deck's own cards carry each tag
    if match_deck_theme and deck_format == "commander" and fit_groups:
        deck_cards = [normalize_name(e.name) for e in wip_entries if e.section != "commander" and normalize_name(e.name) != normalize_name(target_name)
                      and "Land" not in (e.type_line or "")]
        fit_weights = _fit_weights(deck_cards, commander_entry.name if commander_entry else None, fit_groups, tag_labels)
        # A tag counts as what the deck is about only if at least _FIT_MIN_TAG_CARDS of its cards carry it (the commander counts as two): a
        # tag one or two cards happen to have ("egg": artifacts you sacrifice to draw; "per-player") says nothing about the deck.
        tags_by_name, _sizes = _card_tag_index(fit_groups)
        for nm in deck_cards:
            for t in tags_by_name.get(nm, ()):
                tag_cards[t] = tag_cards.get(t, 0) + 1
        for t in tags_by_name.get(normalize_name(commander_entry.name), ()) if commander_entry else ():
            tag_cards[t] = tag_cards.get(t, 0) + 2
        fit_weights = {t: w for t, w in fit_weights.items() if tag_cards.get(t, 0) >= _FIT_MIN_TAG_CARDS and not is_noise(tag_labels.get(t, t))}
        scored = {normalize_name(c["name"]): _fit_score(normalize_name(c["name"]), fit_weights, fit_groups) for c in same_role}
        positives = sorted(v[0] for v in scored.values() if v[0] > 0)
        if len(positives) >= 3:
            cuts = [positives[len(positives) // 2], positives[int(len(positives) * 0.85)]]
            for nm, (score, shared) in scored.items():
                if score > 0:
                    fit_tier[nm] = 1 + (score >= cuts[0]) + (score >= cuts[1])
                    fit_why[nm] = " and ".join(f'{plain_tag(tag_labels.get(x, x))} ({tag_cards[x]} of your cards)' for x in shared)

    def rank_key(c: dict):
        nm = normalize_name(c["name"])
        shares_tag = target_tag is not None and tag_by_name.get(nm) == target_tag
        return (-int(func_tier.get(nm, 0) * 4) / 4 if func_tier.get(nm, 0) >= 2 else 0, voltron_commander and _hits_own_board(c, nm, symmetric_wipes, one_sided_wipes), nm not in staple_names, -inclusion_by_name.get(nm, 0.0) if nm in staple_names else 0.0, -synergy_by_name.get(nm, 0.0), -fit_tier.get(nm, 0), nm not in edhrec_tracked_names, not shares_tag, nm not in game_changers, _costly_filler(c, target_role), _cantrip_filler(c, target_role), _rank_octave(c), min(_effective_cmc(c), 6), _overall_rank(c), c["name"])

    same_role.sort(key=rank_key)
    tag_label = tag_labels.get(target_tag) if target_tag else None
    results = []
    for c in same_role[:limit]:
        nm = normalize_name(c["name"])
        shares_tag = target_tag is not None and tag_by_name.get(nm) == target_tag
        synergy_reason = _synergy_reason(synergy_by_name.get(nm), (edhrec_view["deck_type"] or {}).get("value"))
        fit_reason = f"matches your deck on {fit_why[nm]}" if fit_tier.get(nm) and fit_why.get(nm) else None
        func_reason = f"does the same job as {target_name}: {func_why[nm]}" if func_tier.get(nm, 0) >= 2 and func_why.get(nm) else None
        reason = (
            (f"{func_reason}; {synergy_reason}" if func_reason and synergy_reason else None)
            or func_reason
            or synergy_reason
            or fit_reason
            or (f'shares the "{plain_tag(tag_label)}" role with {target_name}' if shares_tag and tag_label else None)
            or f'fills the same {target_role} role as {target_name}'
        )
        results.append({
            "name": c["name"], "scryfall_id": c["scryfall_id"], "category": c["category"],
            "type_line": c["type_line"], "color_identity": c["color_identity"],
            "cmc": c["cmc"], "mana_cost": c["mana_cost"],
            "set_code": c["set_code"], "collector_number": c["collector_number"],
            "reason": reason,
        })
    return results


def new_card_upgrades(
    new_names: set[str],
    wip_entries: list[CardEntry],
    owned_view: list[dict],
    target_format: str | None,
    commander_color_identity: list[str] | None,
    intended_bracket: str | None = None,
    excluded_set_codes: set[str] | None = None,
    excluded_card_names: set[str] | None = None,
    edhrec_theme: str | None = None,
    protected_names: set[str] | None = None,
    min_gain: float = 0.10,
    limit: int = 15,
) -> dict:
    """Which cards added to the collection since a brew was saved would improve it.

    `new_names`: normalized names with a copy added since then. Of those, the ones that could go in this deck at all (legal, in
    the commander's colors, not excluded, not already in it) are scored the way Suggest ranks cards: how many of EDHREC's decks
    for this commander (and chosen deck type) play the card, plus its positive synergy. Each is then set against the
    weakest same-role card already in the deck, and a swap is proposed only where the new card clearly beats it (by `min_gain`
    of the deck share, so 10 points: 25% against 4% counts, 30% against 24% does not). A card EDHREC does not list for this
    commander scores 0, so the deck's own unlisted cards are the usual cuts; basics, the commander, Game Changers and
    `protected_names` (combo pieces Optimize added) are never cut, and a land is only swapped for one that makes the same colors.

    Returns {"new": count of new names, "fit": how many of them could go in, "proposals": [{add, remove, reason, gain}],
    "others": the fitting new cards that beat nothing (up to 40),
    "problem": text when EDHREC has nothing on the commander (then nothing can be scored)}. The caller applies nothing."""
    out: dict = {"new": len(new_names), "fit": 0, "proposals": [], "others": [], "problem": None}
    commander_entry = next((e for e in wip_entries if e.section == "commander"), None)
    if not commander_entry or not new_names:
        return out
    candidates = [c for c in _filter_candidates(wip_entries, owned_view, "commander", target_format, commander_color_identity,
                                                intended_bracket, excluded_set_codes, excluded_card_names)
                  if normalize_name(c["name"]) in new_names and not _is_basic_land_card(c)]
    candidates = _without_pair_completers(candidates, _pair_completers(wip_entries, intended_bracket))
    out["fit"] = len(candidates)
    if not candidates:
        return out
    view = edhrec_commander_view(commander_entry.name, edhrec_theme)
    data = _alias_dfc_synergy(view["synergy_data"], (c["name"] for c in owned_view))
    if not data:
        out["problem"] = view.get("problem") or "EDHREC has no data for this commander, so new cards cannot be compared against the deck."
        return out
    total = max((info.get("num_decks") or 0) for info in data.values()) or 0
    if not total:
        out["problem"] = "EDHREC has no deck counts for this commander, so new cards cannot be compared against the deck."
        return out

    def share(nm: str) -> float:
        info = data.get(nm)
        return (info.get("num_decks") or 0) / total if info else 0.0

    def score(nm: str) -> float:
        info = data.get(nm)
        return share(nm) + (max(info["synergy"], 0.0) if info else 0.0)

    budget_alt = budget_alt_data_in_index()
    role_members = _role_member_names(budget_alt.get("groups") or {}, budget_alt.get("tag_labels") or {})
    game_changers = game_changers_in_index()
    gameplay = gameplay_data_in_index()
    protected = {normalize_name(n) for n in (protected_names or ())}

    cuts: dict[str, list[CardEntry]] = {}
    for e in wip_entries:
        nm = normalize_name(e.name)
        if e.section == "commander" or nm in protected or nm in game_changers or _is_basic_land(e.type_line):
            continue
        cuts.setdefault(_card_role(e.name, categorize(e.type_line), role_members), []).append(e)
    for pool in cuts.values():
        pool.sort(key=lambda e: (score(normalize_name(e.name)), e.name))

    used_cuts: set[str] = set()
    for cand in sorted(candidates, key=lambda c: (-score(normalize_name(c["name"])), c["name"])):
        nm = normalize_name(cand["name"])
        if not share(nm) and not (data.get(nm) or {}).get("synergy", 0) > 0:
            continue  # EDHREC never pairs it with this commander: no evidence it improves anything
        role = _card_role(cand["name"], cand["category"], role_members)
        have = colors_produced(cand["type_line"], cand.get("oracle_text")) if role == "Lands" else set()
        for e in cuts.get(role, ()):
            en = normalize_name(e.name)
            if en in used_cuts:
                continue
            if role == "Lands":
                need = colors_produced(e.type_line, (gameplay.get(en) or {}).get("oracle_text")) & set(commander_color_identity or [])
                if not need <= have:
                    continue   # would lose a color the land makes
            gain = score(nm) - score(en)
            if gain < min_gain:
                break   # the pool is weakest first: no later card is a bigger gain
            used_cuts.add(en)
            now = f"in {round(share(nm) * 100)}% of EDHREC decks for this commander"
            then = f"{e.name} is in {round(share(en) * 100)}%" if share(en) else f"{e.name} is not listed"
            out["proposals"].append({
                "add": {
                    "name": cand["name"], "scryfall_id": cand["scryfall_id"], "category": cand["category"],
                    "type_line": cand["type_line"], "color_identity": cand["color_identity"],
                    "cmc": cand["cmc"], "mana_cost": cand["mana_cost"],
                    "set_code": cand["set_code"], "collector_number": cand["collector_number"],
                    "layout": cand.get("layout") or "",
                },
                "remove": {"name": e.name, "scryfall_id": e.scryfall_id, "category": categorize(e.type_line)},
                "reason": f"new in your collection, {now} ({then})",
                "gain": round(gain, 3),
            })
            break
        if len(out["proposals"]) >= limit:
            break
    proposed = {normalize_name(p["add"]["name"]) for p in out["proposals"]}
    out["others"] = [
        {"name": c["name"], "scryfall_id": c["scryfall_id"], "color_identity": c["color_identity"], "layout": c.get("layout") or ""}
        for c in candidates if normalize_name(c["name"]) not in proposed
    ][:40]
    return out


def suggest_builder_cards(
    wip_entries: list[CardEntry],
    owned_view: list[dict],
    deck_format: str,
    target_format: str | None,
    target_size: int,
    commander_color_identity: list[str] | None,
    max_suggestions: int = 15,
    mix_targets: dict[str, int] | None = None,
    intended_bracket: str | None = None,
    preferred_theme_tag_ids: list[str] | None = None,
    preferred_theme_label: str | None = None,
    excluded_set_codes: set[str] | None = None,
    excluded_card_names: set[str] | None = None,
    gameplay: dict[str, dict] | None = None,
    pools_out: dict | None = None,
    alternates_per_role: int = 30,
    unowned_alternates_per_role: int = 12,
    unowned_alternates_extra: int = 8,
    edhrec_theme: str | None = None,
    meta_out: dict | None = None,
    use_combos: bool = True,
    cheapest_buy: bool = False,
    buy_over_filler: float | None = None,
    price_lists: dict | None = None,
) -> list[dict]:
    """Fill-the-gaps auto-suggest: proposes owned, legal, color-correct
    cards to fill the remaining slots in a work-in-progress deck. This is
    a heuristic ranking (combo pieces first, then a shared-theme signal,
    then whichever category is most under a rough target shape, then Game
    Changers/price as a power tiebreak) -- not an AI guess, same "no
    AI-generated guesses" approach the existing budget-alternative
    suggestions use (in fact the exact same Scryfall Oracle Tags data,
    see budget_alt_data_in_index).

    `gameplay` (gameplay_data_in_index()'s full MTGJSON pool), if given,
    backs a purchase-suggestion fallback: once owned candidates are
    exhausted, any role still short of its own target (e.g. a colorless
    commander whose owned collection only has 24 of the ~37 lands a
    real build wants) gets filled from the full card pool instead of
    just coming back short, each result marked owned: False with a real
    price (prices_data_in_index -- the same free, already-loaded local
    data /compare's shopping list already uses, no live API call). None
    (the default) skips this entirely and preserves the exact prior
    behavior -- every existing caller that doesn't pass it still only
    ever suggests owned cards.

    `pools_out`, if a dict is passed, is filled IN PLACE with what the
    guided "pick your own cards" flow needs (the return value is
    unchanged either way, so every existing caller is unaffected):
    {"steps": [{"role", "have", "needed", "target", "picks",
    "alternates", "unowned_alternates"}, ...], "gc_cap",
    "library_target", "library_count"}. `picks` is exactly what this
    function chose for that role (so a UI can pre-select them);
    `alternates` are the next-best owned candidates the ranking passed
    over (up to `alternates_per_role`); `unowned_alternates` are the
    best cards NOT owned for that role (up to
    `unowned_alternates_per_role`, plus up to `unowned_alternates_extra`
    more that have real EDHREC synergy), restricted to cards EDHREC actually
    tracks for this commander -- ranking the whole 35k-card pool with no
    real-world signal would just surface alphabetical junk. Needs
    `gameplay`, like the purchase fallback.

    `preferred_theme_tag_ids`/`preferred_theme_label` (the "tag_ids"/
    "label" of one option from list_theme_options -- a curated theme's
    tag_ids can be several underlying Oracle Tags, a raw tag's is just
    itself in a 1-item list), if given, is treated as this deck's theme
    from the very first Suggest click --
    same priority-ordering boost the commander's own tag and any organic
    2+-card overlap already get -- rather than only ever detecting a
    theme after it emerges on its own.

    `intended_bracket` ("1-2"/"3"/"4"/"5"/None; an older "4+" means "5"), if given, is purely a self-
    declared target -- if the WIP deck's Game Changers count is already
    at or above what WotC's own published bracket rules allow for that
    bracket (see WOTC_BRACKET_GAME_CHANGER_MAX), Game Changer candidates
    are excluded outright rather than suggested and then flagged later.
    None (no preference) suggests freely, same as before this existed.

    `buy_over_filler` (also the price limit's): a card to buy that costs no
    more than this and is played with this commander takes the place of a card
    of yours that was only filling a slot, in the same role.

    `price_lists` is prices_data_in_index() when the caller has already read
    it: the file is large, and a total limit builds the deck several times.

    `cheapest_buy` (a price limit is on, see price_limit.py): a card to buy
    is priced and linked at its cheapest copy, as Deck value counts it, not
    at the printing in its picture.

    `excluded_card_names` (normalized names), if given, are never
    suggested -- see _filter_candidates' own docstring for why this
    exists: a card with no EDHREC synergy data can still win a role on
    generic theme-overlap alone, so simply cutting it from the deck isn't
    enough to stop it coming right back the next time this is called."""
    # target_size is the *whole* deck (100 for Commander, matching WotC's
    # own rules -- 99 library + 1 commander); the commander itself never
    # counts toward the library, so the actual library target is one
    # less. Comparing the library count straight against target_size
    # instead would let Suggest keep filling until the library alone hit
    # 100 (101 cards total) and skew every role's numeric target by the
    # same one card.
    library_target = target_size - 1 if deck_format == "commander" else target_size
    used_names = {normalize_name(e.name) for e in wip_entries}
    library_count = sum(e.quantity for e in wip_entries if e.section != "commander")
    remaining = max(0, library_target - library_count)
    if pools_out is not None:
        # Always a valid (possibly empty) shape, even on the early returns
        # below, so a caller never has to special-case "nothing to suggest".
        pools_out.clear()
        pools_out.update({"steps": [], "gc_cap": None, "library_target": library_target, "library_count": library_count})
    if remaining <= 0:
        return []
    # Cap the batch itself to what's actually left, not just gate on
    # remaining>0 -- a deck 3 cards from done shouldn't get handed back a
    # full 15-card batch (every caller so far just appends everything
    # returned, e.g. "Add All" or a repeated build-to-completion loop, so
    # without this a deck can overshoot its target by a full batch).
    max_suggestions = min(max_suggestions, remaining)

    candidates = _filter_candidates(wip_entries, owned_view, deck_format, target_format, commander_color_identity, intended_bracket, excluded_set_codes, excluded_card_names)
    # Brackets 1-2 and 3 allow no two-card loop/lock/win combo: keep out any card that would finish one with a card already in the deck
    barred_pairs = _pair_completers(wip_entries, intended_bracket) if use_combos else set()
    candidates = _without_pair_completers(candidates, barred_pairs)
    pair_guard = _PairGuard(wip_entries, intended_bracket, enabled=use_combos)   # ...and no two picks in this batch that pair up with each other
    if not candidates:
        return []
    game_changers = game_changers_in_index() if deck_format == "commander" else set()
    # _filter_candidates already excludes every Game Changer once the WIP
    # deck is AT its cap *before* this call -- but that's a one-time gate,
    # not a running count, so it doesn't stop a single large batch (Suggest
    # now returns up to the whole remaining deck in one click) from adding
    # several Game Changers in a row before anything rechecks: rank_key
    # below actively sorts them toward the front of their role's pool as a
    # power tiebreak, so a deck that starts under the cap can end several
    # over it by the time one batch finishes. running_gc_count, updated as
    # candidates are actually chosen in the round-robin near the bottom of
    # this function, closes that gap.
    gc_cap = _INTENDED_BRACKET_GC_CAP.get(intended_bracket or "")
    running_gc_count = 0
    running_fast_count = 0
    fast_cap = _INTENDED_BRACKET_FAST_MANA_CAP.get(intended_bracket or "")
    if deck_format == "commander" and gc_cap is not None:
        running_gc_count = sum(e.quantity for e in wip_entries if normalize_name(e.name) in game_changers)
        running_fast_count = sum(e.quantity for e in wip_entries if _fast_mana_game_changer(e.name, game_changers))

    reason_by_name: dict[str, str] = {}
    if deck_format == "commander" and wip_entries and use_combos:   # use_combos=False skips the Commander Spellbook lookup
        combos = find_deck_combos(wip_entries)
        if combos:
            for combo in combos.get("almost_included") or []:
                if _bars_pair_combo(combo, intended_bracket):
                    continue
                for missing_name in combo.get("missing") or []:
                    nm = normalize_name(missing_name)
                    reason_by_name.setdefault(nm, f"completes a combo with {', '.join(combo['uses'][:2])}")

    # Commander-specific synergy, straight from EDHREC's own real-decklist
    # statistics -- not a guess, not a generic Oracle-Tag category match.
    # This is the free, non-AI replacement for what the (now-removed) AI
    # builder existed to do: understand what actually goes well with THIS
    # specific commander's own text, not just "ramp"/"removal" categories.
    # Positive synergy means over-represented in real decks running this
    # commander versus the overall population -- see commander_synergy_cards'
    # own docstring for a real confirmed example. Best-effort: an unplayed/
    # brand-new commander or a network hiccup just yields {}, and every
    # candidate falls through to the existing theme/GC signals below.
    # edhrec_tracked_names is deliberately EVERY name EDHREC returns for
    # this commander, not just the positive-synergy subset in
    # synergy_by_name below -- a real, user-caught design gap: a card with
    # no entry at all (never appears on the commander's own EDHREC page,
    # in ANY of its cardlists) used to be scored identically to one EDHREC
    # tracks but scored at/below zero synergy for this specific commander
    # (both landed at the same synergy_by_name.get(nm, 0.0) == 0.0), so
    # generic theme-overlap alone could push a genuinely-never-played
    # card (confirmed live: Aether Snap, absent from Atraxa's ~291-card
    # EDHREC page entirely, has zero real players pairing it with her)
    # ahead of real, on-role removal just because it happened to share a
    # tag with cards already kept. "Just cut the bad pick and remember
    # not to suggest it again" (excluded_card_names, above) only ever
    # catches problems after a human already noticed one -- this instead
    # makes real-world EDHREC presence itself outrank a same-tag guess,
    # which is what actually being "EDHREC-driven" requires: prefer a
    # card real Atraxa decks are known to play at all, even at neutral or
    # slightly negative synergy, over one they're never seen playing.
    synergy_by_name: dict[str, float] = {}
    edhrec_tracked_names: set[str] = set()
    commander_entry = next((e for e in wip_entries if e.section == "commander"), None)
    inclusion_by_name: dict[str, float] = {}
    edhrec_view = {"synergy_data": {}, "profile": {}, "deck_type": None}
    if deck_format == "commander" and commander_entry:
        edhrec_view = edhrec_commander_view(commander_entry.name, edhrec_theme)
        edhrec_view["synergy_data"] = _alias_dfc_synergy(edhrec_view["synergy_data"], (c["name"] for c in owned_view))
        if meta_out is not None:
            meta_out["deck_type"] = edhrec_view["deck_type"]
            meta_out["edhrec_problem"] = edhrec_view.get("problem")
        synergy_data = edhrec_view["synergy_data"]
        edhrec_tracked_names = set(synergy_data.keys())
        for nm, info in synergy_data.items():
            if info["synergy"] > 0:
                synergy_by_name[nm] = info["synergy"]
        _deck_total = max((info.get("num_decks") or 0) for info in synergy_data.values()) if synergy_data else 0
        if _deck_total:
            inclusion_by_name = {nm: (info.get("num_decks") or 0) / _deck_total for nm, info in synergy_data.items()}
    staple_names = {nm for nm, r in inclusion_by_name.items() if r >= _STAPLE_INCLUSION}

    # Theme/synergy signal -- reuses the exact same Oracle Tags data the
    # budget-alternative suggestions already use (one representative
    # "role" tag per card, e.g. "mana rock"/"ramp"/"tokens matter"; see
    # _compute_budget_alt_groups). Whichever tags are already well-
    # represented in the WIP deck (2+ cards sharing one) are treated as
    # this deck's emerging theme, and owned candidates carrying that same
    # tag get called out -- not a full archetype/EDHREC-style detector,
    # just "what is this deck already doing, and what else you own does
    # the same thing."
    theme_reason_by_name: dict[str, str] = {}
    budget_alt = budget_alt_data_in_index()
    tag_by_name = budget_alt.get("tag_by_name") or {}
    tag_labels = budget_alt.get("tag_labels") or {}
    role_members = _role_member_names(budget_alt.get("groups") or {}, tag_labels)
    if tag_by_name:
        wip_tag_counts: dict[str, int] = {}
        commander_tag_id = None
        for e in wip_entries:
            tag_id = tag_by_name.get(normalize_name(e.name))
            if not tag_id:
                continue
            if e.section == "commander":
                commander_tag_id = tag_id
                continue
            wip_tag_counts[tag_id] = wip_tag_counts.get(tag_id, 0) + e.quantity
        deck_theme_tags = {tag_id: n for tag_id, n in wip_tag_counts.items() if n >= 2}
        # The commander embodies the deck's theme by definition -- surface
        # its own tag as an emerging theme right away (distinct wording
        # below), rather than waiting for two *other* cards to happen to
        # share it. Without this, a brand-new deck with only a commander
        # picked can never clear the >=2 threshold above on the very first
        # Suggest click, since one card can only ever contribute 1.
        if commander_tag_id and commander_tag_id not in deck_theme_tags:
            deck_theme_tags[commander_tag_id] = 0  # sentinel: commander-only, no other cards yet
        # A curated theme (see CURATED_THEMES/list_theme_options) can back
        # onto several underlying tag_ids at once -- every one of them
        # counts as "chosen", and all get the *same* preferred_theme_label
        # in the reason text below (a card tagged "flicker-artifact"
        # should read as matching "Blink / Flicker", not its own narrower
        # raw tag label) rather than each rendering under its own raw tag.
        preferred_label_override: dict[str, str] = {}
        for tag_id in preferred_theme_tag_ids or []:
            if tag_id not in deck_theme_tags:
                deck_theme_tags[tag_id] = -1  # sentinel: explicitly chosen, not (yet) organic
            preferred_label_override[tag_id] = preferred_theme_label or tag_labels.get(tag_id, tag_id)
        if deck_theme_tags:
            for c in candidates:
                tag_id = tag_by_name.get(normalize_name(c["name"]))
                if tag_id in deck_theme_tags:
                    label = preferred_label_override.get(tag_id) or plain_tag(tag_labels.get(tag_id, tag_id))
                    count = deck_theme_tags[tag_id]
                    if count == -1:
                        reason = f'matches your chosen "{label}" theme'
                    elif count == 0:
                        reason = f'shares the "{label}" theme with your commander'
                    else:
                        reason = f'shares the "{label}" theme with {count} card(s) already in your deck'
                    theme_reason_by_name[normalize_name(c["name"])] = reason

    edhrec_profile = edhrec_view["profile"]
    # A commander that is itself a card-draw engine draws when something
    # happens ("whenever the Ring tempts you"); the cards that make that happen
    # (Nazgul, Call of the Ring, Bilbo) are what the deck wants more of than
    # generic draw. Guarded so a very common trigger ("whenever a creature
    # enters") doesn't tag half the collection.
    edhrec_theme_boost: set[str] = set()
    tribal_boost: set[str] = set()
    _engine, _trigger = commander_draw_engine(_find_commander_card(commander_entry.name if commander_entry else None, owned_view, gameplay)) if deck_format == "commander" else (False, None)
    if _engine and _trigger and len(_trigger) >= 8:
        _enablers = [c for c in candidates if _trigger in (c.get("oracle_text") or "").lower()]
        if 1 <= len(_enablers) <= 40:
            for c in _enablers:
                nm = normalize_name(c["name"])
                if nm not in theme_reason_by_name:
                    theme_reason_by_name[nm] = f'sets off your commander\'s card draw ("{_trigger}")'
                edhrec_theme_boost.add(nm)

    wipe_stance, symmetric_wipes, one_sided_wipes = _wipe_policy(
        commander_entry.name if commander_entry else None,
        budget_alt.get("groups") or {}, tag_labels, preferred_theme_label, edhrec_profile,
    ) if deck_format == "commander" else ("neutral", frozenset(), frozenset())
    voltron_commander = wipe_stance == "averse"
    wipe_cap = _WIPE_CAPS[wipe_stance] if deck_format == "commander" else None
    owned_by_name = {normalize_name(c["name"]): c for c in owned_view}

    def is_own_board_wipe(c: dict) -> bool:
        return _hits_own_board(c, normalize_name(c["name"]), symmetric_wipes, one_sided_wipes)

    # Wipes already in the deck count against the cap (a partial deck).
    running_wipe_count = sum(
        e.quantity for e in wip_entries
        if e.section != "commander"
        and is_own_board_wipe(owned_by_name.get(normalize_name(e.name)) or {"name": e.name})
    )

    # Top-end limit on cards with a printed mana value of 6+. Both deck-building
    # walkthroughs checked against (and a real Sauron list) sit at about 3-5, but
    # a build that is deliberately top-heavy -- EDHREC's average deck of that
    # type runs 9+ (Kaalia 24, Zhulodok 32, cheating big things out is the
    # plan) -- keeps its own average. Never below 3. Combo pieces are never
    # blocked but do count.
    _avg_big = edhrec_view.get("avg_big_cards")
    if deck_format == "commander" and _avg_big is not None:
        big_cap = round(_avg_big) if _avg_big >= 9 else max(3, min(round(_avg_big), 5))
    else:
        big_cap = None
    running_big_count = sum(
        e.quantity for e in wip_entries
        if e.section != "commander" and _is_big(owned_by_name.get(normalize_name(e.name)) or {})
    )
    big_blocked = 0
    # EDHREC's average planeswalker count in this commander's decks (Cloud 0,
    # Atraxa 5). Under 1 means players essentially never run them, so a
    # planeswalker with no commander-specific signal shouldn't fill a slot.
    avg_pw = edhrec_profile.get("avg_planeswalkers")
    pw_unwanted = avg_pw is not None and avg_pw < 1

    # EDHREC says what this commander is played as (Teval: Reanimator, Mill).
    # Its per-commander card lists only run ~50 deep per category, so owned
    # cards that clearly serve that plan but sit below the cut (Necromancy,
    # Zombify, Unearth in a Teval deck: 34 owned reanimation cards, 6 picked)
    # got nothing. Give every owned card carrying one of the theme's Oracle
    # Tags the same "fits the theme" standing the deck's own emerging themes
    # already get in rank_key -- after anything EDHREC itself tracks.
    if deck_format == "commander" and tag_labels:
        groups = budget_alt.get("groups") or {}
        label_to_id = {label: tag_id for tag_id, label in tag_labels.items()}
        for theme in _edhrec_theme_names(edhrec_profile):
            theme_names: set[str] = set()
            for label in CURATED_THEMES.get(theme, []):
                for entry in groups.get(label_to_id.get(label)) or []:
                    if entry:
                        theme_names.add(entry[0])
            for c in candidates:
                nm = normalize_name(c["name"])
                if nm in theme_names and nm not in theme_reason_by_name:
                    # Synergy only: a theme tag on a removal spell or mana
                    # creature (e.g. a mill creature in Ramp) says nothing
                    # about whether it's the right Ramp/Interaction pick --
                    # those roles keep choosing on their own signals.
                    if _card_role(c["name"], c["category"], role_members) == "Synergy":
                        theme_reason_by_name[nm] = f"fits this commander's {theme} theme (per EDHREC)"
                        edhrec_theme_boost.add(nm)

    # A tribal deck type (Edgar: Vampires, Krenko: Goblins) means creatures of
    # that type ARE the plan, but EDHREC's per-commander list only runs ~250
    # cards deep, so most of an owned tribe (24 of 31 Vampires) sat unranked
    # behind generic EDHREC-listed filler. Give every owned member the same
    # boost the oracle-tag themes get -- Synergy role only, and not for a
    # tribe so common (Human, Wizard) that the boost would swamp the deck.
    if deck_format == "commander":
        _subtypes = {t for c in candidates for t in ((c.get("type_line") or "").lower().split("\u2014", 1)[1].split() if "\u2014" in (c.get("type_line") or "") and "creature" in (c.get("type_line") or "").lower() else [])}
        _labels = [(edhrec_view.get("deck_type") or {}).get("value")]
        _themes = edhrec_profile.get("themes") or []
        _biggest = (_themes[0].get("count") or 0) if _themes else 0
        _labels += [t.get("value") for t in _themes[:3] if _biggest and (t.get("count") or 0) >= _biggest * 0.5]
        _seen_tribes: set[str] = set()
        for _label in _labels:
            _tribe = _tribe_for_theme(_label or "", _subtypes)
            if not _tribe or _tribe in _seen_tribes:
                continue
            _seen_tribes.add(_tribe)
            # "Each non-Vampire creature gets -X/-X" (Olivia's Wrath) is tagged
            # a symmetric sweeper but spares this deck's own board, so it is
            # not a wipe the wipe-averse stance should block.
            _spares = re.compile(r"\bnon-" + re.escape(_tribe) + r"\b")
            _safe = {normalize_name(c["name"]) for c in candidates if _spares.search((c.get("oracle_text") or "").lower())}
            if _safe & symmetric_wipes:
                symmetric_wipes = frozenset(symmetric_wipes - _safe)
            _members = _tribe_members(candidates, _tribe)
            if not 1 <= len(_members) <= 80:
                continue
            _with_changelings = _tribe_members(candidates, _tribe, changelings=True)
            for c in candidates:
                nm = normalize_name(c["name"])
                if nm in _with_changelings and _card_role(c["name"], c["category"], role_members) == "Synergy":
                    if nm not in theme_reason_by_name:
                        theme_reason_by_name[nm] = f"fits your commander's {_tribe} tribe (per EDHREC, {_label})"
                    edhrec_theme_boost.add(nm)
                    if nm in _members:
                        tribal_boost.add(nm)

    # A commander that is an engine for its EDHREC deck type (Teysa Karlov: Aristocrats, her text pays off creature deaths)
    # wants cards that take part in that plan -- on either side, enabler or payoff -- ahead of generic picks. EDHREC's own list
    # only runs ~250 cards deep and a collection rarely holds the top of it, so without this the Synergy slots go to whatever
    # is popular and what gets drawn doesn't connect with the commander.
    if deck_format == "commander" and commander_entry:
        from . import synergy  # imported here: synergy itself imports this module
        _plan_cmd = _find_commander_card(commander_entry.name, owned_view, gameplay) or {}
        _plan = synergy.engine_plan(commander_entry.name, _plan_cmd.get("oracle_text") or "", (edhrec_view.get("deck_type") or {}).get("value"))
        if _plan:
            for c in candidates:
                nm = normalize_name(c["name"])
                if nm in theme_reason_by_name or _card_role(c["name"], c["category"], role_members) != "Synergy":
                    continue
                hit = synergy.card_plan_packages(c["name"], c.get("oracle_text") or "", c.get("type_line") or "", _plan)
                if hit:
                    theme_reason_by_name[nm] = f"works with {commander_entry.name.split(',')[0]}: {hit[0].lower()}"
                    edhrec_theme_boost.add(nm)

    fit_tier: dict[str, int] = {}  # 0-3, filled once the backed picks are known (see below)
    fit_why: dict[str, str] = {}

    def rank_key(c: dict):
        nm = normalize_name(c["name"])
        # EDHREC synergy sits right after combo-completion and ahead of the
        # generic theme signal -- a real, commander-specific number beats a
        # generic tag-category match. Negated so a HIGHER synergy score
        # sorts EARLIER (ascending sort, same convention every other field
        # here already uses via `not in`). Real EDHREC presence (tracked at
        # all for this commander, regardless of synergy sign -- see
        # edhrec_tracked_names above) outranks a pure theme-tag guess next,
        # so "actually played with this commander" beats "shares a generic
        # tag with cards already kept" whenever EDHREC has an opinion at
        # all; theme-matching only decides among cards EDHREC is silent on.
        return (
            nm not in reason_by_name,
            # Voltron: a symmetric wipe kills the commander the deck is
            # built around, so it sorts behind everything else -- even a
            # card EDHREC tracks for this commander (it's popular as a
            # generic red/white staple, not because it suits the plan).
            voltron_commander and _hits_own_board(c, nm, symmetric_wipes, one_sided_wipes),
            nm not in staple_names,
            -inclusion_by_name.get(nm, 0.0) if nm in staple_names else 0.0,
            # Meaningful EDHREC synergy first; then cards that fit the
            # commander's EDHREC theme (Synergy role only), ahead of cards
            # EDHREC merely lists at noise-level synergy (Lightning Greaves
            # at +0.01 shouldn't beat Necromancy in a reanimator deck).
            synergy_by_name.get(nm, 0.0) < _MEANINGFUL_SYNERGY,
            -synergy_by_name.get(nm, 0.0) if synergy_by_name.get(nm, 0.0) >= _MEANINGFUL_SYNERGY else 0.0,
            nm not in tribal_boost,  # the commander's own creature type first
            nm not in edhrec_theme_boost,
            -synergy_by_name.get(nm, 0.0),
            nm not in edhrec_tracked_names,
            nm not in theme_reason_by_name,
            nm not in game_changers,
            pw_unwanted and c["category"] == "Planeswalkers",
            _costly_filler(c, role_of(c["name"], c["category"])),
            _cantrip_filler(c, role_of(c["name"], c["category"])),
            # Voltron: among equally cheap no-signal cards, a one-sided
            # wipe (clears blockers, spares the commander) goes first. Kept
            # behind the cost check on purpose: the one-sided tag is loose
            # (Elspeth, Sun's Champion carries it, but her -3 destroys the
            # Voltron commander too) and shouldn't override "no 6-drops".
            not (voltron_commander and nm in one_sided_wipes and not _hits_own_board(c, nm, symmetric_wipes, one_sided_wipes)),
            _rank_octave(c) // 2,  # popularity in coarse bands (x4) first, so a fit score can't lift an obscure card over a popular one...
            -fit_tier.get(nm, 0),  # ...within a band, fillers that share tags with the deck's own cards first...
            _rank_octave(c),  # ...then finer popularity...
            min(_effective_cmc(c), 6),  # ...then cheaper (usually better when nothing else separates two cards)
            _overall_rank(c),
            c["name"],
        )

    # Combo-completing candidates are pulled in up front, ahead of the
    # role-shape apportionment below -- rank_key only sorts them to the
    # front of their OWN role's pool, which does nothing if that role
    # already hit its numeric target (e.g. Synergy's default 30-card
    # target, the single biggest bucket, so also the one most likely to
    # already be "full" by the time a combo piece becomes findable). That
    # let a real, owned, legal, one-card-away combo (Commander Spellbook
    # confirmed) get silently skipped every single Suggest call once its
    # role filled up, even though nothing else in the deck could ever
    # complete it. Still respects the intended-bracket Game Changer cap,
    # same check the round-robin below uses.
    combo_first: list[dict] = []
    for c in sorted(
        (c for c in candidates if normalize_name(c["name"]) in reason_by_name),
        key=lambda c: c["name"],
    ):
        if len(combo_first) >= max_suggestions:
            break
        is_gc = normalize_name(c["name"]) in game_changers
        is_fast = _fast_mana_game_changer(c["name"], game_changers)
        if gc_cap is not None and is_gc and (running_gc_count >= gc_cap or (is_fast and running_fast_count >= fast_cap)):
            continue
        if pair_guard.blocked(c):
            continue
        pair_guard.took(c)
        combo_first.append(c)
        if is_gc:
            running_gc_count += 1
            running_fast_count += is_fast
        if is_own_board_wipe(c):
            running_wipe_count += 1  # a real combo piece wins, but it still counts
        if _is_big(c):
            running_big_count += 1
    combo_first_names = {normalize_name(c["name"]) for c in combo_first}
    role_pool_candidates = [c for c in candidates if normalize_name(c["name"]) not in combo_first_names]

    # Deck-shape roles: Commander gets the full Lands/Ramp/Draw/
    # Interaction/Synergy breakdown (see commander_deck_shape_targets and
    # its user-supplied override, mix_targets); constructed keeps the
    # simpler land-only target it always had, since there's no single
    # community-standard ramp/draw/removal ratio across constructed
    # formats/archetypes the way there is for EDH. "Synergy" (the deck's
    # actual creatures/win-cons/theme pieces) is always whatever's left of
    # library_target (the 99-card library, not counting the commander)
    # after the tracked roles -- the single biggest bucket in the standard
    # EDH shape (~30/99), so it's sized like every other role below, never
    # treated as a mere leftover. Sourced from commander_deck_shape_targets
    # rather than a separate local default so Suggest always builds toward
    # the exact same numbers Analyze's Deck Shape breakdown judges it
    # against (its own Synergy figure is dropped here and recomputed below
    # against library_target, not target_size, to stay exact).
    if deck_format == "commander":
        role_targets = {k: v for k, v in commander_deck_shape_targets(deck_format, target_size).items() if k != "Synergy"}
        if mix_targets:
            for role in role_targets:
                if role in mix_targets and mix_targets[role] is not None:
                    role_targets[role] = max(0, int(mix_targets[role]))
    else:
        role_targets = {"Lands": round(library_target * CONSTRUCTED_LAND_FRACTION)}
    _cmd_card = _find_commander_card(commander_entry.name if commander_entry else None, owned_view, gameplay) if deck_format == "commander" else None
    _draw_engine, _draw_trigger = commander_draw_engine(_cmd_card)
    if deck_format == "commander":
        _std_draw = commander_deck_shape_targets(deck_format, target_size).get("Draw")
        _before = role_targets.get("Draw")
        role_targets["Draw"] = draw_target_for_commander(_cmd_card, _before, _std_draw)
        draw_note = (
            f"{commander_entry.name} is itself a card-draw engine (it draws on \"{_draw_trigger or 'its trigger'}\"), "
            f"so the Draw target is lowered from {_before} to {role_targets['Draw']}."
        ) if role_targets["Draw"] != _before else None
    else:
        draw_note = None
    role_targets["Synergy"] = max(0, library_target - sum(role_targets.values()))

    def role_of(name: str, category: str) -> str:
        if deck_format != "commander":
            return "Lands" if category in ("Lands", "Basic Lands") else "Synergy"
        return _card_role(name, category, role_members)

    # LIBRARY cards only: role targets cover the 99, so the commander (which
    # sits in wip_entries) must not count toward its own role -- it silently cost
    # every deck one slot, hidden by a looser cap that no longer applies.
    current_role_counts: dict[str, int] = {}
    for e in wip_entries:
        if e.section == "commander":
            continue
        r = role_of(e.name, categorize(e.type_line))
        current_role_counts[r] = current_role_counts.get(r, 0) + e.quantity
    role_needed = {role: max(0, target - current_role_counts.get(role, 0)) for role, target in role_targets.items()}
    # Combo pieces are pulled in ahead of the role round-robin; they must use up
    # their role's slots too, or a role runs over target and the whole deck over
    # 99 (real case: Nekusar's Peer into the Abyss took a Draw slot ON TOP of
    # the 12 the Draw role budgets -> 13 Draw, 100 library cards, 101 total).
    combo_per_role: dict[str, int] = {}
    for c in combo_first:
        r = role_of(c["name"], c["category"])
        combo_per_role[r] = combo_per_role.get(r, 0) + 1
    slots_needed = {role: max(0, need - combo_per_role.get(role, 0)) for role, need in role_needed.items()}

    role_candidates: dict[str, list[dict]] = {}
    for c in role_pool_candidates:
        role_candidates.setdefault(role_of(c["name"], c["category"]), []).append(c)
    for pool in role_candidates.values():
        pool.sort(key=rank_key)

    # Gap-filler fit: profile the deck by the backed cards each role is about to
    # pick (plus the commander), score every candidate by shared Oracle Tags, and
    # re-sort so fillers that fit this deck come before ones that merely rank
    # well everywhere.
    fit_thresholds: list[float] = []
    fit_weights: dict[str, float] = {}
    fit_groups = budget_alt.get("groups") or {}
    if deck_format == "commander" and fit_groups:
        def _is_backed(nm: str) -> bool:
            return nm in reason_by_name or nm in theme_reason_by_name or synergy_by_name.get(nm, 0.0) >= _MEANINGFUL_SYNERGY
        profile_names: list[str] = []
        for _role, _pool in role_candidates.items():
            if _role == "Lands":
                continue
            profile_names += [normalize_name(c["name"]) for c in _pool if _is_backed(normalize_name(c["name"]))][: max(1, slots_needed.get(_role, 0))]
        fit_weights = _fit_weights(profile_names, commander_entry.name if commander_entry else None, fit_groups, tag_labels)
        scored = {}
        for _role, _pool in role_candidates.items():
            if _role == "Lands":
                continue
            for c in _pool:
                nm = normalize_name(c["name"])
                scored[nm] = _fit_score(nm, fit_weights, fit_groups)
        positives = sorted(v[0] for v in scored.values() if v[0] > 0)
        if len(positives) >= 3:
            fit_thresholds = [positives[len(positives) // 2], positives[int(len(positives) * 0.85)]]
        def _tier_of(score: float) -> int:
            if score <= 0 or not fit_thresholds:
                return 0
            return 1 + (score >= fit_thresholds[0]) + (score >= fit_thresholds[1])
        for nm, (score, shared) in scored.items():
            t = _tier_of(score)
            if t:
                fit_tier[nm] = t
                fit_why[nm] = ", ".join(plain_tag(l) for l in (tag_labels.get(x, x) for x in shared) if not is_noise(l))
        for pool in role_candidates.values():
            pool.sort(key=rank_key)

    # Quality floor for the support roles (see _FILLER_RANK_FLOOR).
    too_obscure: dict[str, list[dict]] = {}
    if deck_format == "commander":
        for _role in ("Draw", "Interaction", "Ramp"):
            keep, dropped = [], []
            for c in role_candidates.get(_role) or []:
                nm = normalize_name(c["name"])
                backed = (
                    nm in edhrec_tracked_names or nm in reason_by_name or nm in theme_reason_by_name
                    or synergy_by_name.get(nm, 0.0) >= _MEANINGFUL_SYNERGY
                )
                rank = c.get("edhrec_rank")
                (dropped if (not backed and rank is not None and rank > _FILLER_RANK_FLOOR) else keep).append(c)
            if dropped:
                role_candidates[_role] = keep
                too_obscure[_role] = dropped

    # Basic lands. Commander lets you run as many basics as you own, and a mono-
    # or two-colour deck's land slots should mostly BE basics -- but each card
    # is suggested once, so without this a Krenko deck got one Mountain and 36
    # random nonbasic lands (Glacial Chasm, Field of the Dead, Exotic Orchard).
    # So: keep only nonbasic lands that earn a slot (EDHREC lists them for this
    # commander, they fit its theme/a combo, or they fix 2+ of its colors),
    # and top the leftover land slots up with basics split by color pips below.
    deck_colors = set(commander_color_identity or []) & set(_BASIC_FOR_COLOR)
    basics_by_color: dict[str, dict] = {}
    basics_available: dict[str, int] = {}
    dropped_lands: list[dict] = []
    use_basics = deck_format == "commander" and bool(deck_colors)
    if use_basics:
        existing_qty = {}
        for e in wip_entries:
            existing_qty[normalize_name(e.name)] = existing_qty.get(normalize_name(e.name), 0) + e.quantity
        for c in owned_view:
            if _is_basic_land_card(c):
                col = next((col for sub, col in _BASIC_SUBTYPE_COLOR.items() if sub in c["type_line"]), None)
                if col in deck_colors and c["name"] == _BASIC_FOR_COLOR[col]:
                    basics_by_color[col] = c
                    basics_available[col] = max(0, c["quantity"] - existing_qty.get(normalize_name(c["name"]), 0))
        lands_pool = role_candidates.get("Lands") or []

        def _earns_slot(c: dict) -> bool:
            nm = normalize_name(c["name"])
            if nm in edhrec_tracked_names and nm not in reason_by_name and nm not in theme_reason_by_name and _one_color_fetch(c.get("oracle_text") or "", deck_colors):
                return False  # EDHREC lists it, but here it is just a worse basic
            if nm in edhrec_tracked_names or nm in reason_by_name or nm in theme_reason_by_name:
                return True
            return len(deck_colors) >= 2 and len(_land_produces(c) & deck_colors) >= 2

        good = [c for c in lands_pool if not _is_basic_land_card(c) and _earns_slot(c)]
        # Real decks for this commander run only so many nonbasic lands (EDHREC's
        # average for the deck type: Krenko 5, Cloud 24); past that, basics are
        # the better land. Lands already in the deck count toward it. `good` is
        # already ranked, so the cap keeps the best ones.
        avg_nonbasic = edhrec_view.get("avg_nonbasic_lands")
        over_cap: list[dict] = []
        if avg_nonbasic is not None:
            have_nonbasic = sum(
                e.quantity for e in wip_entries
                if e.section != "commander" and categorize(e.type_line) in ("Lands", "Basic Lands") and "Basic" not in (e.type_line or "")
            )
            cap = max(0, round(avg_nonbasic) - have_nonbasic)
            if len(good) > cap and sum(basics_available.values()) >= max(0, role_needed.get("Lands", 0) - cap):
                good, over_cap = good[:cap], good[cap:]
        # A land that fetches a BASIC land (Terramorphic Expanse, Evolving Wilds, Fabled Passage, the Landscapes...) finds nothing in a
        # deck with no basics. So when the picks include such lands, keep room for some basics -- the lowest-ranked picks give up their
        # slots (a fetcher that is cut needs none).
        land_slots = role_needed.get("Lands", 0)
        while good:
            fetchers = sum(1 for c in good if _BASIC_FETCH_RE.search(c.get("oracle_text") or ""))
            reserve = min(8, max(2 * fetchers, len(deck_colors)) if fetchers else 0, sum(basics_available.values()))
            if len(good) <= land_slots - reserve:
                break
            over_cap.insert(0, good.pop())
        if sum(basics_available.values()) >= max(0, role_needed.get("Lands", 0) - len(good)):
            dropped_lands = over_cap + [c for c in lands_pool if not _is_basic_land_card(c) and c not in good and c not in over_cap]
            role_candidates["Lands"] = good
        else:
            # Not enough basics owned to cover the gap: fall back to the old
            # behaviour (every owned nonbasic land stays in play).
            role_candidates["Lands"] = [c for c in lands_pool if not _is_basic_land_card(c)]
            use_basics = bool(basics_available)

    # Colorless commanders have no basics to split by color, but Wastes are their basic: when the player owns
    # some, they fill the land slots that earned nonbasics don't (instead of 36 random utility lands).
    wastes_card = None
    wastes_avail = 0
    if deck_format == "commander" and not deck_colors:
        wastes_card = next((c for c in owned_view if c["name"] == "Wastes"), None)
        if wastes_card:
            have_wastes = sum(e.quantity for e in wip_entries if normalize_name(e.name) == "wastes")
            wastes_avail = max(0, wastes_card["quantity"] - have_wastes)
            pool = [c for c in (role_candidates.get("Lands") or []) if not _is_basic_land_card(c)]
            earned = [c for c in pool if normalize_name(c["name"]) in edhrec_tracked_names
                      or normalize_name(c["name"]) in reason_by_name or normalize_name(c["name"]) in theme_reason_by_name]
            avg_nonbasic = edhrec_view.get("avg_nonbasic_lands")
            if avg_nonbasic is not None:
                earned = earned[:max(0, round(avg_nonbasic))]
            # Earned nonbasics first, then the Wastes, and only as many other nonbasics as are still needed after those.
            others = [c for c in pool if c not in earned]
            room = max(0, role_needed.get("Lands", 0) - len(earned) - wastes_avail)
            role_candidates["Lands"] = earned + others[:room]

    # Slot allocation: split the batch across roles proportional to how
    # much each still needs, so a Suggest click always reflects the
    # target deck shape instead of whichever single category happens to
    # be most short by raw count (the bug that made an early-build
    # Suggest click return nothing but lands -- 0/38 lands always beats
    # 0/10 ramp on raw need, so a plain "most needed first" sort starved
    # every other role until lands alone hit target). Uses a largest-
    # remainder apportionment (floor the proportional share per role,
    # then hand out the few leftover slots to whichever roles had the
    # biggest fractional remainder) rather than rounding each role
    # independently -- independent rounding can overshoot max_suggestions
    # and silently starve whichever role happens to be computed last
    # (this cost Synergy -- the actual creatures/win-cons -- its entire
    # share the first time this was tried).
    eligible = {
        role: needed for role, needed in slots_needed.items()
        if needed > 0 and role_candidates.get(role)
    }
    if not eligible:
        # Every tracked role either hit its target already or has no
        # owned/legal/unused candidates left of that specific role (e.g.
        # this deck's colors just don't have many Oracle-tagged "draw" or
        # "interaction" cards in the collection) -- targets are a shape to
        # aim for, not a hard cap once the narrower roles are tapped out.
        # Without this fallback, Suggest stalls well short of a full deck
        # even with hundreds of untouched, perfectly legal Synergy cards
        # still sitting in the collection, because nothing is technically
        # "under target" anymore. Fall back to whichever roles still have
        # any candidates at all, weighted by how many are available.
        fallback_pools = {role: len(pool) for role, pool in role_candidates.items() if pool}
        total_pool = sum(fallback_pools.values())
        if total_pool:
            eligible = {role: max(1, round(max_suggestions * size / total_pool)) for role, size in fallback_pools.items()}
    role_slots: dict[str, int] = {}
    if eligible:
        total_needed = sum(eligible.values())
        raw_shares = {role: max_suggestions * needed / total_needed for role, needed in eligible.items()}
        for role, share in raw_shares.items():
            role_slots[role] = min(int(share), len(role_candidates[role]), eligible[role])
        leftover = max_suggestions - sum(role_slots.values())
        for role in sorted(eligible, key=lambda r: raw_shares[r] - int(raw_shares[r]), reverse=True):
            if leftover <= 0:
                break
            cap = min(len(role_candidates[role]), eligible[role])
            if role_slots[role] < cap:
                role_slots[role] += 1
                leftover -= 1
        if leftover > 0:
            # A role's own target genuinely can't be met (e.g. this
            # color pair has zero owned "Draw" candidates) -- the loop
            # above only ever tops a role up to its OWN eligible[role]
            # target, so that role's unfillable slots would otherwise
            # just be lost even with hundreds of untouched Synergy
            # candidates sitting right there. Reallocate the remainder to
            # any role with spare *pool* capacity beyond its own target,
            # biggest pool first, repeating until nothing more fits.
            #
            # Every role is capped at its OWN role_targets value here --
            # originally this only capped "Lands" (a single Suggest click
            # for Thranduil, the Elvenking landed 41 lands instead of the
            # ~38 target, back when a color pair with zero "Draw"
            # candidates dumped its whole shortfall into whichever role
            # had the single biggest raw pool), on the reasoning that "a
            # few extra Ramp/Interaction/Synergy picks is just more good
            # cards." That reasoning breaks down at scale: confirmed live
            # for Zhulodok, Void Gorger (colorless) -- once today's dead-
            # mana-source fixes correctly shrank the real Lands pool to
            # 24 (this collection's actual count of GOOD colorless lands,
            # not a bug) and Draw's pool was already thin, this exact loop
            # dumped all 19 leftover slots into Ramp/Synergy uncapped,
            # landing Ramp at 20 -- double its 10-card target -- while
            # Lands and Draw stayed starved. A lopsided role is a lopsided
            # role regardless of which one floods; capping every role the
            # same way Lands already was just means a batch can come back
            # short of the full count when the collection genuinely lacks
            # enough good cards for the ideal shape, which is the honest
            # outcome -- better than silently cramming extra Ramp in to
            # hit a number.
            changed = True
            while leftover > 0 and changed:
                changed = False
                for role in sorted(role_candidates, key=lambda r: len(role_candidates[r]), reverse=True):
                    if leftover <= 0:
                        break
                    if not role_candidates[role]:
                        continue
                    role_cap = slots_needed.get(role, len(role_candidates[role]))
                    if role_cap is not None and role_slots.get(role, 0) < min(role_cap, len(role_candidates[role])):
                        role_slots[role] = role_slots.get(role, 0) + 1
                        leftover -= 1
                        changed = True

    # Round-robin across roles rather than role-by-role so even a short
    # list reads as a mix, not a wall of one role followed by another.
    # indices[role] walks the role's whole sorted pool (not just its
    # role_slots[role] budget) so a Game-Changer candidate blocked by the
    # running cap check below can be skipped in favor of the next
    # candidate in that same pool, instead of just shrinking the role's
    # contribution -- added_counts[role] (bounded by role_slots[role]) is
    # what actually limits how many get taken from each role.
    # Mana-curve shaping. EDHREC's page for this deck type says how many cards
    # of each mana value its decks run (Edgar Vampires: 16 two-drops, 17
    # three-drops, 6 five-drops). Ranking alone ignores that and reaches for
    # the most popular cards whatever they cost, so an Edgar build came out
    # with 9 two-drops against ~16-21 in real lists. Each role turn now looks
    # at the next few ranked candidates and takes the first whose mana value
    # is still under EDHREC's count for it; only if none is, it takes the top
    # candidate as before. So the curve bends picks within a short window and
    # never promotes a card far down the ranking.
    curve_target: dict[int, int] | None = None
    _curve = edhrec_view.get("mana_curve")
    if deck_format == "commander" and _curve and sum(_curve.values()) > 0:
        _nonland_slots = max(0, library_target - (role_targets.get("Lands") or 0))
        _scale = _nonland_slots / sum(_curve.values())
        curve_target = {b: round(_curve.get(b, 0) * _scale) for b in range(1, 8)}

    def _bucket(c: dict) -> int:
        return min(max(int(c.get("cmc") or 0), 1), 7)

    running_curve: dict[int, int] = collections.Counter()
    if curve_target is not None:
        for e in wip_entries:
            if e.section == "commander" or categorize(e.type_line) in ("Lands", "Basic Lands"):
                continue
            info = owned_by_name.get(normalize_name(e.name))
            if info is not None:
                running_curve[_bucket(info)] += e.quantity
        for c in combo_first:
            if role_of(c["name"], c["category"]) != "Lands":
                running_curve[_bucket(c)] += 1

    ordered: list[dict] = list(combo_first)
    consumed: dict[str, set[int]] = {role: set() for role in role_slots}
    indices = {role: 0 for role in role_slots}
    added_counts = {role: 0 for role in role_slots}
    active_roles = [r for r in role_slots if role_slots[r] > 0]
    while len(ordered) < max_suggestions and active_roles:
        for role in list(active_roles):
            if len(ordered) >= max_suggestions:
                break
            pool = role_candidates.get(role) or []
            picked = None
            if added_counts[role] < role_slots[role]:
                while indices[role] < len(pool) and id(pool[indices[role]]) in consumed[role]:
                    indices[role] += 1
                window: list[dict] = []
                j = indices[role]
                width = _CURVE_LOOKAHEAD if (curve_target is not None and role != "Lands") else 1
                while j < len(pool) and len(window) < width:
                    candidate = pool[j]
                    j += 1
                    if id(candidate) in consumed[role]:
                        continue
                    is_gc = normalize_name(candidate["name"]) in game_changers
                    if gc_cap is not None and is_gc and (running_gc_count >= gc_cap or (_fast_mana_game_changer(candidate["name"], game_changers) and running_fast_count >= fast_cap)):
                        consumed[role].add(id(candidate))
                        continue  # over the intended bracket's cap
                    if pair_guard.blocked(candidate):
                        consumed[role].add(id(candidate))
                        continue  # would pair up with a card already picked in this batch (Brackets 1-2 and 3)
                    if wipe_cap is not None and running_wipe_count >= wipe_cap and is_own_board_wipe(candidate):
                        consumed[role].add(id(candidate))
                        continue  # enough symmetric wipes for this kind of deck already
                    if big_cap is not None and running_big_count >= big_cap and _is_big(candidate):
                        big_blocked += 1
                        consumed[role].add(id(candidate))
                        continue  # this build's usual top-end is already full
                    window.append(candidate)
                if window:
                    picked = window[0]
                    if curve_target is not None and role != "Lands":
                        # Only bend among cards with the same standing as the
                        # top one (EDHREC-listed or theme/combo-backed vs not),
                        # so the curve never trades a card real decks play for
                        # slot filler.
                        def _standing(c: dict) -> bool:
                            nm = normalize_name(c["name"])
                            return nm in edhrec_tracked_names or nm in reason_by_name or nm in theme_reason_by_name
                        top_standing = _standing(window[0])
                        picked = next(
                            (c for c in window if _standing(c) == top_standing and running_curve[_bucket(c)] < curve_target[_bucket(c)]),
                            window[0],
                        )
                    consumed[role].add(id(picked))
            if picked is None:
                active_roles.remove(role)
                continue
            if curve_target is not None and role != "Lands":
                running_curve[_bucket(picked)] += 1
            ordered.append(picked)
            pair_guard.took(picked)
            added_counts[role] += 1
            if normalize_name(picked["name"]) in game_changers:
                running_gc_count += 1
                running_fast_count += _fast_mana_game_changer(picked["name"], game_changers)
            if is_own_board_wipe(picked):
                running_wipe_count += 1
            if _is_big(picked):
                running_big_count += 1

    # What the owned round-robin (plus the combo-first carve-out) already
    # placed per role. The purchase fallback below needs the real remaining
    # gap -- role_needed (target minus cards ALREADY in the deck) minus what
    # was just placed -- not role_targets minus placed. The latter was a
    # real bug for any partially-built deck: cards the user had already
    # added never counted, so a role that was actually full could still
    # look short and attract purchase picks while a genuinely short role
    # didn't.
    placed_per_role: dict[str, int] = dict(added_counts)
    for c in combo_first:
        r = role_of(c["name"], c["category"])
        placed_per_role[r] = placed_per_role.get(r, 0) + 1

    def _backed(nm: str) -> bool:
        """Real evidence behind a card (combo, meaningful EDHREC synergy, or a
        theme link) -- as opposed to a pick that only fills a slot."""
        return nm in reason_by_name or synergy_by_name.get(nm, 0.0) >= _MEANINGFUL_SYNERGY or nm in theme_reason_by_name

    # Basic lands for the leftover land slots, split by how many colored pips of
    # each color the deck's spells need (counting what the nonbasic lands
    # already produce). Colorless-identity commanders skip this entirely.
    basic_picks: list[tuple[dict, int]] = []
    pips_by_color: dict[str, float] = {}
    if use_basics and basics_by_color:
        # a land that can never untap in this deck (Innovative Commons, no planeswalker) gives its slot back to a basic
        deck_words = _deck_words([(c.get("type_line"), 1) for c in ordered] + [(e.type_line, e.quantity) for e in wip_entries]
                                 + [(c["type_line"], basics_available.get(col, 0)) for col, c in basics_by_color.items()])

        def _dud(c: dict) -> bool:
            return _never_untaps(c.get("oracle_text"), deck_words) and _only_mana(c.get("oracle_text"))

        spare_basics = sum(basics_available.values()) - max(0, role_needed.get("Lands", 0) - placed_per_role.get("Lands", 0))
        for c in [c for c in ordered if role_of(c["name"], c["category"]) == "Lands" and _dud(c)][:max(0, spare_basics)]:
            ordered.remove(c)
            placed_per_role["Lands"] -= 1
        lands_gap = max(0, role_needed.get("Lands", 0) - placed_per_role.get("Lands", 0))

        def _cost_and_text(name: str, fallback_type: str = "") -> dict:
            return owned_by_name.get(normalize_name(name)) or {"type_line": fallback_type, "mana_cost": "", "oracle_text": ""}

        non_land_costs = [c.get("mana_cost") for c in ordered if role_of(c["name"], c["category"]) != "Lands"]
        non_land_mvs = [int(c.get("cmc") or 0) for c in ordered if role_of(c["name"], c["category"]) != "Lands"]
        # in WUBRG order, not the set's: that changes from one run of the app to the next, and the order basics are added
        # in is the order the deck is listed (and shuffled by the simulators) in
        in_order = [col for col in _BASIC_FOR_COLOR if col in deck_colors]
        sources = {col: 0.0 for col in in_order}
        tapped_lands = 0
        for c in ordered:
            if role_of(c["name"], c["category"]) == "Lands":
                made, tapped = _reliable_land(c, deck_words)
                tapped_lands += 1 if tapped else 0
                for col in made & deck_colors:
                    sources[col] += 1
        for e in wip_entries:
            info = _cost_and_text(e.name, e.type_line)
            if categorize(e.type_line) in ("Lands", "Basic Lands") and e.section != "commander":
                made, tapped = _reliable_land({**info, "type_line": info.get("type_line") or e.type_line}, deck_words)
                tapped_lands += e.quantity if tapped else 0
                for col in made & deck_colors:
                    sources[col] += e.quantity
            else:
                non_land_costs.append(info.get("mana_cost"))
                non_land_mvs.append(int(info.get("cmc") or e.cmc or 0))
        for cost in non_land_costs:
            for col, n in _color_pips(cost).items():
                pips_by_color[col] = pips_by_color.get(col, 0.0) + n
        weights = {col: pips_by_color.get(col, 0.0) + 1.0 for col in in_order}  # +1 keeps a pip-light splash alive
        total_w = sum(weights.values())
        land_total = role_targets.get("Lands") or 37
        # A source count proportional to pip share leaves the minor colour of
        # a two-colour deck short: The Scarab God (74% black pips, 26% blue)
        # got 2 Islands and 11 blue sources against 33 black, so blue cards
        # were on time only 62% of the time by turn 2. A colour with a real
        # number of cards needs a minimum of sources whatever its pip share.
        colour_cards = {col: sum(1 for cost in non_land_costs if col in _color_pips(cost)) for col in in_order}
        main_colours = [col for col in in_order if colour_cards[col] >= _MIN_CARDS_FOR_SOURCE_FLOOR]
        floor_share = {1: 0.0, 2: 0.38, 3: 0.32}.get(len(main_colours), 0.28)
        source_floor = {col: (round(land_total * floor_share) if col in main_colours else 0) for col in in_order}
        # Karsten's requirement per color for the cards actually picked, so a color whose spells are hard to cast on
        # time gets sources even when it has few pips (Aerid: 15 Mountain, 6 Forest left green 9 short of its 33).
        karsten_need = source_needs_for_cards(list(zip(non_land_mvs, non_land_costs)))
        def _target(col: str) -> float:
            need = min(karsten_need.get(col, 0), land_total)
            return float(need) if need else max(land_total * weights[col] / total_w, source_floor[col])

        # A basic gives one color; an owned dual or tri-land gives two or three. Where the Karsten requirements can't
        # be met with basics (three or more colors), swap basics for the owned fixers that close the most shortfall,
        # keeping the number of lands that enter tapped to a handful. Fixers are lands the EDHREC cap on nonbasics left out.
        fixer_pool = []
        for c in dropped_lands:
            if _is_basic_land_card(c) or _dud(c):
                continue
            made, tapped = _reliable_land(c, deck_words)
            made &= deck_colors
            if len(made) >= 2:
                fixer_pool.append((c, made, tapped))
        # Lands that fetch a basic need basics left in the deck to fetch: the swaps stop while at least that many basics remain
        # (2 per such land, up to 8), counting the fetchers picked so far and the one a swap would add.
        def _basics_floor(extra: int = 0) -> int:
            n = sum(1 for c in ordered if "Land" in (c.get("type_line") or "") and _BASIC_FETCH_RE.search(c.get("oracle_text") or ""))
            return min(8, max(2 * (n + extra), len(deck_colors)) if n + extra else 0, sum(basics_available.values()))

        while lands_gap > _basics_floor() and fixer_pool and len(deck_colors) >= 2:
            best = None
            for item in fixer_pool:
                _c, made, tapped = item
                if tapped and tapped_lands >= _TAPPED_LAND_CAP:
                    continue
                if pair_guard.blocked(_c):
                    continue
                if lands_gap - 1 < _basics_floor(1 if _BASIC_FETCH_RE.search(_c.get("oracle_text") or "") else 0):
                    continue  # this swap would leave too few basics for the fetch lands
                gain = sum(1 for col in made if sources[col] < _target(col)) - 1  # net of the basic it replaces
                score = gain - (0.3 if tapped else 0.0)
                if gain >= 1 and (best is None or score > best[0]):
                    best = (score, item)
            if best is None:
                break
            chosen, made, tapped = best[1]
            fixer_pool.remove(best[1])
            ordered.append(chosen)
            pair_guard.took(chosen)
            theme_reason_by_name[normalize_name(chosen["name"])] = (
                "fixes " + ", ".join(_COLOR_NAME[col] for col in sorted(made)) + " mana: your deck is short of sources for those colors"
                + (" (enters tapped)" if tapped else ""))
            placed_per_role["Lands"] = placed_per_role.get("Lands", 0) + 1
            lands_gap -= 1
            tapped_lands += 1 if tapped else 0
            for col in made:
                sources[col] += 1
        deficit = {col: max(0.0, _target(col) - sources[col]) for col in in_order}
        if sum(deficit.values()) <= 0:
            deficit = dict(weights)
        # Step 1: cover each color's source shortfall; step 2: split what's left
        # of the land slots by how many pips each color has.
        caps = {col: basics_available.get(col, 0) for col in in_order}
        import math as _math
        first_n = min(lands_gap, sum(_math.ceil(d) for d in deficit.values()))
        alloc, _ = _allocate_counts(first_n, deficit, caps)
        rest, _ = _allocate_counts(
            lands_gap - sum(alloc.values()), weights,
            {col: caps[col] - alloc[col] for col in in_order},
        )
        alloc = {col: alloc[col] + rest[col] for col in in_order}
        # A color other lands already cover can end with no basic at all, and then a land or spell that searches for a basic
        # can never find it. Each color they look for keeps two (one if there is not room), taken from the color with most.
        searched = set().union(set(), *(_basic_colors_sought(c.get("oracle_text")) for c in ordered),
                               *(_basic_colors_sought(_cost_and_text(e.name, e.type_line).get("oracle_text")) for e in wip_entries))
        had = {col: sum(e.quantity for e in wip_entries if e.name == _BASIC_FOR_COLOR[col]) for col in in_order}
        for floor in (1, 2):
            for col in (c for c in in_order if c in searched):
                while alloc[col] + had[col] < floor and alloc[col] < caps[col]:
                    spare = [c for c in in_order if c != col and alloc[c] > 0 and alloc[c] + had[c] > floor]
                    if not spare:
                        break
                    alloc[max(spare, key=lambda c: alloc[c])] -= 1
                    alloc[col] += 1
        basic_picks = [(basics_by_color[col], n) for col, n in alloc.items() if n > 0]
        placed_per_role["Lands"] = placed_per_role.get("Lands", 0) + sum(n for _, n in basic_picks)

    wastes_pick = None
    if wastes_card and wastes_avail:
        gap = max(0, role_needed.get("Lands", 0) - placed_per_role.get("Lands", 0))
        n_wastes = min(wastes_avail, gap)
        if n_wastes > 0:
            wastes_pick = (wastes_card, n_wastes)
            placed_per_role["Lands"] = placed_per_role.get("Lands", 0) + n_wastes

    # Cards that allow several copies in Commander ("A deck can have up to nine
    # cards named Nazgul"): when one is genuinely backed (EDHREC synergy, theme
    # or combo), suggest its legal copies (capped by what you own, and at 4 for
    # "any number" cards) and make room by dropping the weakest same-role picks.
    copy_counts: dict[str, int] = {}
    if deck_format == "commander":
        protected = {id(c) for c in combo_first}
        for c in list(ordered):
            nm = normalize_name(c["name"])
            limit = card_copy_limit(c.get("type_line"), c.get("oracle_text"))
            if limit == 1 or _is_basic_land_card(c) or not _backed(nm):
                continue
            copies = min(limit if limit is not None else 4, c.get("quantity") or 1)
            if copies <= 1:
                continue
            role = role_of(c["name"], c["category"])
            my_synergy = synergy_by_name.get(nm, 0.0)
            # Make room by dropping the weakest same-role picks: unbacked ones
            # first, then backed ones with clearly lower EDHREC synergy than
            # this card (never combo pieces, other multi-copy cards, or a pick
            # about as good as this one).
            def _victim_rank(v: dict) -> float:
                vnm = normalize_name(v["name"])
                return synergy_by_name.get(vnm, 0.0) if _backed(vnm) else -1.0

            pool = sorted(
                (
                    v for v in ordered
                    if v is not c and id(v) not in protected and normalize_name(v["name"]) not in copy_counts
                    and normalize_name(v["name"]) not in reason_by_name
                    and role_of(v["name"], v["category"]) == role
                    and _victim_rank(v) < my_synergy - 0.05
                ),
                key=_victim_rank,
            )
            victims = pool[:copies - 1]
            for v in victims:
                ordered.remove(v)
            copy_counts[nm] = 1 + len(victims)

    # Purchase-suggestion fallback: a role whose OWNED pool simply isn't
    # big enough to reach its own target (role_slots[role] was already
    # capped at len(role_candidates[role]) above) would otherwise just
    # come back short -- real, confirmed case: Zhulodok, Void Gorger
    # (colorless) has only 24 owned lands worth suggesting against a ~37
    # target. Rather than silently returning fewer cards than asked for,
    # fill the remainder from the full card pool when the caller passed
    # one, clearly marked as a purchase (owned: False) rather than mixed
    # in indistinguishably.
    unowned_picks: list[tuple[dict, str]] = []
    shortfall = {role: max(0, role_needed.get(role, 0) - placed_per_role.get(role, 0)) for role in role_targets}
    has_gap = len(ordered) < max_suggestions and any(shortfall.values())
    may_buy_over_filler = bool(buy_over_filler is not None and gameplay and deck_format == "commander" and edhrec_tracked_names)
    unowned_by_role: dict[str, list[dict]] = {}
    if gameplay and (has_gap or pools_out is not None or may_buy_over_filler):
        owned_or_used_names = {normalize_name(c["name"]) for c in owned_view} | used_names
        # An owned double-faced card also keeps its faces out of the
        # purchase pool (the index lists each face as its own card).
        owned_or_used_names |= {f for c in owned_view for f in _dfc_faces(c["name"])}
        cards = gameplay
        if not has_gap and pools_out is None:   # only swaps for slot fillers, and those are all cards EDHREC lists: skip the rest
            cards = {n: gameplay[n] for n in set(edhrec_tracked_names) | set(reason_by_name) if n in gameplay}
        full_pool = full_card_pool_gameplay_view(cards, owned_or_used_names)
        unowned_candidates = _filter_candidates(
            wip_entries, full_pool, deck_format, target_format, commander_color_identity,
            intended_bracket, excluded_set_codes, excluded_card_names,
        )
        unowned_candidates = _without_pair_completers(unowned_candidates, barred_pairs)
        for c in unowned_candidates:
            unowned_by_role.setdefault(role_of(c["name"], c["category"]), []).append(c)
        if fit_weights and fit_thresholds:
            for pool in unowned_by_role.values():
                for c in pool:
                    nm = normalize_name(c["name"])
                    if nm not in fit_tier:
                        score, shared = _fit_score(nm, fit_weights, fit_groups)
                        t = 0 if score <= 0 else 1 + (score >= fit_thresholds[0]) + (score >= fit_thresholds[1])
                        if t:
                            fit_tier[nm] = t
                            fit_why[nm] = ", ".join(plain_tag(l) for l in (tag_labels.get(x, x) for x in shared) if not is_noise(l))
        for role, pool in unowned_by_role.items():
            pool.sort(key=rank_key)
    if gameplay and has_gap:
        for role, need in shortfall.items():
            pool = unowned_by_role.get(role) or []
            i = 0
            taken = 0
            while taken < need and i < len(pool) and len(ordered) + len(unowned_picks) < max_suggestions:
                candidate = pool[i]
                i += 1
                is_gc = normalize_name(candidate["name"]) in game_changers
                is_fast = _fast_mana_game_changer(candidate["name"], game_changers)
                if gc_cap is not None and is_gc and (running_gc_count >= gc_cap or (is_fast and running_fast_count >= fast_cap)):
                    continue
                if pair_guard.blocked(candidate):
                    continue
                if wipe_cap is not None and running_wipe_count >= wipe_cap and is_own_board_wipe(candidate):
                    continue
                if big_cap is not None and running_big_count >= big_cap and _is_big(candidate):
                    continue
                pair_guard.took(candidate)
                unowned_picks.append((candidate, role))
                taken += 1
                if is_gc:
                    running_gc_count += 1
                    running_fast_count += is_fast
                if is_own_board_wipe(candidate):
                    running_wipe_count += 1
                if _is_big(candidate):
                    running_big_count += 1

    prices = price_lists
    if prices is None:
        prices = prices_data_in_index() if (unowned_picks or (unowned_by_role and (pools_out is not None or may_buy_over_filler))) else {}

    def _cheapest_price(nm: str, card: dict | None = None) -> tuple[float, str] | tuple[None, None]:
        """(price, purchase_url) for the cheapest listed nonfoil (falling
        back to foil), cheapest-store-first per prices_data_in_index's own
        convention -- a real, user-caught gap: a bare price with no link
        to actually buy the card isn't a purchase suggestion, just a
        number."""
        pr = None if cheapest_buy else (card or {}).get("print")
        if pr is not None:  # price and link the exact printing in the picture, not the cheapest printing of any set
            offer = pictured_offer(pr)
            return (offer[1], offer[2]) if offer else (None, None)
        entry = prices.get(nm) or {}
        for finish in ("nonfoil", "foil"):
            offer = best_offer(entry, finish)  # cheapest among the stores picked on the Decks page
            if offer:
                return offer[1], offer[2]
        return None, None

    def suggestion_basis(nm: str) -> str:
        """Why this card was picked: "combo" (completes a real combo),
        "synergy" (meaningful EDHREC synergy with this commander), "theme"
        (fits the commander's/deck's theme), "edhrec" (EDHREC lists it with
        this commander but with no distinctive synergy), "staple" (among the
        most played cards in Commander), "filler" (none of
        the above -- chosen purely to fill a slot, ranked by overall
        popularity), or "other" when EDHREC has no data for the commander at
        all, in which case nothing can fairly be called filler."""
        if nm in reason_by_name:
            return "combo"
        if synergy_by_name.get(nm, 0.0) >= _MEANINGFUL_SYNERGY:
            return "synergy"
        if nm in theme_reason_by_name:
            return "theme"
        if nm in edhrec_tracked_names:
            return "edhrec"
        if not (deck_format == "commander" and edhrec_tracked_names):
            return "other"
        return "staple" if is_common_staple((gameplay or {}).get(nm) or owned_by_name.get(nm)) else "filler"

    def make_suggestion(c: dict, role: str, owned: bool) -> dict:
        nm = normalize_name(c["name"])
        synergy_reason = _synergy_reason(synergy_by_name.get(nm), (edhrec_view["deck_type"] or {}).get("value"))
        basis = "basic" if _is_basic_land_card(c) else suggestion_basis(nm)
        out = {
            "name": c["name"],
            "scryfall_id": c["scryfall_id"],
            "category": c["category"],
            "type_line": c["type_line"],
            "color_identity": c["color_identity"],
            "cmc": c["cmc"],
            "mana_cost": c["mana_cost"],
            "set_code": c["set_code"],
            "collector_number": c["collector_number"],
            "layout": c.get("layout") or "",
            "owned": owned,
            "role": role,
            "game_changer": nm in game_changers,
            "basis": basis,
        }
        if owned:
            fallback_reason = f"fills out {role}" if deck_format == "commander" else f"fills out {c['category']}"
            rank = c.get("edhrec_rank")
            if basis == "filler":
                fallback_reason = f"not on EDHREC's list for your commander's decks; picked to fill {role}" + (f" (overall popularity #{rank})" if rank else "")
                if fit_why.get(nm):
                    fallback_reason += f"; shares {fit_why[nm]} with your picks"
            elif basis == "staple":
                fallback_reason = f"a Commander staple (#{rank} most played); fills out {role}"
            elif basis == "edhrec":
                fallback_reason = f"played in EDHREC decks for this commander (no distinctive synergy); fills out {role}"
            out["reason"] = reason_by_name.get(nm) or synergy_reason or theme_reason_by_name.get(nm) or fallback_reason
        else:
            price, price_url = _cheapest_price(nm, c)
            out["reason"] = reason_by_name.get(nm) or synergy_reason or f"not owned -- would fill out {role}"
            out["price"] = price
            out["price_url"] = price_url
            out["price_set"] = ((c.get("print") or {}).get("set") or None) if price_url else None
            # Whether there's any real-world evidence behind this purchase
            # (EDHREC tracks it for this commander, or it completes a combo)
            # vs. it only being next in line when a role came up short. A
            # guided UI shouldn't pre-select the latter -- real, user-caught
            # smell: "Artist Alley", a Plane, got suggested purely as filler.
            out["supported"] = nm in edhrec_tracked_names or nm in reason_by_name
            if nm in instead_of:
                out["instead_of"] = instead_of[nm]
                why = reason_by_name.get(nm) or synergy_reason or "played in EDHREC decks for this commander"
                out["reason"] = f"{why}; to buy instead of {instead_of[nm]}, a slot filler"
        return out

    # Safety net: never hand back more cards than the library has room for. If
    # any path above still overshoots, drop the last-ranked non-combo pick from
    # whichever role is furthest over its own need.
    def _total_cards() -> int:
        return (
            sum(copy_counts.get(normalize_name(c["name"]), 1) for c in ordered)
            + sum(n for _, n in basic_picks) + len(unowned_picks)
        )
    protected_ids = {id(c) for c in combo_first}
    guard = 0
    while deck_format == "commander" and _total_cards() > remaining and guard < 50:
        guard += 1
        placed_now: dict[str, int] = {}
        for c in ordered:
            r = role_of(c["name"], c["category"])
            placed_now[r] = placed_now.get(r, 0) + copy_counts.get(normalize_name(c["name"]), 1)
        placed_now["Lands"] = placed_now.get("Lands", 0) + sum(n for _, n in basic_picks)
        for _c, r in unowned_picks:
            placed_now[r] = placed_now.get(r, 0) + 1
        over_role = max(role_needed, key=lambda r: placed_now.get(r, 0) - role_needed.get(r, 0))
        if over_role == "Lands" and basic_picks:
            card, n = basic_picks[-1]
            basic_picks[-1:] = [(card, n - 1)] if n > 1 else []
            continue
        if unowned_picks and any(r == over_role for _c, r in unowned_picks):
            idx = max(i for i, (_c, r) in enumerate(unowned_picks) if r == over_role)
            unowned_picks.pop(idx)
            continue
        victims = [c for c in ordered if id(c) not in protected_ids and role_of(c["name"], c["category"]) == over_role]
        if not victims:
            break
        ordered.remove(victims[-1])

    # With a price limit on, a cheap card to buy that is played with this commander beats a card of yours that is only filling
    # a slot. Same role, so the deck keeps its shape; the weakest fillers go first and get the best buys last in line.
    instead_of: dict[str, str] = {}
    if may_buy_over_filler:
        words = _deck_words([(c.get("type_line"), 1) for c in ordered] + [(e.type_line, e.quantity) for e in wip_entries])
        taken = {normalize_name(c["name"]) for c, _role in unowned_picks}
        for old in [c for c in ordered if suggestion_basis(normalize_name(c["name"])) == "filler" and not _is_basic_land_card(c)]:
            role = role_of(old["name"], old["category"])
            wipes = running_wipe_count - is_own_board_wipe(old)
            bigs = running_big_count - _is_big(old)
            made, tapped = _reliable_land(old, words) if role == "Lands" else (set(), False)
            for new in unowned_by_role.get(role) or []:
                nm = normalize_name(new["name"])
                if nm in taken or (nm not in edhrec_tracked_names and nm not in reason_by_name):
                    continue
                price = _cheapest_price(nm, new)[0]
                if price is None or price > buy_over_filler:
                    continue
                is_gc = nm in game_changers
                is_fast = _fast_mana_game_changer(new["name"], game_changers)
                if gc_cap is not None and is_gc and (running_gc_count >= gc_cap or (is_fast and running_fast_count >= fast_cap)):
                    continue
                if pair_guard.blocked(new):
                    continue
                if wipe_cap is not None and wipes >= wipe_cap and is_own_board_wipe(new):
                    continue
                if big_cap is not None and bigs >= big_cap and _is_big(new):
                    continue
                if role == "Lands":   # a land never gives up a color of the one it replaces, or starts entering tapped
                    new_made, new_tapped = _reliable_land(new, words)
                    if not (made & deck_colors) <= new_made or (new_tapped and not tapped):
                        continue
                pair_guard.took(new)
                taken.add(nm)
                instead_of[nm] = old["name"]
                unowned_picks.append((new, role))
                ordered.remove(old)
                running_gc_count += is_gc
                running_fast_count += bool(is_gc and is_fast)
                running_wipe_count = wipes + is_own_board_wipe(new)
                running_big_count = bigs + _is_big(new)
                break

    suggestions = [make_suggestion(c, role_of(c["name"], c["category"]), True) for c in ordered]
    for sg in suggestions:
        n = copy_counts.get(normalize_name(sg["name"]), 1)
        if n > 1:
            sg["quantity"] = n
            sg["reason"] += f" -- {n} copies (this card allows more than one)"
    for c, n in basic_picks:
        col = next(col for col, b in basics_by_color.items() if b is c)
        sg = make_suggestion(c, "Lands", True)
        sg.update(
            quantity=n, basis="basic", owned_quantity=basics_available.get(col, 0),
            reason=f"{n} basic {c['name']} to cover your {_COLOR_NAME[col]} mana ({pips_by_color.get(col, 0):g} {_COLOR_NAME[col]} pips in the deck)",
        )
        suggestions.append(sg)
    if wastes_pick:
        c, n = wastes_pick
        sg = make_suggestion(c, "Lands", True)
        sg.update(quantity=n, basis="basic", owned_quantity=wastes_avail, reason=f"{n} Wastes: the basic land for a colorless commander")
        suggestions.append(sg)
    suggestions += [make_suggestion(c, role, False) for c, role in unowned_picks]

    if pools_out is not None:
        picked_names = {normalize_name(s["name"]) for s in suggestions}
        # current_role_counts includes the commander entry itself (it's in
        # wip_entries), but role targets are LIBRARY-only -- a commander
        # shouldn't count toward "cards you already have" for its role, or
        # a step opens reading "27 selected / 26 needed" before the user
        # has touched anything.
        commander_role = role_of(commander_entry.name, categorize(commander_entry.type_line)) if commander_entry else None
        steps = []
        for role in role_targets:
            have = current_role_counts.get(role, 0)
            role_picks = [s for s in suggestions if s["role"] == role and s.get("basis") != "basic"]
            alt_pool = list(role_candidates.get(role) or []) + (dropped_lands if role == "Lands" else []) + too_obscure.get(role, [])
            owned_alts = [
                make_suggestion(c, role, True)
                for c in alt_pool
                if normalize_name(c["name"]) not in picked_names
            ][:(120 if role == "Lands" else alternates_per_role)]  # a land collection runs deep (Nykthos sat at #57 of 85)
            # Only cards EDHREC tracks for this commander: with no real-
            # world signal at all, rank_key's last tiebreak is alphabetical,
            # which across the whole ~35k-card pool would surface junk.
            unowned_alts = []
            if edhrec_tracked_names:
                tracked_pool = [
                    c for c in (unowned_by_role.get(role) or [])
                    if normalize_name(c["name"]) in edhrec_tracked_names and normalize_name(c["name"]) not in picked_names
                ]
                # The first `unowned_alternates_per_role` are always offered;
                # up to `unowned_alternates_extra` more only if they have real
                # EDHREC synergy (or complete a combo) -- Draw/Interaction
                # run out of good buys well before 20, and padding them with
                # noise-level or negative-synergy cards helps nobody.
                head = tracked_pool[:unowned_alternates_per_role]
                extra = [
                    c for c in tracked_pool[unowned_alternates_per_role:]
                    if synergy_by_name.get(normalize_name(c["name"]), 0.0) >= _MEANINGFUL_SYNERGY
                    or normalize_name(c["name"]) in reason_by_name
                ][:unowned_alternates_extra]
                unowned_alts = [make_suggestion(c, role, False) for c in head + extra]
            step = {
                "role": role,
                "have": have,
                "needed": max(0, role_targets.get(role, 0) - have),
                "target": role_targets.get(role, 0),
                "picks": role_picks,
                "alternates": owned_alts,
                "unowned_alternates": unowned_alts,
            }
            if role == "Draw" and draw_note:
                step["note"] = draw_note
            if role == "Synergy" and big_blocked and big_cap is not None:
                step["note"] = (
                    f"Top-end limit: this build is capped at {big_cap} cards costing 6+ mana (real decks average about {round(_avg_big)}; "
                    f"most guides say 3-5), so {big_blocked} more big card{'s' if big_blocked != 1 else ''} were skipped -- they're still in the options below. Discounted or cheated cards (delve, cost reduction, warp) don't count."
                )
            if role == "Lands" and basics_by_color:
                suggested = {s["name"]: s["quantity"] for s in suggestions if s.get("basis") == "basic"}
                step["basics"] = [
                    {
                        "name": b["name"], "color": col, "scryfall_id": b["scryfall_id"], "category": b["category"],
                        "type_line": b["type_line"], "color_identity": b["color_identity"], "cmc": b["cmc"], "mana_cost": b["mana_cost"],
                        "set_code": b["set_code"], "collector_number": b["collector_number"],
                        "owned_quantity": basics_available.get(col, 0), "quantity": suggested.get(b["name"], 0),
                        "pips": round(pips_by_color.get(col, 0.0), 1),
                    }
                    for col, b in sorted(basics_by_color.items())
                ]
            steps.append(step)
        pools_out["steps"] = steps
        pools_out["gc_cap"] = gc_cap
        # Game Changers already in the deck count against the cap too, so
        # a UI warning on the picks can't be accurate without this.
        pools_out["gc_existing"] = sum(e.quantity for e in wip_entries if normalize_name(e.name) in game_changers)
    return suggestions


def optimize_builder_combos(
    wip_entries: list[CardEntry],
    owned_view: list[dict],
    deck_format: str,
    target_format: str | None,
    commander_color_identity: list[str] | None,
    intended_bracket: str | None = None,
    excluded_set_codes: set[str] | None = None,
    excluded_card_names: set[str] | None = None,
    edhrec_theme: str | None = None,
) -> list[dict]:
    """Second-pass optimizer for a deck that's already built (typically to
    its full target size). suggest_builder_cards()'s own combo-completion
    carve-out only ever sees combos as they stand at the *start* of one
    Suggest call -- so a combo piece added in that very same call (e.g.
    the common "Add All" single-batch flow) is invisible to it, and a
    deck already sitting at its target size never calls it again at all
    (suggest_builder_cards returns [] immediately once nothing's left to
    fill). This looks for real, owned, one-card-away combos in the
    *finished* deck and proposes concrete swaps instead: add the missing
    card, cut the lowest-priority card sharing its role.

    Commander Spellbook's own "almost included" results are always
    exactly one card away (verified directly against the live API, not
    assumed from its name) -- find_deck_combos() already relies on this,
    and so does this function: a combo missing 2+ owned cards just won't
    appear here, since there's no single-card swap that completes it.

    A candidate "cut" card is only ever pulled from the SAME role as the
    card being added, and is never a Game Changer, never itself a piece
    of any other included/almost-included combo, and never the deck's
    own theme match -- so a swap can never bump something that already
    earned its slot deliberately. If a combo's role has no safe cut
    candidate, that combo is simply skipped this round rather than
    forcing a cross-role cut.

    Calling this again after applying some swaps can surface combos that
    weren't visible before -- e.g. a 3-card combo the deck had 1 of, 2
    missing, doesn't show up until some other swap happens to add one of
    its other pieces, at which point it's genuinely one away and this
    picks it up on the next call. That's not special-cased here; it just
    falls out of re-querying find_deck_combos() fresh each call.

    Return shape: [{"add": {...card fields...}, "remove": {...card
    fields...}, "produces": [...], "reason": "..."}, ...]. Never applied
    automatically -- same "the user picks, we don't touch the deck
    ourselves" pattern suggest_replacements already uses for its swap
    popup."""
    if deck_format != "commander" or not wip_entries:
        return []
    combos = find_deck_combos(wip_entries)
    if not combos:
        return []
    # Real, user-caught bug: a combo needing a generic template slot (e.g.
    # "Permanent Castable for {C}") in ADDITION to its named cards isn't
    # genuinely "one card away" just because only one *named* card is
    # missing -- the template slot is a real, separate card the deck may
    # or may not actually have. Confirmed concretely, not assumed: for a
    # real Hullbreaker Horror + Sol Ring proposal, the only card in the
    # whole 99 that satisfied "Permanent Castable for {C}" was Sol Ring
    # itself -- which can't count twice, since the combo needs it on the
    # battlefield at the same time a *different* card is cast from hand.
    # There's no general, reliable way to evaluate an arbitrary Scryfall-
    # style template against this app's own card data (that's a real
    # query-language interpreter, not a lookup), so rather than propose
    # something that might quietly still be missing a piece, combos with
    # any such requirement are excluded from Optimize entirely -- only
    # combos that are genuinely complete with named cards alone (no
    # `requires`) get proposed as a clean, trustworthy swap.
    almost = [
        c for c in (combos.get("almost_included") or [])
        if len(c.get("missing") or []) == 1 and not c.get("requires") and not _bars_pair_combo(c, intended_bracket)
    ]
    if not almost:
        return []

    candidates = _filter_candidates(wip_entries, owned_view, deck_format, target_format, commander_color_identity, intended_bracket, excluded_set_codes, excluded_card_names)
    candidates_by_name = {normalize_name(c["name"]): c for c in candidates}

    budget_alt = budget_alt_data_in_index()
    tag_by_name = budget_alt.get("tag_by_name") or {}
    tag_labels = budget_alt.get("tag_labels") or {}
    role_members = _role_member_names(budget_alt.get("groups") or {}, tag_labels)
    game_changers = game_changers_in_index()

    # Same real per-commander EDHREC synergy data suggest_builder_cards/
    # suggest_replacements use -- here it picks which card to CUT, not add:
    # among several same-role candidates safe to cut, prefer cutting the
    # one EDHREC says is least synergistic with this exact commander,
    # rather than an arbitrary alphabetical pick.
    synergy_by_name: dict[str, float] = {}
    commander_entry = next((e for e in wip_entries if e.section == "commander"), None)
    if commander_entry:
        for nm, info in edhrec_commander_view(commander_entry.name, edhrec_theme)["synergy_data"].items():
            synergy_by_name[nm] = info["synergy"]

    def role_of(name: str, category: str) -> str:
        return _card_role(name, category, role_members)

    # Cards to protect from ever being cut: any combo piece already
    # contributing to an included combo or to any almost-included combo
    # (cutting one would either break a real combo or destroy a *different*
    # one-away opportunity), and the commander's own theme tag / anything
    # sharing a 2+-represented tag in the deck (the same organic-theme
    # signal suggest_builder_cards uses, just read in reverse here).
    protected_names: set[str] = set()
    for combo in combos.get("included") or []:
        protected_names.update(normalize_name(n) for n in combo.get("uses") or [])
    for combo in combos.get("almost_included") or []:
        protected_names.update(normalize_name(n) for n in combo.get("uses") or [])
    wip_tag_counts: dict[str, int] = {}
    commander_tag_id = None
    for e in wip_entries:
        tag_id = tag_by_name.get(normalize_name(e.name))
        if not tag_id:
            continue
        if e.section == "commander":
            commander_tag_id = tag_id
        else:
            wip_tag_counts[tag_id] = wip_tag_counts.get(tag_id, 0) + e.quantity
    theme_tags = {tag_id for tag_id, n in wip_tag_counts.items() if n >= 2}
    if commander_tag_id:
        theme_tags.add(commander_tag_id)
    for e in wip_entries:
        if e.section == "commander":
            continue
        tag_id = tag_by_name.get(normalize_name(e.name))
        if tag_id in theme_tags:
            protected_names.add(normalize_name(e.name))

    used_add_names: set[str] = set()
    used_remove_names: set[str] = set()
    proposals = []
    pair_guard = _PairGuard(wip_entries, intended_bracket)   # two proposals must not add both halves of a two-card combo
    for combo in almost:
        missing_name = combo["missing"][0]
        nm = normalize_name(missing_name)
        if nm in used_add_names:
            continue
        add_card = candidates_by_name.get(nm)
        if not add_card:
            continue  # not owned, not legal, or wrong colors -- nothing to propose
        if pair_guard.blocked(add_card):
            continue
        add_role = role_of(add_card["name"], add_card["category"])
        cut_pool = sorted(
            (
                e for e in wip_entries
                if e.section != "commander"
                and normalize_name(e.name) not in used_remove_names
                and normalize_name(e.name) not in protected_names
                and normalize_name(e.name) not in game_changers
                and role_of(e.name, categorize(e.type_line)) == add_role
            ),
            key=lambda e: (synergy_by_name.get(normalize_name(e.name), 0.0), e.name),
        )
        if not cut_pool:
            continue  # no safe filler to cut in this role -- skip, don't force a cross-role cut
        cut = cut_pool[0]
        used_add_names.add(nm)
        pair_guard.took(add_card)
        used_remove_names.add(normalize_name(cut.name))
        proposals.append({
            "add": {
                "name": add_card["name"], "scryfall_id": add_card["scryfall_id"], "category": add_card["category"],
                "type_line": add_card["type_line"], "color_identity": add_card["color_identity"],
                "cmc": add_card["cmc"], "mana_cost": add_card["mana_cost"],
                "set_code": add_card["set_code"], "collector_number": add_card["collector_number"],
            },
            "remove": {"name": cut.name, "scryfall_id": cut.scryfall_id, "category": categorize(cut.type_line)},
            "produces": combo.get("produces") or [],
            # `almost` (above) already excludes any combo with a `requires`
            # template slot, so every proposal reaching this point is a
            # clean, fully-named-cards combo -- naming just the uses is
            # accurate here, not an oversimplification.
            "reason": f"completes a combo with {', '.join(combo['uses'][:2])}",
            "url": combo.get("url"),
        })
    return proposals
