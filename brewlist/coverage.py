"""Which parts of each card in your collection the goldfish reads.

The Turn Clock and the mana table are rule-based: every card is read by patterns, and nothing is learned. So "has the
model been trained on this card" means: does each line of its rules text change what the simulation does with the card?
This module asks that of every card, line by line, the way `turn_clock._unread_lines` does for a commander:

  take the card the simulations are built from (`turn_clock._prepare`), take one line of its text away, build the card
  again. If nothing changed, that line is not read.

A line gets one of these marks:
  read         removing it changes the card the simulations play with
  ignored      can't matter in a goldfish: keywords like flying or ward, or opponent-only interaction (counter, destroy
               target creature), because the opponents never hold or cast anything
  partial      read, but a condition, count or limit in it is ignored (phase-rs's "swallowed clause"): taking the clause away
               leaves the card the same, so the simulation plays the ability as if it always happened
  unread       the simulation plays as if it weren't printed
  (a "read" line is also played: `seen` says whether taking it away changes any of the probe games, see Reader.plays)

A card is then:
  verified     every line read or ignored, and a test or the catalog names the card
  read         every line read or ignored, but nothing names the card, so the reading was never checked against it
  unseen       every line read, but at least one never changed a probe game: a condition the probe can't meet, or a field
               the game doesn't use. Worth a look, not a gap
  gaps         at least one unread or partial line

"Read" means a pattern matched and changed the card, not that the whole sentence was followed (the catalog's "Known gaps"
list those). A back face or second half is checked too. Results go to data/coverage.json and data/coverage.md, never into the
repository: they list your collection.

  python3 -m brewlist.coverage             audit the collection (only what changed since the last run)
  python3 -m brewlist.coverage --new       just the cards added or changed since the last audit
  python3 -m brewlist.coverage --card "Cloud Key" "Land Tax"   one card, line by line
  python3 -m brewlist.coverage --measure   play every read card against a plain one and list the extremes (data/coverage_play.json)
  python3 -m brewlist.coverage --review [N]  the next N cards to check, with what the simulation does for each line
  python3 -m brewlist.coverage --flag NAME "what is wrong" | --flag-file FILE | --unflag NAME...  record a misreading found in review
  python3 -m brewlist.coverage --accept NAME... | @FILE  record that these cards' readings were checked against their text
  python3 -m brewlist.coverage --odd       the read cards whose play stands out from a plain card, with their text, to check by hand
  python3 -m brewlist.coverage --skipped   the lines skipped on purpose, grouped by reason
  python3 -m brewlist.coverage --gaps      the unread lines grouped into families, biggest first
  python3 -m brewlist.coverage --all       rebuild everything
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager

from . import brewlist_core as core
from . import duel, mana_sim
from . import turn_clock as clock
from .deck_builder import brew_to_card_entries

# the probe deck's plain creatures (power, toughness, copies): colorless, so any card can sit beside them
_FILLERS = {"Juggernaut": ("5", "3", 4), "Phyrexian Hulk": ("5", "4", 4)}
# a plain creature of each color (power, toughness), so a pain land has a colored pip to pay
_COLORED = {"W": ("Savannah Lions", "2", "1"), "U": ("Merfolk of the Pearl Trident", "1", "1"), "B": ("Drudge Skeletons", "1", "1"),
            "R": ("Raging Goblin", "1", "1"), "G": ("Grizzly Bears", "2", "2")}
# a cheap legendary creature in each color, so mana only for legendary spells (Delighted Halfling) has something to pay for
_LEGENDS = {"W": ("Isamaru, Hound of Konda", "2", "2"), "U": ("Caelorna, Coral Tyrant", "1", "1"), "B": ("Kalakscion, Hunger Tyrant", "1", "1"),
            "R": ("Tyrox, Saurid Tyrant", "1", "1"), "G": ("Yisan, the Wanderer Bard", "1", "1")}
_CHEAP = {"Bonesplitter": 3}  # one-mana noncreature spells, so tempo and prowess have something to show
_BASICS = {"W": "Plains", "U": "Island", "B": "Swamp", "R": "Mountain", "G": "Forest"}
PROBE_GAMES = 30
PROBE_TURNS = 10

DATA_FILE = "coverage.json"
REPORT_FILE = "coverage.md"
HERE = os.path.dirname(os.path.abspath(__file__))

# lines that change nothing because the opponents never hold, cast or block anything the goldfish follows
_INTERACTION = [
    re.compile(r"^counter target\b"),
    re.compile(r"^you draw a card at the beginning of the next turn's upkeep\.?$"),  # Arcane Denial: the other half of a counterspell
    re.compile(r"^(?:destroy|exile) (?:up to \w+ )?target (?:nonland |nontoken |tapped |attacking |nonartifact |noncreature )*"
               r"(?:creature|permanent|artifact|enchantment|planeswalker|land|nonland permanent)\b"),
    re.compile(r"^(?:return|put) target (?:nonland )?(?:creature|permanent) [^.]*(?:to its owner's hand|on top of|into its owner's library)"),
    re.compile(r"^target creature gets -\d+/-\d+"),
    re.compile(r"^tap target (?:creature|artifact|permanent)\b"),
    re.compile(r"^(?:target|each) (?:player|opponent) sacrifices\b"),
    re.compile(r"^(?:return|put) (?:one or two |up to \w+ |two )?target (?:nonland )?(?:creatures?|permanents?|nontoken creature)(?! you (?:control|own))(?: and/or enchantments?)? [^.]*(?:to (?:its|their) owners?'? ?s?'? hands?|on (?:top|the bottom) of)"),
    re.compile(r"^target creature's owner (?:shuffles it into their library|puts it on their choice of the top or bottom of their library)\.?$"),
    re.compile(r"^destroy target (?:blocked creature|creature with a [+-]\d/[+-]\d counter on it|permanent that's one or more colors)\.?$"),
    re.compile(r"^tap (?:one or two |up to \w+ |x )?target (?:untapped )?(?:creatures?|nonland permanents?|artifact|permanent|artifact, creature, or land)(?! you control)\.?$"),
    re.compile(r"^target player can't cast spells this turn\.(?: if ~ was kicked, creatures can't attack this turn\.)?$"),
    re.compile(r"^~ deals (?:\d+|x|damage)[^.]*?(?: damage)?(?: equal to [^.]*?)? to (?:target|each) (?:attacking or blocking |blocked |black or green |non-\w+ )?creatures?(?: or planeswalker)?\b(?:(?! any target)[^.])*\.?(?: if (?:that|it)[^.]*\.)?$"),
]
# a mode or sentence about something other than the player's own game that a goldfish deck never picks
_NEVER_PICKED_RE = re.compile(r"^(?:destroy|exile) all (?:battles|planeswalkers|artifacts|enchantments|graveyards)\.?$|^each opponent loses all counters\.?$|^exile (?:target card from a graveyard|target player's graveyard|up to two target cards from a single graveyard)\.?$|^(?:\{[^}]+\})+: put target card from (?:a|your) graveyard on the bottom of (?:its owner's|your) library\.(?: activate only as a sorcery\.)?$")
_PLAIN_KEYWORD_RE = re.compile(r"^(?:changeling|split second|wither|(?:flying; trample; )?rampage \d+)\.?$")
_NAME_CHOICE_RE = re.compile(r"^as ~ enters, (?:look at an opponent's hand, then )?choose (?:a nonland card name|any card name)\.?$")
_FORCED_RE = re.compile(r"^~ (?:attacks each combat if able|must be blocked if able|can block an additional creature each combat(?: as long as you're the monarch)?)\.?$")


def code_version() -> str:
    """A hash of the code that does the reading, so a change to it re-audits every card."""
    sha = hashlib.sha1()
    for name in ("turn_clock.py", "mana_sim.py", "coverage.py", "deck_builder.py"):
        with open(os.path.join(HERE, name), "rb") as f:
            sha.update(f.read())
    return sha.hexdigest()[:12]


def sim_version() -> str:
    """A hash of the simulation code alone (not this module's audit and panel code): a play measurement stays good until the game changes."""
    sha = hashlib.sha1()
    for name in ("turn_clock.py", "mana_sim.py", "deck_builder.py"):
        with open(os.path.join(HERE, name), "rb") as f:
            sha.update(f.read())
    return sha.hexdigest()[:12]


def _plain(value):
    """A reading as JSON-able data, empty parts dropped, so only a real change shows."""
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0])) if v not in (None, 0, False, "", [], {}, set())}
    if isinstance(value, (set, frozenset)):
        return sorted(_plain(v) for v in value)
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


class _TagsWithout:
    """The tag index with one card's tags missing: a tutor's tags belong to its name, so a probe that takes the search away has to take them too."""

    def __init__(self, base, key: str):
        self.base, self.key = base, key

    def get(self, name, default=None):
        return default if name == self.key else self.base.get(name, default)


