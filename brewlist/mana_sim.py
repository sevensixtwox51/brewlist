"""Mana goldfish: shuffles a Commander deck's 99 cards over and over and plays out only the
mana game -- land drops, mana rocks and dorks, land-fetching ramp spells -- to answer "does this
deck's mana work?" with numbers: opening-hand quality, mulligans, mana available on each turn,
how often it misses land drops, and how often the commander comes down on curve.

It is deliberately a mana model, not a combat or interaction simulator: every other spell is
dead weight in hand. Simplifications (all biased the same way for any deck, so they compare
decks fairly rather than predicting exact table results):
  - the player is on the draw on turn 1 (draws a card), as Karsten's tables assume
  - the first mulligan is free (multiplayer Commander); London mulligans after that
  - a land is "keepable" in a 7-card hand at 2-5 lands (ramp that costs 2 or less counts as half a land)
  - card draw is played (cheapest first, with the mana ramp leaves) so a deck with a lot of it finds its lands sooner;
    "draw X" spells get what's left after that. A draw paid for by sacrificing something needs a creature or Treasure
    to give up, so only the Turn Clock casts those
  - validated: with 41 untapped basics it reproduces Karsten's published land-only table to within a point at turns 4-6
  - lands that enter tapped only when unconditional ("enters tapped"); conditional ones count as untapped
  - ramp spells are paid with mana from any source; colors only matter for the commander and land choice
"""
from __future__ import annotations

import random
import re
from dataclasses import replace

from .brewlist_core import CardEntry, categorize, gameplay_data_in_index, is_land, normalize_name
from .deck_builder import _BASIC_FOR_COLOR, _color_pips, _land_produces, _net_cards_drawn

_SYMBOL_RE = re.compile(r"\{([^}]+)\}")
# what a card says about the tokens it makes isn't the card's own mana ability
_TOKEN_TEXT_RE = re.compile(r'\([^)]*\)|"[^"]*sacrifice this token[^"]*"', re.I)
_ENTERS_TAPPED_RE = re.compile(r"enters(?: the battlefield)? tapped", re.I)
_CONDITIONAL_TAPPED_RE = re.compile(r"unless|if you control|if you don't|you may pay|if an opponent|if you have|if you reveal", re.I)
_LAND_RAMP_RE = re.compile(r"search your library for [^.]*\b(?:land|plains|island|swamp|mountain|forest)\b[^.]*(?:put|onto)[^.]*onto the battlefield", re.I)
_LANDS_IN_HAND_RE = re.compile(r"(?:put|puts) (?:the other|one of them|it|that card|them)[^.]*into your hand|and the other into your hand", re.I)

# a commander's own mana: "{T}: Add {U} or {R}. Spend this mana only to cast a noncreature spell." / Vivi's "{0}: Add X
# mana ..., where X is ~'s power"
_OWN_MANA_RE = re.compile(r"^(\{t\}|\{0\}): add ([^.\n]*)(\. spend this mana only to cast a noncreature spell)?", re.I | re.M)
_PHYREXIAN_RE = re.compile(r"\{[WUBRG]/P\}")
_NUMBER = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
_FETCH_TAPPED_RE = re.compile(r"search your library for [^.]*\bland card[^.]*, put (?:it|that card) onto the battlefield tapped", re.I)


def tapped_rule(text: str, type_line: str = "") -> tuple[bool, dict | None]:
    """(tapped for sure, a rule that decides it by what is on the battlefield) for a land's text. A rule is
    {"kind": ..., "n": ...}: other_lands_max / other_lands_min (fast and slow lands), basics_min (battle lands), types_any /
    type_min (check lands and "three or more Islands"), board (a planeswalker), opponents_min (bond lands), turn_max
    (Starting Town), reveal (reveal lands), fetch_min_lands (Fabled Passage). A condition not read here leaves the land
    untapped, as before."""
    low = re.sub(r"\([^)]*\)", "", text.lower().replace("this land", "~").replace("this creature", "~"))
    if _FETCH_TAPPED_RE.search(low):  # Evolving Wilds: the land it fetches comes in tapped
        more = re.search(r"if you control (\w+) or more lands, untap", low)
        return (False, {"kind": "fetch_min_lands", "n": _NUMBER.get(more.group(1), 4)}) if more else (True, None)
    sentence = next((x for x in re.split(r"(?<=[.])\s+|\n", low) if re.search(r"enters(?: the battlefield)? tapped", x)), None)
    if sentence is None:
        return False, None
    reveal = re.search(r"you may reveal an? ([a-z ]+?) card from your hand", low)
    if reveal and "if you don't" in low:
        return False, {"kind": "reveal", "types": [w for w in re.findall(r"[a-z]+", reveal.group(1)) if w not in ("or", "and")]}
    shown = re.search(r"tapped unless you revealed an? ([a-z]+) card this way or you control an? ", low)
    if shown:
        return False, {"kind": "reveal_creature", "type": shown.group(1)}
    if "you may pay" in low and "if you don't" in low:
        return False, None  # a shock land: pay the life
    found = re.search(r"enters(?: the battlefield)? tapped unless (.*?)\.?$", sentence)
    if not found:
        return (False, None) if re.search(r"\bif |\bunless |you may", sentence) else (True, None)
    cond = found.group(1).strip()
    if m := re.match(r"you control (\w+) or fewer other lands", cond):
        return False, {"kind": "other_lands_max", "n": _NUMBER.get(m.group(1), 2)}
    if m := re.match(r"you control (\w+) or more other lands", cond):
        return False, {"kind": "other_lands_min", "n": _NUMBER.get(m.group(1), 2)}
    if m := re.match(r"you control (\w+) or more basic lands", cond):
        return False, {"kind": "basics_min", "n": _NUMBER.get(m.group(1), 2)}
    if m := re.match(r"you control (\w+) or more other ([a-z]+)s\b", cond):
        return False, {"kind": "type_min", "n": _NUMBER.get(m.group(1), 3), "type": m.group(2)}
    if cond.startswith("you control a legendary creature"):  # Mines of Moria
        return False, {"kind": "legend"}
    if m := re.match(r"you control an? ([a-z]+(?: or an? [a-z]+)*)$", cond):
        words = [w for w in re.findall(r"[a-z]+", m.group(1)) if w not in ("or", "an", "a")]
        return False, ({"kind": "board", "type": words[0]} if words[0] in ("planeswalker", "creature", "artifact", "enchantment")
                       else {"kind": "types_any", "types": words})
    if m := re.match(r"you have (\w+) or more opponents", cond):
        return False, {"kind": "opponents_min", "n": _NUMBER.get(m.group(1), 2)}
    if re.match(r"it's your first, second, or third turn", cond):
        return False, {"kind": "turn_max", "n": 3}
    if m := re.match(r"your opponents control (\w+) or more lands", cond):
        return False, {"kind": "opp_lands_min", "n": _NUMBER.get(m.group(1), 8)}
    if m := re.match(r"a player has (\d+) or less life", cond):
        return False, {"kind": "life_max", "n": int(m.group(1))}
    return False, None
LIFE_PIPS_PER_SPELL = 2  # black pips K'rrik is assumed to pay with life on each spell

GAMES_DEFAULT = 2000
TURNS = 8
SEED = 20260519


# mana that comes with strings the simulations can't check: a condition, a spending restriction, or only once
_CONDITIONAL_MANA_RE = re.compile(
    r"spend this mana only(?! to cast a noncreature spell)|activate only if|among legendary|for each charge counter|this mana can't be spent to cast", re.I)
_NO_UNTAP_RE = re.compile(r"doesn't untap during your untap step", re.I)
_TAP_ADD_RE = re.compile(r"^(?:[A-Za-z' \-]{3,24} \u2014 )?((?:[^:\n.\"]*)\{T\}[^:\n\"]*): Add ([^.\n]*)", re.I)
_ONE_SHOT_COST_RE = re.compile(r"sacrifice|remove|discard|exile|untapped", re.I)


_RESTRICT_RE = re.compile(r"spend this mana only to ([^.\n]*)", re.I)
# the same restriction said the other way round (Heartwood Crafter, Hydraulic Helper): what the mana is still good for
_BARRED_RE = re.compile(r"this mana can't be spent to cast (spells from your hand|a nonartifact spell)", re.I)
_RESTRICT_WORDS = ("instant", "sorcery", "artifact", "enchantment", "legendary", "planeswalker", "creature", "dragon", "elemental", "elf", "villain", "omen",
                   "noncreature", "ally", "wizard", "human", "goblin", "vampire", "zombie", "merfolk", "soldier", "knight", "angel", "demon", "spirit", "ninja", "turtle",
                   "colorless")


def restriction_of(line: str) -> frozenset | None:
    """The kinds of spell (or "ability") a "Spend this mana only to cast ..." line allows, or None when it doesn't restrict or
    names something the table can't check (mana value, "to cast spells from exile" ...)."""
    barred = _BARRED_RE.search(line)
    if barred:
        return frozenset({"ability"} if "hand" in barred.group(1).lower() else {"artifact", "ability"})
    found = _RESTRICT_RE.search(line)
    if not found:
        return None
    phrase = found.group(1).lower()
    if re.search(r"mana value|from exile|from a graveyard|with flash|face down|spells with|your commander|by a|the chosen|kicked|x\b", phrase):
        return None
    allowed = {w for w in _RESTRICT_WORDS if re.search(r"\b" + w + r"s?\b", phrase)}
    if re.search(r"\bactivate\b", phrase):
        allowed.add("ability")
    if "creature sources" in phrase:
        allowed -= {"creature"}
    if "noncreature" in allowed:
        allowed.discard("creature")
    return frozenset(allowed) if allowed else None


class RestrictedMana(set):
    """The colors one mana source makes when its mana can only be spent on some spells: `only` is the words (artifact, legendary,
    instant, ability ...) at least one of which the spell or ability must have."""
    only: frozenset = frozenset()


class UpgradedMana(set):
    """A source that makes some colors for anything and more of them for some spells (Delighted Halfling: {C}, or any color for a
    legendary spell): `upgrade_only` is the words of the spells that get `upgrade_makes` as well."""
    upgrade_only: frozenset = frozenset()
    upgrade_makes: frozenset = frozenset()


def repeatable_mana(text: str, restricted: bool = False):
    """(mana gained per turn, colors) from a nonland permanent's own tap ability, or None when it has none that works turn
    after turn without strings: a Signet's {1} is taken off what it adds, a filter that gains nothing isn't ramp."""
    if _NO_UNTAP_RE.search(text):
        return None
    best, colors, restricted_to = 0, set(), frozenset()
    for line in _TOKEN_TEXT_RE.sub("", text).split("\n"):
        match = _TAP_ADD_RE.match(line.strip())
        only = restriction_of(line) if restricted else None
        if restricted and (only is None or re.search(r"activate only|among legendary|for each charge counter", line, re.I)):
            continue
        if not match or _ONE_SHOT_COST_RE.search(match.group(1)) or (_CONDITIONAL_MANA_RE.search(line) and not restricted):
            continue
        what = match.group(2)
        low = what.lower()
        symbols = _SYMBOL_RE.findall(what)
        amount = sum(1 for s in symbols if s in "WUBRGC" or "/" in s)
        any_color = "any color" in low or "any one color" in low or "mana of any" in low or "any combination" in low
        if " or " in low:
            amount = min(amount, 1)
        said = 2 if low.startswith("two mana") else 3 if low.startswith("three mana") else 0
        if said:
            amount = said
        elif any_color or not amount:
            amount = max(amount, 1 if "mana" in low else 0)
        paid = sum(int(s) if s.isdigit() else 1 for s in _SYMBOL_RE.findall(match.group(1)) if s.upper() not in ("T", "Q"))
        if amount - paid <= 0:
            continue
        best = max(best, amount - paid)
        restricted_to = restricted_to | (only or frozenset())
        colors |= set(_BASIC_FOR_COLOR) if any_color else {s for s in symbols if s in _BASIC_FOR_COLOR}
    if not best:
        return None
    return (best, colors, restricted_to) if restricted else (best, colors)


_PAID_WITH_SACRIFICE_RE = re.compile(r"as an additional cost to cast this spell, sacrifice", re.I)
_CONDITIONAL_DRAW_RE = re.compile(
    r"[^.:\n]*\bdraws? [^.\n]*?\bcards? if [^.\n]*\.|[^.:\n]*\bif it's [^.\n]*\bdraws? [^.\n]*\."
    r"|[^.:\n]*\bdraws? x cards?\b[^.\n]*\bwhere x is the number of [^.\n]*\.")
_DISCARD_FIRST_RE = re.compile(r"discard (a card|two cards)\. if you do, draw (two|three) cards")  # one card better than it says
_REFILL_RE = re.compile(r"[^.\n]*\bdiscard [^.\n]*, then draw that many[^.\n]*\.")
# "Draw a card. If this spell was cast from a graveyard, draw two cards instead.": the bigger draw has to be earned
_UPGRADE_RE = re.compile(r"[^.:\n]*\bif (?![^.\n]*\bwould\b)[^.\n]*\bdraws? (?:a|one|two|three|four|five|six|seven|that many) "
                         r"(?:more )?cards? instead\b[^.\n]*\.")
