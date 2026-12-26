"""Duel -- the Turn Clock goldfish with somebody on the other side of the table.

Two decks play the same engine (turn_clock._game), taking turns, and this module is the referee between them: who
attacks, who blocks, what dies, which removal and board wipes get cast at what, goad, annihilator, the monarch and
poison. The opponent is a real list (another saved deck, or EDHREC's typical deck for a commander), so its creatures
and answers are the ones that deck actually runs.

The choices are rules of thumb, not play skill:
  - blocks: take a free kill, a safe block or a fair trade; chump only to stay alive
  - attacks: swing when no block would be a bad deal, everything when it is lethal, hold back when their board
    threatens to kill
  - removal (own turn only) goes at the commander or the most valuable creature worth a card; a wipe is cast when
    their board is clearly bigger; a creature with an "enters" answer waits for nothing
  - a protection spell is used when mana was left open
Not modelled: counterspells, combat tricks, planeswalkers being attacked or using removal abilities, removal aimed at
anything but creatures. So read the result as "how does this deck hold up against a board that fights back", not as a
win rate.
"""
from __future__ import annotations

import random
import re
from contextlib import contextmanager

from .brewlist_core import gameplay_data_in_index, normalize_name
from .deck_builder import _BASIC_FOR_COLOR, brew_to_card_entries
from . import research
from .turn_clock import COMMANDER_DAMAGE, POISON_KILL, SEED, _LoopOver, _foe_discards, _game, _prepare

MAX_TURN = 15
GAMES = 400
_REMOVAL_WORTH = 5.0   # a creature has to be worth this much before a single-target answer is spent on it

# -- reading answers -------------------------------------------------------------------------------------------------

_X = r"(\d+|x)"
_THEIRS = r" (?:you don't control|your opponents control|target player controls|that aren't of the chosen type)"
_WIPES = (
    (re.compile(r"destroy all (?:other )?(?:non-?\w+ )?(?:creatures|nonland permanents)" + _THEIRS), "destroy", True),
    (re.compile(r"exile all (?:other )?(?:non-?\w+ )?(?:creatures|nonland permanents)" + _THEIRS), "exile", True),
    (re.compile(r"destroy all (?:other )?(?:non-?\w+ )?creatures(?! (?:cards|you control|your opponents control with))"), "destroy", False),
    (re.compile(r"exile all (?:other )?(?:non-?\w+ )?creatures(?! (?:cards|you control))"), "exile", False),
    (re.compile(r"destroy all (?:artifacts and creatures|nonland permanents)"), "destroy", False),
    (re.compile(r"destroy each nonland permanent with mana value x or less"), "destroy", False),  # Gaze of Granite
    (re.compile(r"deals " + _X + r" damage to each (?:other )?(?:non-?\w+ )?creature(?: and (?:each )?planeswalker)? (?:you don't control|your opponents control)"), "damage", True),
    (re.compile(r"deals " + _X + r" damage to each (?:other )?(?:non-?\w+ )?creature(?! your)"), "damage", False),
    (re.compile(r"(?:creatures your opponents control|creatures target player controls) get -" + _X + r"/-(?:\d+|x)"), "shrink", True),
    (re.compile(r"(?:all|each|each other) creatures? gets? -" + _X + r"/-(?:\d+|x)"), "shrink", False),
    (re.compile(r"return (?:all|each) (?:nonland permanents?|creatures?) (?:you don't control|your opponents control|target player controls)"), "bounce", True),
    (re.compile(r"return all (?:nonland permanents|creatures) to their owners' hands"), "bounce", False),
    (re.compile(r"each (?:player|opponent) sacrifices (?:all|each) creatures?"), "exile", False),
)
_TARGET = r"(?:up to one )?(?:other |another )?target (?!noncreature)(?:attacking |blocking |tapped |non-?(?!creature)\w+,? )*"
_ANY_CREATURE = r"(?:creature|nonland permanent|permanent|artifact, creature|artifact or creature|creature or \w+|spell or (?:nonland permanent|creature))"
_SINGLES = (
    (re.compile(r"exile " + _TARGET + _ANY_CREATURE), "exile"),
    (re.compile(r"destroy " + _TARGET + _ANY_CREATURE), "destroy"),
    (re.compile(r"owner of target (?:nonland )?permanent (?:shuffles|puts) it"), "exile"),
    (re.compile(r"put " + _TARGET + r"creature [^.]*(?:bottom|top) of (?:its|their) owner's library"), "exile"),
    (re.compile(r"deals " + _X + r" damage to " + _TARGET + r"creature"), "damage"),
    (re.compile(r"deals " + _X + r" damage (?:to any target|divided)"), "damage"),
    (re.compile(r"target creature (?:an opponent controls |you don't control )?gets -(?:\d+|x)/-" + _X), "shrink"),
    (re.compile(r"return " + _TARGET + _ANY_CREATURE + r"(?! (?:you control|you own|of yours))[^.]*to (?:its|their) owner's hand"), "bounce"),  # not your own: a retreat saves it
    (re.compile(r"(?:target opponent|each opponent|target player) sacrifices (?:a|an) (?:\w+ )?creature"), "edict"),
    (re.compile(r"(?:deals damage equal to its power to|fights) (?:up to one )?(?:other |another )?target creature(?: or planeswalker)? (?:you don't control|an opponent controls)"), "bite"),
    (re.compile(r"target creature has base power and toughness 0/0"), "exile"),
    (re.compile(r"gain control of (?:up to one )?(?:other |another )?target (?:non\w+ |monocolored )?(?:creature|permanent|nonland permanent)(?: an opponent controls| you don't control| that player controls)?(?: with (?:mana value|power) (?:\d+|x) or less)?(?:\.|$)"), "steal"),
)
_EACH_EDICT_RE = re.compile(r"each player sacrifices (?:a|an) (?:\w+ )?creature")
# "As an additional cost to cast ~, sacrifice a creature [or pay {4}]" / "pay X life" / "behold a Dragon or pay {1}": the price the referee has to be able to meet
_EXTRA_COST_RE = re.compile(r"^as an additional cost to cast ~, (?:sacrifice (?:an? |another )?([a-z, ]+?)|pay (x|\d+) life|(?:behold an? [a-z]+|blight \d+)(?= or pay))(?: or pay \{(\d+)\})?\.?\s*$", re.M)
_OPTIONAL_COST_RE = re.compile(r"^as an additional cost to cast ~, (?:you may |choose a creature you control or reveal)", re.M)
_OVERLOAD_RE = re.compile(r"^overload ((?:\{[^}]+\})+)", re.M)
_GOAD_ALL_RE = re.compile(r"goad (?:all|each) creatures?(?: you don't control| your opponents control)")
_GOAD_ONE_RE = re.compile(r"goad (?:up to \w+ )?(?:other |another )?target creature")
_GOADED_AURA_RE = re.compile(r"enchanted creature [^.]*\bis goaded\b")
_ENTERS_LINE_RE = re.compile(r"^(?:when(?:ever)? ~ enters(?: or attacks)?, )(.*)")
_CHAPTER_RE = re.compile(r"^((?:[ivx]+)(?:\s*[,–-]\s*[ivx]+)*)\s*[—–-]\s*(.*)")
_STATIC_SHRINK_RE = re.compile(r"^creatures your opponents control get -\d+/-\d+\.?$")
_ASSUMED_X = 4  # what an X in a damage or shrink wipe is taken to be when it is paid for with mana


