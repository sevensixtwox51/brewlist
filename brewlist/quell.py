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
        if not held:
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