# "When this creature enters, if you attacked this turn, draw": the condition isn't checked ("if you cast it" always holds)
_CONDITIONAL_TRIGGER_RE = re.compile(r"(?:^|\u2014 )when(?:ever)? [^,.\n]*, if (?!you do|you cast it)[^\n]*(?:\bdraws? |exile the top)")
# draws paid for in permanents or a hand the simulations don't give up
_PRICED_DRAW_RE = re.compile(r"\bsacrifices? (?:any number of|one or more) [^\n]*(?:draws? (?:that many|a card for each))"
                             r"|you may discard your hand[^.\n]*\bdraws? cards equal to")
_TRIGGERED_LINE_RE = re.compile(r"(?:^|\u2014 )(?:when(?:ever)? (?![^,\n]*\benters)|at the beginning of )")
_LOOT_RE = re.compile(r"[^.:\n]*\bdraws? (a card|two cards)\b[^.\n]*, then discards? \1\b[^.\n]*\."
                      r"|[^.:\n]*\bdiscard (a card|two cards)\. if you do, draw \2\.")


def _arrives_with(line: str) -> bool:
    """For a permanent: whether a line's draw comes with casting it or with your own upkeep, draw step or end step. Any
    other trigger (an attack, dying, an opponent being hit) waits for something that putting it down doesn't do."""
    line = re.sub(r"^[a-z' \-]{3,30} \u2014 ", "", line)
    if not line.startswith(("when", "at ")):
        return True
    clause = line.split(",", 1)[0]
    if clause.startswith("at "):
        return bool(re.match(r"at the beginning of your (?:upkeep|draw step|end step)$", clause))
    return bool(re.search(r"\bcast this spell\b|\bunlock this door\b", clause)
                or (" enters" in clause and not re.search(r"\b(?:a|an|another|one or more)\b", clause)))


def _free_draw_text(text: str, permanent: bool = False) -> str:
    """The rules text with the draws the simulations would otherwise get for nothing taken out: abilities that cost more
    than tapping, ones that hand the card to an opponent, draws that need a condition or a price (a sacrifice, a bigger
    "instead" version, one mode of a repeating trigger), and discard-then-redraw."""
    low = re.sub(r"\([^)]*\)", "", text.lower())  # a reminder's "at the beginning of your upkeep" is no engine
    if "pay 4 life or put the card on top" in low:  # Sylvan Library's extras cost life
        return ""
    kept = []
    header = ""  # the line a "choose one" bullet belongs to
    for line in low.split("\n"):
        if not line.startswith("\u2022"):
            header = line
        elif _TRIGGERED_LINE_RE.search(header):
            continue  # Gollum: each time it triggers, drawing is only one of the things it might do
        if _CONDITIONAL_TRIGGER_RE.search(line) or _PRICED_DRAW_RE.search(line) or line.startswith("solved \u2014"):
            continue
        line = re.sub(r"[^.]*\bdraws? that many cards\b[^.]*\.?", "", line)  # how many isn't something we know
        if permanent and not _arrives_with(line):
            continue
        cost = re.match(r'([^:."]*):', line)
        if cost and cost.group(1).split(" \u2014 ")[-1].strip() != "{t}":
            continue
        if ("gains control of" in line or "you may sacrifice" in line  # a draw that costs a creature
                or re.search(r"at the beginning of .*\bif (?!you do)", line)):
            continue
        line = _UPGRADE_RE.sub("", _CONDITIONAL_DRAW_RE.sub("", _LOOT_RE.sub("", _REFILL_RE.sub("", line))))
        line = _DISCARD_FIRST_RE.sub(lambda m: "draw a card" if m.group(2) == "two" else "draw two cards", line)
        kept.append(line.replace("exile the top two cards of your library. choose one of them", "exile the top card of your library"))
    return "\n".join(kept)


_BUFFS_A_CREATURE_RE = re.compile(r"(?<!up to one )\btarget creature(?: you control)? (?:gets?|gains?|becomes?)\b")
_PAID_WITH_DISCARD_RE = re.compile(r"as an additional cost to cast this spell, discard (a|one|two|three) cards?", re.I)
_SACRIFICED_RE = re.compile(r"as an additional cost to cast this spell, sacrifice ([^.\n]*)", re.I)
# "Draw X cards" for you (or a player you pick, which is you): as many as the mana you put into X
_X_DRAW_RE = re.compile(r"(?:^|[.,\u2022\u2014] |\band |\bthen |\btarget player |\byou )draws? x cards\b(?![^.\n]*\bwhere x)", re.M)


def _x_draw(entry: CardEntry, cost: str, low: str) -> dict | None:
    """For a card with {X} in its cost that draws X: {"x": how many {X}, "less": cards discarded back} for an instant or
    sorcery. A permanent's X draw gets None: nothing here puts mana into its X."""
    symbols = cost.split("//")[0].count("{X}")
    if not symbols or not re.search(r"Instant|Sorcery", entry.type_line) or not _X_DRAW_RE.search(low):
        return None
    if re.search(r"\beach player\b[^.\n]*\bdraws x\b|then discards? x cards|for each card drawn this way, discard", low):
        return None  # everyone draws, or the cards go straight back
    back = re.search(r"draws? x cards, then discards? (a|one|two|three) cards?", low)
    return {"x": symbols, "less": {"two": 2, "three": 3}.get(back.group(1), 1) if back else 0}


_FETCH_LINE_RE = re.compile(r"(?:^|\n)(?:when [^,\n]{1,60} enters(?: the battlefield)?, (?:you may )?)?search your library for (?:a|an|up to one) (basic )?(?:snow )?(?:land|plains) card(?: with [^,.]*)?(?: or (?:a |an )?[a-z]+ card(?: with mana value \d+ or less)?)?,? (?:and )?(?:reveal (?:it|that card),? )?(?:and |then )?put (?:it|that card) into your hand")
_REGROW_LINE_RE = re.compile(r"(?:^|\n)(?:mill [a-z]+ cards\. then )?(?:when [^,\n]{1,60} enters(?: the battlefield)?, (?:you may )?)?(?:you may )?return (?:up to (one|two|three) |an? )?(?:another )?(?:target )?(artifact or enchantment|creature or land|creature|nonland permanent|permanent|artifact|land|nonland|instant or sorcery|instant|sorcery|enchantment|planeswalker)? ?cards?(?: with mana value (\d+) or less)?(?: and all other cards with the same name as that card)? from your graveyard to your hand")
_LOOT_COUNT = {"a": 1, "one": 1, "two": 2, "three": 3}
# "discard a card, then draw a card" / "discard up to two cards, then draw that many cards" (Fear of Missing Out, Joshua): the same trade the other way round, with no
# drawn card to throw away
_RUMMAGE_LINE_RE = re.compile(r"(?:^|\n)(?:when [^,\n]{1,60} enters(?: the battlefield)?, )?(?:you may )?discard (?:up to )?(a|one|two|three) cards?(?:, then|\. if you do,) draw (?:a|one|two|three|that many) cards?\.")
_LOOT_LINE_RE = re.compile(r"(?:^|\n)(?:when [^,\n]{1,60} enters(?: the battlefield)?, )?draw (a|one|two|three) cards?, then discard (?:a|one|two|three|that many) cards?\.")


_DIG_HEAD = r"(?:^|\n)(when [^,\n]{1,60} enters(?: the battlefield)?, )?(?:you may )?(?:look at|reveal) the top (\w+) cards? of your library\. "
# "Reveal the top four cards. You may put a land card from among them into your hand. Put the rest into your graveyard" (Satyr Wayfinder) and the same after a mill (Ainok Wayfarer)
_DIG_PUT_RE = re.compile(_DIG_HEAD + r"(?:you may put (?:a|an) ([a-z]+(?: or [a-z]+)*) card from among them into your hand|put all (land) cards revealed this way into your hand and the rest)(?:\. put the rest)? into your graveyard")
_MILL_PICK_RE = re.compile(r"(?:^|\n)(when [^,\n]{1,60} enters(?: the battlefield)?, )mill (\w+) cards?\. you may put (?:a|an) ([a-z]+) card from among them into your hand\.")
_DIG_PICK_RE = re.compile(_DIG_HEAD + r"put (one|two)(?: of them)? into your hand and (?:the rest|the other) (on the bottom of your library|into your graveyard)")
# Expressive Iteration: one into the hand, one to the bottom, one exiled to play this turn: two cards of the three
_DIG_EXILE_RE = re.compile(_DIG_HEAD + r"put one of them into your hand, put one of them on the bottom of your library, and exile one of them\. you may play the exiled card this turn")
_DIG_REVEAL_RE = re.compile(_DIG_HEAD + r"you may reveal (?:up to (one|two) |an? )?([a-z, ]+?) cards? from among them and put (?:it|them) into your hand\.?(?: put the rest on the bottom of your library)?")
_DIG_TYPES = ("artifact", "creature", "land", "enchantment", "planeswalker", "instant", "sorcery")


def _dig_of(entry: CardEntry, printed: str) -> dict | None:
    """A look at the top cards that puts the best fitting ones into the hand: {"n": cards looked at, "take": cards kept,
    "types": types one of which a kept card has (empty: any card), "never": types it must not have, "yard": the rest go
    to the graveyard, not the bottom}. A permanent only digs when it enters; Riddles' piles, a "may" for the top card and
    other shapes are left alone."""
    permanent = not re.search(r"Instant|Sorcery", entry.type_line.split("//")[0])
    picked = _DIG_PICK_RE.search(printed)
    exiled = _DIG_EXILE_RE.search(printed)
    if exiled and not permanent:
        return {"take": 2, "types": [], "never": [], "yard": False, "n": _NUMBER.get(exiled.group(2), 0)}
    if picked:
        found = {"take": _LOOT_COUNT[picked.group(3)], "types": [], "never": [], "yard": picked.group(4).endswith("graveyard")}
        number = picked.group(2)
    elif _DIG_PUT_RE.search(printed) or _MILL_PICK_RE.search(printed):
        put = _DIG_PUT_RE.search(printed)
        picked = put or _MILL_PICK_RE.search(printed)
        kind = (picked.group(3) or picked.group(4)) if put else picked.group(3)
        kinds = kind.split(" or ")
        if any(k not in _DIG_TYPES for k in kinds):
            return None
        found = {"take": 99 if put and picked.group(4) else 1, "types": kinds, "never": [], "yard": True}  # Mulch takes every land it finds
        number = picked.group(2)
    else:
        picked = _DIG_REVEAL_RE.search(printed)
        if not picked:
            return None
        words = [w for w in re.split(r"[, ]+", picked.group(4).strip()) if w not in ("", "or", "and")]
        if any(w not in _DIG_TYPES + ("permanent", "noncreature", "nonland") for w in words):
            return None  # a subtype, a keyword or a mana value: nothing here checks it
        found = {"take": _LOOT_COUNT.get(picked.group(3) or "a", 1), "yard": False,
                 "types": [w for w in words if w in _DIG_TYPES] + (list(_DIG_TYPES[:5]) if "permanent" in words else []),
                 "never": [w[3:] for w in words if w.startswith("non")]}
        number = picked.group(2)
    if permanent and not picked.group(1):
        return None
    n = _NUMBER.get(number, int(number) if number.isdigit() else 0)
    return {**found, "n": n} if n else None