class Reader:
    """Builds a card the way the simulations do, from text we can change, without the per-call cost of the real lookups."""

    def __init__(self, stats: dict):
        self.index = core.gameplay_data_in_index()
        self.budget_alt = clock.budget_alt_data_in_index()
        self.tags = clock._card_tag_index(self.budget_alt["groups"])
        self.stats = stats

    @contextmanager
    def patched(self, name: str, info: dict):
        saved = (clock.gameplay_data_in_index, clock.budget_alt_data_in_index, clock._card_tag_index, clock.ensure_card_stats)
        key = core.normalize_name(name)
        clock.gameplay_data_in_index = lambda: {**self.index, key: info}
        clock.budget_alt_data_in_index = lambda: self.budget_alt
        tags_by_name, labels = self.tags
        if "search your library" not in (info.get("oracle_text") or "").lower():  # without its search it is no tutor, whatever its name is tagged
            tags_by_name = _TagsWithout(tags_by_name, key)
        clock._card_tag_index = lambda groups: (tags_by_name, labels)
        clock.ensure_card_stats = lambda names, *a, **k: self.stats
        try:
            yield
        finally:
            (clock.gameplay_data_in_index, clock.budget_alt_data_in_index, clock._card_tag_index, clock.ensure_card_stats) = saved

    def plays(self, name: str, info: dict, text: str):
        """What a probe deck does when this card reads `text`: a signature per seed, or "error". The deck is four of the card,
        basic lands of its colors and plain creatures, so a line that matters in an ordinary game shows up as a difference."""
        colors = [c for c in "WUBRG" if c in (info.get("color_identity") or []) or c in (info.get("mana_cost") or "")] or ["R"]
        cards = [{"name": name, "quantity": 4, "type_line": info.get("type_line") or "", "color_identity": info.get("color_identity") or [],
                  "mana_cost": info.get("mana_cost"), "cmc": info.get("cmc")}]
        each = 16 // len(colors)
        for c in colors:
            land = _BASICS[c]
            cards.append({"name": land, "quantity": each, "type_line": "Basic Land \u2014 " + land, "color_identity": [c], "mana_cost": None, "cmc": 0})
        for filler, (_, _, qty) in _FILLERS.items():
            cards.append({"name": filler, "quantity": qty, "type_line": "Artifact Creature", "color_identity": [], "mana_cost": self.index[core.normalize_name(filler)].get("mana_cost"),
                          "cmc": self.index[core.normalize_name(filler)].get("cmc")})
        extra_stats = {}
        for col in colors:
            name_c, pw, tg = _COLORED[col]
            got = self.index[core.normalize_name(name_c)]
            cards.append({"name": name_c, "quantity": 4, "type_line": got["type_line"], "color_identity": [col], "mana_cost": got["mana_cost"], "cmc": got["cmc"]})
            extra_stats[core.normalize_name(name_c)] = {"p": pw, "t": tg}
        legend_color = next((c for c in "WUBRG" if c not in colors), colors[0])  # one the lands can't make: only an any-color source pays it
        legend_name, lp, lt = _LEGENDS[legend_color]
        got = self.index[core.normalize_name(legend_name)]
        cards.append({"name": legend_name, "quantity": 3, "type_line": got["type_line"], "color_identity": [legend_color], "mana_cost": got["mana_cost"], "cmc": got["cmc"]})
        extra_stats[core.normalize_name(legend_name)] = {"p": lp, "t": lt}
        for cheap, qty in _CHEAP.items():
            got = self.index[core.normalize_name(cheap)]
            cards.append({"name": cheap, "quantity": qty, "type_line": got.get("type_line") or "Artifact", "color_identity": [], "mana_cost": got.get("mana_cost"), "cmc": got.get("cmc")})
        entries = brew_to_card_entries({"format": "commander", "commander": None, "cards": cards})
        stats = {**self.stats, **extra_stats, **{core.normalize_name(f): {"p": p, "t": t} for f, (p, t, _) in _FILLERS.items()}}
        saved = (clock.ensure_card_stats, clock.TRACE, clock.MAX_TURN)
        with self.patched(name, {**info, "oracle_text": text}):
            clock.ensure_card_stats = lambda names, *a, **k: stats
            clock.TRACE, clock.MAX_TURN = True, PROBE_TURNS
            try:
                deck, commander, colors_, combos, _ = clock._prepare(entries, None)
                out = []
                for seed in range(PROBE_GAMES):
                    r = clock._play(deck, commander, colors_, combos, random.Random(seed), None)
                    out.append(_plain({k: r[k] for k in ("kill_turn", "cast", "damage", "board", "table_turn")}))
                return out
            except Exception:
                return "error"
            finally:
                clock.ensure_card_stats, clock.TRACE, clock.MAX_TURN = saved

    def card(self, entry, info: dict, text: str):
        """The card the simulations play with when its text reads `text` (None when the deck can't be built)."""
        with self.patched(entry.name, {**info, "oracle_text": text}):
            try:
                deck, commander, *_ = clock._prepare([entry], None)
            except Exception:  # a reading that fails is itself worth knowing about
                return "error"
        view = _plain((deck or [commander] or [None])[0])
        if isinstance(view, dict):  # fields that follow from the card's text, not from how a line was read
            view = {k: v for k, v in view.items() if k not in _HIDDEN_FIELDS}
        return view


def _entry(name: str, info: dict):
    card = {"name": name, "quantity": 1, "type_line": info.get("type_line") or "", "color_identity": info.get("color_identity") or [],
            "mana_cost": info.get("mana_cost"), "cmc": info.get("cmc")}
    entries = brew_to_card_entries({"format": "commander", "commander": None, "cards": [card]})
    return entries[0] if entries else None


