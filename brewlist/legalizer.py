"""The Legalizer: what in a decklist isn't legal, and for the bracket you pick what is over its limits, with a plain reason for each
card, and options to replace it from your own collection or with popular cards to buy.

Two kinds of problem:
  * must go: banned or not legal in Commander, outside the commander's colors, more copies than the format allows, and anything a
    bracket allows none of (Permanent Fast Mana in Bracket 3, every Game Changer in Bracket 1-2);
  * over the bracket's limits (Brackets 1 to 4): too many Game Changers or Permanent Fast Mana ones, mass land denial, more than
    one extra-turn card, a two-card combo that loops, locks or wins. For the limits that are counts (Game Changers, extra turns)
    you choose which cards go, and the cards that turn up least in decks of the commander (EDHREC) are marked as the suggested cuts.

Everything is checked locally (the card database, the Commander Spellbook data on disk), so changing the bracket and checking again
is instant. The page keeps the deck, so a new bracket never needs the link again.
"""
from __future__ import annotations

import re

from .brewlist_core import (
    PERMANENT_FAST_MANA, WOTC_BRACKET_LABELS, CardEntry, categorize, commander_eligible, commander_legality_in_index,
    creates_loop_lock_or_win, deck_wotc_bracket, estimate_deck_bracket, find_deck_combos, game_changers_in_index, gameplay_data_in_index, is_lock_only,
    normalize_name,
)
from .deck_builder import card_copy_limit
from .edhrec_data import commander_synergy_cards

BRACKETS = ("1-2", "3", "4", "5")
# What each bracket allows (WotC, Dec 14 2026): Game Changers, how many of those are Permanent Fast Mana, extra-turn cards,
# whether a two-card combo that loops, locks or wins is allowed, whether mass land denial is. None = no limit.
LIMITS = {
    "1-2": {"game_changers": 0, "fast_mana": 0, "extra_turns": 1, "pairs": False, "land_denial": False},
    "3": {"game_changers": 3, "fast_mana": 0, "extra_turns": 1, "pairs": False, "land_denial": False},
    "4": {"game_changers": 6, "fast_mana": 3, "extra_turns": None, "pairs": True, "land_denial": False},
    "5": {"game_changers": None, "fast_mana": None, "extra_turns": None, "pairs": True, "land_denial": True},
}
BRACKET_TITLES = {"1-2": "Bracket 1-2", "3": "Bracket 3", "4": "Bracket 4", "5": "Bracket 5"}


# What each rule means, the same in every bracket (the limit itself differs and comes from LIMITS).
_RULE_ABOUT = {
    "Legal in Commander": "No banned or illegal cards.",
    "Commander": "A legendary creature, or allowed by text.",
    "Color identity": "Inside your commander's colors.",
    "Copies": "One of each, except basics and exceptions.",
    "Game Changers": "Cards on WotC's Game Changers list. A commander that is one counts.",
    "Permanent Fast Mana": f"Part of the Game Changer count, not on top of it: Mox Diamond, Mana Vault, Ancient Tomb... (WotC lists {len(PERMANENT_FAST_MANA)}).",
    "Extra turns": "Intentional extra turns. The Legalizer reads this as one extra-turn card.",
    "Two-card combos": "A pair that loops, locks or wins. A lock-only pair shows as \u201cWorth a look\u201d, not illegal.",
    "Mass land denial": "Armageddon, Ravages of War, Jokulhaups and the like.",
}