def _draw_info(entry: CardEntry, text: str, cost: str = "") -> dict | None:
    """The card-draw a card gives, as {"net": cards, "engine": repeats every turn}, or None. Net counts
    cards drawn minus cards discarded (Faithless Looting is 0). Only draw the player controls counts as an
    engine: "at the beginning of your ..." and {T} abilities, not opponents' actions we can't see in a goldfish.
    A "draw X" spell also has "x" (its {X} symbols) and "less"; a draw paid for with a sacrifice has "sacrifice".
    "until": cards exiled to be played are gone after this turn (0) or the next (1). "later": the engine's first card comes
    next turn. "creature": the spell needs a creature of yours to target. "commander": a ritual that also draws only
    while you control your commander."""
    if is_land(entry.type_line):
        return None
    text = re.sub(r"(?im)^at the beginning of each player's draw step, that player draws (an|one|two|three) additional cards?",
                  r"At the beginning of your draw step, draw \1 additional card", text)  # Dictate of Kruphix: you are one of "each player", the rest is theirs
    if re.search(r"(?m)^counter target [a-z, ]*(?:spell|ability)", text.lower()):
        return None  # a counterspell has nothing to counter in a goldfish game: its draws (Arcane Denial, Remand) never happen
    # "draw a card for each tapped creature target opponent controls": the opponents have none
    text = re.sub(r"[^.\n]*\b(?:its|that \w+'s) controller (?:may )?draws [^.\n]*\.?", "", text, flags=re.I)  # Prophesied End: the card is for whoever lost the creature
    text = re.sub(r"[^.\n]*\bdraws? [^.\n]*? for each [^.\n]*\b(?:opponents?|that player|they) controls?\b[^.\n]*\.?", "", text, flags=re.I)
    cost = cost or getattr(entry, "mana_cost", None) or ""  # a deck from the builder carries no cost: pass the card's
    if "{X}" in cost:
        low = re.sub(r"\([^)]*\)", "", text.lower())
        scaled = _x_draw(entry, cost, low)
        if scaled:
            return {"net": 0, "engine": False, **scaled}
        text = "\n".join(re.sub(r"[^.\n]*\bdraws? x cards\b[^.\n]*\.", "", ln) for ln in low.split("\n"))  # X is 0
    given_up = _SACRIFICED_RE.search(text)
    fodder = None
    if given_up:
        what = given_up.group(1).lower()
        if "creature" not in what and "artifact" not in what:
            return None  # a land or an enchantment: nothing here picks one to give up
        fodder = "artifact" if "creature" not in what else "creature or artifact" if "artifact" in what else "creature"
    sacrificed = 1 if _PAID_WITH_SACRIFICE_RE.search(text) else 0  # Village Rites is a card up, not two
    thrown = _PAID_WITH_DISCARD_RE.search(text)  # Tormenting Voice: the discarded card is part of the price
    sacrificed += {"two": 2, "three": 3}.get(thrown.group(1).lower(), 1) if thrown else 0
    front = entry.type_line.split("//")[0]
    permanent = not re.search(r"Instant|Sorcery", front)
    printed = re.sub(r"\([^)]*\)", "", text.lower())
    text = _free_draw_text(text, permanent)
    result = _net_cards_drawn({"oracle_text": text, "type_line": entry.type_line})
    if not result or result[0] - sacrificed < 1:
        regrown = _REGROW_LINE_RE.search(printed)  # a card back from the graveyard: nothing drawn, one more to cast
        if regrown and not sacrificed and not fodder:
            return {"net": 0, "engine": False, "regrow": (regrown.group(2) or "card").replace("nonland permanent", "nonland") + (f"<={regrown.group(3)}" if regrown.group(3) else ""), "regrow_n": _LOOT_COUNT.get(regrown.group(1), 1)}
        fetched = _FETCH_LINE_RE.search(printed)  # a land card into the hand: the land drop is made, no spell is drawn
        if fetched and not sacrificed and not fodder and "with" not in fetched.group(0):
            return {"net": 0, "engine": False, "fetch": "basic" if fetched.group(1) else "land"}
        looted = _LOOT_LINE_RE.search(printed)  # draw, then discard as many: no cards up, a worse hand thrown away
        if looted and not sacrificed and not fodder:
            return {"net": 0, "engine": False, "loot": _LOOT_COUNT[looted.group(1)]}
        rummaged = _RUMMAGE_LINE_RE.search(printed)
        if rummaged and not sacrificed and not fodder:
            return {"net": 0, "engine": False, "loot": _LOOT_COUNT[rummaged.group(1)], "rummage": True}
        dug = _dig_of(entry, printed) if not sacrificed and not fodder else None  # the best of the top few cards into the hand
        if dug:
            return {"net": 0, "engine": False, "dig": dug}
        return None
    net, repeatable = result[0] - sacrificed, result[1]
    drawing = [line for line in text.lower().split("\n") if _net_cards_drawn({"oracle_text": line, "type_line": entry.type_line})]
    engine = repeatable and any("at the beginning of your" in line or "{t}:" in line for line in drawing)
    if repeatable and not engine:
        return None
    extra = {"sacrifice": fodder} if fodder else {}
    if drawing and not any(re.search(r"\bdraws?\b", line) for line in drawing):  # exiled to be played, not drawn
        said = " ".join(drawing)
        if "next turn" in said or "next end step" in said:
            extra["until"] = 1
        elif "this turn" in said or "until end of turn" in said:
            extra["until"] = 0
    if engine and any(re.search(r"at the beginning of your (?:upkeep|draw step|end step)", line) or ("{t}:" in line and "Creature" in front)
                      for line in drawing):
        extra["later"] = True
    if not permanent and any(_BUFFS_A_CREATURE_RE.search(line) for line in printed.split("\n") if not line.startswith("\u2022")):
        extra["creature"] = True
    if re.search(r"greatest power among (?:other |non-human )?creatures you control", printed):
        extra["creature"] = True  # with none, that is no cards
    if "if you control a commander as you cast this spell, you may choose both" in printed:
        extra["commander"] = True
    landed = re.search(r"you may put a land card from your hand onto the battlefield( tapped)?", printed)  # Growth Spiral, Embrace the Paradox
    if landed and not engine:
        extra["put_land"] = "tapped" if landed.group(1) else "untapped"
    return {"net": min(net, 3), "engine": engine, **extra}


def _scry_of(text: str) -> int:
    """Cards looked at when a land comes in ("When this land enters, scry 1")."""
    found = re.search(r"when (?:this land|~) enters, scry (\w+)", text.lower())
    return _NUMBER.get(found.group(1), int(found.group(1)) if found.group(1).isdigit() else 0) if found else 0


class PainMana(set):
    """The colors one pain land makes (Battlefield Forge, a horizon land): paying a colored pip with it costs `price` life. Its {C}
    mode and any generic cost are free, so the land is only charged for a colored pip nothing else could pay."""
    price = 1


_PAIN_RE = re.compile(r"^\{t\}(?:, pay (\d+) life)?: add ([^.]*)\.(?: [^.]*deals (\d+) damage to you\.)?", re.I | re.M)


_MANLAND_RE = re.compile(r"^((?:\{[^}]+\})+): (?:until end of turn, )?(?:this land|~) becomes an? (\d+)/(\d+) [^.\"]*?creature(?: with ([^.\"]*?))?(?: until end of turn)?(?:\.|\s*\")", re.I | re.M)
_GROW_LAND_RE = re.compile(r"^\{(\d+)\}: put (two|one|three) \+1/\+1 counters? on (?:~|this land)\. then you may have it become a 0/0 ", re.I | re.M)  # Crawling Barrens
_MANLAND_TEAM_RE = re.compile(r"whenever (?:this land|~|this creature) attacks, other creatures you control get \+(\d+)/\+\d+ until end of turn", re.I)
_MANLAND_KEYWORDS = ("flying", "double strike", "first strike", "haste", "menace", "trample", "lifelink", "deathtouch", "reach", "indestructible")


def manland_of(text: str, name: str = "") -> dict | None:
    """A creature land (Mishra's Factory, Needle Spires, Restless Anchorage): {"mana", "pips", "power", "tough", "kw"} for "{1}: This
    land becomes a 2/2 ... creature until end of turn", or None. Ones whose size depends on something else are not read."""
    plain = (text or "").replace(name, "~") if name else (text or "")
    echo = re.search(r"^((?:\{[\dWUBRG]+\})+): (?:~|this land|" + re.escape(name or "~") + r") becomes a copy of target creature you control until end of turn(\.|, except it isn't legendary and it's a robot artifact)", plain, re.I | re.M)
    if echo:  # Hall of Echoes, Shore Leave Planet: as big as the best creature there is, with what it has
        symbols = re.findall(r"\{([^}]+)\}", echo.group(1))
        return {"mana": sum(int(x) if x.isdigit() else 1 for x in symbols), "pips": {c: symbols.count(c) for c in "WUBRG" if c in symbols},
                "power": 0, "tough": 0, "kw": frozenset(), "team": 0, "copy": True, "robot": "robot" in echo.group(2).lower()}
    woods = re.search(r"^delirium \u2014 ((?:\{[\dWUBRG]+\})+): (?:~|this land) becomes a copy of target permanent card in your graveyard until end of turn\."
                      r"( activate only if there are four or more card types among cards in your graveyard)?", plain, re.I | re.M)
    if woods:  # Shifting Woodland: the game copies a creature card there, to attack with, once delirium is on
        symbols = re.findall(r"\{([^}]+)\}", woods.group(1))
        return {"mana": sum(int(x) if x.isdigit() else 1 for x in symbols), "pips": {c: symbols.count(c) for c in "WUBRG" if c in symbols},
                "power": 0, "tough": 0, "kw": frozenset(), "team": 0, "copy": True, "yard": True, "delirium": bool(woods.group(2))}
    found = _MANLAND_RE.search(plain)
    if not found:
        return None
    symbols = re.findall(r"\{([^}]+)\}", found.group(1))
    if any(sym.lower() in ("t", "x", "e") or "/" in sym for sym in symbols):
        return None
    words = (found.group(4) or "").lower()
    return {"mana": sum(int(x) if x.isdigit() else 1 for x in symbols), "pips": {c.upper(): sum(1 for x in symbols if x.lower() == c) for c in "wubrg" if c in "".join(symbols).lower()},
            "power": int(found.group(2)), "tough": int(found.group(3)), "kw": frozenset(w for w in _MANLAND_KEYWORDS if w in words),
            "team": int(team.group(1)) if (team := _MANLAND_TEAM_RE.search(plain)) else 0}


def pain_of(text: str) -> int:
    """Life a land costs for a colored mana: "This land deals 1 damage to you" or "{T}, Pay 1 life: Add {G} or {U}" (0 for none)."""
    price = 1 if re.search(r"whenever (?:~|this land) becomes tapped, it deals 1 damage to you", text or "", re.I) else 0  # City of Brass
    for pay, what, hurt in _PAIN_RE.findall(text or ""):
        if re.search(r"\{[WUBRGC]\}\{[C]\}", what) or re.search(r"\{[WUBRG]", what) or "any color" in what or "one mana of any" in what:
            price = max(price, int(pay or 0), int(hurt or 0))
    return price


# "{T}: Add {R}. Activate only if you control a Swamp or a Mountain" (Verge lands), "... if this land entered this turn or if you control a basic land" (Hidden Lair)
_COND_LAND_TAP_RE = re.compile(r"^\{t\}: add ((?:\{[wubrg]\}(?: or )?)+)\. activate only if (.*?)\.?$", re.I | re.M)


_ARTIFACT_TAP_RE = re.compile(r"^\{t\}, pay 1 life: add one mana of any color\. activate only if you control an artifact\.?$", re.I | re.M)


def _conditional_taps(text: str) -> list[dict]:
    """The colors a land makes only while a condition holds: {"colors", "types": land types one of which you must control, "basic", "entered"}."""
    out = []
    for found in _COND_LAND_TAP_RE.finditer(text or ""):
        cond = found.group(2).lower()
        types = set(re.findall(r"\b(swamp|island|forest|mountain|plains)\b", cond)) if re.match(r"you control an? ", cond) else set()
        basic = "if you control a basic land" in cond
        entered = bool(re.match(r"(?:this land|~) entered this turn", cond))
        if not (types or basic):
            continue  # a condition the table can't check
        out.append({"colors": set(re.findall(r"\{([WUBRG])\}", found.group(1).upper())), "types": types, "basic": basic, "entered": entered})
    if _ARTIFACT_TAP_RE.search(text or ""):  # Spire of Industry: any color while there is an artifact
        out.append({"colors": set("WUBRG"), "types": set(), "basic": False, "entered": False, "artifact": True})
    return out


def _restricted_land_taps(text: str) -> tuple[frozenset, set]:
    """Any-color taps that only pay for some spells (Maelstrom of the Spirit Dragon): (the words of what they may cast, the colors)."""
    words, colors = set(), set()
    for line in (text or "").split("\n"):
        if _TAP_ADD_RE.match(line.strip()) and re.search(r"any color|any one color", line, re.I) and (only := restriction_of(line)):
            words |= only
            colors |= set("WUBRG")
    return frozenset(words), colors


_LAND_SCALE_RE = re.compile(r"^\{(\d+)\}, \{t\}: add \{([wubrg])\} for each (swamp|island|forest|mountain|plains) you control", re.I | re.M)
_LAND_DOUBLE_RE = re.compile(r"^\{t\}: add ((?:\{c\}){2,3})(?:\.| this land deals)", re.I | re.M)


def _land_scale(text: str) -> dict | None:
    """Cabal Coffers: "{2}, {T}: Add {B} for each Swamp you control". What it nets is the Swamps less the {2} it asks for."""
    if re.search(r"\{2\}, \{t\}: add \{b\} for each black creature card in your graveyard", (text or "").lower()):  # Crypt of Agadeem
        return {"cost": 2, "color": "B", "type": "black_yard"}
    found = _LAND_SCALE_RE.search(text or "")
    return {"cost": int(found.group(1)), "color": found.group(2).upper(), "type": found.group(3).lower()} if found else None


def land_amount(text: str) -> int:
    """How much one tap of a land makes: Ancient Tomb's {C}{C}, a Workshop-style {C}{C}{C}. Plain lands make one."""
    found = _LAND_DOUBLE_RE.search(text or "")
    return found.group(1).count("{") if found else 1