def _cost(symbols: str) -> tuple[dict, int]:
    found = [x.lower() for x in re.findall(r"\{([^}]+)\}", symbols)]
    return ({x.upper(): found.count(x) for x in "wubrg" if x in found},
            sum(int(x) if x.isdigit() else 0 if x == "x" else 1 for x in found))


def read_answer(name: str, type_line: str, oracle: str, mana_cost: str = "") -> dict | None:
    """How a card can deal with the other side's creatures, or None. {"single": {...}, "wipe": {...}, "goad": ...};
    "enters" True when it is a permanent doing it as it arrives."""
    front_type = (type_line or "").split("//")[0]
    if "Land" in front_type or "Planeswalker" in front_type:
        return None
    text = (oracle or "").lower()
    front = name.split(" // ")[0]
    for alias in sorted({name, front, front.split(",")[0]}, key=len, reverse=True):
        text = text.replace(alias.lower(), "~")
    text = re.sub(r"\([^)]*\)", "", text)
    text = re.sub(r"\bthis (?:creature|artifact|enchantment|aura|equipment|vehicle|spacecraft|permanent|spell)\b", "~", text)
    permanent = not ("Instant" in front_type or "Sorcery" in front_type)
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if _GOADED_AURA_RE.search(text):
        return {"goad": "aura", "enters": False}
    if permanent:  # only what happens as it arrives, including the modes of "when ~ enters, choose one"
        arriving, modes = [], False
        for ln in lines:
            chapter = _CHAPTER_RE.match(ln) if "Saga" in front_type else None
            if chapter:  # a Saga's first chapter happens as it arrives (Binding the Old Gods, Burn, Burn, Tree and Fern); the later ones wait turns
                if "i" in re.split(r"\s*[,–-]\s*", chapter.group(1).strip()):
                    arriving.append(chapter.group(2))
                continue
            enters = _ENTERS_LINE_RE.match(ln) or re.match(r"when you cast ~, (.*)", ln)
            if _STATIC_SHRINK_RE.match(ln):
                arriving.append(ln)
            elif enters:
                arriving.append(enters.group(1))
                modes = "choose" in enters.group(1)
            elif modes and ln.startswith("•"):
                arriving.append(ln)
            else:
                modes = False
        lines = arriving
    lines = [ln.lstrip("• ") for ln in lines]
    found: dict = {}
    for ln in lines:
        if ("attacking creatures" in ln or "from a graveyard" in ln or "from your graveyard" in ln
                or re.search(r"return (?:it|that card|those cards|them) to the battlefield", ln)):
            continue  # answers that only work mid-combat, effects on graveyards, and flickering your own
        needs_x = re.search(r"if x is (\d+) or more", ln)
        for rx, mode, one_sided in _WIPES:
            hit = rx.search(ln)
            if hit and "wipe" not in found:
                amount = hit.group(1) if hit.groups() else None
                size, extra = int(amount) if amount and amount != "x" else 99, int(needs_x.group(1)) if needs_x else 0
                if amount == "x" and "pay x life" not in text:
                    size = extra = _ASSUMED_X
                found["wipe"] = {"mode": mode, "amount": size, "one_sided": one_sided, "extra": extra}
                if "mana value x or less" in ln:  # X is paid in mana and sets how big a permanent it reaches
                    found["wipe"].update(extra=_ASSUMED_X, max_mv=_ASSUMED_X)
                if "where x is the number of nonartifact creatures destroyed this way" in text:  # Join the Collective
                    found["wipe"]["after"] = "borg"
                elif "return a creature card put into a graveyard this way to the battlefield" in text:  # Necromantic Selection
                    found["wipe"]["after"] = "raise"
        if _EACH_EDICT_RE.search(ln):
            found.setdefault("single", {"mode": "edict", "amount": 0, "each": True})
        if "wipe" in found and needs_x:
            continue
        for rx, mode in _SINGLES:
            hit = rx.search(ln)
            if not hit or "single" in found:
                continue
            if ln[hit.end():].startswith((" you control", " you own")):
                continue
            amount = hit.group(1) if hit.groups() else None
            single = {"mode": mode, "amount": _ASSUMED_X if amount == "x" else int(amount) if amount else 0}
            if amount == "x" and "{x}" in mana_cost.lower():
                single["extra"] = _ASSUMED_X
            for key, rx_limit in (("min_mv", r"mana value (\d+) or greater"), ("max_mv", r"mana value (\d+) or less"),
                                  ("min_power", r"power (\d+) or greater"), ("max_power", r"power (\d+) or less")):
                limit = re.search(rx_limit, ln)
                if limit:
                    single[key] = int(limit.group(1))
            if big := re.search(r"(?:toughness|power or toughness) (\d+) or greater", ln):  # their creatures are one size, power and toughness alike
                single["min_power"] = int(big.group(1))
            if re.search(r"target (?:artifact, enchantment, or )?creature with flying", ln):
                single["fliers"] = True
            if re.search(r"target creature(?: or planeswalker)? that's (?:black|blue|red|green|white)(?: or (?:black|blue|red|green|white))?\b", ln):
                single["half"] = True  # one or two of the five colors: not every creature of theirs
            if mode == "steal":
                if re.search(r"untap (?:that|it)|sacrifice it|until end of turn", ln):
                    continue  # control for a turn, then sacrificed (Slave of Bolas)
                if "mana value x or less" in ln:
                    single.update(max_mv=_ASSUMED_X, extra=_ASSUMED_X)
            if "its controller gains life equal to its power" in ln:
                single["life_back"] = True
            found["single"] = single
        tosses = _foe_discards(ln)
        if tosses:
            found.setdefault("discard", tosses)
        if _GOAD_ALL_RE.search(ln):
            found["goad"] = "all"
        elif _GOAD_ONE_RE.search(ln):
            found["goad"] = "one"
    overload = _OVERLOAD_RE.search((oracle or "").lower())
    if overload and "single" in found:  # the same effect on everything of theirs, for the overload cost
        single = found["single"]
        found["wipe"] = {"mode": single["mode"], "amount": single["amount"] or 99, "one_sided": True, "extra": 0, "cost": _cost(overload.group(1))}
    if not found:
        return None
    price = _EXTRA_COST_RE.search(text)
    if price:
        found["extra_cost"] = {"sacrifice": price.group(1), "life": price.group(2), "or_pay": int(price.group(3) or 0),
                               "forced": price.group(1) is None and price.group(2) is None}
    elif _OPTIONAL_COST_RE.search(text):
        found["extra_cost"] = {}  # an extra the goldfish never needs to pay
    found["enters"] = permanent
    found["cheaper_per_creature"] = "costs {1} less to cast for each creature on the battlefield" in text
    return found