# The five columns of WotC's one-page Commander Brackets graphic (Beta, Dec 14 2026). Exhibition and Battlecruiser have the same
# deck rules, so both use the "1-2" limits. `expect` is a short paraphrase of "Players expect"; `turns` is its "turns of setup before losing".
BRACKET_COLUMNS = [
    {"number": 1, "name": "Exhibition", "key": "1-2", "turns": "about 9", "expect": "Flexible rules, the \u201crule of cool\u201d; thematic decks over power."},
    {"number": 2, "name": "Battlecruiser", "key": "1-2", "turns": "about 8", "expect": "Low-pressure, proactive games; telegraphed, incremental wins."},
    {"number": 3, "name": "Clash", "key": "3", "turns": "about 7", "expect": "Dynamic, splashy games: consistent plans, regular disruption."},
    {"number": 4, "name": "High-Power", "key": "4", "turns": "about 5", "expect": "Explosive, powerful games; abrupt wins from little or no board."},
    {"number": 5, "name": "Unlimited", "key": "5", "turns": "any turn", "expect": "Fast, intricate games with thin margins; no deck restrictions."},
]


def bracket_rules(bracket: str) -> dict:
    """Every rule the Legalizer checks for one bracket, built from the same LIMITS the checker uses so the popup and the checker can't
    drift apart: {"name", "rules": [{"label", "limit", "about"}], "notes": [...]}. `limit` is the short value shown in the table
    ("none", "up to 3", "no limit", "always"...); `about` says what the rule means and is the same for every bracket."""
    limits = LIMITS[bracket]
    gc, fm, et = limits["game_changers"], limits["fast_mana"], limits["extra_turns"]
    values = [
        ("Legal in Commander", "always"), ("Commander", "always"), ("Color identity", "always"), ("Copies", "always"),
        ("Game Changers", "no limit" if gc is None else ("none" if gc == 0 else f"up to {gc}")),
        ("Permanent Fast Mana", "no limit" if fm is None else ("none" if fm == 0 else f"up to {fm}")),
        ("Extra turns", "no limit" if et is None else "one card"),
        ("Two-card combos", "allowed" if limits["pairs"] else "none"),
        ("Mass land denial", "allowed" if limits["land_denial"] else "none"),
    ]
    notes = [
        "Source: Wizards of the Coast's Commander Brackets graphic (Beta, December 14, 2026) and the Commander format page. Combos: Commander Spellbook. Game Changers and legality: the card database.",
    ]
    if bracket == "5":
        notes.append("A deck that fits Bracket 4's limits can still be played as a 5 by intent, which a decklist can't show.")
    return {"name": bracket_name(bracket), "rules": [{"label": k, "limit": v, "about": _RULE_ABOUT[k]} for k, v in values], "notes": notes}


def bracket_name(bracket: str) -> str:
    return f"{BRACKET_TITLES[bracket]} ({WOTC_BRACKET_LABELS[bracket]})"


def measure_bracket(cards: list[dict]) -> dict | None:
    """The lowest bracket this deck fits, by the same limits check_deck uses: {"key": "1-2"/"3"/"4"/"5", "name": "Bracket 3 (Clash)"}.
    None when it can't be said (no card database or Game Changers list, or no way to read the combos). Brackets 1 and 2 can't be told
    apart from a list, and a deck that fits Bracket 4 can still be played as a 5."""
    try:
        found = deck_wotc_bracket(_entries(cards, gameplay_data_in_index()))
    except Exception:  # noqa: BLE001 -- measuring is a nicety: the page falls back to the bracket the player last picked
        return None
    if not found or found[0] not in BRACKET_TITLES:
        return None
    key = found[0]
    out = {"key": key, "name": bracket_name(key), "lower": None, "why": []}
    lower = {"3": "1-2", "4": "3", "5": "4"}.get(key)
    if lower:   # what keeps it out of the bracket below: the groups that bracket's check raises
        out["lower"] = f"Bracket {lower}"
        try:
            for group in check_deck(cards, lower)["groups"][:3]:
                names = group["cards"]
                out["why"].append(f"{group['title'].lower()} ({', '.join(names[:4])}{f' and {len(names) - 4} more' if len(names) > 4 else ''})")
        except Exception:  # noqa: BLE001 -- the reason is a nicety too
            out["why"] = []
    return out


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _entries(cards: list[dict], gameplay: dict) -> list[CardEntry]:
    out = []
    for c in cards:
        info = gameplay.get(normalize_name(c["name"])) or {}
        out.append(CardEntry(
            name=info.get("name") or c["name"], quantity=int(c.get("quantity") or 1), type_line=info.get("type_line") or "", is_foil=False,
            section="commander" if c.get("section") == "commander" else "mainboard", scryfall_id=info.get("scryfall_id"),
            color_identity=list(info.get("color_identity") or []), cmc=info.get("cmc") or 0, mana_cost=info.get("mana_cost") or "",
        ))
    return out