_CASH_RE = re.compile(r"^(?:\{(\d+)\}, )?(?:\{t\}, )?sacrifice [^:\n]+: (?:exile any number of target players' graveyards\. )?draw (a|two|three) cards?\.?$", re.I | re.M)


def _cash_of(text: str) -> dict | None:
    """A rock that gives itself up for cards (Mind Stone: {1}, {T}, Sacrifice: draw a card): {"cost": mana, "cards": drawn}."""
    found = _CASH_RE.search(text or "")
    return {"cost": int(found.group(1) or 0), "cards": _LOOT_COUNT[found.group(2).lower()]} if found else None


def _saga_land_of(low_text: str) -> dict | None:
    """Urza's Saga: a land that taps for {C} from chapter I, can make a Construct during chapter II, and fetches a cheap artifact at chapter III
    before it is sacrificed. None for any other card."""
    if not re.search(r"^i \u2014 this saga gains \"\{t\}: add \{c\}\.\"", low_text, re.M):
        return None
    construct = re.search(r"^ii \u2014 this saga gains \"\{2\}, \{t\}: create a 0/0 colorless construct artifact creature token with 'this token gets \+1/\+1 for each (artifact) you control", low_text, re.M)
    plain = re.search(r"^ii \u2014 this saga gains \"\{2\}, \{t\}: create a 0/0 colorless construct", low_text, re.M)
    return {"construct": "artifacts" if construct else bool(plain),
            "fetch": bool(re.search(r"^iii \u2014 search your library for an artifact card with mana cost \{0\} or \{1\}, put it onto the battlefield", low_text, re.M))}


_EACH_LAND_IS_RE = re.compile(r"^each land is an? (swamp|forest|island|mountain|plains)(?: in addition to its other land types)?\.?$", re.I | re.M)  # Urborg, Yavimaya: every land taps for that color
_BASIC_COLOR = {"swamp": "B", "forest": "G", "island": "U", "mountain": "R", "plains": "W"}
_LANDS_ANY_RE = re.compile(r"^lands you control have \"\{t\}: add one mana of any (?:one )?color\.\"$", re.I | re.M)  # Chromatic Lantern: every land fixes
# "{1}: Add {U}, {R}, or {W}": one mana in, one mana of another color out, so it only changes a color
_FIXER_RE = re.compile(r"^\{1\}(, \{t\})?: add (one mana of any color|(?:\{[wubrg]\},? )+or \{[wubrg]\})\.", re.I | re.M)
# mana that depends on what else is in play: (kind of card it must be, pattern, what the board is asked)
_BOARD_MANA = (
    ("Artifacts", r"^\{t\}: add one mana of any color\. activate only if you control a dragon\.?$", "dragon"),  # Mox Jasper
    ("Artifacts", r"^\{t\}: add \{c\} for each artifact you control named ", "named"),  # Powerstone Shard
    ("Creatures", r"^\{t\}: untap target forest\.?$", "untap_forest"),  # Arbor Elf
    ("Creatures", r"^\{t\}: untap target (?:basic )?land\.?$", "untap_land"),  # Voyaging Satyr, Ley Druid
    ("Creatures", r"^\{t\}: add \{c\} for each halfling you control\.?$", "halflings"),  # The Notary Hobbits
    ("Creatures", r"^\{t\}: choose a color\. add one mana of that color for each different power among creatures you control\.?$", "powers"),  # Loot, the Nexus
    ("Creatures", r"^\{t\}: add x mana of any one color, where x is [^.]*'s power\.?$", "own_power"),  # Mona Lisa
    ("Creatures", r"^tap an untapped artifact you control: add \{u\}\.?$", "artifacts"),  # Urza, Lord High Artificer
    ("Creatures", r"^\{t\}, tap an untapped permanent you control: add one mana of any color\.?$", "helper"),  # Gene Pollinator
    ("Artifacts", r"^\{t\}, tap an untapped creature you control: add one mana of any color\.?$", "helper_creature"),  # Dragonbroods' Relic
)
# Prismatic Lens, Stonework Packbeast: two mana go in (the Lens's own among them) and one of any color comes out
_LOSSY_FIXER_RE = re.compile(r"^(?:\{1\}, \{t\}|\{2\}): add one mana of any color\.", re.I | re.M)
_MAIN_PHASE_MANA_RE = re.compile(r"^at the beginning of your first main phase, add ((?:\{[wubrgc]\})+)\.( spend this mana only [^\n]*)?$", re.I | re.M)


def _classify(entry: CardEntry, info: dict) -> dict:
    """What one card does for the mana game: {kind: land|rock|dork|landramp|spell, mv, makes: set of
    colors, amount (mana per tap), tapped (enters tapped)}."""
    category = categorize(entry.type_line)
    text = info.get("oracle_text") or ""
    mv = int(entry.cmc or info.get("cmc") or 0)
    base = {"kind": "spell", "mv": mv, "makes": set(), "amount": 0, "tapped": False, "draw": _draw_info(entry, text, info.get("mana_cost") or "")}
    fixes = _FIXER_RE.search(text)
    if category not in ("Lands", "Basic Lands") and _LOSSY_FIXER_RE.search(text) and (re.search(r"^\{t\}: add ", text, re.I | re.M) or re.search(r"^\{2\}: add ", text, re.I | re.M)):
        base["lossy_fixer"] = True
    elif fixes and category not in ("Lands", "Basic Lands") and (not fixes.group(1) or not re.search(r"^\{t\}: add ", text, re.I | re.M)):
        base["fixer"] = set("WUBRG") if "any color" in fixes.group(2).lower() else {c.upper() for c in re.findall(r"\{([wubrg])\}", fixes.group(2), re.I)}
    if category in ("Lands", "Basic Lands") and re.search(r"(?im)^creatures you control can't attack\.?$", text) and re.search(r"(?im)^when (?:this land|.+?) enters(?: the battlefield)?, sacrifice a land\.?$", text):
        # Glacial Chasm: a land that costs a land, taps for nothing and stops your attacks. Its own kind, so nothing that reaches for a
        # mana land ever takes it by mistake; the game decides when it is worth playing (turn_clock's haven_* rules)
        upkeep = re.search(r"(?im)^cumulative upkeep\W+pay (\d+) life", text)
        return {**base, "kind": "haven", "mv": 99, "paid_mv": True, "makes": set(), "amount": 0,
                "haven": {"life": int(upkeep.group(1)) if upkeep else 0,
                          "shield": bool(re.search(r"(?im)^prevent all damage that would be dealt to you\.?$", text))}}
    if category in ("Lands", "Basic Lands"):
        tapped, rule = tapped_rule(text)
        conds = _conditional_taps(text)
        kept_text = "\n".join(ln for ln in text.split("\n") if not ((_COND_LAND_TAP_RE.match(ln.strip()) or _ARTIFACT_TAP_RE.match(ln.strip())) and conds)
                              and not (re.search(r"any (?:one )?color", ln, re.I) and _TAP_ADD_RE.match(ln.strip()) and restriction_of(ln)))
        makes = _land_produces({"type_line": entry.type_line, "oracle_text": kept_text})
        extra_only, extra_colors = _restricted_land_taps(text)
        # "Add {C}" lands and utility lands still make mana even with no colors
        amount = land_amount(text)
        front = entry.type_line.split("//")[0]
        types = {w.lower() for w in re.findall(r"[A-Za-z]+", front.split("\u2014")[1])} if "\u2014" in front else set()
        low_text = text.lower()
        if re.search(r"add one mana of the chosen color|mana of any type that a land an opponent controls could produce", low_text):  # Crossroads Village, Exotic Orchard: the color it needs most
            makes = set(makes) | set("WUBRG")
        thriving = re.search(r"as (?:it|~|this land) enters, choose a color other than (white|blue|black|red|green)", low_text)
        thriving = thriving if "or one mana of the chosen color" in low_text else None
        if thriving:  # the table picks the one color the deck wants most
            makes = set(makes) | set("WUBRG")
        legend_land = "add one mana of any color among legendary permanents you control" in low_text  # Plaza of Heroes: only their colors
        if legend_land:
            makes = (set(makes) - set("WUBRG")) | {"C"}
        if _saga_land_of(low_text):
            makes = set(makes) | {"C"}
        reflect = bool(re.search(r"add one mana of any (?:type|color) that a land you control could produce", low_text))  # Reflecting Pool: what the other lands make
        full = set(makes) | {c for cond in conds for c in cond["colors"]}
        if re.search(r"search your library for up to two basic land cards that share a land type", low_text):  # Myriad Landscape taps for {C} itself
            makes, full = {"C"}, {"C"}
        return {**base, "kind": "land", "makes": full or ({"C"} if extra_only else makes), "makes_base": set(makes) if conds else None,
                "cond_makes": conds or None,
                "upgrade": ({"only": extra_only, "makes": frozenset(extra_colors - set(makes))} if extra_only and extra_colors - set(makes) else None),
                "legend_land": legend_land,
                "thriving": {"white": "W", "blue": "U", "black": "B", "red": "R", "green": "G"}[thriving.group(1)] if thriving else None,
                "reflect": reflect, "amount": amount, "tapped": tapped, "tapped_rule": rule, "types": types,
                "snow": "snow" in front.split("\u2014")[0].lower(), "basic": "Basic" in front, "scry": _scry_of(text), "pain": pain_of(text), "manland": manland_of(text, entry.name), "scale": _land_scale(text),
                "lands_are": ({_BASIC_COLOR[m.group(1).lower()]} if (m := _EACH_LAND_IS_RE.search(text)) else None),
                "saga": _saga_land_of(low_text),
                "grow_land": ({"mana": int(g.group(1)), "counters": {"one": 1, "two": 2, "three": 3}[g.group(2).lower()]} if (g := _GROW_LAND_RE.search(text)) else None),
                "lands_needed": (5 if re.search(r"^\{t\}: add \{c\}\{c\}\. activate only if you control five or more lands\.?$", low_text, re.M) else 0),  # Temple of the False God
                "crucible": bool(re.search(r"^\{1\}\{r\}, \{t\}: put a pressure counter on (?:~|this land)\.", low_text, re.M)
                                 and re.search(r"^\{1\}\{r\}, \{t\}, remove two pressure counters from (?:~|this land) and sacrifice it: create a 4/4 red hellion creature token with haste", low_text, re.M)),
                "fetch_sac": bool(re.search(r"^\{t\}, (?:pay 1 life, )?sacrifice (?:~|this land): search your library for [^.]*card, put it onto the battlefield", low_text, re.M)),
                "splits": bool(re.search(r"\{2\}, \{t\}, sacrifice (?:~|this land): search your library for up to two basic land cards that share a land type, put them onto the battlefield tapped", low_text)),  # Myriad Landscape
                "hatches": "put a hatchling counter on" in low_text,
                "bounce": bool(re.search(r"when (?:~|this land) enters(?: the battlefield)?, return a land you control to its owner's hand", low_text)),
                "ruins": bool(re.search(r"\{1\}\{u\}, \{t\}: put target artifact card from your graveyard on top of your library", low_text)),  # Academy Ruins
                "taxed": bool(re.search(r"when (?:~|this land) enters, sacrifice it unless you tap an untapped permanent you control", low_text)),  # Command Bridge
                "devotion_mana": bool(re.search(r"\{2\}, \{t\}: choose a color\. add an amount of mana of that color equal to your devotion to that color", low_text)),  # Nykthos
                "chosen_type_mana": bool(re.search(r"\{t\}: add one mana of any color\. spend this mana only to cast a creature spell of the chosen type", low_text))}
    if category == "Artifacts" and re.search(r"^\{t\}: add one mana of any color among legendary creatures and planeswalkers you control", text, re.I | re.M):
        return {**base, "kind": "rock", "mv": 0, "makes": {"C"}, "amount": 0, "tapped": False, "legend_mox": True}  # Mox Amber: mana once a legend is in play
    for wanted, pattern, asked in _BOARD_MANA:
        if category == wanted and re.search(pattern, text, re.I | re.M):
            return {**base, "kind": "rock" if wanted == "Artifacts" else "dork", "makes": {"C"}, "amount": 0, "tapped": False, "board_mana": asked, "name": entry.name}
    if category == "Artifacts" and re.search(r"^multikicker \{2\}", text, re.I | re.M) and re.search(r"^\{t\}: add \{c\} for each charge counter on", text, re.I | re.M):
        return {**base, "kind": "rock", "mv": 2, "makes": {"C"}, "amount": 1, "tapped": False, "paid_mv": True}  # Everflowing Chalice: kicked once, for {2}
    if mv <= 3 and category in ("Artifacts", "Creatures", "Enchantments"):
        timed = _MAIN_PHASE_MANA_RE.search(text)  # "At the beginning of your first main phase, add {R}{R}.": a rock that pays from next turn on, with no tapping
        if timed:
            amount = timed.group(1).count("{")
            only = restriction_of(timed.group(0)) if timed.group(2) else None
            if not timed.group(2) or only:
                row = {**base, "kind": "rock", "makes": set(re.findall(r"[WUBRG]", timed.group(1).upper())) or {"C"}, "amount": amount, "tapped": True}
                if only:
                    row["only"] = only
                return row
    if mv <= 3:
        found = repeatable_mana(text) if category in ("Artifacts", "Creatures", "Enchantments") else None
        locked = (repeatable_mana(text, restricted=True) if not found and category in ("Artifacts", "Creatures", "Enchantments") else None)
        if locked and not _CONDITIONAL_MANA_RE.search(_BARRED_RE.sub("", _RESTRICT_RE.sub("", text))):
            tapped = bool(_ENTERS_TAPPED_RE.search(text)) and not _CONDITIONAL_TAPPED_RE.search(text)
            return {**base, "kind": "dork" if "Creature" in entry.type_line else "rock", "makes": locked[1], "amount": locked[0], "tapped": tapped, "only": locked[2]}
        if found:
            tapped = bool(_ENTERS_TAPPED_RE.search(text)) and not _CONDITIONAL_TAPPED_RE.search(text)
            kind = "dork" if "Creature" in entry.type_line else "rock"
            more = repeatable_mana(text, restricted=True) if category in ("Artifacts", "Creatures", "Enchantments") else None
            upgrade = ({"only": more[2], "makes": frozenset(more[1] - found[1])} if more and more[1] - found[1] else None)
            extra = {"amount": more[0] - found[0], "makes": more[1], "only": more[2]} if more and more[0] > found[0] else None
            return {**base, "kind": kind, "makes": found[1], "amount": found[0], "tapped": tapped, "upgrade": upgrade, "extra_only": extra,
                    "cash": _cash_of(text) if kind == "rock" else None, "lands_any": bool(_LANDS_ANY_RE.search(text))}
    if category == "Artifacts" and _NO_UNTAP_RE.search(text):  # Basalt Monolith: {C}{C}{C} once; paying {3} to untap it nets nothing
        big = re.search(r"^\{t\}: add ((?:\{c\}){2,4})\.?$", text, re.I | re.M)
        if big and re.search(r"^\{\d+\}: untap ", text, re.I | re.M):
            return {**base, "kind": "rock", "makes": {"C"}, "amount": big.group(1).count("{"), "tapped": False, "once": True}
    front = entry.type_line.split("//")[0]
    short = entry.name.split(" // ")[0].lower()
    extra = (_land_ramp(text, not re.search(r"Instant|Sorcery", front), (short, short.split(",")[0]))
             if mv <= 4 and "Land" not in entry.type_line else None)
    if extra is not None:
        return {**base, "kind": "landramp", "mv": mv + extra, "activation": extra, "amount": 1, "ramp_lands": _ramp_lands(text), "extra_land_to_hand": bool(_LANDS_IN_HAND_RE.search(text)),
                "sac_land": bool(re.search(r"^(?:sacrifice a land\.|as an additional cost to cast this spell, sacrifice a land\.)", text, re.I | re.M)),
                "rebound": bool(re.search(r"^rebound\b", text, re.I | re.M))}
    return base


