"""Reading emblems for the Turn Clock. An emblem is ordinary rules text that nothing can remove, so most of it is read the
way a permanent's text would be; the rules here are the wordings only emblems use. Text arrives lowercased, from
turn_clock's own preparation of a card ("~" for the card's name, reminder text gone)."""
from __future__ import annotations

import re

_GIVES_RE = re.compile(r'(?P<who>each opponent|target opponent|target player|each player dealt damage this way|you) gets? an emblem with,? '
                       r'(?P<quoted>"[^"]*"(?:,? and "[^"]*")*)\.?')
_THEIRS = ("each opponent", "target opponent", "each player dealt damage this way")
_N = r"(a|an|one|two|three|four|five|six|seven|\d+)"


def split(effect: str) -> tuple[tuple[bool, list[str]] | None, str]:
    """(the emblem an ability hands out as (the opponents get it, its quoted abilities), the ability without that part).
    The rest is read as usual: what is inside the quotes doesn't happen when the emblem is made."""
    found = _GIVES_RE.search(effect)
    if not found:
        return None, effect
    quoted = [q.replace("this emblem", "~") for q in re.findall(r'"([^"]*)"', found.group("quoted"))]
    rest = (effect[:found.start()] + effect[found.end():]).strip()
    return (found.group("who") in _THEIRS, quoted), rest


# an opponent holds it: only what the clock can turn on them
_THEIR_RULES = (
    (r"^at the beginning of your upkeep, ~ deals (\d+) damage to you", "opp_upkeep", lambda m: int(m.group(1))),
    (r"^whenever a player draws a card, you lose (\d+) life", "foe_draw_loses", lambda m: int(m.group(1))),
    (r"^whenever a creature attacks you, it gets \+(\d+)/\+\d+", "foe_attacked_pump", lambda m: int(m.group(1))),
)

# you hold it. (pattern, rule, what it holds)
_OWN_RULES = (
    (r"^whenever you cast a creature or planeswalker spell, target opponent gets " + _N + r" poison counters", "cast_poison",
     lambda m: m.group(1)),
    (r"^whenever you cast a red spell, ~ deals x damage to any target, where x is the amount of mana spent", "cast_mana_damage",
     lambda m: True),
    (r"^whenever you cast a creature spell, you may search your library for a creature card, put it onto the battlefield", "cast_fetch",
     lambda m: "creature"),
    (r"^at the beginning of your end step, you may search your library for a (creature|permanent) card, put it onto the battlefield",
     "end_fetch", lambda m: m.group(1)),
    (r"^whenever a creature you control deals combat damage to a player, search your library for a blue or black creature card",
     "connect_fetch", lambda m: ("U", "B")),
    (r"^whenever a creature you control deals combat damage to a player, that player loses the game", "connect_kills", lambda m: True),
    (r"^whenever an opponent is dealt combat damage by one or more creatures you control, if that player lost less than (\d+) life",
     "connect_up_to", lambda m: int(m.group(1))),
    (r"^at the end of the first combat phase on your turn, untap target creature you control\. after this phase, there is an additional",
     "extra_solo", lambda m: 1),
    (r"^at the beginning of your end step, create x (\d+)/\d+ [a-z]+ zombie creature tokens, where x is two plus the number of zombies",
     "end_zombies", lambda m: int(m.group(1))),
    (r"^at the beginning of your end step, (create .*)", "end_tokens", lambda m: m.group(1)),
    (r"^at the beginning of each end step, (create .*)", "each_end_tokens", lambda m: m.group(1)),
    (r"^at the beginning of combat on your turn, put " + _N + r" \+1/\+1 counters on target artifact you control\. if it's not a creature, it becomes",
     "combat_counters", lambda m: m.group(1)),
    (r"^at the beginning of combat on your turn, target artifact you control becomes an artifact creature with base power and toughness (\d+)",
     "combat_animate", lambda m: int(m.group(1))),
    (r"^at the beginning of combat on your turn, put target creature card from a graveyard onto the battlefield", "combat_reanimate",
     lambda m: True),
    (r"^whenever a creature you control enters, you may draw a card", "creature_draw", lambda m: 1),
    (r"^whenever a mountain you control enters, ~ deals (\d+) damage to any target", "mountain_damage", lambda m: int(m.group(1))),
    (r"^whenever an artifact you control enters, ~ deals (\d+) damage to any target", "artifact_damage", lambda m: int(m.group(1))),
    (r"^tap an untapped artifact you control: ~ deals (\d+) damage to any target", "tap_artifacts", lambda m: int(m.group(1))),
    (r"^mountains you control have '\{t\}: (?:this land|~) deals (\d+) damage to any target", "tap_mountains", lambda m: int(m.group(1))),
    (r"^swamps you control have '\{t\}: add ((?:\{b\}){2,})", "swamp_mana", lambda m: m.group(1).count("{b}") - 1),
    (r"^at the beginning of your precombat main phase, add \{([wubrg])\} for each creature you control", "creature_mana",
     lambda m: m.group(1).upper()),
    (r"^at the beginning of your draw step, draw " + _N + r" additional cards", "draw_step", lambda m: m.group(1)),
    (r"^at the beginning of your end step, discard your hand", "discard_hand", lambda m: True),
    (r"you draw a card during each opponent's draw step", "their_draw_step", lambda m: 1),
    (r"^you may cast spells from your hand without paying their mana costs", "free_spells", lambda m: "all"),
    (r"^once during each of your turns, you may cast a spell without paying its mana cost", "free_spells", lambda m: "once"),
    (r"^whenever you cast (a red instant or sorcery|an instant or sorcery) spell, copy it( twice)?\.", "copies",
     lambda m: (2 if m.group(2) else 1, "red" in m.group(1))),
    (r"^instant and sorcery spells you cast have storm", "storm_spells", lambda m: True),
    (r"^at the beginning of each opponent's upkeep, that player sacrifices a creature", "edict", lambda m: 1),
    (r"^creatures you control of the chosen type get \+(\d+)/\+\d+", "chosen_type", lambda m: int(m.group(1))),
)


def _as_card_text(line: str) -> str:
    """Wordings the ordinary reader knows under another form."""
    line = re.sub(r"^(creatures you control have haste) and '[^']*'\.?", r"\1.", line)  # the ping isn't counted
    line = re.sub(r"^whenever a player casts a spell, you create", "whenever you cast a spell, create", line)  # your casts only
    return re.sub(r"^(?!creatures)([a-z]+s) you control get \+", r"other \1 you control get +", line)  # "Ninjas you control"


def read(theirs: bool, quoted: list[str]) -> tuple[dict, list[str]]:
    """(rules only emblems have, lines left for the ordinary card reader). An opponent's emblem is never read as yours."""
    rules: dict = {}
    plain: list[str] = []
    for line in quoted:
        for pattern, rule, value in (_THEIR_RULES if theirs else _OWN_RULES):
            found = re.search(pattern, line)
            if found:
                rules[rule] = value(found)
                break
        else:
            if not theirs:
                plain.append(_as_card_text(line))
    return rules, plain
