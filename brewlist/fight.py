"""The opponents who fight back.

The Turn Clock's plain numbers are against opponents who never do anything to you. This is the second number: the
same deck against opponents who counter spells, remove and wipe creatures, attack you, make you discard and put down
a permanent that taxes your spells. The game itself is turn_clock._game with the "fight" scenario; here are the rates
those opponents act at, and the readings of the cards that answer them.

The rates are set for a table of ordinary Commander decks: about ten removal spells, three board wipes and a few
counterspells in ninety-nine cards, three opponents, and only about a third of what they do aimed at you."""

import re

_COLORS = {"white", "blue", "black", "red", "green", "multicolored", "monocolored"}

FROM_TURN = 3          # nothing is pointed at you before this turn
REMOVAL_CHANCE = 0.2   # each turn: someone's removal on your best creature (under two a game by turn ten)
EXILE_SHARE = 0.3      # of that removal, the part that exiles (indestructible doesn't help)
WARD_PAID = 0.5        # how often the price of ward is paid
WIPE_GAMES = 0.6       # share of games with a board wipe, on a turn from WIPE_TURNS
WIPE_TURNS = (5, 10)
COUNTER_CHANCE = 0.08  # each spell of mana value COUNTER_MV or more you cast
COUNTER_MV = 3
COLOR_SHARE = 1 / 3    # how often their spell is of the color a counter names
TAX_PAID = 0.5         # how often an opponent pays for "unless its controller pays {N}"
DISCARD_CHANCE = 0.05  # each turn: you discard a card
HATE_CHANCE = 0.08     # each turn from HATE_FROM: an artifact or enchantment that makes your spells cost {1} more
HATE_FROM = 4
PRISON_STOPS = 0.3     # for each mana an attack costs them, the chance that attacker stays home
DISCARD_HITS = 0.3     # for each card you make them discard, the chance it was the removal or counter they'd have used
RELIC_CHANCE = 0.06    # each turn cycle from FROM_TURN: they destroy your best artifact or enchantment that isn't a creature
GRAVE_CHANCE = 0.08    # each turn from GRAVE_FROM: one of their creatures comes back from a graveyard
GRAVE_FROM = 5
ATTACK_SHARE = 1 / 3   # how often each opponent attacks you and not someone else


_GRAVE_STATIC = re.compile(r"if a card(?: or token)?(?: you didn't control)? would be put into (?:a|an opponent's) graveyard from anywhere[^.]*exile it"
                           r"|if a creature an opponent controls would die, exile it instead|whenever a nontoken creature an opponent controls dies, exile it")
_GRAVE_TAKE = re.compile(r"(?:exile|put) (?:up to (?:one|two|x) )?(?:all graveyards|target player's graveyard|target opponent's graveyard|any number of target players' graveyards"
                         r"|each opponent's graveyard|(?:target )?cards? from (?:a|a single) graveyard|(?:target )?cards? from graveyards)")