def _popularity_rank(name: str, gameplay: dict) -> float:
    """Lower is more popular (EDHREC's overall rank); a card it has never ranked counts as the least popular."""
    rank = (gameplay.get(normalize_name(name)) or {}).get("edhrec_rank")
    return float(rank) if rank else 10 ** 9


def check_deck(cards: list[dict], bracket: str) -> dict:
    """What is not legal in `cards` ([{"name", "quantity", "section"}], commanders with section "commander") for `bracket`.

    Returns {"bracket", "bracket_name", "legal", "deck": {...}, "problems": [one per card with its reasons], "groups": [the limits
    that are counts], "notes": [...]}."""
    if bracket not in LIMITS:
        raise ValueError("Pick a bracket: 1-2, 3, 4 or 5.")
    limits = LIMITS[bracket]
    gameplay = gameplay_data_in_index()
    legality = commander_legality_in_index()
    changers = game_changers_in_index()
    entries = _entries(cards, gameplay)
    commanders = [e for e in entries if e.section == "commander"]
    mainboard = [e for e in entries if e.section != "commander"]
    colors = set().union(*(set(e.color_identity) for e in commanders)) if commanders else None
    notes: list[str] = []
    warnings: list[dict] = []   # worth a look, but they don't make the deck illegal and nothing has to be cut

    # which card of a group to suggest cutting: the one that shows up least in decks of this commander (EDHREC), then the least popular overall
    fit: dict[str, int] = {}
    for e in commanders:
        try:
            for key, row in commander_synergy_cards(e.name).items():
                fit[key] = max(fit.get(key, 0), int(row.get("num_decks") or 0))
        except Exception:  # noqa: BLE001 -- offline: the overall ranking alone
            pass

    def cut_key(e: CardEntry) -> tuple:
        """Larger = cut first."""
        seen = fit.get(normalize_name(e.name), fit.get(normalize_name(e.name.split(" // ")[0]), 0)) if fit else 0
        return (-seen, _popularity_rank(e.name, gameplay))

    problems: dict[str, dict] = {}

    def flag(entry: CardEntry, kind: str, text: str, must: bool, group: str | None = None) -> None:
        key = normalize_name(entry.name)
        found = problems.setdefault(key, {
            "name": entry.name, "scryfall_id": entry.scryfall_id, "type_line": entry.type_line, "quantity": entry.quantity,
            "mana_cost": entry.mana_cost, "category": categorize(entry.type_line), "reasons": [], "must": False,
            "layout": (gameplay.get(key) or {}).get("layout"),
            "suggested_cut": False, "groups": [],
        })
        found["reasons"].append({"kind": kind, "text": text})
        found["must"] = found["must"] or must
        if group and group not in found["groups"]:
            found["groups"].append(group)

    unknown = [e.name for e in entries if normalize_name(e.name) not in gameplay]
    if unknown:
        notes.append("Not in the card database, so not checked: " + ", ".join(unknown[:8]) + ("…" if len(unknown) > 8 else "") + ".")
    if not commanders:
        notes.append("No commander was found in this list, so colors and the Game Changer count can't be checked fully.")
    for c in commanders:
        info = gameplay.get(normalize_name(c.name)) or {}
        if info and not commander_eligible(info.get("type_line"), info.get("oracle_text")):
            flag(c, "commander", "This card can't be your commander (it isn't a legendary creature, and its text doesn't allow it).", True)

    # -- legal in any bracket
    for e in entries:
        info = gameplay.get(normalize_name(e.name)) or {}
        status = legality.get(normalize_name(e.name))
        if status == "Banned":
            flag(e, "banned", "Banned in Commander.", True)
        elif status and status != "Legal":
            flag(e, "not_legal", f"Not legal in Commander ({status.lower()}).", True)
        if colors is not None and e.section != "commander" and not set(e.color_identity) <= colors:
            outside = sorted(set(e.color_identity) - colors)
            have = "".join(sorted(colors)) or "colorless"
            flag(e, "colors", f"Outside your commander's colors: it has {''.join(outside)} in its color identity, and your commander is {have}.", True)
        limit = card_copy_limit(info.get("type_line"), info.get("oracle_text")) if info else None
        if limit is not None and e.quantity > limit:
            flag(e, "copies", f"{e.quantity} copies; Commander allows {limit}." if limit == 1 else f"{e.quantity} copies; this card allows up to {limit}.", True)

    # -- the bracket's own limits
    groups: list[dict] = []
    flags = None
    if limits["land_denial"] is False or limits["extra_turns"] is not None:
        estimate = None
        try:
            estimate = estimate_deck_bracket(entries)
        except Exception:  # noqa: BLE001 -- the flags are a bonus: no network or no database must not stop the rest
            estimate = None
        flags = (estimate or {}).get("cards") or {}
        if estimate is None:
            notes.append("Mass land denial and extra turns couldn't be checked (the Commander Spellbook data isn't available).")

    def add_group(kind: str, title: str, text: str, members: list[CardEntry], need: int, why: str, required: bool = False) -> None:
        names = []
        for e in members:
            flag(e, kind, why, required, kind)   # a limit of none: every one of them has to go, there is nothing to choose
            names.append(e.name)
        if required:
            groups.append({"kind": kind, "title": title, "need": len(members), "cards": names, "covered": False, "text": text})
            return
        already = sum(1 for e in members if problems[normalize_name(e.name)]["suggested_cut"])   # cut for another limit, so it counts here too
        fresh = [e for e in members if not problems[normalize_name(e.name)]["suggested_cut"]]
        for e in sorted(fresh, key=cut_key, reverse=True)[:max(0, need - already)]:
            problems[normalize_name(e.name)]["suggested_cut"] = True
        covered = already >= need
        groups.append({"kind": kind, "title": title, "need": need, "cards": names, "covered": covered,
                       "text": text + (" The cuts suggested for the limit above already cover this." if covered else "")})

    label = BRACKET_TITLES[bracket]

    def leaving(e: CardEntry) -> bool:
        return bool((problems.get(normalize_name(e.name)) or {}).get("must"))

    # a card that has to go for the reasons above is not counted against the limits: it will be gone (and replaced) either way
    gc_all = [e for e in mainboard if normalize_name(e.name) in changers]
    gc_cards = [e for e in gc_all if not leaving(e)]
    commander_gc = sum(1 for e in commanders if normalize_name(e.name) in changers)
    if limits["fast_mana"] is not None:
        fast = [e for e in gc_cards if normalize_name(e.name) in PERMANENT_FAST_MANA]
        if len(fast) > limits["fast_mana"]:
            allowed = limits["fast_mana"]
            need = len(fast) - allowed
            what = "no Game Changers from the Permanent Fast Mana category" if allowed == 0 else f"up to {_plural(allowed, 'Game Changer')} from the Permanent Fast Mana category"
            add_group("fast_mana", "Permanent Fast Mana", f"{label} allows {what}; this deck has {len(fast)}. " + ("All of them have to go." if allowed == 0 else f"Cut at least {need}."), fast, need,
                      f"Permanent Fast Mana (a Game Changer category): {label} allows {'none' if allowed == 0 else 'up to ' + str(allowed)}.", required=allowed == 0)
    gc_cards = [e for e in gc_all if not leaving(e)]   # the Permanent Fast Mana that has to go is not counted again below
    if limits["game_changers"] is not None:
        total = len(gc_cards) + commander_gc
        if total > limits["game_changers"]:
            allowed = limits["game_changers"]
            need = total - allowed
            what = "no Game Changers" if allowed == 0 else f"up to {allowed} Game Changers"
            if allowed and limits["fast_mana"]:
                what += f", at most {limits['fast_mana']} of them Permanent Fast Mana"   # the fast mana limit sits inside the Game Changer limit
            extra = " (your commander is one of them)" if commander_gc else ""
            after = " once the cards that have to go anyway are gone" if len(gc_all) > len(gc_cards) else ""
            add_group("game_changers", "Game Changers", f"{label} allows {what}; this deck has {total}{extra}{after}. " + ("All of them have to go." if allowed == 0 else f"Cut at least {need}."), gc_cards, min(need, len(gc_cards)),
                      f"A Game Changer: {label} allows {'none' if allowed == 0 else 'up to ' + str(allowed)}.", required=allowed == 0)
    if flags is not None:
        if not limits["land_denial"]:
            for e in mainboard:
                if (flags.get(normalize_name(e.name)) or {}).get("massLandDenial") and not leaving(e):
                    flag(e, "land_denial", f"Mass land denial: not allowed below Bracket 5 ({label} is the bracket you picked).", False, "land_denial")
        if limits["extra_turns"] is not None:
            turns = [e for e in mainboard if (flags.get(normalize_name(e.name)) or {}).get("extraTurn") and not leaving(e)]
            if len(turns) > limits["extra_turns"]:
                need = len(turns) - limits["extra_turns"]
                add_group("extra_turns", "Extra turns", f"{label} allows no intent to take more than one extra turn, which in practice means one extra-turn card; this deck has {len(turns)}. Cut at least {need}.",
                          turns, need, "An extra-turn card: more than one in a deck is taken as a plan to chain them.")
    if not limits["pairs"]:
        try:
            combos = find_deck_combos(entries)
        except Exception:  # noqa: BLE001
            combos = None
        if combos is None:
            notes.append("Two-card combos couldn't be checked (the Commander Spellbook data isn't available).")
        by_name = {normalize_name(e.name): e for e in entries}
        pair_sets: list[set[str]] = []
        for combo in (combos or {}).get("included") or []:
            uses = combo.get("uses") or []
            if len(uses) > 2 or not creates_loop_lock_or_win(combo):
                continue
            members = [by_name[normalize_name(n)] for n in uses if normalize_name(n) in by_name]
            if len(members) < 2 or any(leaving(e) for e in members):
                continue    # a piece that has to go anyway breaks the combo
            results = ", ".join(str(p) for p in (combo.get("produces") or [])[:3])
            pair = " + ".join(e.name for e in members)
            conditions = [t.strip() for t in str(combo.get("notes") or "").split("\n") if t.strip()]
            if is_lock_only(combo):
                extra = (" Only works if: " + " ".join(t if t.endswith(".") else t + "." for t in conditions[:3])) if conditions else ""
                warnings.append({"kind": "lock", "title": "A lock, but not a win", "cards": [
                    {"name": e.name, "scryfall_id": e.scryfall_id, "layout": (gameplay.get(normalize_name(e.name)) or {}).get("layout"), "type_line": e.type_line} for e in members],
                    "text": f"{pair} make a lock ({results}). Commander Spellbook counts that as a lock, which {label} doesn't allow, but it can't win the game or loop forever, so it is left for you to judge.{extra}"})
                continue
            # what Commander Spellbook says has to be true besides the two cards (a third piece, your life total...): shown so a
            # combo that needs more than it looks like is not taken for a sure thing
            conditions = [t.strip() for t in str(combo.get("notes") or "").split("\n") if t.strip()]
            when = (" Only works if: " + " ".join(t if t.endswith(".") else t + "." for t in conditions[:3])) if conditions else ""
            for e in members:
                flag(e, "pair", f"Two-card combo with {[m.name for m in members if m is not e][0]} ({results}): {label} doesn't allow one that loops, locks or wins.{when}", False, "pairs")
            need = 1
            groups.append({"kind": "pairs", "title": "Two-card combos", "text": f"{pair}: {results}. Cut one of the two.{when}", "need": need, "cards": [e.name for e in members]})
            pair_sets.append({normalize_name(e.name) for e in members})
        # the fewest cuts that break every pair: the card in the most pairs first, the least popular of those on a tie
        left = [p for p in pair_sets]
        total_pairs = len(left)
        while left:
            counts: dict[str, int] = {}
            for pair in left:
                for key in pair:
                    counts[key] = counts.get(key, 0) + 1
            pick = max(counts, key=lambda k: (counts[k], cut_key(by_name[k])))
            problems[pick]["suggested_cut"] = True
            if counts[pick] > 1:    # one card behind several combos: say so, since each combo is listed as its own "cut one"
                notes.append(f"{by_name[pick].name} is in {counts[pick]} of the {total_pairs} two-card combos listed: cutting it alone clears {'all of them' if counts[pick] == total_pairs else 'those ' + str(counts[pick])}.")
            left = [p for p in left if pick not in p]

    if fit and any(p["suggested_cut"] for p in problems.values()):
        notes.append(f"Suggested cuts are the cards that turn up least in {' / '.join(e.name for e in commanders)} decks on EDHREC.")
    ordered = sorted(problems.values(), key=lambda p: (not p["must"], not p["suggested_cut"], p["name"]))
    return {
        "bracket": bracket, "bracket_name": bracket_name(bracket), "legal": not ordered,
        "deck": {"cards": sum(e.quantity for e in entries), "commanders": [e.name for e in commanders], "colors": sorted(colors) if colors is not None else None,
                 "game_changers": len(gc_cards) + commander_gc},
        "problems": ordered, "groups": groups, "warnings": warnings, "notes": notes,
    }