_HALF = "\0half"


def _answers_for(deck: list[dict], commander: dict | None) -> dict:
    """{card name: read_answer(...)} for the cards of one deck that have one."""
    gameplay = gameplay_data_in_index()
    out = {}
    for card in deck + ([commander] if commander else []):
        name = card["name"]
        if name not in out:
            info = gameplay.get(normalize_name(name)) or {}
            out[name] = read_answer(name, card.get("type_line") or "", info.get("oracle_text") or "", info.get("mana_cost") or "")
            if out[name] and "Creature" in (card.get("type_line") or "").split("//")[0]:
                out[name].pop("single", None)   # a creature's own enters trigger does that when it is cast: the table plays it (foe_hit), not the referee
                if not (out[name].get("wipe") or out[name].get("goad")):
                    out[name] = None
        half = card.get("answer_side")  # the other half of an Adventure, split or modal card (Swift End, Spew Flame) is read on its own
        if half and name + _HALF not in out:
            out[name + _HALF] = read_answer(half["name"], half["type_line"], half["text"], half["mana_cost"])
    return {k: v for k, v in out.items() if v}


# -- one side of the table ---------------------------------------------------------------------------------------------

_ENGINE_KEYS = ("on_cast", "landfall", "anthem", "tribe_anthem", "type_anthem", "on_attack", "death", "each_turn_tokens", "each_turn_drain",
                "draw_punish", "activated", "doubles", "stifle", "etb_ping", "art_ping", "ping", "on_gain", "creature_enters", "each_turn_counters", "discount",
                "global_haste", "extra_combat", "outlet")