def grave_hate_of(type_line: str, text: str) -> dict | None:
    """How a card keeps their graveyards from coming back: {"how": "static" (while it is out) | "cast" | "enters" |
    "activated", "cost": N}."""
    low = _plain(text)
    static = bool(_GRAVE_STATIC.search(low))
    enters = bool(re.search(r"(?m)(?:^when [^,\n]+ enters, |^•[^\n]*)" + _GRAVE_TAKE.pattern, low))
    if static:  # "once": it also takes what is there as it arrives (Rest in Peace)
        return {"how": "static", "cost": 0, **({"once": True} if enters else {})}
    if not _GRAVE_TAKE.search(low):
        return None
    if "Instant" in type_line or "Sorcery" in type_line:
        return {"how": "cast", "cost": 0}
    for line in low.split("\n"):
        if not _GRAVE_TAKE.search(line):
            continue
        if re.match(r"^whenever ~ attacks|^at the beginning of combat|^whenever this [a-z]+ attacks", line):
            return {"how": "static", "cost": 0}  # one every turn it is out
        cost, colon, _ = line.partition(":")
        if colon and "{" in cost:
            return {"how": "activated", "cost": sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", cost) if x != "t")}
        if re.search(r"\benters\b|^when you cast|^•", line):
            return {"how": "enters", "cost": 0}
    return None


def hex_of(name: str, text: str) -> float:
    """The part of their removal that can't point at the card itself: hexproof from a color or from instants, and the
    hexproof it has while a condition a game keeps is true (untapped, hasn't dealt damage, a counter it enters with)."""
    low = _plain(text)
    if re.search(r"(?m)^(?:[a-z, ]+, )?hexproof from each color", low):
        return 0.9  # colorless removal is rare
    if re.search(r"(?m)^(?:[a-z, ]+, )?hexproof from instants", low):
        return 0.5
    if re.search(r"(?m)^(?:[a-z, ]+, )?hexproof from (?:white|blue|black|red|green)", low):
        return COLOR_SHARE
    own = "|".join(re.escape(x) for x in {(name or "").lower(), (name or "").lower().split(",")[0], "this creature", "~"} if x)
    if re.search(rf"(?m)^(?:{own}) has (?:hexproof|indestructible) as long as (?:it's untapped|it hasn't dealt damage|(?:they )?hasn't dealt combat damage|it has a divinity counter|they haven't dealt combat damage)", low):
        return 1.0
    return 0.0


def team_shield_of(text: str) -> dict | None:
    """An ability that gives a creature of yours hexproof, shroud or indestructible when removal points at it, and its price."""
    found = re.search(r"(?m)^([^\n:]+): (?:another )?target (?:legendary )?(?:creature|planeswalker|creature or planeswalker)(?: you control)? (?:gets [^.]*? and )?gains (?:hexproof|indestructible|shroud)", _plain(text))
    if not found:
        return None
    cost = found.group(1)
    price = {"mana": sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", cost) if x != "t")}
    for word, key in (("discard a card", "discard"), ("sacrifice a land", "land"), ("sacrifice a creature", "creature"), ("exile ~", "itself"), ("exile this", "itself")):
        if word in cost:
            price[key] = True
    return price


def flash_guard_of(type_line: str, text: str) -> bool:
    """A creature with flash whose arrival saves your others."""
    low = _plain(text)
    return "Creature" in type_line and bool(re.search(r"(?m)^(?:[a-z, ]+, )?flash\b", low)) \
        and bool(re.search(r"when [^,\n]+ enters[^\n]*(?:creatures you control|other permanents you control|target (?:creature|hero|permanent))[^.\n]*gains? [^.\n]*(?:hexproof|indestructible)", low))


def flash_of(text: str) -> str | None:
    """"self" when the card can be cast at instant speed; "sorcery"/"artifact"/"all" when it lets others be."""
    low = _plain(text)
    if found := re.search(r"you may cast (sorcery spells|colorless spells and artifact spells|spells)[^.\n]* as though (?:they|it) had flash", low):
        return {"sorcery spells": "sorcery", "colorless spells and artifact spells": "artifact"}.get(found.group(1), "all")
    if re.search(r"(?m)^(?:flash\b|you may cast ~ as though it had flash)", low):
        return "self"
    return None


def tough_of(text: str) -> bool:
    """The card itself can't be destroyed."""
    return bool(re.search(r"(?m)^(?:[a-z ,]+, )?indestructible$", _plain(text)))


def team_tough_of(text: str) -> bool:
    """It shields your other artifacts from their removal."""
    return bool(re.search(r"(?m)^other artifacts you control have (?:hexproof|indestructible|shroud)", _plain(text)))


def you_hexproof_of(text: str) -> bool:
    return bool(re.search(r"(?m)^you have hexproof", _plain(text)))


def discards_of(text: str) -> int:
    """How many cards one use of the card takes from their hands ("each opponent" takes one from each)."""
    low = _plain(text)
    if re.search(r"each opponent discards their hand", low):
        return 9
    total = 1 if re.search(r"(?:target opponent reveals their hand\. you (?:may )?choose a nonland card from it\.[^\n]*?exile|target opponent exiles a card from their hand)", low) else 0
    if re.search(r"each opponent exiles a card from their hand", low):
        total = 3
    for sentence in re.split(r"(?<=\.) |\n", low):
        found = re.search(r"\b(each opponent|each other player|each player|target opponent|target player|that player)\b[^.]*?\bdiscards? (a|one|two|three|four|that|x)\b", sentence)
        if not found or "you may discard" in sentence or re.search(r"\bdraws? [^.]*then discards?", sentence):  # a loot is your own
            continue
        count = {"a": 1, "one": 1, "that": 1, "two": 2, "x": 2, "three": 3, "four": 4}[found.group(2)]
        total = max(total, count * (3 if found.group(1).startswith("each") else 1))
    return total


def summary() -> dict:
    """The rates, for the page to say what the number assumes."""
    return {"removal": REMOVAL_CHANCE, "wipe_games": WIPE_GAMES, "counter": COUNTER_CHANCE, "discard": DISCARD_CHANCE,
            "hate": HATE_CHANCE, "from_turn": FROM_TURN}


def _plain(text: str) -> str:
    return re.sub(r"[ \t]*\([^)]*\)", "", (text or "").lower())


def counter_of(type_line: str, text: str) -> dict | None:
    """How an instant counters the removal and wipes aimed at your creatures: {"tax": N, "vs": their spells it can
    name, "share": how often their spell is one it can name}. None when it can't name either."""
    if "Instant" not in type_line:
        return None
    found = re.search(r"counter target ([a-z, -]*?)spell(?: unless its controller pays \{(\d+)\})?", _plain(text))
    if not found:
        return None
    words = set(re.findall(r"[a-z]+", found.group(1)))
    vs, share = ("instant", "sorcery"), 1.0
    if words & {"instant", "sorcery"}:
        vs = tuple(w for w in vs if w in words)
    elif words & _COLORS:
        share = COLOR_SHARE
    elif "creature" in words and words & {"artifact", "planeswalker", "legendary", "enchantment"} or words == {"creature"}:
        return None  # played as removal of one of theirs (quell.spell_removal)
    elif words - {"noncreature"}:
        return None  # creature, artifact, enchantment spells: their removal and wipes are none of these
    low = _plain(text)
    extra = {"draw": 1} if re.search(r"you draw a card at the beginning of the next turn's upkeep|^(?:counter [^.]*\. )?draw a card\.?$", low, re.M) else {}
    if re.search(r"draw a card, then discard a card", low):
        extra["loot"] = 1
    return {"tax": int(found.group(2) or 0), "vs": vs, "share": share, **extra}


def fog_of(type_line: str, text: str) -> bool:
    return "Instant" in type_line and bool(re.search(r"return all attacking creatures to their owner's hand|exile all attacking creatures target player controls|prevent all (?:combat )?damage that would be dealt (?:to you[a-z ]*)?this turn|creatures can't attack this turn"
                                                    r"|all damage that would be dealt this turn to you[^.]*is dealt to (?:the chosen|that) (?:creature|permanent)"
                                                    r"|the next time a source of your choice would deal damage to you this turn, prevent that damage", _plain(text)))


def reflects(text: str) -> bool:
    """A fog that sends the damage back (Deflecting Palm)."""
    return "if damage is prevented this way, ~ deals that much damage to that source's controller" in _plain(text)


def dies_fog_of(text: str) -> bool:
    """A permanent that is sacrificed to stop an attack (Spore Frog)."""
    return bool(re.search(r"(?m)^sacrifice (?:~|this creature): prevent all combat damage that would be dealt this turn", _plain(text)))


def undying_of(text: str) -> str | None:
    """"no_lose" for what keeps you in the game while it stays out (Platinum Angel)."""
    return "no_lose" if re.search(r"(?m)^you can't lose the game", _plain(text)) else None


def self_shield_of(name: str, text: str) -> dict | None:
    """What the card pays to make itself indestructible when removal points at it: mana, another creature to tap, or a card."""
    found = re.search(r"(?m)^([^\n:]+): (?:tap (?:~|this creature)\. )?(?:it|~|this creature|[a-z'\- ]+?) gains indestructible until end of turn", _plain(text))
    if not found or "sacrifice" in found.group(1):
        return None
    cost = found.group(1)
    price = {"mana": sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", cost) if x != "t")}
    if "tap another untapped creature" in cost:
        price["tap_other"] = True
    elif "discard a card" in cost:
        price["discard"] = True
    elif not price["mana"]:
        return None
    return price


def uncounterable_of(text: str) -> tuple[bool, str | None]:
    """(this card can't be countered, which of your spells it keeps from being countered: "creature", "instant" or "all")."""
    low = _plain(text)
    own = bool(re.search(r"^(?:this spell|~) can't be countered|^split second\b", low, re.M))  # nothing can answer it
    for pattern, kind in ((r"^creature spells you control can't be countered", "creature"),
                          (r"^instant and sorcery spells you control (?:can't be countered|have split second)", "instant"),
                          (r"^(?:spells you control|spells and abilities) can't be countered|each spell you cast has split second|your opponents can't cast spells during your turn", "all")):
        if re.search(pattern, low, re.M):
            return own, kind
    return own, None


def warded_of(name: str, text: str) -> bool:
    """The card has ward itself."""
    return bool(re.search(r"(?m)^(?:[a-z ,]+, )?ward(?: \{|—| \d)", _plain(text)))


def team_ward_of(text: str) -> bool:
    """Its controller's other creatures (or all of them) have ward."""
    return bool(re.search(r"(?m)^(?:other )?(?:[a-z ]+ )?(?:creatures|permanents) you control have ward\b", _plain(text)))


_HATE_AIM = re.compile(r"(?:destroy|exile) (?:up to (?:one|two) )?(?:(?:other )?target|all|each) ([^.]*)")


def _hate_kinds(line: str) -> set[str]:
    """Which of "artifact" and "enchantment" a line can take off an opponent's battlefield."""
    kinds: set[str] = set()
    for phrase in _HATE_AIM.findall(line):
        if re.search(r"\bcards?\b|(?<!don't )\byou (?:both )?(?:own|control)\b", phrase):
            continue  # a card in a graveyard, or your own permanent
        if re.match(r"(?:nonland |noncreature )?permanent|noncreature", phrase):
            kinds |= {"artifact", "enchantment"}
        first = re.split(r" (?:with|that|unless|until|if|an opponent|you|and you|then)\b", phrase)[0]
        kinds |= {word for word in ("artifact", "enchantment") if re.search(rf"\b{word}s?\b", first)}
    return kinds


def hate_answer_of(type_line: str, text: str) -> dict | None:
    """How a card gets rid of their taxing permanent: {"how": "cast" | "enters" | "activated", "cost": N,
    "sacrifice": bool, "kinds": what it can take}."""
    low = _plain(text)
    if not _hate_kinds(low.replace("\n", ". ")):
        return None
    if "Instant" in type_line or "Sorcery" in type_line:
        return {"how": "cast", "cost": 0, "sacrifice": False, "kinds": _hate_kinds(low.replace("\n", ". "))}
    for line in low.split("\n"):
        kinds = _hate_kinds(line)
        if not kinds:
            continue
        if re.match(r"^(?:[a-z' ]{3,30} — )?when (?:~|this [a-z]+|you cast)", line) or re.match(r"^when [^,]+ enters", line):
            return {"how": "enters", "cost": 0, "sacrifice": False, "kinds": kinds}
        cost, colon, _ = line.partition(":")
        if colon and ("{" in cost or cost.startswith("sacrifice")):  # "sacrifice ~: destroy target enchantment" costs no mana
            return {"how": "activated", "cost": sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{([^}]+)\}", cost) if x != "t"),
                    "sacrifice": "sacrifice" in cost, "kinds": kinds}
    return None