def _normal(line: str, name: str) -> str:
    """A line with the card's name as ~ and numbers as N, to group the same wording on different cards."""
    plain = re.sub(r"\s*\([^)]*\)", "", line).strip()
    for alias in (name.split(" // ")[0], name.split(",")[0]):
        plain = re.sub(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", "~", plain, flags=re.I)  # whole words: "Ori" is not in "Storied"
    plain = re.sub(r"\bthis (?:creature|spell|artifact|enchantment|permanent|land)\b", "~", plain, flags=re.I)
    return plain


# a mode header or an Aura's "Enchant" line: what it does is on the lines under it or on the other lines
# the opponents never act in a goldfish game, and nothing attacks or targets the player: lines that wait for them or keep the player safe
_IDLE_RE = re.compile(
    r"^you may cast ~ as though it had flash\.(?: if you cast it any time a sorcery couldn't have been cast, the controller of the permanent it becomes sacrifices it at the beginning of the next cleanup step\.)?$"
    r"|^\[[^\]]+\]: destroy all non-zombie creatures\.?$"
    r"|^\{1\}, sacrifice ~: choose one \u2014$|^~ deals 2 damage to target creature\.?$|^destroy target colorless nonland permanent\.?$"
    r"|^exile all attacking creatures target player controls\. that player may search their library for that many basic land cards, put those cards onto the battlefield tapped, then shuffle\.?$"
    r"|^change the target of target spell or ability with a single target\.?$"
    r"|^if an opponent would draw a card except the first one they draw in each of their draw steps, instead that player skips that draw and you draw a card\.?$"
    r"|^whenever a player loses life, that player mills that many cards\.?$"
    r"|^\[[^\]]+\]: exile each permanent with mana value x or less that's one or more colors\.?$"
    r"|^\{2\}\{u\}\{u\}: return (?:~|\w+) to its owner's hand\.?$"
    r"|^when ~ enters, the owner of up to one other target nonland permanent puts it on their choice of the top or bottom of their library\.?$"
    r"|^whenever an opponent (?:casts a spell, if no mana was spent to cast it, counter that spell|sacrifices a nontoken permanent or discards a permanent card, you may put that card from a graveyard onto the battlefield under your control)\.?$"
    r"|^you can't lose the game and your opponents can't win the game\.?$|^creatures you control can't have -1/-1 counters put on them\.?$"
    r"|^\[[^\]]+\]: destroy all creatures with power (?:\d+) or greater\.?$"
    r"|^\{x\}\{[wubrg]\}: put target artifact or creature card with mana value x from an opponent's graveyard onto the battlefield tapped under your control\. then that player mills x cards\.?$"
    r"|^\{x\}: destroy each nonland permanent with mana value x whose controller was dealt combat damage by ~ this turn\. activate only once each turn\.?$"
    r"|^(?:[a-z' ]+ \u2014 )?\{1\}, \{t\}: target legendary creature gains menace until end of turn\. activate only as a sorcery\.?$"
    r"|^[a-z' ]+ \u2014 when ~ enters from a graveyard, exile up to one target nonland permanent\.?$", re.I)
_STRUCTURE_RE = re.compile(r"^(?:whenever you cast a spell, )?choose up to one (?:\u2014|—)$|^choose one\. if ~ was cast using teamwork, choose both instead\.?$|^(?:when ~ enters, )?choose (?:one|two|three|one or both|one or more|up to \w+)(?: or (?:both|more))? ?(?:\u2014|—)$|^enchant (?:creature|land|permanent|artifact)\b[^.]*$|^as ~ enters, choose (?:an? )?[a-z, ]*(?:type|color|artifact, creature)|^storied$")
# a plain mana ability, possibly with its life or damage price; a land that has one is read by the mana table
_MANA_LINE_RE = re.compile(r"^\{t\}(?:, pay \d+ life)?: add (?:\{[wubrgc]\}(?:,? (?:or )?)?|one mana of any color[^.]*)+\.?(?: ~ deals \d damage to you\.)?$")


# lines about the deck's construction or about what only you may see, which no game of goldfish can change
_PAPER_RE = re.compile(r"^a deck can have\b|^look at target player's hand\.?$|^you may look at the top card of your library any time\b|^devoid$|^spells your opponents cast that target ~ cost an additional \d+ life to cast\.?$|^your [^.]* life total (?:is|can't)\b.*never\b")
# something done to an opponent's permanent or hand, or an Aura that does it: the opponents hold and cast nothing the goldfish follows
_OPPONENT_THING_RE = re.compile(
    r"^(?:i|ii|iii|iv) \u2014 tap up to (?:one|two|three) target creatures\. put a stun counter on each of them\.?$"
    r"|^return all attacking creatures to their owner's hand\.?$"
    r"|^corrupted \u2014 as long as an opponent has three or more poison counters, creatures you control with toxic have lifelink\.?$"
    r"|^\[[^\]]+\]: for each opponent, return up to one target [^.]*? that player controls to its owner's hand\.?$"
    r"|^\[[^\]]+\]: (?:~|\w+) deals \d+ damage to each creature except for tokens you control\.?$"
    r"|^when ~ enters, destroy all tapped creatures your opponents control\. you gain 1 life for each creature destroyed this way\.?$"
    r"|^whenever you cycle or discard another card, put a -1/-1 counter on each creature your opponents control\.?$"
    r"|^(?:when ~ enters, )?(?:exile|tap|detain|destroy|return|bounce) (?:up to (?:one|two|three) )?(?:other )?target [^.]*?\b(?:an opponent|opponents|you don't|target opponent|target player) controls?\b"
    r"|^(?:when ~ enters, )?(?:~|it) deals \d+ damage to (?:up to one )?target (?:creature|planeswalker|battle) an opponent controls"
    r"|^\u2022? ?target creature you control fights target creature an opponent controls"
    r"|^when ~ enters, target (?:player|opponent) sacrifices\b|^when ~ enters, each opponent discards\b|^target opponent reveals their hand\b|^target opponent discards\b"
    r"|^when ~ enters, target creature an opponent controls gets -\d+/-\d+"
    r"|^when ~ enters, target opponent (?:reveals their hand\.|discards two cards\.|exiles a card from their hand\.|may have you [^.]*\.)"
    r"|^whenever you cast [^,]+, target (?:player|opponent) mills (?:\w+) cards\.?$"
    r"|^when (?:you cast )?~(?: enters)?, target (?:player|opponent) (?:mills (?:\w+) cards|exiles the top half of their library, rounded up)\.?$"
    r"|^whenever ~ deals combat damage to a player, (?:that player (?:exiles the top card of their library|mills that many cards|discards a card at random)|you may destroy target artifact or enchantment that player controls)\.?$"
    r"|^\{[^}]+\}(?:, \{t\})?(?:, sacrifice (?:~|this \w+))?: exile each opponent's graveyard\.?$"
    r"|^(?:\{[^}]+\})+(?:, \{t\})?: creatures your opponents control attack this turn if able\.?$"
    r"|^when ~ enters, (?:you may )?destroy (?:up to one )?target (?:artifact|enchantment|artifact or enchantment|land|planeswalker|nonland permanent)\.?$"
    r"|^when ~ enters, (?:if you cast it, )?target opponent reveals their hand\."
    r"|^when ~ enters, each other player may put a creature card from their hand onto the battlefield\.?$"
    r"|^when ~ enters, exile (?:target player's graveyard|target card from a graveyard)\.?$"
    r"|^(?:\{[^}]+\}, )*(?:\{t\}, )?(?:sacrifice (?:~|a land)(?: and a [a-z ]+ you control)?|return ~ to its owner's hand): destroy target (?:nonbasic )?(?:land|permanent)\b[^.]*\.?$"
    r"|^\{t\}: ~ deals \d+ damage to target attacking creature\b"
    r"|^~ has hexproof as long as it's untapped\.?$"
    r"|^when ~ enters, for each opponent, tap up to one target creature that player controls\. put a stun counter on each of those creatures\.?$"
    r"|^whenever equipped creature attacks, tap up to one target creature\.?$"
    r"|^whenever ~ attacks, (?:tap|exile) (?:up to one )?target [^.]*?(?:an opponent controls|from a graveyard)\.?$"
    r"|^whenever ~ attacks, put target creature card from defending player's graveyard onto the battlefield under your control\.?$"
    r"|^whenever ~ attacks, if defending player controls no [a-z ]+ creatures, (?:it|~) gains [a-z, ]+ until end of turn\.?$"
    r"|^~ costs \{\d+\} less to cast if it targets an? (?:tapped|attacking|blocking|nonland|creature|legendary|artifact|enchantment)\b"
    r"|^(?:when this aura enters, tap enchanted|you control enchanted|enchanted (?:creature|permanent|land) (?:gets -(?!1/-0\.?$)|loses all|doesn't untap|can't|has defender))"
    r"|^as long as enchanted permanent is a creature, it (?:has (?:defender|lifelink)|gets -)")
_GRANT_RE = re.compile(r"^(?:[^.:\u2014]*?\b(?:has|have|gains?)\b) ((?:[a-z' ]+?)(?:(?:,| and|, and) [a-z' ]+?)*?)(?: until end of turn)?\.?$")


def _grants_nothing(plain: str) -> bool:
    """A line that only hands out keywords the goldfish has no use for (first strike on your turn, deathtouch and lifelink on a wearer)."""
    low = re.sub(r"^(?:when ~ enters|whenever ~ attacks|whenever equipped creature attacks|whenever a [a-z ]+? you control(?: with power \d+ or greater)? attacks), (?=(?:(?:another )?target (?:attacking |legendary )?creature(?: you control)?|it) gains? )", "", plain.lower())  # Nezumi Prowler, Hardened Escort's keyword half
    if re.match(r"^(?:when|whenever|at the beginning|if|as long as)\b", low) and "as long as" not in low[:10]:
        return False
    m = _GRANT_RE.match(low)
    if not m:
        return False
    parts = [x.strip() for x in re.split(r",| and ", m.group(1)) if x.strip()]
    return bool(parts) and all(clock._NO_EFFECT_RE.match(x) for x in parts)


_PAID_IF_RE = re.compile(r"(?:, )?\b(?:if|when) (?:it|this \w+|~) (?:was kicked|was cast using teamwork)(?: with its [^,]+)?,? ?", re.I)


# a line that only works with another card of the same name (Relentless Rats, Tempest Hawk, Hare Apparent): a singleton deck has none
_COPIES_RE = re.compile(r"search your library for (?:any number of |a )?cards? named ~|discard another card named ~|and (?:two|four) other cards named ~|equal to the number of other creatures you control named ~")


_SMALL_SACRIFICE_RE = re.compile(r"^whenever ~ attacks, you may sacrifice another (?:creature or artifact|creature)\. if you do, (?:surveil \d|~ gets \+\d/\+\d until end of turn)\.?$")


_TOUGHNESS_ONLY_RE = re.compile(r"^(?:whenever ~ attacks, another target attacking creature|(?:(?:\{[^}]+\})+: )?~) gets \+0/\+\d until end of turn\.(?: untap that creature\.)?$")


_TRIGGER_HEAD_RE = re.compile(r"^(?:[a-z' ]{1,28} \u2014 )?(?:(?:when|whenever|at) [^,]+(?:, [^,]+)*?, |(?:\{[^}]+\}|[a-z]+ ?[a-z]*)(?:, (?:\{[^}]+\}|[^:,]+))*: )")
_PROTECT_BIT = (r"(?:have|has|gains?) (?:hexproof(?: from [a-z ]+)?|shroud|ward(?: \{\w+\})?|indestructible|protection from [a-z -]+|an? indestructible counter)"
                r"(?: and (?:hexproof|indestructible|shroud))?")
_SAFE_SENTENCE_RE = re.compile(
    r"^(?:you may pay \{\d\}\. when you do, |choose [^.]*\. |until end of turn, )?"
    r"(?:"
    # evasion: a goldfish table has no blockers
    r"(?:~|it|they|that creature|equipped creature|enchanted creature|target [^.]*?|creatures you control[^.]*?|[a-z]+s you control[^.]*?) (?:has hexproof and )?can't be blocked(?: by [^.]*| except by [^.]*| this turn[^.]*)?"
    # protection: nothing targets, destroys or counters what the player controls
    r"|(?:~|it|they|them|that creature|this creature|equipped creature|enchanted creature|another target [^.]*?|target [^.]*?|(?:other )?[a-z, ]+ you control|permanents you control|permanents your opponents control) (?:" + _PROTECT_BIT + r")(?: until end of turn| for as long as [^.]*| as long as [^.]*)?"
    r"|(?:~ )?has (?:hexproof|indestructible|protection from [a-z -]+)(?: from [a-z ]+)? as long as [^.]*"
    r"|(?:[a-z ]+ )?spells(?: you control)? can't be countered|spells and abilities can't be countered|the next spell you cast this turn can't be countered"
    r"|(?:hexproof|ward|shroud|indestructible)(?: from [a-z ]+| \{\w+\})?(?:, (?:hexproof|ward|shroud|indestructible)(?: from [a-z ]+)?)*"
    r"|lifelink, hexproof from [a-z ]+"
    r")\.?$")


_OPP_TRIGGER_RE = re.compile(
    r"^(?:[a-z' ]{1,28} \u2014 )?"
    r"(?:whenever (?:an opponent|a (?:nontoken |non-token )?(?:creature|permanent|nonland permanent|artifact) (?:an opponent|your opponents?) controls?|each opponent) "
    r"(?:casts|discards|dies|enters|activates|sacrifices|draws|plays|attacks|searches|gains|cycles|becomes|puts)"
    r"|creatures your opponents control (?:enter|attack|can't)|whenever a creature an opponent controls is dealt"
    r"|each opponent can't|when ~ enters, until your next turn, creatures your opponents control)"
)


_OPP_BOARD_RE = re.compile(
    r"^(?:you may )?(?:destroy|exile|tap|untap|return|gain control of|put a stun counter on|sacrifice|~ deals? \d+ damage to target [a-z -]*creature|this saga deals \d+ damage to target [a-z -]*creature|"
    r"for each opponent, gain control of|target creature an opponent controls deals damage equal to its power to)\b[^.:]*"
    r"\b(?:an opponent|your opponents?|that player|each opponent|target opponent|opponents)\b(?! controls? .*\byou control\b)[^.:]*\.?$")
_OPP_FOLLOWUP_RE = re.compile(
    r"^(?:untap|tap) (?:it|that (?:creature|permanent|artifact))\.?$|^(?:it|that (?:creature|permanent)|they) gains? [a-z ]+(?: and [a-z]+)? until end of turn\.?$"
    r"|^put a stun counter on (?:it|each of those creatures)\.?$|^activate only as a sorcery\.?$")


def _only_opponent_board(low: str) -> bool:
    """A line that only removes, taps or takes the opponents' creatures and permanents: a goldfish table has none."""
    bare = re.sub(r"\s*\([^)]*\)", "", low).strip().lstrip("\u2022 ")
    sentences = [x for x in re.split(r"(?<=[.!?])\s+", bare) if x]
    if not sentences:
        return False
    for k, sentence in enumerate(sentences):
        if _TRIGGER_HEAD_RE.match(sentence):
            sentence = _TRIGGER_HEAD_RE.sub("", sentence, count=1)
        sentence = re.sub(r"^(?:i|ii|iii|iv|v)(?:, (?:i|ii|iii|iv|v))* \u2014 (?:[a-z' ]+ \u2014 )?", "", sentence)
        sentence = sentence.strip()
        if k and _OPP_FOLLOWUP_RE.match(sentence):
            continue
        if not _OPP_BOARD_RE.match(sentence):
            return False
    return True


_IDLE_EXTRA_RE = re.compile(
    r"^\[[^\]]+\]: until your next turn, whenever a creature attacks you or a planeswalker you control, it gets -\d+/-0 until end of turn\.?$"
    r"|^\[[^\]]+\]: exile all but the bottom card of each opponent's library\."
    r"|^whenever a creature attacks you or a planeswalker you control, it gets -\d+/-\d+ until end of turn\.?$"
    r"|^(?:when|whenever) ~ (?:enters|deals combat damage to a player), (?:you )?create (?:x|a) (?:tapped )?treasure tokens?(?:, where x is the number of artifacts your opponents control| for each artifact that player controls)\.?$"
)


def _only_safety(low: str) -> bool:
    """A line whose every sentence only evades blockers or shields the player's permanents: a goldfish table has no
    blockers, removal or counterspells, so none of it can change a game."""
    bare = re.sub(r"\s*\([^)]*\)", "", low).strip().lstrip("\u2022 ")
    sentences = [x for x in re.split(r"(?<=[.!?])\s+", bare) if x]
    if not sentences:
        return False
    seen = False
    for sentence in sentences:
        sentence = _TRIGGER_HEAD_RE.sub("", sentence, count=1) if _TRIGGER_HEAD_RE.match(sentence) and not re.match(r"^(?:hexproof|ward|shroud|indestructible)", sentence) else sentence
        if not _SAFE_SENTENCE_RE.match(sentence.strip()):
            return False
        seen = True
    return seen


# reasons whose claim ("the goldfish never uses it") is checked against the card before it is believed
_CHECKED_REASONS = {"a keyword the goldfish can't use", "hands out keywords the goldfish can't use",
                    "evades only some blockers (the goldfish follows plain unblockable, flying and menace, not the rest) or shields a permanent from removal and counterspells, which a goldfish table never casts",
                    # some of these are followed now (your own effects can make an opponent sacrifice or draw, and their blockers can be destroyed)
                    "waits for an opponent to cast, discard, sacrifice or lose a creature: the opponents never act in a goldfish game",
                    "something done to the opponents' creatures or permanents, and a goldfish table has none",
                    "waits for the opponents to act, or keeps the player safe from what never happens in a goldfish game"}


def _kind_of_line(plain: str) -> str | None:
    """"ignored" with the reason when the goldfish can't care about the line."""
    if _STRUCTURE_RE.match(plain.lower().lstrip("\u2022 ")):
        return "a heading: the effects are on the other lines"
    plain = _PAID_IF_RE.sub(lambda m: ", " if m.group(0).startswith(",") else "", plain).strip()
    plain = plain[:1].upper() + plain[1:] if plain[:1].islower() and not plain.startswith("~") else plain
    low = plain.lower().lstrip("\u2022 ")  # a mode's bullet
    if _PAPER_RE.match(low):
        return "deck construction or private information: no game of goldfish changes"
    if _COPIES_RE.search(low):
        return "needs a second copy of this card, and a Commander deck holds one"
    if _IDLE_RE.match(low):
        return "waits for the opponents to act, or keeps the player safe from what never happens in a goldfish game"
    if _IDLE_EXTRA_RE.match(low):
        return "waits on what the opponents attack with, hold or have in their library: a goldfish game has none of it"
    if _OPP_TRIGGER_RE.match(low):
        return "waits for an opponent to cast, discard, sacrifice or lose a creature: the opponents never act in a goldfish game"
    if re.match(r"^add (?:\{[wubrgc]\})+ for each (?:tapped )?(?:land|artifact|creature|permanent)s? (?:your )?opponents? controls?\.?$", low):
        return "counts the opponents' permanents, and the goldfish table has no tapped lands or artifacts on your turn"
    if _only_opponent_board(low):
        return "something done to the opponents' creatures or permanents, and a goldfish table has none"
    if _only_safety(low):
        return "evades only some blockers (the goldfish follows plain unblockable, flying and menace, not the rest) or shields a permanent from removal and counterspells, which a goldfish table never casts"
    if _OPPONENT_THING_RE.match(low):
        return "something done to the opponents' cards or hands, which the goldfish doesn't follow"
    if _TOUGHNESS_ONLY_RE.match(low):
        return "a toughness boost: nobody blocks or burns the goldfish's creatures, so it changes nothing"
    if _SMALL_SACRIFICE_RE.match(low):
        return "gives up a creature or artifact for a small gain (surveil, +2/+0): the goldfish never makes that trade"
    filt = re.match(r"^\{(\d+)\}, \{t\}: add (one|two|three|four|five|six|seven|eight|\d+) mana in any combination of (?:colors|\{[^}]+\}(?: and/or \{[^}]+\})*)\.?$", low)
    if filt and {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}.get(filt.group(2), int(filt.group(2)) if filt.group(2).isdigit() else 0) <= int(filt.group(1)):
        return "a filter: it costs as much mana as it makes, so it adds nothing the goldfish counts"
    if re.match(r"^\{2\}, \{t\}, sacrifice ~: destroy target nonbasic land an opponent controls\. .*basic land card, puts? it onto the battlefield", low):
        return "gives up this land for a basic one and costs {2}: the goldfish never makes that trade (the opponent's land isn't followed)"
    if re.match(r"^at the beginning of your next upkeep, pay \{3\}\{u\}\{u\}\. if you don't, you lose the game\.?$", low):
        return "the delayed cost of a free counterspell, which the goldfish never casts"
    if re.match(r"^if x is 10 or more, instead shuffle your graveyard into your library, draw x cards, untap up to five lands", low):
        return "only with X of 10 or more (twelve mana): the plain draw is read, the rest is left out"
    if re.match(r"^\[[^\]]+\]: each player sacrifices (?:two|three|\d) creatures of their choice\.?$|^\[[^\]]+\]: each opponent chooses a permanent they control of each permanent type and sacrifices the rest\.?$", low):
        return "a board wipe that hits the goldfish's own creatures too (or only the opponents' permanents): the goldfish never uses it"
    if re.match(r"^exile (?:~|this spell)\.?$", low):
        return "the spell exiles itself instead of going to the graveyard: only recursion cares, and recursion skips it"
    if re.match(r"^if you control a commander, you may cast ~ without paying its mana cost\.?$", low):
        return "a free cast of a protection or counter spell, which the goldfish never needs"
    if re.match(r"^when ~ enters, if you cast it, you gain protection from everything until your next turn\.?$", low):
        return "protection for you for a turn: nothing attacks a goldfish player"
    bare = re.sub(r"^(?:(?:\{[^}]+\})+|\[[^\]]+\]): ", "", plain)
    if bare != plain and _grants_nothing(bare):
        return "hands out keywords the goldfish can't use"
    if _FORCED_RE.match(low):
        return "a rule the goldfish already follows (it attacks every turn and nothing blocks it)"
    if _PLAIN_KEYWORD_RE.match(low):
        return "a keyword the goldfish can't use"
    if _NAME_CHOICE_RE.match(low):
        return "names a card the opponents might play: a goldfish table plays none"
    if _NEVER_PICKED_RE.match(low):
        return "a mode or ability aimed at graveyards, artifacts or planeswalkers the opponents have: a goldfish table has none"
    if _grants_nothing(plain):
        return "hands out keywords the goldfish can't use"
    if _STRUCTURE_RE.match(low):
        return "a heading: the effects are on the other lines"
    if clock._DEFENCE_RE.search(plain) or all(clock._NO_EFFECT_RE.match(part.strip()) for part in re.split(r"[,;] ", plain)):
        return "a keyword the goldfish can't use"
    lowbare = re.sub(r"^(?:(?:\{[^}]+\})+|\[[^\]]+\]): ", "", low)
    if any(rx.match(low) or rx.match(lowbare) for rx in _INTERACTION):
        return "interaction with the opponents' cards"
    return None


# The clauses that make an ability conditional, counted or timed. If a line is read but the card comes out the same with
# one of these taken away, the simulation ignores it: it plays the ability as if it always happened, or happened once.
# (phase-rs calls this the swallow check: a marker phrase in the text with nowhere in the parse for it to go.)
_CLAUSES = [
    ("its condition", re.compile(r"^(?P<cut>(?:if|as long as) [^,.:]+, )", re.I)),
    ("its condition", re.compile(r"(?P<cut>,? (?:but )?only if [^.]+?)(?=\.|$)", re.I)),
    ("its condition", re.compile(r"(?P<cut>, if [^,.:]+?)(?=[,.]|$)", re.I)),  # "Whenever ~ attacks, if you attacked with creatures with total power 6 or greater, ..."
    ("its condition", re.compile(r"(?P<cut>(?<!for) as long as [^,.:]+?)(?=[,.]|$)", re.I)),  # "for as long as you control ~" is a duration
    ("its unless clause", re.compile(r"(?P<cut> unless [^.]+?)(?=\.|$)", re.I)),
    ("its count", re.compile(r"(?P<cut> for each [^.,;]+?)(?=[.,;]|$)", re.I)),
    ("its timing", re.compile(r"(?P<cut> ?Activate (?:only|no more than)[^.]*\.)", re.I)),
    ("its limit", re.compile(r"(?P<cut> ?(?:This ability|Activate) (?:triggers|can be activated)? ?(?:only )?once each turn\.?)", re.I)),
]


# sentences the goldfish has nothing to do with: sorcery-speed timing, a shock land's other branch (it pays the life), a removal spell's exile
_NOTHING_TO_ADD_RE = re.compile(r"^(?:they put the rest|then each opponent puts the other cards they revealed this way) on the bottom (?:of their library )?in a random order\.?$|^when ~ leaves the battlefield, that creature's controller sacrifices it\.?$|^if you cast it any time a sorcery couldn't have been cast, the controller of the permanent it becomes sacrifices it at the beginning of the next cleanup step\.?$|^activate only during your turn and only once each turn\.?$|^that creature is a black zombie in addition to its other colors and types\.?$|^if the sacrificed creature was legendary, draw three cards instead\.?$|^if there is an instant card and a sorcery card in your graveyard, instead put two of them into your hand and the rest on the bottom of your library in any order\.?$|^it gains lifelink and haste until end of turn\.?$|^it's still a land\.?$|^the \"legend rule\" doesn't apply to permanents you control this turn\.?$|^they're zombies in addition to their other types\.?$|^then each creature you control becomes a phyrexian in addition to its other types\.?$|^round up each time\.?$|^if ~ was cast from exile, you gain twice x life\.?$|^when that mana is spent to cast a creature spell that shares a creature type with your commander, scry 1\.?$|^you draw a card at the beginning of the next turn's upkeep\.?$|^activate only (?:as an? (?:sorcery|instant)|during your turn)\.?$|^if you don't, it enters tapped\.?$|would die this turn, exile it instead|^exile (?:~|this spell)\.?$|^until end of turn, you may cast that card\.?$|^if you do, exile a card from your hand\.?$|^when this aura leaves the battlefield, that creature's controller sacrifices it\.?$|^untap that creature\.?$|^you lose \d+ life\.?$|^as it enters, choose a color\.?$|^put the rest on the bottom of your library in (?:a random|any) order\.?$|^it has \"sacrifice this token: add \{c\}\.\"$", re.I)  # a spell that exiles itself only matters to recursion, which skips it


# conditions a goldfish game always meets: the first combat phase, the one opponent being the player with the most life, an Aura that is on the battlefield
_ALWAYS_MET_RE = re.compile(r"if it's the first combat phase of the turn|attacking the player with the most life|if it's on the battlefield|if you cast it$|unless you attacked this turn", re.I)


def _ignored_clause(reader: Reader, entry, info: dict, lines: list[str], i: int, whole) -> tuple[str, str] | None:
    """(what it is, the clause) when a read line has a condition, count or timing that doesn't change the card."""
    line = lines[i]
    for label, rx in _CLAUSES:
        m = rx.search(line)
        if not m:
            continue
        cut = m.group("cut")
        if line.count("(", 0, m.start("cut")) > line.count(")", 0, m.start("cut")):
            continue  # inside reminder text: the card's own words don't say it
        if _ALWAYS_MET_RE.search(cut):
            continue  # true in every goldfish game
        if _PAID_IF_RE.search(cut):
            continue  # the kicked and teamwork versions of the card read these
        if label == "its timing" and re.search(r"only (?:as an? (?:sorcery|instant)|during your (?:turn|main phase))", cut, re.I):
            continue  # the goldfish acts at sorcery speed on its own turn anyway
        shorter = (line[:m.start("cut")] + line[m.end("cut"):]).strip()
        shorter = shorter[:1].upper() + shorter[1:] if line[:1].isupper() else shorter
        if not shorter or shorter == line:
            continue
        again = reader.card(entry, info, "\n".join(lines[:i] + [shorter] + lines[i + 1:]))
        if again != "error" and again == whole:
            return label, cut.strip(" ,")
    # a line read for its first sentence can hide a later one the simulation ignores ("Add {R} or {W}. ~ deals 1 damage to you.")
    bare = re.sub(r"\s*\([^)]*\)", "", line).strip()
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z{])", bare)
    for j in range(1, len(sentences)):
        sentence = sentences[j]
        if _kind_of_line(_normal(sentence, entry.name)) or len(sentence) < 12 or _NOTHING_TO_ADD_RE.search(sentence) or _NOTHING_TO_ADD_RE.search(_normal(sentence, entry.name)):
            continue
        shorter = " ".join(sentences[:j] + sentences[j + 1:])
        again = reader.card(entry, info, "\n".join(lines[:i] + [shorter] + lines[i + 1:]))
        if again != "error" and again == whole:
            return "a sentence", _normal(sentence, entry.name)
    return None