class Seat:
    """What turn_clock._game talks to (its `link`), one per deck."""

    max_turn = MAX_TURN

    def __init__(self, deck, commander, colors, combos, answers, rng):
        self.answer_cards = answers
        self.rng = rng
        self.foe: Seat | None = None
        self.side = None
        self.stats = {"removed": 0, "wiped": 0, "blocked_deaths": 0, "commander_removed": 0, "wipes_cast": 0, "answers_cast": 0, "stolen": 0, "discarded": 0,
                      "protected": 0, "goaded": 0}
        self.result: dict | None = None
        self.together = False
        self.owed = 0  # sacrifices waiting for the deaths that happen together to be over
        self.game = _game(deck, commander, colors, combos, rng, link=self)
        next(self.game)  # binds self.side and stops before turn 1

    def bind(self, side) -> None:
        self.side = side

    # ---- reading the board

    def perm_of(self, creature):
        return next((p for p in self.side.permanents if p["creature"] is creature), None)

    def base_power(self, c) -> int:
        return self.side.power_of(c) // (2 if c["ds"] else 1)

    def value(self, c) -> float:
        side = self.side
        worth = side.strike_of(c) + 0.5 * max(0, side.toughness_of(c)) + 0.5 * len(side.keywords_of(c))
        perm = self.perm_of(c)
        if perm:
            profile = perm["profile"]
            if perm["commander"]:
                worth += 6
            if any(profile[k] for k in _ENGINE_KEYS):
                worth += 3
        return worth

    def died(self, creature) -> None:
        """One of this side's creatures died, by any means: the other side's death triggers hear of it."""
        self.foe.side.they_lost(creature)

    def their_count(self) -> int:
        return len(self.foe.side.creatures)

    def stun(self, n: int, turn: int, span: int = 1) -> None:
        """`n` of the other side's best creatures can't block on turn `turn` (their own turn counter) and the `span - 1` after it:
        tapped, goaded away, stopped."""
        for c in sorted(self.foe.side.creatures, key=self.foe.value, reverse=True)[:max(0, n)]:
            c.setdefault("cant_block", set()).update(range(turn, turn + span))

    def _steal(self, c) -> None:
        """Gain control of one of the other side's creatures for good: it leaves their board (it doesn't die: nothing triggers) and a
        creature of the same size, type and keywords joins this one, too new to attack unless it has haste. (Its own abilities aren't
        played here, only the body; and its counters count as plain size.)"""
        foe = self.foe
        words = foe.side.keywords_of(c)
        power, tough = c["power"] + c.get("counters", 0), c["tough"] + c.get("counters", 0)
        foe._take(c, "exile")
        self.side.take_control(power, tough, c["subtypes"], bool(c["ds"]), words)
        foe.stats["removed"] += 1
        self.stats["stolen"] += 1

    def foe_discards(self, n: int, how: str = "choice") -> None:
        """The other side throws `n` cards away from hand (`how`: they choose, it is random, or half their hand). They keep what wins:
        removal and wipes, then the cards that cost the most, and let go of a spare land first."""
        foe = self.foe
        hand = foe.side.table.hand
        n = len(hand) // 2 if how == "half" else n
        if how == "random":
            def pick(held):
                return held[self.rng.randrange(len(held))]
        else:
            def pick(held):
                lands = [c for c in held if c.get("kind") == "land"]
                if len(lands) > 1:
                    return lands[0]  # a spare land
                return min(held, key=lambda c: (c.get("name") in foe.answer_cards, c.get("kind") == "land", c.get("mv", 0)))
        before = len(hand)
        foe.side.discard(n, pick)
        self.stats["discarded"] = self.stats.get("discarded", 0) + before - len(hand)

    def kill(self, n: int, how: str = "destroy", amount: int = 0, skip: tuple = (), spare_legendary: bool = False) -> None:
        """`n` of the other side's creatures are dealt with: the best of those it can hit (the worst of them, for a sacrifice, which is
        their choice). `how`: destroy, exile, bounce, damage or shrink by `amount`, sacrifice."""
        foe = self.foe
        if foe._protects():
            return
        mine = max((self.side.power_of(c) for c in self.side.creatures), default=0)
        answer = {"mode": how, "amount": amount}

        def legal(c) -> bool:
            if how == "sacrifice":
                return True
            if skip and set(skip) & set(c["subtypes"]):
                return False
            if how == "steal" and (foe.perm_of(c) or {}).get("commander"):
                return False  # a commander stays theirs here
            if spare_legendary:
                perm = foe.perm_of(c)
                if perm and "Legendary" in (perm["card"].get("type_line") or ""):
                    return False
            return foe._can_hit(c, answer, how != "destroy" or n < 99, mine)
        chosen = sorted((c for c in foe.side.creatures if legal(c)), key=foe.value, reverse=(how != "sacrifice"))[:max(0, n)]
        with self.at_once():
            for c in chosen:
                if any(c is x for x in foe.side.creatures):
                    if how == "steal":
                        self._steal(c)
                        continue
                    foe._take(c, "sacrifice" if how == "sacrifice" else "destroy" if how in ("damage", "shrink") else how)
                    foe.stats["removed"] += 1

    def sacrificed(self, card, token: bool) -> None:
        """One of this side's creatures was sacrificed (an edict, or to pay for something): the other side's "whenever an opponent
        sacrifices" hears of it: Harkonnen draws, and Tergrid puts a nontoken creature from the graveyard onto its battlefield."""
        foe = self.foe
        foe.side.they_sacrificed(token)
        if card is not None and not token and foe.side.steals() and any(card is c for c in self.side.yard):
            self.side.yard.remove(card)
            foe.side.yard.append(card)
            foe.side.bring_back(card)
            foe.stats["stolen"] += 1

    def edict(self, count: int) -> None:
        """Grave Pact: the other side sacrifices `count` creatures, the ones it would miss least."""
        if self.together:
            self.owed += count
            return
        foe = self.foe
        for _ in range(count):
            if not foe.side.creatures:
                break
            foe._take(min(foe.side.creatures, key=foe.value), "sacrifice")
            foe.stats["removed"] += 1

    @contextmanager
    def at_once(self):
        """Creatures dying together, on either side: a wipe, or one round of combat. What the deaths make someone
        sacrifice happens afterwards."""
        seats = (self, self.foe)
        for seat in seats:
            seat.together = True
            seat.side.together(True)
        try:
            yield
        finally:
            for seat in seats:
                seat.together = False
                seat.side.together(False)
            for seat in seats:
                owed, seat.owed = seat.owed, 0
                seat.edict(owed)

    def life(self) -> int:
        return self.side.net_life() - self.foe.side.damage()

    def _enters_off(self, card: dict) -> bool:
        kinds = {w.lower() for w in (card.get("type_line") or "").split("—")[0].split()}
        return self.foe.stifled(kinds) or any((st := p["profile"]["stifle"]) and st["mine"] and (st["types"] is None or bool(st["types"] & kinds))
                                               for p in self.side.permanents)

    def stifled(self, kinds: set) -> bool:
        """Whether the other side's Elesh Norn or Torpor Orb keeps this side's entering permanents from triggering anything."""
        return any((st := p["profile"]["stifle"]) and (st["types"] is None or bool(st["types"] & kinds)) for p in self.foe.side.permanents)

    def hasted(self) -> bool:
        """Whether something of the other side's gives all creatures haste, this side's too."""
        return any(p["profile"]["all_haste"] for p in self.foe.side.permanents)

    def untapped(self) -> list:
        now = self.foe.side.turn()   # a creature the other side's spell or ability stopped from blocking this turn
        return [c for c in self.side.creatures if not c.get("away") and not c["decayed"] and "can't block" not in self.side.keywords_of(c)
                and now not in c.get("cant_block", ())]

    # ---- answers

    def _protects(self) -> bool:
        """This side was targeted or wiped: a protection spell with the mana left open stops it."""
        side = self.side
        held = side.held()
        guard = next((c for c in side.table.hand if c.get("protect")), None)
        if guard is None:
            return False
        paid = side.pay_for(guard, held)
        if paid is None:
            return False
        held[:] = paid
        side.table.hand.remove(guard)
        side.yard.append(guard)
        side.on_spell_cast(guard, side.turn())
        self.stats["protected"] += 1
        return True

    def _take(self, creature, mode: str) -> None:
        """One of this side's creatures is dealt with by the other side."""
        side = self.side
        perm = self.perm_of(creature)
        if perm and perm["commander"]:
            self.stats["commander_removed"] += 1
        card = perm["card"] if perm else creature.get("card")
        commander = bool(perm and perm["commander"])
        side.remove_creature(creature, side.turn(), exiled=mode in ("exile", "bounce"))
        if mode == "bounce" and card is not None and not commander and not creature["token"]:
            side.table.hand.append(card)
        if mode == "sacrifice" and not commander:
            self.sacrificed(card, bool(creature["token"]))
        side.refresh()

    def _can_hit(self, c, answer: dict, targeted: bool, my_best: int) -> bool:
        side = self.side
        words = side.keywords_of(c)
        mode = answer["mode"]
        if targeted and (words & {"hexproof", "shroud"}):
            return False
        if "indestructible" in words and mode in ("destroy", "damage", "bite"):
            return False
        if mode in ("damage", "shrink") and side.toughness_of(c) > answer["amount"]:
            return False
        if mode == "bite" and side.toughness_of(c) > my_best:
            return False
        perm = self.perm_of(c)
        mv = perm["card"].get("mv", 0) if perm else 0
        power = self.base_power(c)
        return (mv >= answer.get("min_mv", 0) and mv <= answer.get("max_mv", 99)
                and power >= answer.get("min_power", 0) and power <= answer.get("max_power", 999))

    def _extra_price(self, answer: dict, victims: list, worth: float) -> tuple | None:
        """What the spell's additional cost comes to: (mana added to the price, what to do once it is cast), or None when this
        side can't or won't pay it: a creature to sacrifice that is worth less than what the spell gets, life it can afford, or
        the mana instead when the card allows that."""
        cost = answer.get("extra_cost")
        if not cost:
            return 0, None
        side, foe = self.side, self.foe
        if cost.get("forced"):
            return cost["or_pay"], None
        if cost.get("life"):
            need = max((foe.side.toughness_of(c) for c in victims), default=0) if cost["life"] == "x" else int(cost["life"])
            if need > 0 and self.life() - need < 6:
                return None
            return 0, (lambda: side.lose_life(need))
        fodder = min(side.creatures, key=self.value, default=None)
        if fodder is not None and self.value(fodder) < min(worth, _REMOVAL_WORTH):
            return 0, (lambda: self._take(fodder, "sacrifice") if any(fodder is c for c in side.creatures) else None)
        return (cost["or_pay"], None) if cost.get("or_pay") else None

    def _cost_of(self, card, answer: dict, wipe: bool, extra: int = 0) -> tuple:
        pips, mv = self.side.cast_cost(card)
        mv += extra
        how = answer["wipe" if wipe else "single"]
        if "cost" in how:
            return how["cost"]
        mv += how.get("extra", 0)
        if answer["cheaper_per_creature"]:
            crowd = len(self.side.creatures) + len(self.foe.side.creatures)
            mv = max(sum(pips.values()), mv - crowd)
        return pips, mv

    def _wipe_worth_it(self, how: dict) -> bool:
        theirs = [c for c in self.foe.side.creatures if self.foe._can_hit(c, how, False, 0)]
        mine = [] if how["one_sided"] else [c for c in self.side.creatures if self._can_hit(c, how, False, 0)]
        gap = sum(self.foe.side.power_of(c) for c in theirs) - sum(self.side.power_of(c) for c in mine)
        if how["one_sided"]:
            return len(theirs) >= 2 and gap >= 5
        return len(theirs) >= 3 and gap >= 6

    def _wipe(self, how: dict) -> None:
        foe = self.foe
        guarded = foe._protects()
        with self.at_once():
            theirs = [] if guarded else [c for c in foe.side.creatures if foe._can_hit(c, how, False, 0)]
            mine = [] if how["one_sided"] else [c for c in self.side.creatures if self._can_hit(c, how, False, 0)]
            for c in theirs:
                if any(c is x for x in foe.side.creatures):
                    foe._take(c, how["mode"])
                    foe.stats["wiped"] += 1
            for c in mine:
                if any(c is x for x in self.side.creatures):
                    self._take(c, how["mode"])
        gone = [c for c in [*theirs, *mine] if not any(c is x for x in foe.side.creatures) and not any(c is x for x in self.side.creatures)]
        if how.get("after") == "borg":
            count = sum(1 for c in gone if "Artifact" not in c["subtypes"])
            if count:
                self.side.make_tokens([(count, 1, frozenset({"Artifact", "Borg"}), False, 1, frozenset())], self.side.turn())
        elif how.get("after") == "raise" and gone:
            best = max(gone, key=lambda c: (c["power"], not c["token"]))
            card = best.get("card")
            if card is not None and any(card is x for x in self.side.yard):
                self.side.bring_back(card)
            elif not best["token"]:  # theirs: a black Zombie of the same size
                self.side.make_tokens([(1, best["power"], frozenset({"Zombie"}), False, best["tough"], best["kw"])], self.side.turn())
        self.stats["wipes_cast"] += 1

    def _targets(self, how: dict) -> list:
        foe = self.foe
        mine = max((self.side.power_of(c) for c in self.side.creatures), default=0)
        if how["mode"] == "bite" and not self.side.creatures:
            return []
        if how["mode"] == "edict":  # their choice: the creature they would miss least
            return sorted(foe.side.creatures, key=foe.value)[:1]
        legal = [c for c in foe.side.creatures if foe._can_hit(c, how, True, mine)]
        return sorted(legal, key=foe.value, reverse=True)[:1]

    def _single(self, how: dict, target) -> None:
        foe = self.foe
        if foe._protects():
            return
        if how.get("life_back"):
            foe.side.gain_life(foe.side.power_of(target))
        if how["mode"] == "steal":
            self._steal(target)
            return
        foe._take(target, "destroy" if how["mode"] in ("damage", "shrink", "bite", "destroy") else "sacrifice" if how["mode"] == "edict" else how["mode"])
        foe.stats["removed"] += 1
        if how.get("each") and self.side.creatures:  # "each player sacrifices a creature": you too
            self._take(min(self.side.creatures, key=self.value), "sacrifice")

    def _cast(self, whole, card, half: bool, turn: int, sources: list, cost, as_itself: bool):
        """Pays for and casts an answer: the card from hand, or one half of it."""
        if half:
            return self.side.cast_answer_side(whole, card, turn, sources, cost)
        return self.side.cast_from_hand(card, turn, sources, cost, as_itself=as_itself) if cost is not None else self.side.cast_from_hand(card, turn, sources, as_itself=as_itself)

    def answers(self, turn: int, sources: list) -> list:
        """Before the commander and the rest: wipes, removal and goad from hand."""
        side, foe = self.side, self.foe
        for whole, half in [(c, h) for c in list(side.table.hand) for h in (False, True)]:  # each card as itself, then as its other half
            card = whole
            answer = self.answer_cards.get((whole.get("name") or "") + (_HALF if half else ""))  # (a card made by another card has no name)
            if half and not whole.get("answer_side"):
                continue  # the creature waiting in exile has had its other half
            if half and answer:  # cast as its other half: that half's cost and type, the card itself goes where the half sends it
                card = {**whole, **{k: whole["answer_side"][k] for k in ("mv", "pips", "devo", "type_line")}, "permanent": False, "creature": False, "profile": None}
            if not answer or not any(whole is c for c in side.table.hand):
                continue
            if not foe.side.creatures and not (answer.get("discard") and foe.side.table.hand):
                continue
            if answer["enters"] and self._enters_off(card):  # its answer is a trigger on entering, which Elesh Norn or Torpor Orb stops
                continue
            how = answer.get("wipe")
            if how and self._wipe_worth_it(how):
                victims = [c for c in foe.side.creatures if foe._can_hit(c, how, False, 0)]
                price = self._extra_price(answer, victims, 99)
                paid = self._cast(whole, card, half, turn, sources, self._cost_of(card, answer, True, price[0]), answer["enters"]) if price else None
                if paid is not None:
                    sources = paid
                    if price[1]:
                        price[1]()
                    self._wipe(how)
                    self.stats["answers_cast"] += 1
                    continue
            how = answer.get("single")
            if how:
                target = self._targets(how)
                # an edict takes their weakest creature: worth it when it is a big one, when they have only a few (it lands on one of their best),
                # or when something here pays for what they sacrifice (Harkonnen draws, Tergrid steals it)
                edict = how["mode"] == "edict" and (len(foe.side.creatures) <= 2 or side.sac_payoff())
                worth = bool(target) and (answer["enters"] or foe.value(target[0]) >= _REMOVAL_WORTH or how.get("each") or edict)
                if how.get("each") and side.creatures and not answer["enters"]:
                    worth = bool(target) and len(foe.side.creatures) >= 1 and min(map(self.value, side.creatures)) < max(map(foe.value, foe.side.creatures))
                price = self._extra_price(answer, target, foe.value(target[0]) if target else 0) if worth else None
                if worth and price:
                    paid = self._cast(whole, card, half, turn, sources, self._cost_of(card, answer, False, price[0]), answer["enters"])
                    if paid is not None:
                        sources = paid
                        if price[1]:
                            price[1]()
                        self._single(how, target[0])
                        self.stats["answers_cast"] += 1
                        continue
            tosses = answer.get("discard")
            if tosses and len(foe.side.table.hand) >= (1 if answer["enters"] else 2):  # a discard spell is wasted on an empty hand
                paid = self._cast(whole, card, half, turn, sources, None, answer["enters"])
                if paid is not None:
                    sources = paid
                    for count, how in tosses:
                        self.foe_discards(count, how)
                    self.stats["answers_cast"] += 1
                    continue
            goad = answer.get("goad")
            if goad and (goad != "all" or len(foe.side.creatures) >= 2):
                paid = self._cast(whole, card, half, turn, sources, None, answer["enters"] and goad != "aura")
                if paid is None:
                    continue
                sources = paid
                victims = list(foe.side.creatures) if goad == "all" else sorted(foe.side.creatures, key=foe.value, reverse=True)[:1]
                for c in victims:
                    c["goaded"] = "always" if goad == "aura" else "next"
                self.stats["goaded"] += len(victims)
        return sources

    # ---- combat

    def _can_block(self, blocker, attacker) -> bool:
        words = self.foe.side.keywords_of(attacker)
        if "unblockable" in words:
            return False
        return "flying" not in words or bool(self.side.keywords_of(blocker) & {"flying", "reach"})

    def _fight(self, attacker, blockers: list, hit: int):
        """What happens if `blockers` (this side's) block the other side's `attacker`, whose combat damage totals `hit`:
        (attacker dies, blockers that die, damage that reaches the player, damage the attacker dealt, damage blockers dealt)."""
        foe, side = self.foe.side, self.side
        words = foe.keywords_of(attacker)
        double = "double strike" in words
        strike = hit // 2 if double else hit
        toughness = foe.toughness_of(attacker)
        marked_a = 0
        attacker_dead = False
        marks = {id(b): 0 for b in blockers}
        dead: list = []
        dealt = taken = through = 0
        for first in (True, False):
            def acts(kw):
                return ("double strike" in kw) or (("first strike" in kw) == first)
            blows = 0
            if not attacker_dead:
                for b in blockers:
                    if b not in dead and acts(side.keywords_of(b)):
                        power = side.strike_of(b) // (2 if b["ds"] else 1)
                        blows += power
                        if power and "deathtouch" in side.keywords_of(b):
                            marked_a = max(marked_a, toughness)
            strikes = not attacker_dead and acts(words)
            if strikes:
                left = strike
                living = sorted((b for b in blockers if b not in dead), key=side.toughness_of)
                if not living and "trample" not in words:
                    left = 0
                for b in living:
                    lethal = 1 if "deathtouch" in words else max(0, side.toughness_of(b) - marks[id(b)])
                    given = min(left, lethal)
                    marks[id(b)] += given
                    left -= given
                    dealt += given
                    if given >= lethal and given and "indestructible" not in side.keywords_of(b):
                        dead.append(b)
                if "trample" in words or not blockers:
                    through += left
                    dealt += left
                elif living:
                    marks[id(living[-1])] += left
                    dealt += left
            marked_a += blows
            taken += blows
            if marked_a >= toughness and "indestructible" not in words:
                attacker_dead = True
        return attacker_dead, dead, through, dealt, taken

    def choose_blocks(self, attackers: list, swing) -> list:
        """[(attacker, [blockers])] for the other side's attack on this one."""
        foe = self.foe
        free = self.untapped()
        order = sorted(attackers, key=lambda c: (-swing(c), not c.get("cmd")))
        blocks = {id(a): [] for a in order}
        for a in order:
            if "menace" in foe.side.keywords_of(a):
                continue
            best = None
            for b in free:
                if not self._can_block(b, a):
                    continue
                a_dies, dead, through, _, _ = self._fight(a, [b], swing(a))
                b_dies = bool(dead)
                if a_dies and not b_dies:
                    score = 3
                elif not b_dies and through < swing(a):
                    score = 2
                elif a_dies and foe.value(a) >= self.value(b):
                    score = 1
                else:
                    continue
                key = (score, -self.value(b))
                if best is None or key > best[0]:
                    best = (key, b)
            if best:
                blocks[id(a)] = [best[1]]
                free.remove(best[1])

        def coming() -> tuple[int, int, int]:
            damage = cmd = poison = 0
            for a in order:
                through = self._fight(a, blocks[id(a)], swing(a))[2] if blocks[id(a)] else swing(a)
                if "infect" in foe.side.keywords_of(a):
                    poison += through
                else:
                    damage += through
                    cmd += through if a.get("cmd") else 0
            return damage, cmd, poison

        def dying() -> bool:
            damage, cmd, poison = coming()
            return (damage >= self.life() or foe.side.commander_damage() + cmd >= COMMANDER_DAMAGE
                    or (poison > 0 and foe.side.poison() + poison >= POISON_KILL))

        for a in order:  # stay alive: chump the biggest unblocked with whatever matters least
            if not dying():
                break
            if blocks[id(a)]:
                continue
            need = 2 if "menace" in foe.side.keywords_of(a) else 1
            chumps = sorted((b for b in free if self._can_block(b, a)), key=self.value)[:need]
            if len(chumps) == need:
                blocks[id(a)] = chumps
                for b in chumps:
                    free.remove(b)
        return [(a, blocks[id(a)]) for a in order]

    def _bad_attack(self, a) -> bool:
        """Whether some single blocker would make attacking with `a` a poor deal."""
        foe = self.foe
        if "menace" in self.side.keywords_of(a):
            return False
        hit = self.side.strike_of(a)
        for b in foe.untapped():
            if not foe._can_block(b, a):
                continue
            a_dies, dead, through, _, _ = foe._fight(a, [b], hit)
            if a_dies and (not dead or foe.value(b) < self.value(a)):
                return True
            if not a_dies and not dead and through == 0 and hit == 0:
                return True
        return False

    def choose_attackers(self, attackers: list) -> list:
        side, foe = self.side, self.foe
        goaded = [c for c in attackers if c.get("goaded")]
        blockers = foe.untapped()
        ordered = sorted(attackers, key=side.strike_of, reverse=True)
        stoppable = [a for a in ordered if any(foe._can_block(b, a) for b in blockers)][:len(blockers)]
        unstoppable = sum(side.strike_of(a) for a in attackers) - sum(side.strike_of(a) for a in stoppable)
        if unstoppable >= foe.life():
            return list(attackers)  # lethal through everything they can do
        swarm = len(attackers) >= 2 * max(1, len(blockers)) and unstoppable * 3 >= foe.life()  # too many to stop: all go
        chosen = []
        for a in attackers:
            if side.strike_of(a) <= 0 and not (self.perm_of(a) or {}).get("profile", {}).get("on_attack"):
                continue
            if swarm or a.get("goaded") or not self._bad_attack(a):
                chosen.append(a)
        theirs = sorted((foe.side.strike_of(c) for c in foe.side.creatures), reverse=True)
        if sum(theirs) >= self.life():  # keep enough home to survive the swing back
            def exposed() -> int:
                home = sum(1 for c in side.creatures if not c["decayed"]
                           and ("vigilance" in side.keywords_of(c) or not any(c is x for x in chosen)))
                return sum(theirs[home:])
            for a in sorted((c for c in chosen if not c.get("goaded") and "vigilance" not in side.keywords_of(c)),
                            key=lambda c: -side.toughness_of(c)):
                if exposed() < self.life():
                    break
                chosen = [c for c in chosen if c is not a]
        for c in goaded:
            if not any(c is x for x in chosen):
                chosen.append(c)
        return chosen

    def _annihilate(self, count: int) -> None:
        """This side sacrifices `count` permanents, its own choice."""
        side = self.side
        for _ in range(count):
            spare = [c for c in side.creatures if c["token"]]
            lands = [p for p in side.table.battlefield if p["land"]]
            if spare:
                self._take(min(spare, key=self.value), "destroy")
            elif len(lands) > 5:
                side.table.battlefield.remove(lands[-1])
            elif side.creatures:
                self._take(min(side.creatures, key=self.value), "destroy")
            elif lands:
                side.table.battlefield.remove(lands[-1])

    def combat(self, attackers: list, swing) -> tuple[int, int]:
        """Resolve this side's attack. Returns (damage to the player, commander damage to the player)."""
        side, foe = self.side, self.foe
        for a in attackers:
            perm = self.perm_of(a)
            # its own, and what an Aura or Equipment on it gives (Eldrazi Conscription)
            count = (perm["profile"]["annihilator"] if perm else 0) + sum(
                int(k.split()[1]) for k in side.keywords_of(a) if k.startswith("annihilator "))
            if count:
                foe._annihilate(count)
        hits = {id(a): swing(a) for a in attackers}
        blocks = foe.choose_blocks(attackers, lambda c: hits[id(c)])
        through = through_cmd = my_life = their_life = 0
        mine_dead: list = []
        their_dead: list = []
        for a, blockers in blocks:
            words = side.keywords_of(a)
            if "vigilance" not in words:
                a["away"] = True
            if blockers:
                a_dies, dead, to_player, dealt, taken = foe._fight(a, blockers, hits[id(a)])
                if a_dies:
                    mine_dead.append(a)
                their_dead += dead
                their_life += taken if any("lifelink" in foe.side.keywords_of(b) for b in blockers) else 0
            else:
                to_player = dealt = hits[id(a)]
            if "lifelink" in words:
                my_life += dealt
            if "infect" in words:
                side.add_poison(to_player)
            else:
                through += to_player
                if a.get("cmd"):
                    through_cmd += to_player
                if "toxic" in words and to_player:
                    perm = self.perm_of(a)
                    side.add_poison(perm["profile"]["toxic"] if perm and perm["profile"]["toxic"] else 1)
        side.gain_life(my_life)
        foe.side.gain_life(their_life)
        with self.at_once():
            for c in their_dead:
                if any(c is x for x in foe.side.creatures):
                    foe._take(c, "destroy")
                    foe.stats["blocked_deaths"] += 1
            for c in mine_dead:
                if any(c is x for x in side.creatures):
                    self._take(c, "destroy")
                    self.stats["blocked_deaths"] += 1
        if through and foe.side.monarch():
            foe.side.crown(False)
            side.crown(True)
        return through, through_cmd

    def beaten(self) -> bool:
        """Whether this side has finished the other one."""
        side = self.side
        return (side.damage() >= self.foe.side.net_life() or side.commander_damage() >= COMMANDER_DAMAGE
                or side.poison() >= POISON_KILL)

    # ---- turns

    def play_turn(self) -> bool:
        """One turn; False when this side's game is over (it won, or ran out of turns)."""
        self.foe.side.new_turn()  # "the fourth time this turn" counts afresh for them too
        try:
            next(self.game)
        except StopIteration as done:
            self.result = done.value
            return False
        for c in self.side.creatures:  # goad lasts until they have had their attack
            if c.get("goaded") == "next":
                c["goaded"] = None
        return True