def land_side_of(entry: CardEntry, info: dict, back: dict | None) -> dict | None:
    """The land on the other face of a modal double-faced card (Malakir Rebirth // Malakir Mire): a whole land card that
    can be played instead of casting the front. None for every other card. `back` is the other face from the card stats."""
    front_type = (entry.type_line or info.get("type_line") or "").split("//")[0]
    if info.get("layout") != "modal_dfc" or "Land" in front_type or not back or "Land" not in (back.get("tl") or ""):
        return None
    text = back.get("x") or ""
    other = replace(entry, type_line=back["tl"], mana_cost="", cmc=0)
    land = _classify(other, {**info, "oracle_text": text, "type_line": back["tl"], "mana_cost": "", "cmc": 0, "layout": None})
    if land.get("kind") != "land":
        return None
    pays = re.search(r"pay (\d+) life", text.lower())
    return {**land, "name": entry.name, "type_line": back["tl"], "mv": 0, "pips": {}, "devo": {}, "creature": False, "permanent": True,
            "targets_creature": False, "land_profile": None, "gain_life": 0, "lose_life": int(pays.group(1)) if pays else 0}


_RAMP_COUNT_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4}


def _ramp_lands(text: str) -> int:
    """How many lands a land-fetching card puts onto the battlefield: "up to two basic land cards ... put them onto the battlefield" is two,
    "put one onto the battlefield and the other into your hand" (Cultivate) is one."""
    for line in text.lower().split("\n"):
        plain = re.sub(r'\([^)]*\)|"[^"]*"', "", line)
        if not _LAND_RAMP_RE.search(plain):
            continue
        found = re.search(r"search your library for (?:up to )?(a|an|one|two|three|four|\d+)\b", plain)
        count = (_RAMP_COUNT_WORDS.get(found.group(1)) or int(found.group(1))) if found and (found.group(1) in _RAMP_COUNT_WORDS or found.group(1).isdigit()) else 1
        if re.search(r"put (?:one|a|that card)[^.]*onto the battlefield[^.]*(?:the other|another|the rest|a second)[^.]*(?:hand|library|graveyard)", plain):
            return max(1, count - 1)
        if re.search(r"put (?:it|that card) onto the battlefield[^.]*(?:hand)", plain):
            return 1
        return count
    return 1


_LANDER_RE = re.compile(r"\bcreate a lander token\b")
LANDER_COST = 2  # "{2}, {T}, Sacrifice this token: Search your library for a basic land card ..."


def _land_ramp(text: str, permanent: bool, names: tuple) -> int | None:
    """The mana a card asks on top of its own cost to put a land onto the battlefield (a Lander token's {2}, a "{3},
    Sacrifice this creature:" ability), or None when casting it doesn't lead to one: the search waits for an attack, a
    death or an opponent, hangs on a condition, costs another card or permanent, or only trades land for land."""
    header = ""
    for line in text.lower().split("\n"):
        if not line.startswith("\u2022"):
            header = line
        if "remove a counter from" in header and "choose one" in header:
            continue  # Reconnaissance Partition: the search waits for the creature to tap, and the game does that
        plain = re.sub(r'\([^)]*\)|"[^"]*"', "", line)
        for name in names:
            plain = plain.replace(name, "this card")
        lander = _LANDER_RE.search(plain)
        search = _LAND_RAMP_RE.search(plain)
        if not (lander or search) or "that many land cards" in plain or "up to x " in plain:
            continue
        cost = re.match(r'([^:."]*):', plain)
        extra = LANDER_COST if lander and not search else 0
        if cost:
            parts = [p.strip() for p in cost.group(1).split(" \u2014 ")[-1].split(",")]
            if not all(re.fullmatch(r"(?:\{[^}]+\})+|sacrifice (?:this \w+|~)", p) for p in parts):
                continue
            extra += sum(int(s) if s.isdigit() else 1 for p in parts for s in _SYMBOL_RE.findall(p) if s not in ("t", "q"))
            return extra
        before = plain[:(search or lander).start()]
        if re.search(r"\bif (?!you do\b)[^.]*$", before):
            continue  # only the sentence that does it: a kicker's "instead" comes after
        if permanent:
            trigger = header if line.startswith("\u2022") else plain
            chapter = re.match(r"([ivx]+)(?:, [ivx]+)* \u2014 ", trigger)
            if chapter and chapter.group(1) != "i" or not _arrives_with(trigger):
                continue
        elif lander and not search and "target" in plain:
            continue  # the Lander comes after something done to a target
        spree = re.match(r"\+ ((?:\{[^}]+\})+) \u2014 ", plain)
        if spree:
            extra += sum(int(s) if s.isdigit() else 1 for s in _SYMBOL_RE.findall(spree.group(1)))
        return extra
    return None


def is_artifact_card(card: dict) -> bool:
    """For the artifact count: an artifact land still counts once it is on the battlefield."""
    return "Artifact" in (card.get("type_line") or "").split("//")[0]


def own_mana(text: str) -> dict | None:
    """What a "{T}: Add ..." or "{0}: Add ..." line makes: {"colors", "amount" (a number, or "power"), "tap",
    "noncreature_only"}; None when there is no such line or the amount depends on something else."""
    match = _OWN_MANA_RE.search(text or "")
    if not match or _CONDITIONAL_MANA_RE.search(text) or _NO_UNTAP_RE.search(text):
        return None
    what = match.group(2).lower()
    symbols = [s.upper() for s in _SYMBOL_RE.findall(what)]
    colors = {s for s in symbols if s in _BASIC_FOR_COLOR}
    if "any color" in what or "any one color" in what or "any combination of colors" in what:
        colors = set(_BASIC_FOR_COLOR)
    if re.search(r"equal to [^.]*\bpower\b|where x is [^.]*(?:~'s|its|this creature's) power", what) and "greatest" not in what:
        amount = "power"
    elif re.search(r"\bx\b|equal to|for each", what):
        return None
    elif what.startswith(("two mana", "three mana")):
        amount = 2 if what.startswith("two") else 3
    elif " or " in what:
        amount = 1
    else:
        amount = sum(1 for s in symbols if s in _BASIC_FOR_COLOR or s == "C") or (2 if what.startswith("two mana") else 3 if what.startswith("three mana") else 1)
    return {"colors": colors, "amount": amount, "tap": match.group(1).lower() == "{t}", "noncreature_only": bool(match.group(3))}


def castable_cost(cost: str, mv: int) -> tuple[str, int, int]:
    """(cost without Phyrexian symbols, mana left to pay, life paid): a commander like K'rrik is cast by paying life."""
    paid = len(_PHYREXIAN_RE.findall(cost or ""))
    return _PHYREXIAN_RE.sub("", cost or ""), mv - paid, 2 * paid


def _commander_info(e: CardEntry, info: dict) -> dict:
    cost, mv, life = castable_cost(e.mana_cost or info.get("mana_cost") or "", int(e.cmc or info.get("cmc") or 0))
    text = (info.get("oracle_text") or "").replace(e.name.split(",")[0], "~")
    return {"mv": mv, "mana_cost": cost, "name": e.name, "life": life, "own_mana": own_mana(text)}


def _can_pay_pips(pips: dict[str, int], sources: list[set[str]]) -> bool:
    """Whether each colored pip can be paid by a distinct source (colorless sources can't pay a pip)."""
    needed = [col for col, n in pips.items() for _ in range(n)]
    if not needed:
        return True
    taken = [False] * len(sources)

    def assign(i: int) -> bool:
        if i == len(needed):
            return True
        for j, makes in enumerate(sources):
            if not taken[j] and needed[i] in makes:
                taken[j] = True
                if assign(i + 1):
                    return True
                taken[j] = False
        return False

    return assign(0)


def _opening_hand(deck: list[dict], rng: random.Random) -> tuple[list[dict], list[dict], int]:
    """(hand, library, mulligans) with a free first mulligan and London mulligans after."""
    mulligans = 0
    while True:
        shuffled = deck[:]
        rng.shuffle(shuffled)
        hand, library = shuffled[:7], shuffled[7:]
        score = sum(1 if c["kind"] == "land" or c.get("land_side") else 0.5 if c["kind"] in ("rock", "dork", "landramp") and c["mv"] <= 2 else 0 for c in hand)
        lands = sum(1 for c in hand if c["kind"] == "land" or c.get("land_side"))
        keepable = 2 <= lands <= 5 and 2 <= score <= 5.5
        if keepable or mulligans >= 3:
            for _ in range(max(0, mulligans - 1)):  # free first mulligan: bottom one card per mulligan after it
                lands_in = [c for c in hand if c["kind"] == "land"]
                bottom = (lands_in[-1] if len(lands_in) > 3 else max(hand, key=lambda c: (c["kind"] == "spell", c["mv"])))
                hand.remove(bottom)
                library.append(bottom)
            return hand, library, mulligans
        mulligans += 1


def source_of(entry: dict) -> set:
    """One mana source as the color set the payment code works with (a pain land keeps its price)."""
    if entry.get("upgrade"):
        made = UpgradedMana(entry["makes"])
        made.upgrade_only, made.upgrade_makes = entry["upgrade"]["only"], entry["upgrade"]["makes"]
        return made
    if entry.get("only"):
        made = RestrictedMana(entry["makes"])
        made.only = entry["only"]
        return made
    if entry.get("pain"):
        made = PainMana(entry["makes"])
        made.price = entry["pain"]
        return made
    return set(entry["makes"])


def extras_of(entry: dict) -> list:
    """The mana a source adds on top when it is spent on the right thing."""
    extra = entry.get("extra_only")
    if not extra:
        return []
    out = []
    for _ in range(extra["amount"]):
        made = RestrictedMana(extra["makes"])
        made.only = extra["only"]
        out.append(made)
    return out


LAND_SIDE_UNTIL = 5  # lands on the battlefield before a two-faced card is kept for its spell