def _diff(whole, less, limit: int = 5) -> str:
    """What a line adds to the card: the fields that differ between the card as printed and without the line, as "path: before -> after"."""
    if not isinstance(whole, dict) or not isinstance(less, dict):
        return "" if whole == less else "(the reading fails without it)" if less == "error" else "(whole card)"
    found = []

    def short(v):
        t = json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)
        return t if len(t) <= 60 else t[:57] + "..."

    def walk(x, y, path):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y), key=str):
                if k in _HIDDEN_FIELDS:
                    continue
                if x.get(k) != y.get(k):
                    walk(x.get(k), y.get(k), f"{path}.{k}" if path else str(k))
        elif x != y:
            found.append(f"{path}: {short(y)} -> {short(x)}")
    walk(whole, less, "")
    return "; ".join(found[:limit]) + (f"; +{len(found) - limit} more" if len(found) > limit else "")


# card fields the game reads off the card text itself: they follow from a line, they are not what the line was read as
_HIDDEN_FIELDS = {"targets_creature", "targets_own_creature", "modal_spell"}


# profile keys added later: left out of a reading while empty, so a card that doesn't use one keeps the digest it was checked under
_NEW_WHEN_EMPTY = {"enchant_arrivals", "on_scry", "art_arrivals"}


def _strip_for_digest(x):
    if isinstance(x, dict):
        return {k: _strip_for_digest(v) for k, v in x.items() if k not in _HIDDEN_FIELDS and not (k in _NEW_WHEN_EMPTY and not v)}
    if isinstance(x, (list, tuple)):
        return [_strip_for_digest(v) for v in x]
    return x