def play_duel(mine: tuple, theirs: tuple, rng: random.Random, first: bool) -> dict:
    """One game between two prepared decks (deck, commander, colors, combos, answers). `first`: whether you start."""
    you = Seat(*mine, rng)
    them = Seat(*theirs, rng)
    you.foe, them.foe = them, you
    order = [you, them] if first else [them, you]
    winner = turn = None
    drawn = False
    for number in range(1, MAX_TURN + 1):
        for seat in order:
            try:
                alive = seat.play_turn()
            except _LoopOver as ended:  # a loop finished them, or one neither deck can end: the game is a draw
                if ended.args[0]["kill_turn"] is None:
                    drawn = True
                else:
                    winner, turn = seat, number
                break
            if (not alive and seat.result["kill_turn"] is not None) or (alive and seat.beaten()):
                winner, turn = seat, number
            elif seat.foe.beaten():  # their death triggers or lifegain swings can end it on your turn
                winner, turn = seat.foe, number
            if winner:
                break
        if winner or drawn:
            break
    return {"winner": None if winner is None else "you" if winner is you else "them", "turn": turn, "first": first,
            "you": you.stats, "them": them.stats}


def _prepared(entries, combos=None):
    deck, commander, colors, combos, _ = _prepare(entries, combos)
    return (deck, commander, colors, combos, _answers_for(deck, commander)) if len(deck) >= 40 else None


