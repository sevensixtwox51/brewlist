"""Cards that hold their creatures down without destroying them: tapping, stun counters, detain, "can't block",
the Pacifism auras, the auras that leave a creature weak, and the taxes on attacking you.

This module reads the cards; the game (turn_clock._game) plays them. A reading is a list of holds:
{"when": ..., "do": "tap" | "lock" | "meek" | "take" | "borrow", "n": how many of theirs, "turns": how long a tap lasts, ...}

It also reads the cards that answer what opponents do (casting, drawing, discarding), at the rates assumed below."""

import re

_COUNTS = {"a": 1, "one": 1, "two": 2, "three": 3, "one or two": 2, "x": 2}
_KIND = r"(?:artifact|creature|land)"
_THEIRS = (r"(?:up to )?(?P<n>one or two|one|two|three|x)? ?(?:other |another )?target (?:non[a-z]+ )?"
           rf"(?:{_KIND}(?:, | or |, or ))*(?:creature|nonland permanent|permanent)s?(?! you control| you own)"
           r"(?: or planeswalker)?(?: an opponent controls| your opponents control| you don't control| that player controls)?")
_TAP = re.compile(rf"\b(?:tap or untap|tap|detain) {_THEIRS}")
_CANT = re.compile(rf"{_THEIRS} can't (?:attack or )?block")
_TAP_ALL = re.compile(r"\btap all creatures your opponents control")
_CHAPTER = re.compile(r"^((?:i{1,3}|iv|v)(?:, (?:i{1,3}|iv|v))*) [—–-] (.*)")
_LATER = {"i": 0, "ii": 1, "iii": 2, "iv": 3, "v": 4}
_ABILITY_WORD = r"(?:[a-z' !]{3,30} — )?"
_PRISON = re.compile(r"creatures can't attack you(?: or [a-z ]+)? unless their controller pays \{(\d+)\}")


# How often one opponent does each thing in a turn cycle (never more than once)
FOE_RATES = {"spell": 1.0, "noncreature": 0.5, "instant_sorcery": 0.25, "wu_instant": 0.1, "blue_black": 0.4, "small": 0.35,
             "named": 0.1, "paid_spell": 0.5, "creature": 0.5, "draw": 1.0, "rock": 1.0}
NONCREATURE_MV = 3  # the mana value a noncreature spell of theirs is taken to have