def _reading_digest(whole) -> str:
    return hashlib.sha1(json.dumps(_strip_for_digest(whole), sort_keys=True, default=str).encode()).hexdigest()[:12]


def _back_face(stats: dict, name: str) -> dict | None:
    """The second face or half of a two-part card, when it has rules text."""
    back = (stats.get(core.normalize_name(name)) or {}).get("b") if " // " in name else None
    return back if back and back.get("x") else None


def _back_lines(reader: Reader, entry, info: dict, text: str, name: str, whole) -> list[dict]:
    """The back face's lines, judged like the front's: each is taken out of that face's text to see if the card changes."""
    back = _back_face(reader.stats, name)
    if not back:
        return []
    keys = [k for k in (core.normalize_name(name), core.normalize_name(name.split(" // ")[0])) if k in reader.stats]
    lines = [ln.strip() for ln in back["x"].split("\n") if ln.strip()]

    def without(i: int):
        kept = {k: reader.stats[k] for k in keys}
        for k in keys:
            reader.stats[k] = {**kept[k], "b": {**back, "x": "\n".join(lines[:i] + lines[i + 1:])}}
        try:
            return reader.card(entry, info, text)
        finally:
            reader.stats.update(kept)

    out = []
    for i, line in enumerate(lines):
        if not re.sub(r"\s*\([^)]*\)", "", line).strip():
            continue
        plain = _normal(line, back.get("n") or name)
        ignored = _kind_of_line(plain)
        less = without(i) if not ignored or ignored in _CHECKED_REASONS else None
        if less is not None and less != "error" and whole != "error" and less != whole:
            out.append({"text": plain, "mark": "read", "why": "back face", "gives": _diff(whole, less)})
        elif ignored:
            out.append({"text": plain, "mark": "ignored", "why": ignored})
        else:
            out.append({"text": plain, "mark": "unread", "why": "back face"})
    return out