# Mana that is only as good as the number of one basic land type you control: Cabal Coffers, Cabal Stronghold, Crypt Ghast...
_COUNTS_LANDS_RE = re.compile(r"add [^.]*for each (basic )?(plains|island|swamp|mountain|forest) you control"
                              r"|whenever you tap an? (plains|island|swamp|mountain|forest) for mana", re.I)
_LANDS_SHARE_NEEDED = 0.5   # Coffers pays {2} to make one mana a Swamp, so it wants four in play: that takes a deck of mostly Swamps


def _short_of_lands(name: str, deck: list[CardEntry], gameplay: dict) -> bool:
    """Whether a card counts a land type that fewer than half of this deck's lands are (planeswalkers have other uses)."""
    info = gameplay.get(normalize_name(name)) or {}
    m = _COUNTS_LANDS_RE.search(info.get("oracle_text") or "")
    if not m or "Planeswalker" in (info.get("type_line") or ""):
        return False
    basic, kind = bool(m.group(1)), (m.group(2) or m.group(3)).capitalize()
    lands = of_kind = 0
    for e in deck:
        front = (e.type_line or "").split(" // ")[0]
        if "Land" not in front:
            continue
        lands += e.quantity
        # Urborg and Yavimaya turn every land into their type, but a deck can't count on drawing them: each is one land of it
        is_kind = kind in front or (e.name, kind) in (("Urborg, Tomb of Yawgmoth", "Swamp"), ("Yavimaya, Cradle of Growth", "Forest"))
        if is_kind and (not basic or "Basic" in front):
            of_kind += e.quantity
    return of_kind < lands * _LANDS_SHARE_NEEDED