def _deck_facts(side: tuple) -> dict:
    deck, commander, _, _, answers = side
    kinds = [answers.get(c["name"]) or {} for c in deck]
    return {"commander": commander["name"] if commander else None,
            "creatures": sum(1 for c in deck if c.get("creature")),
            "removal": sum(1 for a in kinds if a.get("single") and not a.get("wipe")),
            "wipes": sum(1 for a in kinds if a.get("wipe")),
            "protection": sum(1 for c in deck if c.get("protect"))}


def typical_entries(commander_name: str) -> dict:
    """EDHREC's typical list for a commander (its most played deck type) as card entries, for when there is no saved
    deck to play against: {"entries", "name", "note"} or {"error"}. The first look at a commander needs the internet."""
    found = research.archetypes(commander_name)
    if not found["archetypes"]:
        return {"error": found["problem"] or "EDHREC has no decks for that commander."}
    typical = research.typical_deck(commander_name, found["archetypes"][0]["slug"], {})
    if typical.get("error"):
        return {"error": typical["error"]}
    gameplay = gameplay_data_in_index()

    def row(name: str, quantity: int = 1) -> dict:
        info = gameplay.get(normalize_name(name)) or {}
        return {"name": name, "quantity": quantity, "type_line": info.get("type_line"), "color_identity": info.get("color_identity") or [],
                "mana_cost": info.get("mana_cost"), "cmc": info.get("cmc")}

    commander = row(typical["commander"]["name"])
    colors = [c for c in "WUBRG" if c in commander["color_identity"]]
    basics = [_BASIC_FOR_COLOR[c] for c in colors] or ["Wastes"]
    each, spare = divmod(typical["basics"], len(basics))
    cards = [row(e["name"]) for e in typical["cards"]] + [row(b, each + (i < spare)) for i, b in enumerate(basics) if each + (i < spare)]
    return {"entries": brew_to_card_entries({"commander": commander, "cards": cards}),
            "name": f"EDHREC typical {commander['name'].split(' // ')[0]}",
            "note": typical["note"]}