def audit_card(reader: Reader, name: str, info: dict, play: bool = True) -> dict | None:
    """{"lines": [{"text", "mark", "why"}], "status": "read" | "gaps"} for one card; None for cards with nothing to read."""
    text = info.get("oracle_text") or ""
    type_line = info.get("type_line") or ""
    if (not text.strip() and not _back_face(reader.stats, name)) or type_line.startswith("Basic Land"):
        return None
    entry = _entry(name, info)
    if entry is None:
        return None
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    whole = reader.card(entry, info, text)
    out = []
    starts, withs = {}, {}  # where each text line's entries begin in `out`, and the card read without that line
    for i, line in enumerate(lines):
        starts[i] = len(out)
        shown = re.sub(r"\s*\([^)]*\)", "", line).strip()
        if not shown:  # reminder text only
            continue
        plain = _normal(line, name)
        ignored = _kind_of_line(plain)
        if ignored in _CHECKED_REASONS:  # said to change nothing, but the combat rules read flying, trample, menace, deathtouch and more: take it away and see
            less = reader.card(entry, info, "\n".join(lines[:i] + lines[i + 1:]))
            if less != "error" and less != whole:
                withs[i] = less
                out.append({"text": plain, "mark": "read", "why": ""})  # no play check: a plain blocker table rarely tests one keyword on a small creature
                continue
        if ignored:
            out.append({"text": plain, "mark": "ignored", "why": ignored})
            continue
        without = reader.card(entry, info, "\n".join(lines[:i] + lines[i + 1:]))
        withs[i] = without
        gear = isinstance(whole, dict) and (whole.get("profile") or {})
        if re.match(r"^when ~ enters, attach it to target (?:legendary )?creature you control\.?$", plain.lower()) and "Equipment" in type_line and not (gear and (gear.get("equipment") or gear.get("clamp"))):
            out.append({"text": plain, "mark": "ignored", "why": "attaches an Equipment whose bonus the goldfish doesn't use"})
            continue
        if re.match(r"^(?:[a-z' -]{3,24} \u2014 )?equip\b", plain.lower()) and "Equipment" in type_line:
            if gear and (gear.get("equipment") or gear.get("clamp")):
                out.append({"text": plain, "mark": "read", "why": "the equip cost"})
            else:
                out.append({"text": plain, "mark": "ignored", "why": "an Equipment whose bonus the goldfish doesn't use"})
        elif re.match(r"^(?:kicker|teamwork|warp|overload|foretell|unearth|encore|evoke)\b", plain.lower()):
            if isinstance(whole, dict) and whole.get("variants"):
                out.append({"text": plain, "mark": "read", "why": "its other version", "i": i})
            else:
                out.append({"text": plain, "mark": "ignored", "why": "paying it changes nothing the goldfish sees"})
        elif _MANA_LINE_RE.match(plain.lower()) and isinstance(whole, dict) and whole.get("kind") in ("land", "rock", "dork"):
            out.append({"text": plain, "mark": "read", "why": "mana"})  # a second line like it can hide this one from the test below
        elif isinstance(whole, dict) and whole.get("paid_mv") and re.match(r"^(?:~|\w+) enters with a charge counter on it for each time it was kicked\.?$", plain.lower().replace(name.lower(), "~")):
            out.append({"text": plain, "mark": "read", "why": "kicked once for {2}: the table makes the mana", "i": i})
        elif isinstance(whole, dict) and (whole.get("manland") or {}).get("copy") and re.match(r"^\{\d+\}: .* becomes a copy of target creature you control until end of turn\.", plain):
            out.append({"text": plain, "mark": "read", "why": "creature land: a copy of the best creature, animated with spare mana", "i": i})
        elif isinstance(whole, dict) and whole.get("manland") and mana_sim._MANLAND_RE.match(plain):
            out.append({"text": plain, "mark": "read", "why": "creature land: animated with spare mana, attacks", "i": i})
        elif clock._SELF_LESS_RE.match(plain.lower()) and clock._cost_rules_of(plain, name):
            if any("never" in (r.get("count"), r.get("cond")) for r in clock._cost_rules_of(plain, name)):
                out.append({"text": plain, "mark": "ignored", "why": "a cost cut that needs the other side's board, a target or an attack: the goldfish never meets it"})
            else:
                out.append({"text": plain, "mark": "read", "why": "what makes the card cheaper: the cost rules", "i": i})
        elif plain.lower().startswith("as an additional cost to cast") and "extra_cost" in (duel.read_answer(name, type_line, info.get("oracle_text") or "", info.get("mana_cost") or "") or {}):
            out.append({"text": plain, "mark": "read", "why": "the price of an answer: the Duel referee pays it (a creature, life, or the mana instead)"})
        elif duel.read_answer(name, type_line, plain, info.get("mana_cost") or ""):
            out.append({"text": plain, "mark": "read", "why": "answers the other side's creatures: the Duel referee casts it",
                        "gives": "duel: " + json.dumps(duel.read_answer(name, type_line, plain, info.get("mana_cost") or ""), sort_keys=True, default=str)[:140]})
        elif whole == "error" or without == "error":
            out.append({"text": plain, "mark": "unread", "why": "reading the card failed"})
        elif without != whole:
            ignored_part = _ignored_clause(reader, entry, info, lines, i, whole)
            if ignored_part:
                out.append({"text": plain, "mark": "partial", "why": ignored_part[0], "clause": ignored_part[1]})
            elif '"never"' in _diff(whole, without):
                out.append({"text": plain, "mark": "partial", "why": "its condition", "clause": "read as never met (the simulation has no way to meet it)"})
            else:
                out.append({"text": plain, "mark": "read", "why": "", "i": i})
        else:
            out.append({"text": plain, "mark": "unread", "why": ""})
    starts[len(lines)] = len(out)
    for i in range(len(lines)):
        for x in out[starts[i]:starts[i + 1]]:
            if x["mark"] == "read" and i in withs:
                x["gives"] = _diff(whole, withs[i])
    out += _back_lines(reader, entry, info, text, name, whole)
    priced = [x for x in out if x["mark"] == "unread" and x["text"].lower().startswith("as an additional cost to cast")]
    if priced and all(x["mark"] == "ignored" for x in out if x not in priced):  # a counterspell's price: nothing the goldfish pays
        for x in priced:
            x.update(mark="ignored", why="the price of a spell that only answers the opponents' cards")
    i = 0
    while i < len(out):  # a "choose one" card plays its best mode: the others are alternatives, not gaps
        if not out[i]["text"].startswith("\u2022"):
            i += 1
            continue
        j = i
        while j < len(out) and out[j]["text"].startswith("\u2022"):
            j += 1
        header = out[i - 1]["text"].lower() if i else ""
        if re.search(r"choose (?:one|two|three|up to \w+)\b", header) and not re.search(r"one or both|one or more|any number", header) \
                and any(x["mark"] == "read" for x in out[i:j]):
            for x in out[i:j]:
                if x["mark"] in ("unread", "partial"):
                    x.update(mark="ignored", why="another mode of a choose-one card: the goldfish plays the best one")
        i = j
    base = "gaps" if any(x["mark"] in ("unread", "partial") for x in out) else "read"
    if base == "read" and play:
        solo = reader.plays(name, info, text)
        for x in out:
            if x["mark"] == "read" and "i" in x:
                alone = reader.plays(name, info, "\n".join(lines[:x["i"]] + lines[x["i"] + 1:]))
                x["seen"] = solo != "error" and alone != "error" and solo != alone
    for x in out:
        x.pop("i", None)
    if base == "read" and any(x.get("seen") is False for x in out):
        base = "unseen"
    return {"base": base, "lines": out, "reading": _reading_digest(whole)}


def _tested_names() -> str:
    """The text of the catalog and every test, lower case: a card named there has had its reading looked at."""
    root = os.path.dirname(HERE)
    parts = []
    catalog = os.path.join(root, "docs", "turn-clock-catalog.md")
    if os.path.exists(catalog):
        parts.append(open(catalog, encoding="utf-8").read())
    for folder, _, files in os.walk(os.path.join(root, "tests")):
        for fname in files:
            if fname.endswith(".py"):
                parts.append(open(os.path.join(folder, fname), encoding="utf-8").read())
    return "\n".join(parts).lower()


EXTRA_FILE = "coverage_extra.txt"  # cards owned but not in the collection file (unscanned precons): audited too


def extra_names(data_dir: str) -> list[str]:
    path = os.path.join(data_dir, EXTRA_FILE)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [core.normalize_name(line.strip()) for line in f if line.strip() and not line.startswith("#")]


def owned_cards(data_dir: str) -> dict[str, dict]:
    """{name: card info} for every distinct card you own that the card index knows: the collection file's, and EXTRA_FILE's."""
    index = core.gameplay_data_in_index()
    out = {}
    for key in [*core.load_collection(os.path.join(data_dir, "collection.csv")), *extra_names(data_dir)]:
        info = index.get(key)
        if info and info.get("name"):
            out[info["name"]] = info
    return out


def _load(path: str) -> dict:
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


REVIEWED_FILE = "coverage_reviewed.json"


def line_key(line: dict) -> str:
    """The wording of a rules line and the shape of what the simulation does with it (numbers as N): a review of one card's line
    covers every card with the same wording and the same reading."""
    wording = re.sub(r"\{[^}]+\}", "{M}", re.sub(r"\d+", "N", line["text"]))
    return wording + "\t" + re.sub(r"\d+(?:\.\d+)?", "N", line.get("gives", ""))


FLAGGED_FILE = "coverage_flagged.json"


def load_flagged(data_dir: str) -> dict:
    """{card name: what review found wrong}: cards whose reading drops something that matters, until it is fixed (or shown not to matter)."""
    return _load(os.path.join(data_dir, FLAGGED_FILE))


def load_reviewed(data_dir: str) -> dict:
    saved = _load(os.path.join(data_dir, REVIEWED_FILE))
    return {"lines": saved.get("lines", {}), "cards": saved.get("cards", {})}


SKIPPED_FILE = "coverage_skipped.json"


def load_skipped(data_dir: str) -> dict:
    """{line_key: reason}: lines the simulation doesn't model (or models partly) that review judged to change nothing in a goldfish game."""
    return _load(os.path.join(data_dir, SKIPPED_FILE))


def lift_skipped(result: dict) -> None:
    """Puts back the marks an earlier apply_skipped changed on a kept result, so a judgement that was withdrawn stops counting."""
    lifted = False
    for x in result["lines"]:
        if (x.get("why") or "").startswith("judged in review: "):
            x["mark"] = "unread" if x["mark"] == "ignored" else "partial"
            x["why"] = ""
            lifted = True
    if lifted and result["base"] == "read":
        result["base"] = "gaps"


def apply_skipped(result: dict, skipped: dict) -> int:
    """Marks the unread lines review judged irrelevant "ignored" (with the reason) and the partly read ones "read"; returns how many changed."""
    changed = 0
    for x in result["lines"]:
        if x["mark"] in ("unread", "partial") and line_key(x) in skipped:
            reason = skipped[line_key(x)]
            if x["mark"] == "unread":
                x["mark"], x["why"] = "ignored", "judged in review: " + reason
            else:
                x["mark"], x["why"] = "read", "judged in review: " + reason
            changed += 1
    if changed and result["base"] == "gaps" and not any(x["mark"] in ("unread", "partial") for x in result["lines"]):
        result["base"] = "read"
    return changed


def final_status(name: str, result: dict, tested: bool, reviewed: dict, flagged: dict | None = None) -> str:
    """The pile a card is in. "na": nothing on it applies to a goldfish game. "verified": every line is read (or skipped on purpose) and
    the reading was checked: a test or the catalog names the card, the card's whole reading was reviewed, or each line's wording and
    reading were reviewed on some card. "changed": it was reviewed, but the simulation reads it differently now. Anything else is still to do."""
    base, lines = result["base"], result["lines"]
    if flagged and name in flagged:
        return "gaps"  # review found the reading drops something that matters
    if base == "nothing" or (base in ("read", "unseen") and lines and all(x["mark"] == "ignored" for x in lines)):
        return "na"
    if base not in ("read", "unseen"):
        return base
    kept = reviewed["cards"].get(name)
    if tested or (kept and kept == result.get("reading")):
        return "verified"
    if all(line_key(x) in reviewed["lines"] for x in lines if x["mark"] == "read"):
        return "verified"
    return "changed" if kept else base


def run(data_dir: str, rebuild: bool = False, only: list[str] | None = None, progress=None) -> dict:
    """Audits the collection (or `only` these names), reusing earlier results for cards whose text hasn't changed."""
    path = os.path.join(data_dir, DATA_FILE)
    before = _load(path)
    version = code_version()
    same_code = before.get("code") == version and not rebuild
    old = before.get("cards", {}) if same_code else {}
    cards = owned_cards(data_dir)
    if only:
        wanted = {core.normalize_name(n) for n in only}
        cards = {n: i for n, i in cards.items() if core.normalize_name(n) in wanted}
    creatures = [n for n, i in cards.items() if any(t in (i.get("type_line") or "") for t in ("Creature", "Planeswalker", "Vehicle", "Spacecraft"))]
    two_part = {n for n in cards if " // " in n}
    stats = clock.ensure_card_stats(creatures + sorted(two_part - set(creatures)), need_back=two_part)
    reader = Reader(stats)
    tested = _tested_names()
    reviewed = load_reviewed(data_dir)
    flagged = load_flagged(data_dir)
    skipped_lines = load_skipped(data_dir)
    audited, fresh = {}, []
    for done, (name, info) in enumerate(sorted(cards.items()), 1):
        digest = hashlib.sha1(((info.get("oracle_text") or "") + ((_back_face(stats, name) or {}).get("x") or "")).encode()).hexdigest()[:10]
        kept = old.get(name)
        if kept and kept.get("hash") == digest:
            result = kept
        else:
            result = audit_card(reader, name, info) or {"base": "nothing", "lines": []}
            result["hash"] = digest
            fresh.append(name)
        short = name.split(" // ")[0].lower()
        result["tested"] = short in tested
        lift_skipped(result)
        apply_skipped(result, skipped_lines)
        result["status"] = final_status(name, result, result["tested"], reviewed, flagged)
        audited[name] = result
        if progress and done % 200 == 0:
            progress(done, len(cards))
    report = {"code": version, "cards": {**({} if only is None else before.get("cards", {})), **audited}, "new": fresh,
              "first_run": not before}
    if only is None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False)
    return report