def _clean(candidates: list[dict], deck: list[CardEntry], target: str, bracket: str, gameplay: dict) -> list[dict]:
    """Drops replacement picks that would not work or would bring the problem straight back: mana that counts a land type the deck
    is short of, mass land denial below Bracket 5, a second extra-turn card where only one is allowed, and (Brackets 1 to 3) a card
    that makes a two-card loop, lock or win with one already in the deck."""
    limits = LIMITS[bracket]
    rest = [e for e in deck if normalize_name(e.name) != normalize_name(target)]
    candidates = [c for c in candidates if not _short_of_lands(c["name"], rest, gameplay)]
    if not candidates or (limits["land_denial"] and limits["extra_turns"] is None and limits["pairs"]):
        return candidates
    extra_in_deck = 0
    if limits["extra_turns"] is not None:
        try:
            flags = (estimate_deck_bracket(rest) or {}).get("cards") or {}
        except Exception:  # noqa: BLE001
            flags = {}
        extra_in_deck = sum(1 for e in rest if (flags.get(normalize_name(e.name)) or {}).get("extraTurn"))
    pieces = [_entries([{"name": c["name"], "section": "mainboard"}], gameplay)[0] for c in candidates]
    try:
        cand_flags = (estimate_deck_bracket(pieces) or {}).get("cards") or {}
    except Exception:  # noqa: BLE001
        cand_flags = {}
    kept = []
    for c, piece in zip(candidates, pieces):
        flag = cand_flags.get(normalize_name(c["name"])) or {}
        if not limits["land_denial"] and flag.get("massLandDenial"):
            continue
        if limits["extra_turns"] is not None and flag.get("extraTurn") and extra_in_deck >= limits["extra_turns"]:
            continue
        if not limits["pairs"]:
            try:
                combos = find_deck_combos(rest + [piece])
            except Exception:  # noqa: BLE001
                combos = None
            mine = normalize_name(c["name"])
            if any(len(x.get("uses") or []) <= 2 and creates_loop_lock_or_win(x) and mine in {normalize_name(n) for n in x.get("uses") or []}
                   for x in (combos or {}).get("included") or []):
                continue
        kept.append(c)
    return kept