class Table:
    """One game's mana state: hand, library and the permanents that make mana. `begin_turn` does the
    draw, the land drop and the ramp casting for a turn; the Turn Clock then spends what's left."""

    def __init__(self, deck: list[dict], deck_colors: set[str], rng: random.Random):
        self.deck_colors = deck_colors
        self.hand, self.library, self.mulligans = _opening_hand(deck, rng)
        self.opening_lands = sum(1 for c in self.hand if c["kind"] == "land" or c.get("land_side"))
        self.battlefield: list[dict] = []  # {"makes", "amount", "ready_turn", "land"}
        self.played: set[str] = set()  # normalized names of lands and ramp already on the battlefield
        self.auto_draw = True  # cast pure card-draw spells with mana left over after ramp (the Turn Clock turns this off)
        self.devotion = None   # set by the clock: color -> devotion, for Nykthos
        self.skip_draw = False  # set by the clock while Necropotence is in play
        self.legend_colors = None  # set by the clock: the colors of the legendary creatures and planeswalkers in play, for Mox Amber
        self.board_mana = None  # set by the clock: (amount, colors) a source that counts the board makes right now
        self.lossy_fixers = None  # set by the clock: whether a creature that trades two mana for a color is in play
        self.fixers = None  # set by the clock: the colors each color-changing creature in play can give one mana
        self.engines = 0       # extra cards drawn every turn by draw engines on the battlefield
        self.fodder = None     # set by the Turn Clock: fodder(kind) gives a function that sacrifices one, or None
        self.has_creature = None  # set by the Turn Clock: whether there is a creature of yours to target
        self.alive = None      # set by the Turn Clock: whether a creature is still on the battlefield (an Eldrazi Spawn's mana goes with it)
        self.sacrificed = None  # set by the Turn Clock: gives up the creature a spent one-shot mana source was
        self.on_sacrifice = None  # set by the Turn Clock: a land (the card) or a token (no card) was sacrificed
        self.creature_types = None  # set by the Turn Clock: the creature types on the battlefield, lower case
        self.black_yard = None    # set by the Turn Clock: black creature cards in the graveyard (Crypt of Agadeem)
        self.turn = 0
        self.lands_any = False  # Chromatic Lantern is out: every land makes any color
        self.impulse_engines: list[int] = []  # engines whose card is gone if not played: how many turns it keeps
        self.cast_log: list[dict] = []  # ramp and draw spells cast here, for the Turn Clock's cast triggers
        self.land_played: dict | None = None  # the card played as this turn's (first) land drop
        self.lands_played: list[dict] = []    # every land played at the start of this turn
        self.land_drops = 1    # land drops a turn: the Turn Clock raises it for Exploration, Azusa, Icetill ...
        self.opponents = 3     # for "enters tapped unless you have two or more opponents"
        self.board_types = None  # set by the Turn Clock: the permanent types on the battlefield, for "unless you control a planeswalker"
        self.max_hand = 7      # set by the Turn Clock: Reliquary Tower makes it None (no maximum)
        self.drawn = 0         # cards drawn this turn
        self.most_opponent_lands = None  # set by the Turn Clock: the most lands any opponent has ("unless your opponents control eight or more")
        self.lowest_life = None   # set by the Turn Clock: the lowest life total at the table right now ("unless a player has 13 or less life")
        self.regrow_hook = None   # set by the Turn Clock: (kind, n) puts the best fitting cards of the graveyard in the hand; (kind, 0) asks if there is one
        self.discard_hook = None  # set by the Turn Clock: throws cards away from the hand (a loot)
        self.yard_sink = None     # set by the Turn Clock: where surveilled cards go (the graveyard)
        self.scried = 0           # times scried or surveilled
        self.discount_for = None  # set by the Turn Clock: cards a spell costs less right now (affinity, delve, "costs {1} less if ...")
        self.life_symbols = 4  # Phyrexian symbols the deck pays life for over a game (2 life each)
        self.extra_now = 0     # "you may play an additional land this turn" spells cast so far this turn
        self.top_lands = False  # "you may play lands from the top of your library": the top land is played before one from the hand
        self.drops_used = 0
        self.held_drops = 0    # land drops kept back for after combat (Glacial Chasm)
        self.untapped_lands = False  # "Lands you control enter untapped" (The Wandering Minstrel, Warp Speed)
        self.double_draws = False    # "If you would draw a card except the first one you draw in each of your draw steps, draw two cards instead"
        self.rebounding: list[dict] = []  # land ramp with rebound, cast at the next upkeep for free
        self.treasures_spent = 0   # Treasures sacrificed for mana so far (Mirkwood Bats counts each one)
        self.produced = 0   # mana the table can make this turn
        self.pool = 0       # ...of which is still unspent after ramp

    def enters_tapped(self, land: dict, turn: int) -> bool:
        """Whether this land comes in tapped if it is played now: for good, or because its condition isn't met."""
        if land.get("tapped"):
            return True
        rule = land.get("tapped_rule")
        if not rule:
            return False
        lands = [p for p in self.battlefield if p["land"]]
        kind = rule["kind"]
        if kind == "legend":
            return not (self.legend_colors and self.legend_colors())
        if kind == "other_lands_max":
            return len(lands) > rule["n"]
        if kind == "other_lands_min":
            return len(lands) < rule["n"]
        if kind == "basics_min":
            return sum(1 for p in lands if p.get("basic")) < rule["n"]
        if kind == "types_any":
            return not any(set(rule["types"]) & p.get("types", set()) for p in lands)
        if kind == "type_min":
            return sum(1 for p in lands if rule["type"] in p.get("types", set())) < rule["n"]
        if kind == "board":
            return rule["type"] not in (self.board_types() if self.board_types else set())
        if kind == "opponents_min":
            return self.opponents < rule["n"]
        if kind == "turn_max":
            return turn > rule["n"]
        if kind == "opp_lands_min":
            return not (self.most_opponent_lands and self.most_opponent_lands() >= rule["n"])
        if kind == "life_max":
            return not (self.lowest_life and self.lowest_life() <= rule["n"])
        if kind == "reveal_creature":  # Temple of the Dragon Queen
            held = any(rule["type"] in (c.get("type_line") or "").lower() for c in self.hand if c is not land)
            return not (held or rule["type"] in (self.creature_types() if self.creature_types else ()))
        if kind == "reveal":
            return not any(c is not land and c["kind"] == "land" and set(rule["types"]) & c.get("types", set()) for c in self.hand)
        if kind == "fetch_min_lands":
            return len(lands) + 1 < rule["n"]
        return False

    def on_battlefield_names(self) -> set[str]:
        return self.played

    def land_entry(self, land: dict, turn: int, tapped: bool | None = None) -> dict:
        """The battlefield entry for a land that comes in now."""
        if self.untapped_lands:
            tapped = False
        elif tapped is None:
            tapped = self.enters_tapped(land, turn)
        return {"makes": set(land["makes_base"]) if land.get("makes_base") is not None else land["makes"], "amount": land.get("amount", 1), "ready_turn": turn + (1 if tapped else 0), "land": True,
                "artifact": is_artifact_card(land), "types": land.get("types", set()), "basic": land.get("basic", False), "snow": land.get("snow", False), "name": land.get("name"),
                "scry": land.get("scry", 0), "pain": land.get("pain", 0), "manland": land.get("manland"), "came": turn, "scale": land.get("scale"),
                "reflect": land.get("reflect", False), "lands_are": land.get("lands_are"), "upgrade": land.get("upgrade"),
                "cond_makes": land.get("cond_makes"), "base_makes": set(land["makes_base"]) if land.get("makes_base") is not None else None, "saga": land.get("saga"), "card": land}

    def play_land(self, turn: int) -> dict | None:
        """Plays the best land in hand as a land drop (untapped ones first, then ones that add a missing color); None without one."""
        lands_in_hand = [c for c in self.hand if c["kind"] == "land"]
        whole = None
        if not lands_in_hand:
            # a two-faced card played as its land: while lands are still wanted, or when its front does nothing here
            useful = lambda c: bool(c.get("profile") or c.get("draw") or c.get("waits"))
            short = sum(1 for p in self.battlefield if p["land"]) < LAND_SIDE_UNTIL
            spare = [c for c in self.hand if c.get("land_side") and "until" not in c and (short or not useful(c))]
            if not spare:
                return None
            whole = min(spare, key=lambda c: (useful(c), -c.get("mv", 0)))
            lands_in_hand = [{**whole["land_side"], "whole": whole}]
        have_colors = {col for p in self.battlefield for col in p["makes"]}
        lands_in_hand.sort(key=lambda c: (self.enters_tapped(c, turn), -len((c["makes"] & self.deck_colors) - have_colors), -len(c["makes"])))
        land = lands_in_hand[0]
        if whole is None:
            self.hand.remove(land)
        else:
            self.hand.remove(whole)
        self._mark_played(land)
        if land.get("taxed") and not self.battlefield:
            return land  # Command Bridge with nothing to tap: it is sacrificed
        self.battlefield.append(self.land_entry(land, turn))
        if land.get("bounce"):  # a Karoo: one of your lands goes back to hand, a tapped one by choice (itself if there is no other)
            others = [e for e in self.battlefield[:-1] if e["land"] and e.get("card")]
            back = next((e for e in others if e["ready_turn"] > turn), None) or (others[0] if others else self.battlefield[-1])
            self.battlefield = [e for e in self.battlefield if e is not back]
            self.hand.append(back["card"].get("whole") or back["card"])
        if land.get("fetch_sac") and self.on_sacrifice:  # a fetch land goes to the graveyard; the entry stands for what it found
            self.on_sacrifice(land)
        if land.get("scry"):
            self.scry(land["scry"])
        return land

    def play_extra(self, turn: int) -> list[dict]:
        """Land drops still open once the turn's spells are cast (an Exploration that came down this turn, an "additional land
        this turn" spell): plays those lands. Returns them."""
        n = max(0, self.land_drops - self.held_drops - self.drops_used) + self.extra_now
        self.extra_now = 0
        out = []
        for _ in range(n):
            land = self.play_land(turn)
            if land is None:
                break
            self.drops_used += 1
            out.append(land)
        return out

    def cleanup(self, limit: int | None, value) -> list[dict]:
        """The end-of-turn discard to `limit` cards (None: no maximum): the lowest `value` goes first, the dearest of those
        before the cheap. Cards only exiled to be played aren't in the hand. Returns what was discarded."""
        held = [c for c in self.hand if "until" not in c]
        gone: list[dict] = []
        while limit is not None and len(held) > limit:
            card = min(held, key=lambda c: (value(c), -c.get("mv", 0)))
            held = [c for c in held if c is not card]
            gone.append(card)
        if gone:
            self.hand[:] = [c for c in self.hand if not any(c is g for g in gone)]
        return gone

    def scry(self, n: int, to_yard: list | None = None) -> None:
        """Look at the top n cards and keep a land only while the deck still wants one (and send a spell to the bottom while
        there are too few lands to cast it). `to_yard`: surveil, where what goes away goes to the graveyard."""
        self.scried += 1
        top, rest = self.library[:n], self.library[n:]
        lands = self.lands_seen()
        keep, away = [], []
        for card in top:
            is_land = card["kind"] == "land"
            want_land = lands + sum(1 for k in keep if k["kind"] == "land") < 6
            too_dear = card["mv"] > max(3, sum(p["amount"] for p in self.battlefield if p["land"]) + 2)
            (keep if (is_land and want_land) or (not is_land and not (lands < 3 and too_dear)) else away).append(card)
        if to_yard is not None:
            to_yard.extend(away)
            self.library[:] = keep + rest
        else:
            self.library[:] = keep + rest + away

    def dig(self, n: int, take: int, types: list, never: list, yard: bool = False) -> None:
        """Look at the top n cards and put the `take` best that fit into the hand: a land while the deck still wants one,
        then the dearest spell that can be cast soon. The rest go to the bottom (or the graveyard). `types`: types one of
        which the card must have (empty: any card), `never`: types it must not have."""
        top, below = self.library[:n], self.library[n:]

        def words(card: dict) -> set:
            return {w.lower() for w in re.findall(r"[A-Za-z]+", (card.get("type_line") or "").split("//")[0].split("\u2014")[0])}

        fits = [c for c in top if (not types or words(c) & set(types)) and not words(c) & set(never)]
        want_land = self.lands_seen() + sum(1 for c in self.hand if c["kind"] == "land") < 5
        reach = sum(p["amount"] for p in self.battlefield if p["land"]) + 3
        fits.sort(key=lambda c: (not (c["kind"] == "land" and want_land), c["kind"] == "land", -min(c["mv"], reach)))
        kept = fits[:take]
        self.hand.extend(kept)
        rest = [c for c in top if not any(c is k for k in kept)]
        if yard and self.yard_sink:
            self.yard_sink(rest)
            rest = []
        self.library[:] = below + rest

    def _mark_played(self, card: dict) -> None:
        name = card.get("name")
        if name:
            self.played.update({normalize_name(name), normalize_name(name.split(" // ")[0])})

    def draw(self, n: int, until: int | None = None, first: bool = False) -> None:
        """`until`: cards exiled to be played, gone at the end of this turn (0) or the next (1). `first`: the one card of the draw
        step that a draw replacement (Alhammarret's Archive, Bard) leaves alone."""
        if self.double_draws and not first:
            n *= 2
        self.drawn += n
        for _ in range(n):
            if self.library:
                card = self.library.pop(0)
                self.hand.append(card if until is None else {**card, "until": self.turn + until})

    def take(self, draw: dict, times: int = 1) -> None:
        """The cards of a card's one-off draw (see _draw_info)."""
        self.draw(draw["net"] * times, draw.get("until"))
        for _ in range(times if draw.get("put_land") else 0):  # a land from the hand onto the battlefield, outside the land drop
            lands_in_hand = [c for c in self.hand if c["kind"] == "land"]
            if lands_in_hand:
                have_colors = {col for p in self.battlefield for col in p["makes"]}
                land = min(lands_in_hand, key=lambda c: (self.enters_tapped(c, self.turn), -len((c["makes"] & self.deck_colors) - have_colors), -len(c["makes"])))
                self.hand.remove(land)
                self._mark_played(land)
                self.battlefield.append(self.land_entry(land, self.turn, True if draw["put_land"] == "tapped" else None))
        if draw.get("regrow") and self.regrow_hook:
            self.regrow_hook(draw["regrow"], draw.get("regrow_n", 1) * times)
        if draw.get("fetch"):
            found = next((c for c in self.library if c["kind"] == "land" and (c.get("basic") or draw["fetch"] == "land")), None)
            if found:
                self.library.remove(found)
                self.hand.append(found)
        if draw.get("dig"):
            for _ in range(times):
                self.dig(**draw["dig"])
        if draw.get("loot") and self.discard_hook:
            if draw.get("rummage"):  # the card goes first: it can't be the one just drawn
                self.discard_hook(draw["loot"] * times)
                self.draw(draw["loot"] * times)
            else:
                self.draw(draw["loot"] * times)
                self.discard_hook(draw["loot"] * times)

    def start(self, draw: dict, times: int = 1) -> None:
        """A card with a draw arrives: what it draws at once, and the engine it leaves behind."""
        if not draw.get("later"):
            self.take(draw, times)
        if draw["engine"]:
            if draw.get("until") is None:
                self.engines += 1
            else:
                self.impulse_engines.append(draw["until"])

    def _cash_in(self, spare: int) -> int:
        """A rock that gives itself up for cards (Mind Stone, Hedron Archive) once the lands are plenty and the mana would go
        unused: returns the mana that went into it (the price, and the rock's own tap)."""
        spent = 0
        if sum(1 for p in self.battlefield if p["land"]) < 6:
            return 0
        for p in list(self.battlefield):
            cash = p.get("cash")
            if not cash or p["ready_turn"] > self.turn or spare - spent < cash["cost"] + p["amount"]:
                continue
            self.battlefield.remove(p)
            spent += cash["cost"] + p["amount"]
            self.draw(cash["cards"])
        return spent

    def cast_draw_spells(self, budget: int) -> int:
        """Casts the cheapest card-draw cards in hand that fit `budget` mana, newest cards drawn included;
        returns the mana spent. Engines (a permanent that draws every turn) are cast and then draw each turn.
        "Draw X" spells come last and take what is left, once that makes X at least 2."""
        spent = 0
        while True:
            options = []
            price = {}
            for c in self.hand:
                draw = c.get("draw")
                if not draw or c.get("profile") or c["kind"] != "spell":
                    continue
                cost = 0 if c.get("free") else c["mv"]  # free: exiled to be cast without paying its mana cost
                if c.get("free") and "x" in draw:
                    continue  # X is 0 then
                if self.discount_for and cost:
                    cost = max(sum(c.get("pips", {}).values()), cost - self.discount_for(c))
                if cost + 2 * draw.get("x", 0) > budget - spent and c.get("phyrexian") and self.life_symbols:
                    cost = max(0, cost - min(sum(c["phyrexian"].values()), self.life_symbols))  # pay life for the Phyrexian symbols
                if cost + 2 * draw.get("x", 0) > budget - spent:
                    continue
                if draw.get("sacrifice") and not (self.fodder and self.fodder(draw["sacrifice"])):
                    continue
                if draw.get("creature") and not (self.has_creature and self.has_creature()):
                    continue
                if draw.get("regrow") and not (self.regrow_hook and self.regrow_hook(draw["regrow"], 0)):
                    continue  # nothing there to bring back
                if draw.get("fetch") and sum(1 for x in self.hand if x["kind"] == "land") >= 3:
                    continue  # lands enough
                if draw.get("loot") and (not self.discard_hook or sum(1 for x in self.hand if x["kind"] == "land") < 2 + draw["loot"]):
                    continue  # nothing spare to throw away
                options.append(c)
                price[id(c)] = cost
            if not options:
                return spent + self._cash_in(budget - spent)
            card = min(options, key=lambda c: ("x" in c["draw"], c["mv"], -c["draw"]["net"]))
            give_up = self.fodder(card["draw"]["sacrifice"]) if card["draw"].get("sacrifice") else None
            self.hand.remove(card)
            if give_up:
                give_up()  # after the spell has left the hand: a death trigger can change the hand
            self.cast_log.append(card)
            card["_paid_mv"] = price[id(card)]
            if price[id(card)] < card["mv"] - (self.discount_for(card) if self.discount_for else 0):
                self.life_symbols -= card["mv"] - (self.discount_for(card) if self.discount_for else 0) - price[id(card)]
            spent += price[id(card)]
            self._mark_played(card)
            if "x" in card["draw"]:
                x = (budget - spent) // card["draw"]["x"]
                spent += x * card["draw"]["x"]
                self.draw(x - card["draw"]["less"])
            else:
                look = card.get("look")
                if look:  # Consider, Opt: the scry or surveil comes before the draw
                    self.scry(look["scry"]) if look["scry"] else None
                    if look["surveil"]:
                        fell: list = []
                        self.scry(look["surveil"], to_yard=fell)
                        if self.yard_sink:
                            self.yard_sink(fell)
                self.start(card["draw"])
            self.extra_now += card.get("extra_now", 0)

    def put_ramp(self, c: dict, turn: int) -> int:
        """A mana card or ramp spell, paid for, takes effect. Returns the mana it can tap for right away."""
        self.cast_log.append(c)
        self._mark_played(c)
        return self.ramp_arrives(c, turn)

    def ramp_arrives(self, c: dict, turn: int) -> int:
        """What a mana card does once it is there; a token copy of one arrives this way too, without being cast."""
        hand, battlefield, deck_colors = self.hand, self.battlefield, self.deck_colors
        if c["kind"] == "landramp":
            if c.get("sac_land"):  # Roiling Regrowth, Harrow: one of your lands pays for them
                gone = next((e for e in reversed(battlefield) if e["land"] and e.get("basic")), None) or next((e for e in reversed(battlefield) if e["land"]), None)
                if gone is not None:
                    battlefield.remove(gone)
                    if self.on_sacrifice:
                        self.on_sacrifice(gone.get("card"), gone)
            for _ in range(c.get("ramp_lands", 1)):
                battlefield.append({"makes": self._basic_makes(), "amount": 1, "ready_turn": turn + (0 if self.untapped_lands else 1), "land": True, "basic": True, "types": set()})
            if c.get("rebound"):
                self.rebounding.append(c)
            if c.get("extra_land_to_hand") and self.library:
                hand.append({"kind": "land", "mv": 0, "makes": set(deck_colors), "amount": 1, "tapped": True})
        else:
            ready = turn + (1 if (c["tapped"] or c["kind"] == "dork") else 0)
            if c.get("legend_mox"):  # a legend already in play: its mana counts from the turn the Mox comes down
                cols = self.legend_colors() if self.legend_colors else set()
                c = {**c, "amount": 1 if cols else 0, "makes": cols or {"C"}}
            if c.get("board_mana") and self.board_mana:
                amount, cols = self.board_mana(c, hand)
                c = {**c, "amount": amount, "makes": cols}
            battlefield.append({"makes": c["makes"], "amount": c["amount"], "ready_turn": ready, "land": False,
                                "artifact": c["kind"] == "rock", "only": c.get("only"), "upgrade": c.get("upgrade"), "once": c.get("once", False), "cash": c.get("cash"), "blitz": c.get("blitz"), "dragon_haste": c.get("dragon_haste"), "extra_only": c.get("extra_only"),
                                "card": c})
            if c.get("lands_any"):
                self.lands_any = True
            if ready <= turn and not c.get("only"):
                return c["amount"]
        return 0

    def play_given(self, card: dict, turn: int) -> list[dict]:
        """A land drop with this very card (one exiled to be played), whatever lands are in hand."""
        held = self.hand[:]
        self.hand[:] = [card]
        land = self.play_land(turn)
        back = [c for c in self.hand if c is not card]  # a bounce land returns one of yours
        self.hand[:] = held + back
        if land is None:
            return []
        self.drops_used += 1
        return [land]

    def _basic_makes(self) -> set[str]:
        """The basic land a ramp spell fetches: a color the table is missing."""
        missing = sorted(self.deck_colors - {col for p in self.battlefield for col in p["makes"]})
        return {missing[0]} if missing else (set(sorted(self.deck_colors)[:1]) if self.deck_colors else set())

    def begin_turn(self, turn: int) -> int:
        hand, battlefield, deck_colors = self.hand, self.battlefield, self.deck_colors
        self.turn = turn
        self.drawn = 0
        self.hand[:] = [c for c in self.hand if c.get("until", turn) >= turn]  # exiled cards nobody got to
        if self.skip_draw:  # Necropotence: no draw step, so nothing that triggers in it either
            pass
        else:
            self.draw(1, first=True)
            self.draw(self.engines)
        for c in self.rebounding:  # Terramorph's rebound: the land comes in again at the upkeep
            battlefield.append({"makes": self._basic_makes(), "amount": 1, "ready_turn": turn + (0 if self.untapped_lands else 1), "land": True, "basic": True, "types": set()})
        self.rebounding.clear()
        for keeps in self.impulse_engines:
            self.draw(1, keeps)
        self.land_played = None
        self.lands_played = []
        self.extra_now = 0
        for _ in range(self.land_drops - self.held_drops):
            if self.top_lands and self.library and self.library[0].get("kind") == "land":
                self.hand.append(self.library.pop(0))  # played off the top, the land in hand kept for later
            land = self.play_land(turn)
            if land is None:
                break
            self.lands_played.append(land)
            self.land_played = self.land_played or land
        self.drops_used = len(self.lands_played)
        for p in battlefield:  # Cabal Coffers: a Swamp for each Swamp you control, less the {2} it takes to tap it
            if p.get("scale"):
                if p["scale"]["type"] == "black_yard":  # it taps for {B} itself when that is no better
                    p["amount"] = max(1, (self.black_yard() if self.black_yard else 0) - p["scale"]["cost"])
                    continue
                kin = sum(1 for q in battlefield if q["land"] and p["scale"]["type"] in q.get("types", ()) and q["ready_turn"] <= turn)
                p["amount"] = max(0, kin - p["scale"]["cost"])
        for p in battlefield:  # Nykthos: {2}, tap for the color you are most devoted to (it still taps for {C} when that is no better)
            if p["land"] and (p.get("card") or {}).get("devotion_mana") and self.devotion:
                best = max("WUBRG", key=self.devotion)
                net = self.devotion(best) - 2
                p["amount"] = max(1, net)
                p["makes"] = {"C"} | ({best} if net > 1 else set())
        for p in battlefield:  # Mox Amber: one mana of a color among the legends in play (a legend that arrives later in the turn counts from the next one)
            if (p.get("card") or {}).get("legend_mox") and self.legend_colors:
                cols = self.legend_colors()
                p["amount"], p["makes"] = (1, cols) if cols else (0, {"C"})
        for p in battlefield:
            if (p.get("card") or {}).get("legend_land") and self.legend_colors:
                p["makes"] = {"C"} | self.legend_colors()
        for p in battlefield:  # Powerstone Shard, Loot: as much as the board says
            if (p.get("card") or {}).get("board_mana") and self.board_mana:
                p["amount"], p["makes"] = self.board_mana(p["card"], hand)
        produced = sum(p["amount"] for p in battlefield if p["ready_turn"] <= turn)
        pool = produced
        ramp = sorted((c for c in hand if c["kind"] in ("rock", "dork", "landramp")), key=lambda c: c["mv"])
        for c in ramp:
            if c["mv"] > pool:
                continue
            pool -= c["mv"]
            hand.remove(c)
            got = self.put_ramp(c, turn)
            pool += got
            produced += got
        if self.auto_draw:
            pool -= self.cast_draw_spells(pool)
        self.produced, self.pool = produced, pool
        return produced

    def mana_sources(self, turn: int) -> list[set[str]]:
        """The colors of each unspent mana this turn (the ramp's cost taken from the least colorful first)."""
        self.prune()
        for p in self.battlefield:  # Reflecting Pool: any color another land could make
            if p.get("reflect"):
                p["makes"] = {col for q in self.battlefield if q is not p and q["land"] and not q.get("reflect") for col in q["makes"] if col in "WUBRG"}
        for p in self.battlefield:  # Verge lands, Hidden Lair: the second color only while a Swamp or Mountain (a basic land, or this land's first turn) is there
            if p.get("cond_makes"):
                lands = [q for q in self.battlefield if q["land"]]
                p["makes"] = set(p["base_makes"] or ()) | {
                    col for cond in p["cond_makes"] for col in cond["colors"]
                    if (cond["entered"] and p.get("came") == turn) or (cond["basic"] and any(q.get("basic") for q in lands))
                    or (cond["types"] and any(q.get("types", set()) & cond["types"] for q in lands))
                    or (cond.get("artifact") and (any(q.get("artifact") for q in self.battlefield) or "artifact" in (self.board_types() if self.board_types else ())))}
        short = sum(1 for p in self.battlefield if p["land"])
        also = {col for p in self.battlefield if p.get("lands_are") for col in p["lands_are"]}  # Urborg: every land is a Swamp
        sources = sorted(
            [*((set("WUBRG") if self.lands_any and p["land"] and not p.get("manland") and not isinstance(source_of(p), RestrictedMana)
              else (source_of(p) | also) if also and p["land"] and not p.get("manland") and not isinstance(source_of(p), RestrictedMana) else source_of(p))
             for p in self.battlefield if p["ready_turn"] <= turn and short >= (p.get("card") or {}).get("lands_needed", 0)
             # Glacial Chasm taps for nothing of its own, but Urborg or Chromatic Lantern give it mana
             for _ in range(p["amount"] or int(bool((also or self.lands_any) and (p.get("card") or {}).get("haven"))))),
             *(x for p in self.battlefield if p["ready_turn"] <= turn for x in extras_of(p))],
            key=lambda x: (isinstance(x, RestrictedMana), len(x)),  # mana for only some spells is last in line
        )
        sources = sources[self.produced - self.pool:]
        for colors in self.fixers() if self.fixers else ():  # one of the plainest mana changes color on the way through
            at = next((i for i, x in enumerate(sources) if not isinstance(x, RestrictedMana) and not colors <= x), None)
            if at is not None:
                sources[at] = set(sources[at]) | colors
        lossy = any((p.get("card") or {}).get("lossy_fixer") for p in self.battlefield) or (self.lossy_fixers and self.lossy_fixers())
        if lossy:
            made = set().union(*sources) if sources else set()
            wanted = next((col for c in self.hand for col in c.get("pips", {}) if col in "WUBRG" and col not in made), None)
            plain = [i for i, x in enumerate(sources) if not isinstance(x, RestrictedMana)]
            if wanted and len(plain) >= 2:  # worth losing a mana for a color nothing else gives
                sources = [x for i, x in enumerate(sources) if i not in plain[:2]] + [{wanted}]
        return sorted(sources, key=lambda x: (isinstance(x, RestrictedMana), len(x)))

    def prune(self) -> None:
        """A one-shot source that is a creature (an Eldrazi Spawn) is gone when the creature is."""
        if self.alive:
            self.battlefield = [p for p in self.battlefield if not p.get("body") or self.alive(p["body"])]

    def settle(self, turn: int, spent: int, other: int) -> None:
        """At the end of a turn, use up the one-shot mana (Treasures) that was needed for it. `spent`: mana spent after
        the ramp; `other`: mana that came from somewhere the table doesn't track. Lasting sources are tapped first."""
        self.prune()
        ready = [p for p in self.battlefield if p["ready_turn"] <= turn]
        needed = (self.produced - self.pool) + spent - other - sum(p["amount"] for p in ready if not p.get("once"))
        for source in [p for p in ready if p.get("once")]:
            if needed <= 0:
                break
            used = min(needed, source["amount"])
            source["amount"] -= used
            needed -= used
            if source.get("treasure"):
                self.treasures_spent += used
                if self.on_sacrifice:
                    for _ in range(used):
                        self.on_sacrifice()
        # only a used-up one-shot goes: Cabal Coffers short of Swamps, or Glacial Chasm, makes no mana and stays where it is
        spent_up = [p for p in self.battlefield if not p["amount"] and p.get("once") and p.get("body")]
        self.battlefield = [p for p in self.battlefield if p["amount"] or not p.get("once")]
        for source in spent_up:
            if self.sacrificed:
                self.sacrificed(source["body"])

    def lands_seen(self) -> int:
        """Lands drawn so far: in hand or on the battlefield."""
        return sum(1 for c in self.hand if c["kind"] == "land" or c.get("land_side")) + sum(1 for p in self.battlefield if p["land"])

    def colors_ready(self, turn: int) -> set[str]:
        return {col for p in self.battlefield if p["ready_turn"] <= turn for col in p["makes"]}