def their_rocks(turn: int) -> int:
    """The mana artifacts one opponent is taken to have on the battlefield."""
    return min(3, turn // 2)


def their_hand(turn: int) -> int:
    return max(1, 6 - turn // 2)


_WATCH = tuple((re.compile(rx), of, do) for rx, of, do in (
    (r"^creatures (?:and nonbasic lands )?your opponents control enter(?: the battlefield)? tapped", "enters_tapped", "tapped"),
    (r"^(?:sonic blast — )?whenever a creature an opponent controls dies, ~ deals (\d+) damage to that (?:player|creature's controller)", "their_death", "damage"),
    (r"^whenever a creature an opponent controls(?: with the greatest power among creatures that player controls)? dies, (?:if ~ dealt damage to it this turn, )?draw a card", "their_death", "draw"),
    (r"^whenever a creature an opponent controls is dealt damage, put a \+1/\+1 counter on ~", "their_death", "counter"),
    (r"^whenever (?:~|this creature) becomes the target of a spell or ability an opponent controls, draw a card", "targeted", "draw"),
    (r"^whenever a creature you control or a creature spell you control becomes the target of a spell or ability an opponent controls, draw a card", "targeted_any", "draw"),
    (r"^whenever a creature attacks you or a planeswalker you control, that creature's controller loses 1 life and you gain 1 life", "attacked", "ravens"),
    (r"^whenever a creature deals combat damage to you, destroy that creature\. create a 1/1 white and black spirit creature token with flying", "hit_me", "spirit"),
    (r"^whenever an opponent casts a spell, you may put a \+1/\+1 counter on ~", "spell", "counter"),
    (r"^whenever an opponent casts a blue or black spell, you may put a \+1/\+1 counter on ~", "blue_black", "counter"),
    (r"^whenever an opponent casts a spell with mana value 2 or less, you gain (\d+) life", "small", "life"),
    (r"^whenever an opponent casts a white or blue instant or sorcery spell, ~ deals (\d+) damage to that player", "wu_instant", "damage"),
    (r"^whenever an opponent casts their first noncreature spell each turn, that player loses life equal to that spell's mana value", "noncreature", "damage_mv"),
    (r"^whenever an opponent casts their first noncreature spell each turn, you recruit", "noncreature", "recruit"),
    (r"^whenever an opponent casts a spell, that player loses (\d+) life unless they discard a card", "paid_spell", "damage"),
    (r"^whenever an opponent casts a spell with the chosen name or activates an ability of a source with the chosen name, that player loses (\d+) life", "named", "damage"),
    (r"^whenever an opponent draws a card, you may pay \{1\}\. if you do, draw a card", "draw", "paid_draw"),
    (r"^whenever a creature an opponent controls enters, you gain (\d+) life", "creature", "life"),
    (r"^whenever a creature an opponent controls enters, (?:~|[a-z]+) deals (\d+) damage to that player", "creature", "damage"),
    (r"^whenever an opponent activates an ability of an artifact they control, ~ deals (\d+) damage to that player", "rock", "damage"),
    (r"^whenever an opponent taps an artifact for mana, gain control of that artifact until the end of your next turn", "rock", "mana"),
    (r"^at the beginning of the chosen player's upkeep, ~ deals x damage to that player, where x is 3 minus the number of cards in their hand", "rack", "rack"),
    (r"^at the beginning of each opponent's end step, that player chooses up to (two) creatures they control, then sacrifices the rest", "keep", "keep"),
    (r"^whenever an opponent discards a card, ~ deals (\d+) damage to that player", "discard", "damage"),
    (r"^whenever an opponent discards a creature card, create a 2/2 black zombie creature token", "discard", "zombie"),
    (r"^whenever an opponent discards a land card, add \{b\}\{b\}", "discard", "mana_bb"),
    (r"^whenever an opponent discards a noncreature, nonland card, draw a card", "discard", "third_draw"),
    (r"^whenever an opponent draws their second card each turn, put a \+1/\+1 counter on ~ and you draw a card", "second", "counter_draw"),
    (r"^whenever an opponent draws their second card each turn, you create a treasure token", "second", "treasure"),
    (r"^if an opponent would draw a card except the first one they draw in each of their draw steps, instead that player skips that draw and you draw a card", "second", "steal_draw"),
))


def watches_of(name: str, text: str) -> list[dict]:
    """What the card does when an opponent does something: [{"of": their action, "do": yours, "n": amount}]."""
    found = []
    front = (name or "").split(" // ")[0].split(",")[0].lower()
    for line in _lines(name, text):
        body = line.replace(front, "~") if front else line
        for rx, of, do in _WATCH:
            if hit := rx.match(body):
                amount = hit.group(1) if hit.groups() else None
                found.append({"of": of, "do": do, "n": int(amount) if amount and amount.isdigit() else 2 if amount == "two" else 1})
                break
    return found


_KW = r"(?:flying|reach|trample|lifelink|deathtouch|first strike|double strike|menace|vigilance|haste|intimidate)"
_KWS = rf"(?P<kw>{_KW}(?:(?:,? and |, ){_KW})*)"
_PUMP = r"(?:gets? \+(?P<p>\d+)/\+(?P<t>\d+) (?:until end of turn )?and )?"
_COST = r"^(?P<cost>(?:\{[^}]+\})+(?:, \{t\})?): "
_TARGET = r"(?:up to (?:one|two) )?(?:another )?target (?:attacking )?(?:legendary )?(?:creature|insect)(?: you control)?"
_TEAM = r"(?P<who>(?:non-)?[a-z]+) you control(?: with power 2 or less)? (?:get \+(?P<p>\d+)/\+(?P<t>\d+) and )?gain "


def boons_of(name: str, type_line: str, text: str) -> list[dict]:
    """Keywords the card hands to your creatures until end of turn: {"when": "activated" | "attack" | "enters" | "spell",
    "who": "self" | "one" | "team", "kw": set, "mana": price, "pump": +N, "kind": only that creature type}."""
    front = (type_line or "").split("//")[0]
    spell = "Instant" in front or "Sorcery" in front
    found = []
    for line in _lines(name, text):
        body = line.lstrip("• ")
        body = body.split("— ", 1)[-1] if " — " in body else body
        hit = who = when = None
        if spell:
            if hit := re.match(rf"^{_TEAM}{_KWS} until end of turn", body):
                who = "team"
            elif hit := re.match(rf"^until end of turn, {_TEAM}{_KWS}", body):
                who = "team"
            elif hit := re.match(rf"^{_TARGET}s? {_PUMP}gains? {_KWS}(?: until end of turn)?", body):
                who = "one"
            when = "spell"
        else:
            if hit := re.match(rf"{_COST}(?:until end of turn, )?~ (?:gets [+0-9/]+ and )?gains {_KWS} until end of turn", body):
                when, who = "activated", "self"
            elif hit := re.match(rf"{_COST}{_TARGET} {_PUMP}gains {_KWS} until end of turn", body):
                when, who = "activated", "one"
            elif hit := re.match(rf"{_COST}{_TEAM}{_KWS} until end of turn", body):
                when, who = "activated", "team"
            elif hit := re.match(rf"^whenever (?:~|equipped creature) attacks, {_TARGET} {_PUMP}gains {_KWS} until end of turn", body):
                when, who = "attack", "one"
            elif hit := re.match(rf"^whenever (?:~|equipped creature) attacks, it gains {_KWS} until end of turn", body):
                when, who = "attack", "self"
            elif hit := re.match(rf"^when ~ enters, {_TARGET} {_PUMP}gains {_KWS} until end of turn", body):
                when, who = "enters", "one"
        if not hit:
            continue
        got = hit.groupdict()
        symbols = re.findall(r"\{([^}]+)\}", got.get("cost") or "")
        kind = got.get("who")
        if kind and kind not in ("creatures", "creature"):
            kind = kind[:-1] if kind.endswith("s") else kind
        else:
            kind = None
        found.append({"when": when, "who": who, "kw": frozenset("menace" if w == "intimidate" else w for w in re.findall(_KW, got["kw"])),
                      "mana": sum(int(s) if s.isdigit() else 1 for s in symbols if s != "t"), "pump": int(got.get("p") or 0), "kind": kind})
    return found


def _lines(name: str, text: str) -> list[str]:
    low = (text or "").lower()
    front = (name or "").split(" // ")[0]
    for alias in sorted({name or "", front, front.split(",")[0]}, key=len, reverse=True):
        if alias:
            low = low.replace(alias.lower(), "~")
    low = re.sub(r"[ \t]*\([^)]*\)", "", low)
    low = re.sub(r"\bthis (?:creature|artifact|enchantment|aura|equipment|vehicle|spacecraft|permanent|spell)\b", "~", low)
    return [ln.strip() for ln in low.split("\n") if ln.strip()]


def _taps(effect: str) -> dict | None:
    """The tap, detain or "can't block" in one effect: {"do": "tap", "n": count, "turns": how many of your attacks it covers}."""
    if _TAP_ALL.search(effect):
        found, count = True, 99
    else:
        found = _TAP.search(effect) or _CANT.search(effect)
        if not found:
            return None
        count = _COUNTS.get(found.group("n") or "one", 1)
    turns = 1
    if re.search(r"(?:three|twice x) stun counters", effect):
        turns = 4
    elif re.search(r"stun counter|doesn't untap", effect):
        turns = 2
    return {"do": "tap", "n": count, "turns": turns}


def _aura(lines: list[str]) -> list[dict]:
    """What an Aura does to the creature of theirs it enchants."""
    text = "\n".join(lines)
    if re.search(r"(?:enchanted (?:creature|permanent)|, it) can't (?:attack|block)", text) \
            or re.search(r"enchanted creature loses all abilities and can't attack", text) \
            or "enchanted creature gets -5/-0" in text and "becomes tapped or is dealt damage, destroy it" in text:  # it can't hurt, and dies to the block
        return [{"when": "aura", "do": "lock", "n": 1}]
    if re.search(r"when ~ enters, tap enchanted (?:creature|permanent)", text):
        if re.search(r"doesn't untap|can't become untapped|would untap", text):
            return [{"when": "aura", "do": "lock", "n": 1}]
        return [{"when": "aura", "do": "tap", "n": 1, "turns": 1}]
    based = re.search(r"enchanted creature[^.\n]*base power and toughness (\d+)/(\d+)", text)
    if based:
        return [{"when": "aura", "do": "meek", "n": 1, "power": int(based.group(1)), "toughness": int(based.group(2))}]
    weaker = re.search(r"enchanted creature gets -(\d+|x)/-0", text)
    if weaker:
        return [{"when": "aura", "do": "meek", "n": 1, "weaker": _COUNTS.get(weaker.group(1)) or int(weaker.group(1)), "toughness": None}]
    return []


_CONTROL = re.compile(r"gain control of (?:up to )?(?P<n>one|two|three)? ?(?:other |another )?target (?:artifact or creature|creature or spacecraft|creature|nonland permanent|permanent)s?"
                      r"(?! you control| you own)(?: an opponent controls| you don't control| that player controls)?")
_BORROWED = re.compile(r"until end of (?:your next )?turn|for as long as (?:~|this saga) remains")


def _control(effect: str) -> dict | None:
    """What one effect takes from them: a creature for a turn ("borrow"), for good ("take"), or their mana rocks."""
    if "for each opponent, gain control of up to one target artifact" in effect:
        return {"do": "rocks", "n": 3}
    if "gain control of each noncommander creature with mana value 3 or less" in effect:
        return {"do": "take", "n": 99, "part": 0.5}
    if re.search(r"choose target (?:human or artifact|creature) an opponent controls\. for as long as .*gain control of that .*can't attack or block", effect):
        return {"do": "lock", "n": 1}
    if "for each opponent, gain control of up to one target creature" in effect:
        count = 3
    elif found := _CONTROL.search(effect):
        count = _COUNTS.get(found.group("n") or "one", 1)
    else:
        return None
    if _BORROWED.search(effect):
        return {"do": "borrow", "n": count, "span": 2 if "for as long as" in effect else 0}
    return {"do": "take", "n": count}


def takes_of(name: str, type_line: str, text: str) -> list[dict]:
    """Every way the card takes control of what is theirs."""
    front = (type_line or "").split("//")[0]
    lines = _lines(name, text)
    if "Aura" in front:
        return [{"when": "aura", "do": "take", "n": 1}] if re.search(r"(?m)^you control enchanted (?:permanent|creature)", "\n".join(lines)) else []
    found: list[dict] = []
    for line in lines:
        body = line.lstrip("• ")
        chapter = _CHAPTER.match(body) if "Saga" in front else None
        if chapter:
            if held := _control(chapter.group(2)):
                found.append({"when": "chapter", "later": [_LATER[c] for c in chapter.group(1).split(", ")], **held})
            continue
        if not (held := _control(body)):
            continue
        if "Instant" in front or "Sorcery" in front:
            found.append({"when": "spell", **held})
        elif re.match(rf"^{_ABILITY_WORD}(?:when ~ enters|when you cast ~)", body):
            found.append({"when": "enters", **held})
        elif re.match(rf"^{_ABILITY_WORD}when ~ dies", body):
            found.append({"when": "dies", **held})
    return found


_AIM = r"(?P<aim>(?:attacking or blocking |attacking |tapped |nonbasic )?creature(?: or planeswalker)?|nonland permanent)(?P<flies> with flying)?(?! you control| you own)"
_REMOVE = re.compile(rf"(?P<verb>destroy|exile) target (?P<tint>(?:black|green|white|blue|red)(?: or (?:black|green|white|blue|red))? )?{_AIM}")
_BURN = re.compile(rf"deals (?P<n>\d+) damage to target {_AIM}")
_BITE = re.compile(rf"deals damage (?:to target {_AIM} )?equal to (?P<by>its power|the number of creatures you control|the number of lands you control)")


def _kills(effect: str) -> dict | None:
    """Removal in one effect: {"do": "kill", "mode": "destroy" | "exile" | "damage", "amount": N or what it counts}."""
    if found := _REMOVE.search(effect):
        kill = {"mode": found.group("verb"), "amount": 0, **({"half": True} if found.group("tint") else {})}
    elif found := _BURN.search(effect):
        kill = {"mode": "damage", "amount": int(found.group("n"))}
    elif found := _BITE.search(effect):
        kill = {"mode": "damage", "amount": {"its power": "power", "the number of creatures you control": "creatures"}.get(found.group("by"), "lands")}
    else:
        return None
    aim = found.group("aim") or ""
    if re.search(r"target (?:creature|permanent|planeswalker|creature or planeswalker|artifact or creature)(?: or planeswalker)? you (?:control|own)", effect[found.start():found.end() + 40]):
        return None  # your own creature: a blink, not removal
    if "tapped" in aim or "attacking" in aim and "blocking" not in aim:
        return None  # only while they attack: not on your turn
    return {"do": "kill", "n": 1, **kill, **({"fliers": True} if found.group("flies") else {})}


_SPELL_REMOVAL = tuple((re.compile(rx), single) for rx, single in (
    # a creature counterspell takes one of the creatures they were about to have
    (r"counter target (?:creature|artifact or creature|creature or legendary|creature or enchantment|artifact, creature, or planeswalker) spell with power or toughness 2 or less", {"mode": "exile", "amount": 0, "max_power": 2}),
    (r"counter target (?:creature|artifact or creature|creature or legendary|creature or enchantment|artifact, creature, or planeswalker) spell", {"mode": "exile", "amount": 0}),
    (r"put target attacking or blocking creature on top of its owner's library", {"mode": "exile", "amount": 0}),
    (r"^return (?:one or two )?target nonland permanents? to (?:its|their) owners?'? ?s?'? ?hands?", {"mode": "bounce", "amount": 0}),
    (r"^each opponent sacrifices a nontoken creature of their choice", {"mode": "edict", "amount": 0}),
    (r"^each opponent sacrifices a creature token of their choice", {"mode": "edict", "amount": 0, "max_power": 2}),
    (r"^exile target skeleton, spirit, or zombie", {"mode": "exile", "amount": 0, "half": True}),
    (r"^~ deals 4 damage to target creature or planeswalker", {"mode": "damage", "amount": 4}),
    (r"deals damage to target creature equal to the number of lands you control", {"mode": "damage", "amount": "lands"}),
    (r"deals damage equal to the number of creatures you control plus the number of equipment you control to target creature", {"mode": "damage", "amount": "creatures"}),
    (r"deals damage equal to twice the number of creatures you control to target creature", {"mode": "damage", "amount": "creatures2"}),
    (r"deals damage equal to the number of creatures you control to target creature", {"mode": "damage", "amount": "creatures"}),
    (r"deals x damage to target attacking or blocking creature, where x is 2 plus the number of creatures", {"mode": "damage", "amount": "creatures+2"}),
    (r"^the creature you control deals twice that much damage", {"mode": "bite", "amount": 0, "twice": True}),
    (r"target creature you control deals damage equal to its power to target creature|deals damage equal to the power of the creature you chose", {"mode": "bite", "amount": 0}),
    (r"deals (\d+) damage to target (?:attacking or blocking |black or green )?creature", {"mode": "damage"}),
    (r"destroy target (?:blocked creature|green or white creature)", {"mode": "destroy", "amount": 0}),
    (r"target creature(?: or spacecraft)?'s owner puts it on their choice of the top or bottom of their library", {"mode": "exile", "amount": 0}),
    (r"(?:return two target creatures|choose two target creatures controlled by different players\. return those creatures) to their owners' hands", {"mode": "bounce", "amount": 0, "count": 2}),
    (r"exile target creature with mana value 3 or less|choose target creature with mana value 3 or less", {"mode": "exile", "amount": 0, "max_mv": 3}),
    (r"^choose target creature\.(?: if [^.]*\.)? exile the chosen creature", {"mode": "exile", "amount": 0}),
))


def spell_removal(name: str, text: str) -> dict | None:
    """Removal the Duel's reading leaves out: damage that counts your board, and narrower aims."""
    for line in _lines(name, text):
        for rx, single in _SPELL_REMOVAL:
            if hit := rx.search(line):
                return {**single, "amount": int(hit.group(1))} if "amount" not in single else dict(single)
    return None


# planeswalker abilities against their creatures: "each" hits both sides (mine too), "theirs" only theirs
_WALKER = tuple((re.compile(rx), sweep) for rx, sweep in (
    (r"deals (\d+) damage to each creature except for tokens you control", {"each": "damage", "spare": "token"}),
    (r"deals (\d+) damage to each non-elemental creature", {"each": "damage", "spare": "Elemental"}),
    (r"^destroy all creatures with power 4 or greater", {"each": "destroy", "least": 4}),
    (r"^destroy all non-zombie creatures", {"each": "destroy", "spare": "Zombie"}),
    (r"^each player sacrifices two creatures", {"each": "sacrifice", "count": 2}),
    (r"^each opponent chooses a permanent they control of each permanent type and sacrifices the rest", {"theirs": "sacrifice", "keep": 1}),
    (r"^destroy target permanent that's one or more colors", {"theirs": "destroy", "count": 1}),
    (r"^destroy up to three target creatures", {"theirs": "destroy", "count": 3}),
    (r"^exile each permanent with mana value x or less that's one or more colors", {"theirs": "exile", "count": 2}),
    (r"^for each opponent, return up to one target artifact or creature", {"theirs": "bounce", "count": 3}),
    (r"deals x damage to target creature or planeswalker", {"theirs": "damage", "amount": 3, "count": 1}),
    (r"^tap target artifact or creature\. put x stun counters", {"theirs": "tap", "count": 1}),
    (r"^you may sacrifice a creature\. when you do, destroy target creature or planeswalker", {"theirs": "destroy", "count": 1, "cost_body": True}),
    (r"^destroy target creature with a -1/-1 counter on it", {"theirs": "destroy", "count": 1}),
))


def walker_sweep(effect: str) -> dict | None:
    """What a loyalty ability does to their creatures that nothing else reads."""
    for rx, sweep in _WALKER:
        if hit := rx.search(effect):
            return {**sweep, **({"amount": int(hit.group(1))} if hit.groups() else {})}
    return None


THEIR_LIBRARY = 85  # what an opponent has left to mill at the start of the game
_MILLS = tuple((re.compile(rx), when) for rx, when in (
    (r"^whenever another permanent you control enters, each opponent mills a card", "permanent"),
    (r"^when ~ enters, target player mills (\w+) cards", "enters"),
    (r"^target opponent mills (\w+) cards", "spell"),
    (r"^whenever you cast a historic spell, target player mills (\w+) cards", "historic"),
    (r"^whenever you draw a card, each opponent mills (\w+) cards", "draw"),
    (r"^whenever you draw your second card each turn, target player mills (\w+) cards", "second_draw"),
    (r"^at the beginning of your end step, each opponent mills x cards, where x is the amount of life you gained", "life"),
    (r"^whenever this spacecraft attacks, defending player mills (\w+) cards|^whenever ~ attacks, defending player mills (\w+) cards", "attack"),
    (r"^whenever ~ deals combat damage to a player, that player mills that many cards", "hit"),
    (r"^whenever enchanted land becomes tapped, its controller mills (\w+) cards", "upkeep"),
    (r"^\{u\}, \{t\}: target player mills (\w+) cards", "activated"),
    (r"^\{4\}\{u\}\{u\}, \{t\}: each opponent mills cards equal to the number of cards in your hand", "hand"),
    (r"^if an opponent would mill one or more cards, they mill that many cards plus (\w+) instead", "more"),
))


def mills_of(name: str, text: str) -> list[dict]:
    """How the card mills opponents: [{"when": ..., "n": cards}]."""
    words = {"a": 1, "two": 2, "three": 3, "four": 4, "five": 5, "seven": 7, "ten": 10}
    found = []
    for line in _lines(name, text):
        for rx, when in _MILLS:
            if hit := rx.match(line):
                word = next((g for g in hit.groups() if g), None)
                found.append({"when": when, "n": words.get(word, int(word) if word and word.isdigit() else 1)})
                break
    return found


def tapped_removal_of(name: str, type_line: str, text: str) -> str | None:
    """Removal that needs their creature tapped, which it is when it attacks you: "repeat" (an ability that stays), "once" (a spell
    or an arrival held until they attack)."""
    front = (type_line or "").split("//")[0]
    for line in _lines(name, text):
        body = line.lstrip("• ")
        if re.match(r"^\{t\}: (?:destroy target tapped creature|~ deals \d+ damage to target attacking creature)", body):
            return "repeat"
        if ("Instant" in front or re.search(r"(?m)^flash\b", "\n".join(_lines(name, text)))) \
                and re.search(r"(?:destroy|exile) target tapped (?:nonland permanent|creature)|deals \d+ damage to (?:target tapped|each attacking) creature"
                              r"|enters, exile target tapped creature|destroy any number of target tapped creatures|destroy all tapped creatures", body):
            return "once"
    return None


# cards of theirs you get to use. Their decks aren't known, so a spell of theirs counts as a card drawn, a creature as a body their size.
_THEIR_CARDS = tuple((re.compile(rx, re.S), when, do, n) for rx, when, do, n in (
    (r"when ~ enters, for each opponent, you may cast up to one target instant or sorcery card from that player's graveyard", ("enters",), "draw", 3),
    (r"you may cast target instant or sorcery card from an opponent's graveyard", ("spell",), "draw", 1),
    (r"for each opponent, assimilate up to one target creature card from that player's graveyard", ("spell",), "bodies", 3),
    (r"put onto the battlefield under your control all creature cards in your opponents' graveyards", ("spell",), "bodies", 1),
    (r"each opponent exiles cards from the top of their library until they have exiled cards with total mana value", ("spell",), "draw", 2),
    (r"whenever ~ deals combat damage to a player, that player exiles cards from the top of their library until they (?:exile|reveal) an instant or sorcery card", ("hit",), "draw", 1),
    (r"whenever ~ deals combat damage to a player, look at the top card of that player's library, then exile it face down", ("hit",), "draw", 1),
    (r"whenever ~ deals combat damage to a player, that player exiles the top card of their library.*you may play lands and cast spells from among", ("hit",), "draw", 1),
    (r"whenever ~ enters or attacks, target opponent reveals cards from the top of their library until they reveal", ("enters", "attack"), "draw", 1),
    (r"when [^\n]* enters, each opponent exiles the top x cards of their library", ("enters",), "draw", 2),
    (r"\{x\}\{b\}: put target artifact or creature card with mana value x from an opponent's graveyard", ("activated",), "bodies", 1),
))


def their_cards_of(name: str, text: str) -> list[dict]:
    """[{"when": ..., "do": "draw" | "bodies", "n": how many}] for what the card lets you use of theirs."""
    whole = "\n".join(_lines(name, text))
    return [{"when": when, "do": do, "n": n} for rx, whens, do, n in _THEIR_CARDS if rx.search(whole) for when in whens]


def holds_of(name: str, type_line: str, text: str) -> list[dict]:
    """Every way the card holds their creatures down, one entry for each ability."""
    front = (type_line or "").split("//")[0]
    lines = _lines(name, text)
    if "Aura" in front:
        return [] if takes_of(name, type_line, text) else _aura(lines)  # Tractor Beam is yours, not just held
    spell = "Instant" in front or "Sorcery" in front
    found: list[dict] = []
    header = ""  # the trigger or cost a "choose one" hangs its bullets from
    for line in lines:
        body = line.lstrip("• ")
        if "choose" in line and line.endswith(("—", "-")):
            header = line
        elif not line.startswith("•"):
            header = ""
        if spell:
            held = _taps(body)
            if held:
                found.append({"when": "spell", **held})
            elif re.match(r"^(?:choose two target creatures controlled by the same opponent).*can't block", body):
                found.append({"when": "spell", "do": "tap", "n": 1, "turns": 1})
            elif weak := re.match(r"^target creature (?:you don't control )?gets -(\d+)/-0 until end of turn", body):
                every = "overload" in "\n".join(lines)
                found.append({"when": "spell", "do": "meek", "n": 99 if every else 1, "weaker": int(weak.group(1)), "toughness": None, "passing": True})
            elif re.match(r"^target creature has base power and toughness 1/1", body):
                found.append({"when": "spell", "do": "meek", "n": 1, "power": 1, "toughness": 1, "passing": True})
            continue
        chapter = _CHAPTER.match(body) if "Saga" in front else None
        if chapter:
            if held := _taps(chapter.group(2)):
                found.append({"when": "chapter", "later": [_LATER[c] for c in chapter.group(1).split(", ")], **held})
            continue
        held = _taps(body)
        if not held:  # an ability that removes one of theirs, paid for on the battlefield or from hand
            kill = _kills(body)
            ability = re.match(r"^((?:\{[^}]+\})+(?:, (?:\{t\}|sacrifice ~|sacrifice a land|discard this card|exile ~))*): ", header + " " if header and line.startswith("•") else body)
            if kill and ability:
                cost = ability.group(1)
                symbols = re.findall(r"\{([^}]+)\}", cost.split(",")[0]) + [s for part in cost.split(",")[1:] for s in re.findall(r"\{([^}]+)\}", part)]
                found.append({"when": "hand" if "discard this card" in cost else "activated", **kill,
                              "pips": {c.upper(): symbols.count(c) for c in "wubrg" if c in symbols}, "mana": sum(int(s) if s.isdigit() else 1 for s in symbols if s != "t"),
                              "taps": "t" in symbols, "spend": "sacrifice ~" in cost or "exile ~" in cost, **({"land": True} if "sacrifice a land" in cost else {})})
            continue
        if header and line.startswith("•"):
            body = header + " " + body.split("— ", 1)[-1]
        if re.match(rf"^{_ABILITY_WORD}(?:when ~ enters|when you cast ~)", body):
            found.append({"when": "enters", **held, **({"cost": {}, "mana": 5} if "you may pay {5}" in body else {})})
        elif re.match(rf"^{_ABILITY_WORD}whenever (?:~ attacks|~ becomes tapped)", body):
            price = re.search(r"you may pay \{(\d)\}", body)
            found.append({"when": "attack", **held, **({"mana": int(price.group(1))} if price else {})})
        elif body.startswith("whenever equipped creature attacks"):
            found.append({"when": "equipped", **held})
        elif re.match(rf"^{_ABILITY_WORD}whenever you cast a noncreature spell", body):
            least = re.search(r"at least (four|eight) mana", body)
            found.append({"when": "noncreature", "least": {"four": 4, "eight": 8}[least.group(1)] if least else 0, **held})
        elif re.match(rf"^{_ABILITY_WORD}whenever you cast your second spell", body):
            found.append({"when": "second", **held})
        elif re.match(rf"^{_ABILITY_WORD}whenever (?:a land you control enters|another white creature you control enters|you draw a card)", body):
            what = "landfall" if "a land you control" in body else "white" if "white creature" in body else "draw"
            price = re.search(r"you may pay \{(\d)\}", body)
            found.append({"when": what, **held, **({"mana": int(price.group(1))} if price else {})})
        elif cost := re.match(r"^(boast — |renew — )?((?:\{[^}]+\})+(?:, (?:\{t\}|exile ~ from your graveyard|exile this card from your graveyard))*):", body):
            symbols = re.findall(r"\{([^}]+)\}", cost.group(2))
            price = {c.upper(): symbols.count(c) for c in "wubrg" if c in symbols}
            mana = sum(int(s) if s.isdigit() else 1 for s in symbols if s != "t")
            when = "yard" if "from your graveyard" in cost.group(2) else "attack" if (cost.group(1) or "").startswith("boast") else "activated"
            found.append({"when": when, **held, "pips": price, "mana": mana, "taps": "t" in symbols,
                          **({"cheaper": 1} if "costs {1} less to activate if it targets a creature with power 3 or less" in body else {}),
                          **({"cheaper": 2, "needs": "counter"} if "costs {2} less to activate if you control a creature with a +1/+1 counter" in body else {})})
    return found


def prison_of(text: str) -> dict | None:
    """What it takes from their attacks on you: {"pays": N a creature} and/or {"blunt": power off each attacker},
    "story": True when it needs an enduring story."""
    low = (text or "").lower()
    found: dict = {}
    if paid := _PRISON.search(low):
        found["pays"] = int(paid.group(1))
        if "enduring story" in low:
            found["story"] = True
    if blunt := re.search(r"(?m)^creatures attacking you get -(\d+)/-0", low):
        found["blunt"] = int(blunt.group(1))
    return found or None


def shrinks_theirs(text: str) -> int:
    """A standing -N/-N on their creatures."""
    found = re.search(r"(?m)(?:^|— )creatures your opponents control get -(\d+)/-(\d+)\.?$", (text or "").lower())
    return int(found.group(2)) if found else 0