def families(report: dict) -> list[tuple[str, list[str]]]:
    """The unread lines grouped by wording, the most common first: [(wording, [card names])]."""
    groups: dict[str, list[str]] = defaultdict(list)
    for name, card in report["cards"].items():
        for line in card["lines"]:
            if line["mark"] in ("unread", "partial"):
                key = re.sub(r"\d+", "N", line["text"] if line["mark"] == "unread" else f"[ignores {line['why']}] {line.get('clause', '')}")
                key = re.sub(r"\{[^}]+\}", "{M}", key)
                groups[key].append(name)
    return sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))


PLAY_FILE = "coverage_play.json"


def _play_score(runs) -> dict | None:
    """The averages of a probe deck's games: damage dealt, spells cast, and the turn it killed (11 when it did not)."""
    if runs == "error" or not runs:
        return None
    cast = lambda r: r["cast"] if isinstance(r.get("cast"), (int, float)) else len(r.get("cast") or [])
    n = len(runs)
    return {"damage": round(sum(r.get("damage", 0) for r in runs) / n, 2), "cast": round(sum(cast(r) for r in runs) / n, 2),
            "kill": round(sum((r.get("kill_turn") or 11) for r in runs) / n, 2)}


def measure(data_dir: str, games: int = 60, progress=None) -> dict:
    """The play check: every card that is read (or read but unseen) is played in the probe deck twice, as printed and as a plain card of
    its type with no rules text, with the opponents blocking and without. The difference is what the simulation thinks the card is
    worth. A card far above or below the rest is where a misreading hides: a condition played as always true, a draw for a spell that
    can't be cast, a trigger that fires on the wrong thing. Written to data/coverage_play.json; `--measure` lists the extremes."""
    report = _load(os.path.join(data_dir, DATA_FILE))
    names = [n for n, c in report.get("cards", {}).items() if c["status"] in ("verified", "read", "unseen")]
    cards = owned_cards(data_dir)
    reader = Reader(clock.ensure_card_stats([n for n in names if any(t in (cards[n].get("type_line") or "") for t in ("Creature", "Planeswalker", "Vehicle"))]))
    saved = (PROBE_GAMES, clock.BLOCKS)
    out = {}
    try:
        globals()["PROBE_GAMES"] = games
        for done, name in enumerate(names, 1):
            info = cards[name]
            row = {}
            for mode, blocks in (("blocked", True), ("open", False)):
                clock.BLOCKS = blocks
                row[mode] = {"card": _play_score(reader.plays(name, info, info.get("oracle_text") or "")), "plain": _play_score(reader.plays(name, info, ""))}
            out[name] = row
            if progress and done % 100 == 0:
                progress(done, len(names))
    finally:
        globals()["PROBE_GAMES"], clock.BLOCKS = saved
    with open(os.path.join(data_dir, PLAY_FILE), "w", encoding="utf-8") as f:
        json.dump({"code": code_version(), "sim": sim_version(), "games": games, "cards": out}, f, ensure_ascii=False)
    return out


def play_gain(row: dict, mode: str) -> float | None:
    """How much more damage the probe deck deals with the card as printed than with a plain one."""
    a, b = row[mode]["card"], row[mode]["plain"]
    return None if not a or not b else round(a["damage"] - b["damage"], 1)


# How much more damage than a plain card of its type a card may be worth before it "stands out" (the middle 90% of 1,753 measured cards):
# with the opponents blocking, between -1.5 and +7; with the table open, between -8 and +15.
PLAY_BAND = {"blocked": (-1.5, 7.0), "open": (-8.0, 15.0)}


def play_state(row: dict) -> str:
    """"ok" when the card plays out within the usual spread of both modes, "odd" when either is outside it (a misreading hides there)."""
    for mode, (low, high) in PLAY_BAND.items():
        gain = play_gain(row, mode)
        if gain is None or not low <= gain <= high:
            return "odd"
    return "ok"


def load_play(data_dir: str) -> dict:
    """The play measurements that match the current simulation code ({} when there are none, or the game changed since)."""
    saved = _load(os.path.join(data_dir, PLAY_FILE))
    return saved.get("cards", {}) if saved.get("sim") == sim_version() else {}


def play_extremes(measured: dict, mode: str, count: int = 25) -> tuple[list, list]:
    """(the cards the simulation likes most, the ones it likes least) as [(gain, name)]."""
    rows = sorted(((play_gain(r, mode), n) for n, r in measured.items() if play_gain(r, mode) is not None), reverse=True)
    return rows[:count], rows[-count:]


def skipped(report: dict) -> list[dict]:
    """The lines marked "ignored", grouped by the reason given: [{reason, lines, cards: [names]}], the most cards first.
    These are the lines the goldfish deliberately doesn't model, so the Insights panel can show what is skipped and why."""
    groups: dict[str, dict] = {}
    for name, card in report["cards"].items():
        for line in card["lines"]:
            if line["mark"] == "ignored":
                g = groups.setdefault(re.sub(r"\d+", "N", line["why"]), {"reason": line["why"], "lines": 0, "cards": set()})
                g["lines"] += 1
                g["cards"].add(name)
    return sorted(({"reason": g["reason"], "lines": g["lines"], "cards": sorted(g["cards"])} for g in groups.values()),
                  key=lambda g: (-len(g["cards"]), g["reason"]))


def summary(report: dict) -> dict:
    """Counts by pile: verified (read and checked), na (doesn't apply to goldfishing), and what is left: read (nothing checked yet),
    changed (checked, but the simulation reads it differently now), unseen (a line no probe game uses), gaps (a line not read)."""
    counts = Counter(card["status"] for card in report["cards"].values())
    out = {"cards": len(report["cards"]), **{k: counts.get(k, 0) for k in ("verified", "na", "read", "changed", "unseen", "gaps")}}
    out["todo"] = out["read"] + out["changed"] + out["unseen"] + out["gaps"]
    return out


def odd_cards(report: dict, measured: dict) -> list[tuple[str, float, float]]:
    """The read cards whose play stands out: [(name, blocked gain, open gain)], the biggest swing first."""
    out = [(n, play_gain(measured[n], "blocked"), play_gain(measured[n], "open")) for n, c in report["cards"].items()
           if c["status"] in ("read", "changed", "unseen") and n in measured and play_state(measured[n]) == "odd"]
    return sorted(out, key=lambda x: -max(abs(x[1] or 0) / 5, abs(x[2] or 0) / 12))


def write_report(report: dict, data_dir: str) -> str:
    """data/coverage.md: counts, the cards with gaps, and the families of unread lines."""
    s = summary(report)
    lines = ["# Goldfish coverage of your collection", "",
             f"{s['cards']} cards: **{s['verified']}** fully read and checked, **{s['na']}** that don't apply to a goldfish game, "
             f"**{s['todo']}** still to do ({s['read']} read but not yet checked, {s['changed']} checked but read differently now, "
             f"{s['unseen']} with a line no probe game uses, {s['gaps']} with a line the simulation doesn't read or reads only in part).", "",
             "## Lines skipped on purpose", ""]
    for g in skipped(report):
        lines.append(f"- **{len(g['cards'])}** cards ({g['lines']} lines): {g['reason']}  ({', '.join(g['cards'][:4])}{', ...' if len(g['cards']) > 4 else ''})")
    flagged = load_flagged(data_dir)
    if flagged:
        lines += ["", "## Misreadings found in review", ""] + [f"- **{n}**: {note}" for n, note in sorted(flagged.items())]
    lines += ["", "## Families of unread lines (most cards first)", ""]
    for wording, names in families(report)[:150]:
        lines.append(f"- **{len(names)}**  `{wording}`  ({', '.join(sorted(names)[:4])}{', ...' if len(names) > 4 else ''})")
    lines += ["", "## Cards with gaps", ""]
    for name, card in sorted(report["cards"].items()):
        if card["status"] == "gaps":
            lines.append(f"- **{name}**")
            lines += [f"  - `{x['text']}`" + (f"  (ignores {x['why']}: {x.get('clause', '')})" if x["mark"] == "partial" else "") for x in card["lines"] if x["mark"] in ("unread", "partial")]
    path = os.path.join(data_dir, REPORT_FILE)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path


def status(data_dir: str, wordings: int = 60, sample: int = 12) -> dict:
    """What the Collection Insights panel shows: counts, how stale the last audit is, and the unread wordings grouped by family."""
    report = _load(os.path.join(data_dir, DATA_FILE))
    if not report.get("cards"):
        return {"audited": False}
    cards = owned_cards(data_dir)
    audited = report["cards"]
    pending = [n for n, info in cards.items()
               if n not in audited or audited[n].get("hash") != hashlib.sha1((info.get("oracle_text") or "").encode()).hexdigest()[:10]]
    fams = families(report)
    skips = skipped(report)
    return {"audited": True, "skipped": [{"reason": g["reason"], "lines": g["lines"], "count": len(g["cards"]), "cards": g["cards"][:sample]} for g in skips],
            "skipped_cards": len({n for g in skips for n in g["cards"]}), "skipped_lines": sum(g["lines"] for g in skips), "summary": summary(report), "flagged": [{"name": n, "note": note} for n, note in sorted(load_flagged(data_dir).items())], "pending": len(pending), "pending_names": sorted(pending)[:8],
            "code_changed": report.get("code") != code_version(), "wordings": len(fams),
            "families": [{"text": w, "count": len(names), "cards": sorted(names)[:sample]} for w, names in fams[:wordings]]}