def _play(deck: list[dict], commander: dict | None, deck_colors: set[str], rng: random.Random) -> dict:
    table = Table(deck, deck_colors, rng)
    mana_by_turn: list[int] = []
    colors_by_turn: list[set[str]] = []
    commander_cast_turn = None
    cmd_pips = {col: int(round(n)) for col, n in _color_pips(commander["mana_cost"]).items()} if commander else {}
    own = commander.get("own_mana") if commander else None
    for turn in range(1, TURNS + 1):
        produced = table.begin_turn(turn)
        # the commander's own mana, from the turn after it arrives (an amount set by its power can't be known here)
        extra = own["amount"] if own and own["amount"] != "power" and commander_cast_turn is not None else 0
        mana_by_turn.append(produced + extra)
        colors_by_turn.append(table.colors_ready(turn) | (own["colors"] if extra else set()))
        if commander and commander_cast_turn is None and produced >= commander["mv"]:
            sources = [p["makes"] for p in table.battlefield if p["ready_turn"] <= turn for _ in range(p["amount"])]
            if _can_pay_pips(cmd_pips, sources):
                commander_cast_turn = turn
    return {
        "mulligans": table.mulligans, "opening_lands": table.opening_lands, "mana": mana_by_turn, "colors": colors_by_turn,
        "commander_turn": commander_cast_turn, "lands_seen": table.lands_seen(),
    }


