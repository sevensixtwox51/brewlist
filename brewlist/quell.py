"""Cards that hold their creatures down without destroying them: tapping, stun counters, detain, "can't block",
the Pacifism auras, the auras that leave a creature weak, and the taxes on attacking you.

This module reads the cards; the game (turn_clock._game) plays them. A reading is a list of holds:
{"when": ..., "do": "tap" | "lock" | "meek", "n": how many of theirs, "turns": how long a tap lasts, ...}"""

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


def holds_of(name: str, type_line: str, text: str) -> list[dict]:
    """Every way the card holds their creatures down, one entry for each ability."""
    front = (type_line or "").split("//")[0]
    lines = _lines(name, text)
    if "Aura" in front:
        return _aura(lines)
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