def show_card(report: dict, name: str) -> None:
    key = next((n for n in report["cards"] if core.normalize_name(n) == core.normalize_name(name)), None)
    if not key:
        print(f"{name}: not in the collection")
        return
    card = report["cards"][key]
    print(f"{key}  [{card['status']}{', named by a test' if card.get('tested') else ''}]")
    for x in card["lines"]:
        note = x["why"] + (f": {x['clause']}" if x.get("clause") else "") + ("; never changed a probe game" if x.get("seen") is False else "")
        print(f"   {x['mark']:8} {x['text']}" + (f"   ({note.strip('; ')})" if note.strip('; ') else ""))
        if x.get("gives"):
            print(f"            -> {x['gives']}")


def accept(data_dir: str, report: dict, names: list[str]) -> int:
    """Records that these cards' readings were checked against their text: every read line's wording and reading (so the same line on
    another card counts as checked) and the card's whole reading (so any change to it asks for a new look). Returns how many cards moved."""
    reviewed = load_reviewed(data_dir)
    moved = 0
    for name in names:
        card = report["cards"].get(name)
        if not card or card["base"] not in ("read", "unseen"):
            continue
        for x in card["lines"]:
            if x["mark"] == "read":
                reviewed["lines"][line_key(x)] = 1
        reviewed["cards"][name] = card.get("reading")
        before = card["status"]
        card["status"] = final_status(name, card, card.get("tested", False), reviewed, load_flagged(data_dir))
        moved += card["status"] != before
    with open(os.path.join(data_dir, REVIEWED_FILE), "w", encoding="utf-8") as f:
        json.dump(reviewed, f, ensure_ascii=False, sort_keys=True)
    with open(os.path.join(data_dir, DATA_FILE), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False)
    return moved


def review_batch(data_dir: str, report: dict, limit: int = 40, start: int = 0) -> list[str]:
    """Prints the next cards to check, each with its lines and what the simulation does with each: the cards whose play stood out
    first (marked !), then those whose lines are least often seen elsewhere. Returns the names printed."""
    cards = owned_cards(data_dir)
    measured = load_play(data_dir)
    odd = {n for n, _, _ in odd_cards(report, measured)}
    todo = [n for n, c in report["cards"].items() if c["status"] in ("read", "changed", "unseen")]
    todo.sort(key=lambda n: (n not in odd, n))
    shown = todo[start:start + limit]
    for name in shown:
        info, card = cards.get(name, {}), report["cards"][name]
        print(f"\n## {name}  {info.get('mana_cost') or ''}  {info.get('type_line') or ''}  [{card['status']}]" + ("  ! stands out in play" if name in odd else ""))
        for x in card["lines"]:
            print(f"   {x['mark'][:3]} {x['text'][:200]}")
            if x["mark"] == "read":
                print(f"       -> {x.get('gives') or '(no field changes: the line is read through other cards)'}")
    print(f"\n{len(shown)} shown of {len(todo)} to check")
    return shown


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    data_dir = os.path.join(core.PROJECT_DIR, "data")
    if "--data" in args:
        i = args.index("--data")
        data_dir = args[i + 1]
        del args[i:i + 2]
    names = []
    if "--card" in args:
        i = args.index("--card")
        names = [a for a in args[i + 1:] if not a.startswith("--")]
        args = args[:i] + [a for a in args[i + 1:] if a.startswith("--")]
    report = run(data_dir, rebuild="--all" in args, only=names or None,
                 progress=lambda done, total: print(f"  {done}/{total}", flush=True))
    if names:
        for name in names:
            show_card(report, name)
        return 0
    measured = load_play(data_dir)
    s = summary(report)
    print(f"{s['cards']} cards: {s['verified']} fully read and checked, {s['na']} don't apply to a goldfish game, {s['todo']} still to do "
          f"({s['read']} to check, {s['changed']} read differently since checked, {s['unseen']} with a line no probe game uses, {s['gaps']} with gaps)")
    if "--new" in args:
        print(f"\n{len(report['new'])} cards audited this run (new or changed):")
        for name in report["new"]:
            card = report["cards"][name]
            print(f"  {card['status']:9} {name}")
        return 0
    if "--measure" in args:
        measured = measure(data_dir, progress=lambda done, total: print(f"  {done}/{total}", flush=True))
        for mode in ("blocked", "open"):
            best, worst = play_extremes(measured, mode)
            print(f"\n{mode}: the cards worth the most damage over a plain card of their type, then the least")
            print("  " + "\n  ".join(f"{g:6.1f}  {n}" for g, n in best[:15]))
            print("  ...")
            print("  " + "\n  ".join(f"{g:6.1f}  {n}" for g, n in worst[-10:]))
        return 0
    if "--review" in args:
        i = args.index("--review")
        count = int(args[i + 1]) if len(args) > i + 1 and args[i + 1].isdigit() else 40
        review_batch(data_dir, report, count)
        return 0
    if "--flag" in args:  # --flag "Card Name" "what is wrong"
        i = args.index("--flag")
        name, note = args[i + 1], args[i + 2]
        flagged = load_flagged(data_dir)
        flagged[name] = note
        with open(os.path.join(data_dir, FLAGGED_FILE), "w", encoding="utf-8") as f:
            json.dump(flagged, f, ensure_ascii=False, indent=1, sort_keys=True)
        if name in report["cards"]:
            report["cards"][name]["status"] = "gaps"
            with open(os.path.join(data_dir, DATA_FILE), "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False)
        print(f"flagged {name}: {note}")
        return 0
    if "--find" in args:  # which unread or partly read lines match a pattern
        rx = re.compile(args[args.index("--find") + 1], re.I)
        hits = [(n, x["text"]) for n, c in report["cards"].items() for x in c["lines"] if x["mark"] in ("unread", "partial") and rx.search(x["text"])]
        for n, t in sorted(hits):
            print(f"{n[:30].ljust(30)} | {t[:150]}")
        print(f"{len(hits)} lines on {len({n for n, _ in hits})} cards")
        return 0
    if "--skip-file" in args:  # lines of "[Card Name ::] pattern || why it changes nothing in a goldfish game"
        path = args[args.index("--skip-file") + 1]
        skipped_lines = load_skipped(data_dir)
        for ln in open(path, encoding="utf-8"):
            if "||" not in ln:
                continue
            spec, reason = (x.strip() for x in ln.rsplit("||", 1))
            only_card, _, pattern = spec.rpartition(" :: ")
            rx = re.compile(pattern.strip(), re.I)
            hit = 0
            for n, c in report["cards"].items():
                if only_card and n != only_card:
                    continue
                for x in c["lines"]:
                    if x["mark"] in ("unread", "partial") and rx.search(x["text"]):
                        skipped_lines[line_key(x)] = reason
                        hit += 1
            print(f"{hit:4} lines  {spec[:70]}")
        with open(os.path.join(data_dir, SKIPPED_FILE), "w", encoding="utf-8") as f:
            json.dump(skipped_lines, f, ensure_ascii=False, indent=1, sort_keys=True)
        reviewed, flagged = load_reviewed(data_dir), load_flagged(data_dir)
        moved = 0
        for n, c in report["cards"].items():
            apply_skipped(c, skipped_lines)
            before = c["status"]
            c["status"] = final_status(n, c, c.get("tested", False), reviewed, flagged)
            moved += c["status"] != before
        with open(os.path.join(data_dir, DATA_FILE), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False)
        print(f"{moved} cards changed pile; {len(skipped_lines)} line wordings judged in all")
        return 0
    if "--flag-file" in args:  # a file of "Card Name | what is wrong" lines
        path = args[args.index("--flag-file") + 1]
        flagged = load_flagged(data_dir)
        for ln in open(path, encoding="utf-8"):
            if "|" in ln:
                name, note = (x.strip() for x in ln.split("|", 1))
                flagged[name] = note
                if name in report["cards"]:
                    report["cards"][name]["status"] = "gaps"
        with open(os.path.join(data_dir, FLAGGED_FILE), "w", encoding="utf-8") as f:
            json.dump(flagged, f, ensure_ascii=False, indent=1, sort_keys=True)
        with open(os.path.join(data_dir, DATA_FILE), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False)
        print(f"{len(flagged)} cards flagged in all")
        return 0
    if "--unflag" in args:
        flagged = load_flagged(data_dir)
        for name in args[args.index("--unflag") + 1:]:
            flagged.pop(name, None)
        with open(os.path.join(data_dir, FLAGGED_FILE), "w", encoding="utf-8") as f:
            json.dump(flagged, f, ensure_ascii=False, indent=1, sort_keys=True)
        return 0
    if "--accept" in args:
        i = args.index("--accept")
        wanted = [a for a in args[i + 1:] if not a.startswith("--")]
        if wanted and wanted[0].startswith("@"):  # a file with one card name per line
            wanted = [ln.strip() for ln in open(wanted[0][1:], encoding="utf-8") if ln.strip()]
        names = [n for n in report["cards"] if n in wanted or n.split(" // ")[0] in wanted]
        print(f"{accept(data_dir, report, names)} of {len(names)} cards moved to fully read and checked")
        return 0
    if "--odd" in args:
        cards = owned_cards(data_dir)
        for name, blocked, open_ in odd_cards(report, measured):
            print(f"\n{blocked:6.1f} blocked {open_:6.1f} open  {name}  {cards[name].get('mana_cost') or ''}  {cards[name].get('type_line')}")
            print("    " + (cards[name].get("oracle_text") or "").replace("\n", " / ")[:600])
        return 0
    if "--skipped" in args:
        for g in skipped(report):
            print(f"{len(g['cards']):4} cards {g['lines']:4} lines  {g['reason'][:100]}   ({', '.join(g['cards'][:3])})")
        return 0
    if "--gaps" in args:
        for wording, cards in families(report)[:60]:
            print(f"{len(cards):4}  {wording[:110]}   ({', '.join(sorted(cards)[:3])})")
        return 0
    print("report:", write_report(report, data_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