def _land_sides(entries: list[CardEntry], gameplay: dict) -> dict:
    """{card name: land side} for the deck's modal double-faced cards with a land on the back (the Turn Clock's stats cache holds the back face)."""
    names = [e.name for e in entries if (gameplay.get(normalize_name(e.name)) or {}).get("layout") == "modal_dfc"]
    if not names:
        return {}
    from .turn_clock import ensure_card_stats  # (turn_clock imports this module, so only now)
    stats = ensure_card_stats(names, need_back=set(names))
    sides = {}
    for e in entries:
        if e.name in names:
            side = land_side_of(e, gameplay.get(normalize_name(e.name)) or {}, (stats.get(normalize_name(e.name)) or {}).get("b"))
            if side:
                sides[e.name] = side
    return sides


def simulate_mana(entries: list[CardEntry], games: int = GAMES_DEFAULT) -> dict | None:
    """Runs the mana goldfish on a Commander deck; None when there's no 99-card library to shuffle."""
    gameplay = gameplay_data_in_index()
    sides = _land_sides(entries, gameplay)
    deck: list[dict] = []
    commander = None
    deck_colors: set[str] = set()
    for e in entries:
        info = gameplay.get(normalize_name(e.name)) or {}
        if e.section == "commander":
            if commander is None:
                commander = _commander_info(e, info)
            deck_colors |= set(_color_pips(e.mana_cost or info.get("mana_cost")))
            continue
        card = _classify(e, info)
        if e.name in sides:
            card["land_side"] = sides[e.name]
        deck_colors |= set(_color_pips(e.mana_cost or info.get("mana_cost")))
        deck.extend([card] * e.quantity)
    if len(deck) < 40:
        return None
    rng = random.Random(SEED)
    runs = [_play(deck, commander, deck_colors, rng) for _ in range(games)]

    def pct(n: int) -> float:
        return round(100.0 * n / games, 1)

    on_curve = {t: pct(sum(1 for r in runs if r["mana"][t - 1] >= t)) for t in range(2, 7)}
    avg_mana = {t: round(sum(r["mana"][t - 1] for r in runs) / games, 2) for t in range(1, 7)}
    out = {
        "games": games,
        "lands": sum(1 for c in deck if c["kind"] == "land"),
        "ramp": sum(1 for c in deck if c["kind"] in ("rock", "dork", "landramp")),
        "mulligan_rate": pct(sum(1 for r in runs if r["mulligans"] > 0)),
        "avg_opening_lands": round(sum(r["opening_lands"] for r in runs) / games, 2),
        "on_curve": on_curve,
        "avg_mana": avg_mana,
        "four_mana_by_turn_4": pct(sum(1 for r in runs if r["mana"][3] >= 4)),
        "stuck_on_two_turn_4": pct(sum(1 for r in runs if r["mana"][3] <= 2)),
        "color_by_turn_4": {
            col: pct(sum(1 for r in runs if col in r["colors"][3])) for col in sorted(deck_colors)
        },
    }
    if commander and commander["mv"]:
        mv = commander["mv"]
        out["commander"] = {
            "name": commander["name"], "mv": mv,
            "on_curve": pct(sum(1 for r in runs if r["commander_turn"] is not None and r["commander_turn"] <= mv)),
            "within_two": pct(sum(1 for r in runs if r["commander_turn"] is not None and r["commander_turn"] <= mv + 2)),
            "life": commander["life"],
        }
        own = commander["own_mana"]
        if own:
            name = commander["name"].split(" // ")[0]
            out["commander_mana"] = (
                f"{name}'s mana grows with its power, which only the Turn Clock follows, so it isn't counted here." if own["amount"] == "power"
                else f"Includes {own['amount']} mana from {name} once it is out"
                     + (" (noncreature spells only)." if own["noncreature_only"] else "."))
    return out


def _deck_and_commander(entries: list[CardEntry]):
    gameplay = gameplay_data_in_index()
    sides = _land_sides(entries, gameplay)
    deck: list[dict] = []
    commander = None
    deck_colors: set[str] = set()
    for e in entries:
        info = gameplay.get(normalize_name(e.name)) or {}
        if e.section == "commander":
            if commander is None:
                commander = _commander_info(e, info)
            deck_colors |= set(_color_pips(e.mana_cost or info.get("mana_cost")))
            continue
        card = _classify(e, info)
        if e.name in sides:
            card["land_side"] = sides[e.name]
        deck_colors |= set(_color_pips(e.mana_cost or info.get("mana_cost")))
        deck.extend([card] * e.quantity)
    return deck, commander, deck_colors


def _with_land_count(deck: list[dict], target_lands: int) -> list[dict]:
    """The same deck with more or fewer lands: extra lands copy the deck's own land mix, cut lands are the
    basics first; the swapped-out or swapped-in cards are plain spells, so the deck stays at 99."""
    deck = list(deck)
    lands = [c for c in deck if c["kind"] == "land"]
    while len(lands) > target_lands:
        victim = next((c for c in reversed(lands) if not c["tapped"] and len(c["makes"]) == 1), lands[-1])
        lands.remove(victim)
        deck.remove(victim)
        deck.append({"kind": "spell", "mv": 3, "makes": set(), "amount": 0, "tapped": False})
    i = 0
    while len(lands) < target_lands and lands:
        deck.remove(next(c for c in reversed(deck) if c["kind"] == "spell" and c["mv"] >= 3)) if any(
            c["kind"] == "spell" and c["mv"] >= 3 for c in deck) else deck.pop()
        copy = dict(lands[i % len(lands)])
        deck.append(copy)
        lands.append(copy)
        i += 1
    return deck


def land_count_curve(entries: list[CardEntry], games: int = 1500, span: int = 5) -> dict | None:
    """How the deck's mana changes with the number of lands, from `span` fewer to `span` more than it has:
    chance of four mana on turn 4, five on turn 5, and of flooding (8+ lands in the first 14 cards).
   """
    deck, commander, deck_colors = _deck_and_commander(entries)
    if len(deck) < 40:
        return None
    current = sum(1 for c in deck if c["kind"] == "land")
    rows = []
    for lands in range(max(28, current - span), min(46, current + span) + 1):
        variant = _with_land_count(deck, lands)
        rng = random.Random(SEED)
        runs = [_play(variant, commander, deck_colors, rng) for _ in range(games)]
        rows.append({
            "lands": lands,
            "four_on_four": round(100.0 * sum(1 for r in runs if r["mana"][3] >= 4) / games, 1),
            "five_on_five": round(100.0 * sum(1 for r in runs if r["mana"][4] >= 5) / games, 1),
            "flood": round(100.0 * sum(1 for r in runs if r["lands_seen"] >= 8) / games, 1),
        })
    return {"current": current, "rows": rows, "games": games}