def simulate_duel(entries, their_entries, games: int = GAMES, combos_included: list[dict] | None = None,
                  on_progress=None) -> dict | None:
    """Your deck against theirs, `games` times, alternating who starts. None when either list is too small.
    `on_progress(done, total)` is told after each game."""
    mine, theirs = _prepared(entries, combos_included), _prepared(their_entries)
    if not mine or not theirs:
        return None
    rng = random.Random(SEED)
    runs = []
    for i in range(games):
        runs.append(play_duel(mine, theirs, rng, first=i % 2 == 0))
        if on_progress:
            on_progress(i + 1, games)

    def share(rows, test) -> float:
        return round(100.0 * sum(1 for r in rows if test(r)) / len(rows), 1) if rows else 0.0

    def middle(values: list):
        return sorted(values)[len(values) // 2] if values else None

    def average(seat: str, key: str) -> float:
        return round(sum(r[seat][key] for r in runs) / len(runs), 1)

    return {
        "games": games, "max_turn": MAX_TURN,
        "win": share(runs, lambda r: r["winner"] == "you"), "loss": share(runs, lambda r: r["winner"] == "them"),
        "neither": share(runs, lambda r: r["winner"] is None),
        "win_first": share([r for r in runs if r["first"]], lambda r: r["winner"] == "you"),
        "win_second": share([r for r in runs if not r["first"]], lambda r: r["winner"] == "you"),
        "win_turn": middle([r["turn"] for r in runs if r["winner"] == "you"]),
        "loss_turn": middle([r["turn"] for r in runs if r["winner"] == "them"]),
        "win_by_12": share(runs, lambda r: r["winner"] == "you" and r["turn"] <= 12),
        "removed": average("you", "removed"), "wiped": average("you", "wiped"), "lost_in_combat": average("you", "blocked_deaths"),
        "commander_removed": average("you", "commander_removed"), "protected": average("you", "protected"),
        "their_removed": average("them", "removed"), "their_wiped": average("them", "wiped"),
        "their_lost_in_combat": average("them", "blocked_deaths"),
        "you": _deck_facts(mine), "them": _deck_facts(theirs),
    }