def replacement_options(cards: list[dict], bracket: str, name: str, owned_view: list[dict], limit: int = 6) -> dict:
    """Swap-ins for one card of the deck: {"owned": cards from your collection, "buy": popular cards you don't own, with the cheapest
    price and where to buy it}. Same job as the card it replaces, in the commander's colors, legal, inside the bracket's limits."""
    from .brewlist_core import best_offer, prices_data_in_index
    from .deck_builder import suggest_replacements

    if bracket not in LIMITS:
        raise ValueError("Pick a bracket: 1-2, 3, 4 or 5.")
    gameplay = gameplay_data_in_index()
    deck = _entries(cards, gameplay)
    target = next((e for e in deck if normalize_name(e.name) == normalize_name(name)), None)
    if target is None:
        raise ValueError("That card isn't in this deck.")
    commanders = [e for e in deck if e.section == "commander"]
    colors = sorted(set().union(*(set(e.color_identity) for e in commanders))) if commanders else None
    intended = bracket if bracket in ("1-2", "3", "4") else None
    out = {}
    for key, buy in (("owned", False), ("buy", True)):
        found = suggest_replacements(
            target.name, categorize(target.type_line), deck, owned_view, "commander", None, commander_color_identity=colors,
            limit=limit * 3, intended_bracket=intended, buy=buy, match_deck_theme=True, match_function=True,
        )
        out[key] = _clean(found, deck, target.name, bracket, gameplay)[:limit]
    for c in out["owned"] + out["buy"]:
        c["layout"] = (gameplay.get(normalize_name(c["name"])) or {}).get("layout")   # a double-faced card gets a Flip
    prices = prices_data_in_index() if out["buy"] else {}
    for c in out["buy"]:
        entry = prices.get(normalize_name(c["name"])) or {}
        offer = best_offer(entry, "nonfoil") or best_offer(entry, "foil")
        c["price"], c["url"], c["store"] = (offer[1], offer[2], offer[0]) if offer else (None, None, None)
    return out
