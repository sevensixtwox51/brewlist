"""Fastest table kill: which Commander deck you can build from your collection finishes all three opponents soonest on the
Turn Clock, within a bracket you pick.

Four stages, each narrower and slower than the last:
  1. every commander you own: Suggest's own deck for it, a short goldfish
  2. the best SECOND_LOOK: rebuilt with the Commander Spellbook combos you own pieces for, a longer goldfish
  3. the best TUNE_COUNT: cards swapped for others you own while the goldfish keeps getting faster, one pass over the
     collection each, then checked against the bracket and measured again on shuffles the swapping never saw. A swap is
     played on a short run of shuffles first and only the ones that look better go on to a long one; after a swap, only
     the cards that led the last look at everything are looked at again, and the pass ends on a look at everything.
     Each deck's swapping stops after a set number of shuffles (SWAP_SHUFFLES, and DEEPEN_SHUFFLES in stage 4), so it
     can stop short of the best it would find; the "Make this one faster" button carries on from there
  4. the fastest DEEPEN_COUNT of those: pass after pass until a full one finds nothing, then the same again from there
     with the cards listed in another order. The practice shuffles follow that order, so it is a fresh set of games and
     often finds swaps the first set missed. Only the leaders get this, to keep the search to a reasonable time, so a
     deck further down might still have caught up

A bracket 4 or 5 search also takes each finalist's bracket 3 deck, swaps it as a bracket 3 search would and then carries
on with the higher bracket's cards, and keeps whichever route is faster. Swapping only ever finds the best deck near where
it started, and without this a deck could come out slower than the same commander's bracket 3 deck, which is also allowed.
(The bracket 5 search, with no limits, is kept under its old name, "4+".)

It is a search, not a proof: "strongest" here means fastest against opponents who block with a few plain creatures and remove nothing, among the
decks the search tried. Interaction and card draw that don't speed up a kill are fair game for cutting, which is why each
result also says how it holds up against a board wipe and removal.

A search can be held to a budget (--budget=100): every deck is then made from the cheapest copy you own of each card and costs
no more than that at today's prices, commander included (brewlist/price_limit.py). Its results have a file of their own.

Runs in a process of its own (it keeps several cores busy for minutes):  python3 -m brewlist.fastest <bracket> <data dir> [--open] [--how]
(--open: the older search, where opponents never block; its results are kept in their own file. --how: fill in how each saved deck wins, no search)
Progress goes to stdout, one JSON object per line; results are saved to <data dir>/fastest_<bracket>.json as they arrive.
"""
from __future__ import annotations

import json
import os
import random
import signal
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from functools import partial
from multiprocessing import TimeoutError as NotYet, get_context

from . import brewlist_core as core
from .brewlist_core import (
    CardEntry, commander_eligible, estimate_deck_bracket, estimate_wotc_bracket, find_deck_combos, game_changers_in_index,
    gameplay_data_in_index, load_collection, normalize_name, EXTRA_TURN_LOW_QUANTITY_MAX, PERMANENT_FAST_MANA, WOTC_BRACKET_GAME_CHANGER_MAX,
    WOTC_BRACKET_FAST_MANA_MAX,
    creates_loop_lock_or_win, prices_data_in_index, scryfall_prices_in_index,
)
from .deck_builder import (
    _filter_candidates, auto_deck_mix, brew_to_card_entries, card_copy_limit, owned_collection_gameplay_view, suggest_builder_cards,
)
from . import deck_builder as builder
from . import turn_clock as clock
from .price_limit import Limit, Prices, apply_card_limit, fit_total, parse_limit

BRACKETS = ("1-2", "3", "4", "4+")
_RANK = {"1-2": 0, "3": 1, "4": 2, "5": 3, "4+": 3}    # "4+" is the search with no limits: Bracket 5
_LIMITED = {"1-2": 2, "3": 3, "4": 4}      # the brackets that cap Game Changers, by their number in WotC's limits
PAIRS = os.environ.get("BREWLIST_PAIRS") != "0"    # False: no deck with a two-card combo (main's --no-pairs)


def budget_amount(value) -> float | None:
    """A budget in dollars, or None when `value` isn't a usable one."""
    limit = parse_limit({"total": value})
    return limit.total if limit else None


BUDGET = budget_amount(os.environ.get("BREWLIST_BUDGET"))    # the most a deck may cost today (main's --budget=); None: no limit
SCREEN_GAMES = 300
SECOND_LOOK = 40
SECOND_GAMES = 600
TUNE_COUNT = 10
DEEPEN_COUNT = 4                  # ...of which the fastest are gone over until nothing makes them faster
TUNE_SECONDS = 3600               # these two only stop a runaway: a pass ends when nothing makes the deck faster, so a
TUNE_PASSES = 12                  # busy computer can't cut one deck short of another
PASS_TYPICAL = 1800               # these two pace the progress bar: one deck's swapping,
DEEPEN_TYPICAL = 1000             # and a leader's further passes
SWAP_SHUFFLES = 70_000            # the games one deck's swapping may play (a shuffle is two games: with and without removal); about 40 core-minutes.
DEEPEN_SHUFFLES = 40_000          # ...and each of a leader's two further rounds of it. On one deck the first 70,000 found about 70% of what
                                  # swapping to the very end did (which took four times as long); "Try for more swaps" goes on from there
FINAL_GAMES = 2000
MIN_GAIN = 0.04     # turns: a swap must be at least this much better on both sets of training shuffles
LOOK = 20           # shuffles every card is first tried on; the SHORTLIST best go on to SCAN_GAMES of them
SCAN_GAMES = 80
SHORTLIST = 150
EARLY = 100         # shuffles a swap is played on first: one that does no better than the deck it replaces on those is dropped there
LONG = 500
RESCAN = 40         # cards looked at again after a swap (the rest keep the standing the last full look gave them)
SHUFFLES = "shuffles"       # where a climb's memo keeps count of the shuffles it has played
_STRETCHES = (0, LOOK, SCAN_GAMES, EARLY, LONG)     # games are played in these stretches, so a longer look carries on where a shorter one ended
_TRAIN_SEEDS = (11, 23)
_OTHER_ORDER = 2                  # shuffles the card list for a leader's second try
SPELLBOOK_SPACING = 2.0           # seconds between questions to Commander Spellbook, across all the search's processes
SPELLBOOK_RETRIES = (15, 30, 60)  # ...and the waits when it still says too many
_CARD_FIELDS = ("name", "scryfall_id", "type_line", "color_identity", "cmc", "mana_cost", "category", "set_code", "collector_number")


def pairs_allowed(bracket: str) -> bool:
    """Whether the decks searched for may hold a two-card combo: not in Brackets 1 to 3, which bar the ones that loop, lock or win."""
    return PAIRS and bracket not in ("1-2", "3")


def results_path(data_dir: str, bracket: str, blocks: bool = True, pairs: bool = True, budget: float | None = None) -> str:
    """Where a bracket's results are kept: the search with opponents who block, and the older one where nothing does, each have a file."""
    return os.path.join(data_dir, f"fastest_{bracket.replace('+', 'plus').replace('-', '')}{'' if blocks else '_open'}{'' if bracket == '1-2' or (pairs and bracket != '3') else '_nopairs'}{'' if budget is None else f'_under{budget:g}'}.json")


def workers() -> int:
    wanted = os.environ.get("BREWLIST_WORKERS")     # set it to use more or fewer; each one holds the card database
    if wanted and wanted.isdigit():
        return max(1, int(wanted))
    try:
        gigabytes = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2 ** 30
    except (AttributeError, ValueError, OSError):       # Windows can't be asked this way
        gigabytes = 0
    most = 8 if gigabytes >= 15 else 4                  # (several hundred MB each)
    return max(1, min(most, (os.cpu_count() or 2) - 1))


# --------------------------------------------------------------------------
# One process's view of the collection
# --------------------------------------------------------------------------

_STATE: dict = {}


def _spellbook_turn(lock, last) -> None:
    """Waits until this process may ask Commander Spellbook something: it is a small volunteer service and turns away
    a burst of questions."""
    with lock:
        wait = last.value + SPELLBOOK_SPACING - time.time()
        if wait > 0:
            time.sleep(wait)
        last.value = time.time()


def _tell(slot: int | None, step: str, share: float) -> None:
    """From a worker finishing off one deck: what it is doing now and roughly how far along that deck is (0 to 1)."""
    reports = _STATE.get("reports")
    if reports is not None and slot is not None:
        reports.put((slot, step, share))


def _load(data_dir: str, spellbook: tuple | None = None, reports=None) -> None:
    _STATE["reports"] = reports
    if spellbook:
        core.SPELLBOOK_GATE = partial(_spellbook_turn, *spellbook)
        core.SPELLBOOK_RETRY_WAITS = SPELLBOOK_RETRIES
    gameplay = gameplay_data_in_index()
    owned = load_collection(os.path.join(data_dir, "collection.csv"))
    view = owned_collection_gameplay_view(owned, gameplay)
    _STATE.pop("prices", None)
    _STATE.update(owned=owned, left_out=set())
    if BUDGET is not None:    # every card as the cheapest copy you own; one with no price is left out
        view, _STATE["left_out"] = apply_card_limit(Limit(total=BUDGET), _price_list(), view,
                                                    [normalize_name(r["name"]) for r in view], set(), cheapest=True)
    rows = {normalize_name(r["name"]): r for r in view}
    commanders = {k: r for k, r in rows.items() if commander_eligible(r["type_line"], r.get("oracle_text"))
                  and (r.get("legalities") or {}).get("commander") in (None, "Legal")}
    _STATE.update(gameplay=gameplay, view=view, rows=rows, commanders=commanders, game_changers=game_changers_in_index())


def _price_list() -> Prices | None:
    """Today's prices, read the first time they are wanted (None before the collection is read)."""
    if "prices" not in _STATE and "owned" in _STATE:
        _STATE["prices"] = Prices(_STATE["owned"], scryfall_prices_in_index(), prices_data_in_index())
    return _STATE.get("prices")


def _price(entries: list[CardEntry]) -> float | None:
    """What a deck costs today, commander included; None when there are no prices to go by."""
    prices = _price_list()
    return None if prices is None else round(prices.deck_cost(entries)[0], 2) or None


def _cost(commander: dict, cards: list[dict]) -> float:
    return round(_price_list().deck_cost(brew_to_card_entries({"commander": commander, "cards": cards}))[0], 2)


def _card_dict(row: dict, quantity: int = 1) -> dict:
    return {**{k: row.get(k) for k in _CARD_FIELDS}, "quantity": quantity}


def _entries(commander: dict, cards: list[dict]) -> list[CardEntry]:
    gameplay = _STATE["gameplay"]
    entries = brew_to_card_entries({"commander": commander, "cards": cards})
    for e in entries:
        info = gameplay.get(normalize_name(e.name)) or {}
        if e.section != "commander":
            e.cmc = info.get("cmc") or 0
    return entries


def _build(key: str, bracket: str, banned: set[str], combos: bool) -> tuple[dict, list[dict]] | None:
    """(commander, cards) the way Suggest would build it from owned cards; None when the collection can't fill it."""
    row = _STATE["commanders"][key]
    commander = _card_dict(row)
    wip = brew_to_card_entries({"commander": commander, "cards": []})
    mix = auto_deck_mix(row["name"], _STATE["gameplay"].get(key), None)["mix"]

    def pick(view: list, excluded: set) -> list[dict]:
        return suggest_builder_cards(
            wip, view, "commander", None, target_size=100, commander_color_identity=row.get("color_identity"),
            max_suggestions=100, mix_targets=mix, gameplay=_STATE["gameplay"], intended_bracket=bracket,
            excluded_card_names=excluded or None, use_combos=combos,
            stand_ins=True,     # as the app's Suggest does: a job you run out of cards for is filled with another of yours
        )

    if BUDGET is None:
        suggestions = pick(_STATE["view"], banned)
    else:
        limit, prices, excluded = Limit(total=BUDGET), _price_list(), banned | _STATE["left_out"]
        held = prices.deck_total(limit, wip)[0]
        if held > BUDGET:
            return None     # the commander alone is over
        fit = fit_total(limit, prices, _STATE["view"], excluded, list(_STATE["rows"]), {normalize_name(row["name"])}, held,
                        lambda view, left_out, pools: pick(view, left_out), first=(pick(_STATE["view"], excluded), {}), want_pools=False)
        if fit.over:
            return None
        suggestions = fit.picks
    cards = []
    for s in suggestions:
        if not s.get("owned", True):
            continue
        known = _STATE["rows"].get(normalize_name(s["name"])) or {}
        cards.append({**{k: s.get(k, known.get(k)) for k in _CARD_FIELDS}, "quantity": s.get("quantity", 1)})
    cards = _within_game_changers(key, cards, bracket)
    if sum(c["quantity"] for c in cards) != 99 or (BUDGET is not None and _cost(commander, cards) > BUDGET + 0.005):
        return None
    return commander, cards


def _within_game_changers(key: str, cards: list[dict], bracket: str) -> list[dict]:
    """Swaps Game Changers beyond the bracket's allowance for a basic land the deck already runs."""
    if bracket not in _LIMITED:
        return cards
    left = WOTC_BRACKET_GAME_CHANGER_MAX[_LIMITED[bracket]] - (1 if key in _STATE["game_changers"] else 0)
    fast_left = WOTC_BRACKET_FAST_MANA_MAX[_LIMITED[bracket]]     # how many of those may be Permanent Fast Mana
    basic = next((c for c in cards if "Basic" in (c.get("type_line") or "")), None)
    kept = []
    for c in cards:
        if normalize_name(c["name"]) in _STATE["game_changers"]:
            fast = normalize_name(c["name"]) in PERMANENT_FAST_MANA
            if left > 0 and not (fast and fast_left <= 0):
                left -= 1
                fast_left -= fast
            elif basic is not None:
                basic["quantity"] += c["quantity"]
                continue
        kept.append(c)
    return kept


def _combos_in(entries: list[CardEntry], bracket: str) -> list[dict] | None:
    found = find_deck_combos(entries)
    return None if found is None else clock.hold_early_combos(found.get("included") or [], bracket)


REMOVAL = {"spot": clock.SPOT_CHANCE}    # the second half of what a deck is scored on: opponents who remove a creature now and then


def _score(result: dict) -> float:
    """The whole table dead by each turn, added up: half with no interaction and half with removal (when the result has
    both, as every deck the search keeps does; the first screening looks only at the clean games)."""
    clean = sum(result["table_by_turn"].values())
    if "removal_table_by_turn" not in result:
        return round(clean, 1)
    return round((clean + sum(result["removal_table_by_turn"].values())) / 2, 1)


def _measured(entries: list[CardEntry], games: int, combos: list[dict] | None) -> dict | None:
    """The deck's goldfish with no interaction, carrying the whole-table turns of the same deck against removal as well."""
    clean = clock.simulate_turn_clock(entries, games=games, combos_included=combos)
    if clean is not None:
        clean["removal_table_by_turn"] = clock.simulate_turn_clock(entries, games=games, combos_included=combos, scenario=REMOVAL)["table_by_turn"]
    return clean


# --------------------------------------------------------------------------
# Stages 1 and 2
# --------------------------------------------------------------------------

def _screen(job: tuple) -> tuple[str, float | None]:
    key, bracket = job
    try:
        built = _build(key, bracket, set(), combos=False)
        if not built:
            return key, None
        result = clock.simulate_turn_clock(_entries(*built), games=SCREEN_GAMES)
        return key, _score(result) if result else None
    except Exception as e:  # noqa: BLE001 -- one odd commander never stops the rest
        print(f"screen {key}: {e!r}", file=sys.stderr)
        return key, None


def _first_clock(key: str, bracket: str) -> dict | None:
    """The deck Suggest builds for this bracket, combos included, and a longer goldfish of it."""
    built = _build(key, bracket, set(), combos=True)
    if not built:
        return None
    entries = _entries(*built)
    combos = _combos_in(entries, bracket)
    usable = [c for c in combos or [] if pairs_allowed(bracket) or len(c.get("uses") or []) > 2]
    result = clock.simulate_turn_clock(entries, games=SECOND_GAMES, combos_included=usable)
    return {"key": key, "commander": built[0], "cards": built[1], "score": _score(result), "unchecked": combos is None}


def _second(job: tuple) -> dict | None:
    key, bracket = job
    try:
        found = _first_clock(key, bracket)
        if found and bracket in ("4", "4+"):
            within = _first_clock(key, "3")
            if within:
                found["within"] = (within["commander"], within["cards"])
                found["score"] = max(found["score"], within["score"])
        return found
    except Exception as e:  # noqa: BLE001
        print(f"second {key}: {e!r}", file=sys.stderr)
        return None


# --------------------------------------------------------------------------
# Stage 3: swapping cards
# --------------------------------------------------------------------------

def _turns(deck: list[dict], commander: dict, colors: set, combos: list, seed: int, first: int, end: int) -> float:
    """The turns saved over shuffles `first` up to `end` (each played twice: no interaction, then removal), added up. It is a
    whole number of quarters, so the sum is the same however the games are shared out."""
    pool = _STATE.get("games_pool")
    if pool is None:
        return _played((deck, commander, colors, combos, seed, first, end))
    size = max(1, -(-(end - first) // (2 * workers())))     # two shares each: some cores are slower than others
    return sum(pool.map(_played, [(deck, commander, colors, combos, seed, at, min(at + size, end)) for at in range(first, end, size)]))


def _fitness(deck: list[dict], commander: dict, colors: set, combos: list, seed: int, games: int) -> float:
    """Turns saved against the horizon, averaged over fixed shuffles: mostly for the whole table, a little for the first
    opponent so that decks which rarely finish the table still have something to climb. Each shuffle is played twice,
    once with no interaction and once against removal, and the two count the same."""
    return _turns(deck, commander, colors, combos, seed, 0, games) / (2 * games)


def _played(share: tuple) -> float:
    """The turns saved over shuffles `first` up to `end`, each played with and without removal."""
    deck, commander, colors, combos, seed, first, end = share
    horizon = clock.MAX_TURN + 1
    total = 0.0
    for i in range(first, end):
        for scenario in (None, REMOVAL):
            try:
                r = clock._play(deck, commander, colors, combos, random.Random(seed * 1_000_003 + i), scenario)
            except Exception as e:  # noqa: BLE001 -- a fault in the simulator: the game counts as one that killed nobody, so a
                _fault(e, deck)     # card that trips it looks slow and is passed over instead of ending the deck's whole search
                continue
            total += horizon - (r["table_turn"] or horizon) + 0.25 * (horizon - (r["kill_turn"] or horizon))
    return total


def _fault(error: Exception, deck: list[dict]) -> None:
    """Notes a simulator fault once for each kind in this process (the search's own log keeps it)."""
    seen = _STATE.setdefault("faults", set())
    if type(error).__name__ not in seen:
        seen.add(type(error).__name__)
        print(f"simulator fault: {type(error).__name__}: {error} (deck of {len(deck)} cards with {deck[0]['name'] if deck else '?'})", file=sys.stderr)


def _role(name: str, type_line: str) -> str:
    """The part a card plays in a deck's shape, as Suggest and Analyze count it: Lands, Ramp, Draw, Interaction or Synergy."""
    members = _STATE.get("role_members")
    if members is None:
        budget_alt = builder.budget_alt_data_in_index()
        members = _STATE["role_members"] = builder._role_member_names(budget_alt["groups"], budget_alt["tag_labels"])
    return builder._card_role(name, core.categorize(type_line), members)


def _tune_cards(commander_card: dict, cards: list[dict], bracket: str, banned: set[str], combos_found: list[dict],
                deadline: float, beat=lambda swaps, tried=0: None, memo: dict | None = None, budget: int | None = None) -> list[dict]:
    """Hill climb: put an owned card in the place of one of the deck's weakest, keep it when the kill comes sooner. A card only
    takes the place of one with the same role (ramp for ramp, removal for removal, and so on), so the deck keeps the shape it
    was built with instead of turning into whatever kills fastest. `memo` holds what earlier passes over this commander played
    (and, under "shuffles", how many it has played in all). `budget`: the most shuffles to play, the swaps found by then kept."""
    rows, gameplay, game_changers = _STATE["rows"], _STATE["gameplay"], _STATE["game_changers"]
    cap = WOTC_BRACKET_GAME_CHANGER_MAX[_LIMITED[bracket]] if bracket in _LIMITED else 999
    fast_cap = WOTC_BRACKET_FAST_MANA_MAX[_LIMITED[bracket]] if bracket in _LIMITED else 999
    entries = _entries(commander_card, cards)
    pool_rows = _filter_candidates(brew_to_card_entries({"commander": commander_card, "cards": []}), _STATE["view"], "commander", None,
                                   commander_card.get("color_identity"), bracket, None, banned or None)
    pool_rows = [r for r in pool_rows if "Land" not in (r.get("type_line") or "").split("//")[0]
                 and normalize_name(r["name"]) not in _STATE.get("left_out", ())]
    pool_entries = _entries(commander_card, [_card_dict(r) for r in pool_rows])

    # every card read once, then swaps are just list surgery
    deck, commander, colors, combos, _ = clock._prepare(entries, combos_found)
    pool, _, _, _, _ = clock._prepare(pool_entries, [])
    useful = [c for c in pool if c["kind"] in ("rock", "dork", "landramp") or c.get("profile") or c.get("draw") or c.get("tutor") or c.get("ritual")]
    basics = {c["name"]: c for c in deck if "Basic" in c["type_line"]}
    useful += list(basics.values())
    blank = {**next(c for c in deck if c["kind"] != "land"), "name": "", "kind": "spell", "mv": 99, "pips": {}, "devo": {},
             "type_line": "Sorcery", "creature": False, "permanent": False, "profile": None, "draw": None, "tutor": None, "ritual": None,
             "protect": False, "reanimate": None, "again": None, "treasure": 0, "tempt": 0, "investigate": 0, "monarch": 0, "poison": 0}

    def with_card(at: int, card: dict) -> list[dict]:
        trial = deck[:]
        trial[at] = card
        return trial

    roles: dict[str, str] = {}

    def role_of(card: dict) -> str:
        if card["name"] not in roles:
            roles[card["name"]] = _role(card["name"], card["type_line"])
        return roles[card["name"]]

    guard = builder._PairGuard(entries, bracket)   # nothing that pairs into a combo this deck may not hold

    prices_paid: dict[tuple, float] = {}

    def paid(name: str, copies: int) -> float:
        if (name, copies) not in prices_paid:    # asked for every card of every deck tried
            row = rows.get(normalize_name(name)) or {}
            prices_paid[name, copies] = _price_list().value(name, copies, row.get("scryfall_id"))[0]
        return prices_paid[name, copies]

    def cost(of: list[dict]) -> float:
        held = Counter(c["name"] for c in of)
        held[commander_card.get("name") or commander["name"]] += 1
        return sum(paid(name, n) for name, n in held.items())

    # a deck whose prices have gone up past the budget since it was built still takes swaps that cost no more
    most = None if BUDGET is None else max(BUDGET, cost(deck))

    def allowed(card: dict, at: int) -> bool:
        name = card["name"]
        if role_of(card) != role_of(deck[at]):
            return False
        guard.taken = {guard._key(c["name"]) for i, c in enumerate(deck) if i != at}
        if guard.blocked(card):
            return False
        if most is not None and cost(with_card(at, card)) > most + 0.005:
            return False
        if name in basics:
            return deck[at]["name"] != name
        info = gameplay.get(normalize_name(name)) or {}
        limit = card_copy_limit(info.get("type_line"), info.get("oracle_text"))
        held = sum(1 for c in deck if c["name"] == name)
        owned = int((rows.get(normalize_name(name)) or {}).get("quantity") or 1)
        if held >= min(owned, limit if limit is not None else owned):
            return False
        if normalize_name(name) in game_changers:
            if normalize_name(name) in PERMANENT_FAST_MANA:
                fast = sum(1 for i, c in enumerate(deck) if i != at and normalize_name(c["name"]) in PERMANENT_FAST_MANA)
                if fast >= fast_cap:
                    return False
            others = sum(1 for i, c in enumerate(deck) if i != at and normalize_name(c["name"]) in game_changers)
            if others + (normalize_name(commander["name"]) in game_changers) >= cap:
                return False
        return True

    swaps, told = 0, 0.0
    memo = {} if memo is None else memo
    with_combos = json.dumps(combos_found, sort_keys=True)

    def total(trial: list[dict], seed: int, first: int, games: int) -> float:
        nonlocal told
        if time.time() - told >= 1:     # every simulation passes through here, so this is the sign of life
            told = time.time()
            beat(swaps, len(memo))   # `memo` is every swap this climb has played out so far: a count that is always moving
        key = (tuple(c["name"] for c in trial), seed, first, games, with_combos)
        if key not in memo:     # the shuffles are fixed, so the same deck plays the same games again
            memo[key] = _turns(trial, commander, colors, combos, seed, first, games)
            memo[SHUFFLES] = memo.get(SHUFFLES, 0) + games - first
        return memo[key]

    def spent() -> bool:
        """Time or shuffles to play have run out: what has been found so far is what is kept."""
        return time.time() > deadline or (budget is not None and memo.get(SHUFFLES, 0) >= budget)

    def fit(trial: list[dict], seed: int, games: int) -> float:
        """The deck's turns saved a game over the first `games` shuffles (LOOK, SCAN_GAMES, EARLY or LONG), played stretch by
        stretch: a swap dropped after a short look has cost no more than that, and a longer look never plays a game twice."""
        return sum(total(trial, seed, a, b) for a, b in zip(_STRETCHES, _STRETCHES[1:]) if b <= games) / (2 * games)

    current = {seed: fit(deck, seed, LONG) for seed in _TRAIN_SEEDS}
    shortlist = useful
    missed: dict[int, float] = {}       # by slot: what the deck gets without that card, as last measured
    standing: set[str] = set()          # the cards that led the last look at all of them
    full = True                         # whether this round looks at every card again: the first, and any that decides nothing is left
    for _round in range(25):
        if spent():
            break
        spells = [i for i, c in enumerate(deck) if c["kind"] != "land"]
        for i in spells:
            if full or i not in missed:     # after a swap only the new card's slot is measured again
                missed[i] = fit(with_card(i, blank), _TRAIN_SEEDS[0], SCAN_GAMES)
        spells.sort(key=lambda i: -missed[i])       # the least missed come first
        weak, per_role = [], Counter()
        for i in spells:    # the least missed of each role: they can only be traded for their own kind
            if per_role[role_of(deck[i])] < 4:
                per_role[role_of(deck[i])] += 1
                weak.append(i)
        spare_basic = next((i for i, c in enumerate(deck) if "Basic" in c["type_line"]), None)
        if spare_basic is not None:
            weak.append(spare_basic)    # a basic can only become another basic: the mix of colors
        first_of_role: dict[str, int] = {}
        for i in weak:
            first_of_role.setdefault(role_of(deck[i]), i)
        def place(card: dict) -> int | None:
            """The slot a card is first tried in: the least missed of its role. On a budget a card too dear for that one may
            still fit in place of a dearer card further down."""
            role = role_of(card)
            if role not in first_of_role:
                return None
            if most is None:
                return first_of_role[role] if allowed(card, first_of_role[role]) else None
            return next((i for i in weak if role_of(deck[i]) == role and allowed(card, i)), None)

        tried = [(card, at) for card in shortlist if full or card["name"] in standing for at in [place(card)] if at is not None]
        if len(tried) > SHORTLIST:      # a short look at every card picks the ones worth a longer one
            tried = [t for _, _, t in sorted(((-fit(with_card(at, card), _TRAIN_SEEDS[0], LOOK), n, (card, at)) for n, (card, at) in enumerate(tried)),
                                             key=lambda x: x[:2])[:SHORTLIST]]
            shortlist = [card for card, _ in tried]
        scored = []
        for card, at in tried:
            if spent():
                break
            scored.append((fit(with_card(at, card), _TRAIN_SEEDS[0], SCAN_GAMES), len(scored), card))
        scored.sort(key=lambda x: (-x[0], x[1]))
        standing = {c["name"] for _, _, c in scored[:RESCAN]}
        # only a card that beat the deck on a short game is worth the long one
        here = fit(deck, _TRAIN_SEEDS[0], SCAN_GAMES)
        worth = [x for x in scored if x[0] > here]
        improved = 0
        for _, _, card in worth[:24]:
            if spent() or not weak:
                break
            for at in [i for i in weak if role_of(deck[i]) == role_of(card)][:4]:
                if not allowed(card, at):
                    continue
                trial = with_card(at, card)
                if fit(trial, _TRAIN_SEEDS[0], EARLY) < fit(deck, _TRAIN_SEEDS[0], EARLY):
                    continue    # no better on the first shuffles: not worth the rest of them
                first = fit(trial, _TRAIN_SEEDS[0], LONG)
                if first < current[_TRAIN_SEEDS[0]] + MIN_GAIN:
                    continue
                second = fit(trial, _TRAIN_SEEDS[1], LONG)
                if second < current[_TRAIN_SEEDS[1]] + MIN_GAIN:
                    continue
                deck, current = trial, {_TRAIN_SEEDS[0]: first, _TRAIN_SEEDS[1]: second}
                weak.remove(at)
                missed.pop(at, None)
                improved += 1
                swaps += 1
                break
        if not improved:
            if full:
                break
            full = True     # nothing came of the cards that led: look at all of them once more before calling it done
        else:
            full = False

    counts: dict[str, int] = {}
    for c in deck:
        counts[c["name"]] = counts.get(c["name"], 0) + 1
    before = {c["name"]: c for c in cards}
    return [{**(before.get(name) or _card_dict(rows[normalize_name(name)])), "quantity": n} for name, n in counts.items()]


def _made_of(cards: list[dict]) -> Counter:
    return Counter({c["name"]: c["quantity"] for c in cards})


def _swap_until_stuck(commander: dict, cards: list[dict], bracket: str, banned: set[str], combos: list[dict],
                      beat=lambda number, swaps, tried=0: None, passes: int = TUNE_PASSES, budget: int | None = None) -> list[dict]:
    """Swapping, over and over until a whole pass changes nothing (or `passes` have been made, or `budget` shuffles have been
    played in all). One pass narrows the collection to the cards that looked good beside the deck it started with; the next
    ranks all of it again beside the deck as it is now, with any combo the last pass completed."""
    changed = 0
    played: dict = {}
    for number in range(1, passes + 1):
        better = _tune_cards(commander, cards, bracket, banned, combos, time.time() + TUNE_SECONDS,
                             lambda swaps, tried=0: beat(number, changed + swaps, tried), played, budget=budget)
        moved = sum((_made_of(better) - _made_of(cards)).values())
        if not moved:
            break
        changed, cards = changed + moved, better
        if budget is not None and played.get(SHUFFLES, 0) >= budget:
            break
        found = _combos_in(_entries(commander, cards), bracket)
        combos = combos if found is None else found
    return cards


def _bracket_problems(commander: dict, entries: list[CardEntry], combos: list[dict], bracket: str) -> tuple[str | None, set[str]]:
    """(the app's bracket estimate or None when Commander Spellbook can't be asked, the cards to leave out if it is higher
    than the one asked for)."""
    estimate = estimate_deck_bracket(entries)
    if estimate is None:
        return None, set()
    flags = {normalize_name(e.name): estimate["cards"].get(normalize_name(e.name)) or {} for e in entries}
    changers = [n for n in flags if n in _STATE["game_changers"]]
    denial = [n for n, f in flags.items() if f.get("massLandDenial")]
    turns = [n for n, f in flags.items() if f.get("extraTurn")]
    pairs = [c["uses"] for c in combos if len(c.get("uses") or []) <= 2 and creates_loop_lock_or_win(c)]
    fast = [n for n in changers if n in PERMANENT_FAST_MANA]
    found = estimate_wotc_bracket(len(changers), bool(pairs), bool(denial), len(turns), len(fast))
    bad: set[str] = set()
    if found is not None and _RANK[found[0]] > _RANK[bracket]:
        bad = set(denial)
        if bracket != "4":      # brackets 1 to 3 allow one extra-turn card; bracket 4 has no limit on them
            bad |= set(turns[EXTRA_TURN_LOW_QUANTITY_MAX:])
        number = _LIMITED.get(bracket, 4)
        bad |= set(changers[WOTC_BRACKET_GAME_CHANGER_MAX[number]:])
        bad |= set(fast[WOTC_BRACKET_FAST_MANA_MAX[number]:])
    barred = [c["uses"] for c in combos if builder.draws_the_game(c)]     # a draw is nobody's kill, in any bracket
    if not pairs_allowed(bracket):
        barred += pairs
    cmd = normalize_name(commander["name"])
    for uses in barred:
        names = [normalize_name(n) for n in uses]
        bad.add(next((n for n in reversed(names) if n != cmd), names[0]))
    return found[0] if found else None, bad


def _tune(job: tuple) -> tuple[dict, dict] | None:
    candidate, bracket, slot = job
    found = None
    try:
        found = _tune_deck(candidate, bracket, slot)
        return found
    finally:
        _tell(slot, "Done" if found else _left_out("could not be finished inside this bracket"), 1.0)


def _left_out(default: str) -> str:
    """What the progress line says about a deck that has no result: the error that stopped it when there was one (so a deck
    that vanishes from the list has a reason somewhere to read), else why it could not be made."""
    return "Left out: " + (_STATE.pop("dropped", None) or default)


def _list_deck(job: tuple) -> dict | None:
    """One finalist as Suggest builds it, brought inside the bracket and measured: no swapping (see improve)."""
    candidate, bracket, slot = job
    key, found = candidate["key"], None
    try:
        _tell(slot, "Checking the bracket", 0.1)
        choices = [_inside(key, candidate["commander"], candidate["cards"], bracket)]
        if candidate.get("within"):     # brackets 4 and 5: its bracket 3 build is allowed too, and is sometimes the faster one
            choices.append(_inside(key, *candidate["within"], "3"))
        _tell(slot, "Measuring on fresh games", 0.4)
        measured = [(_measure(deck), deck) for deck in choices if deck]
        if measured:
            final, best = max(measured, key=lambda m: _score(m[0]))
            _tell(slot, "Testing against a board wipe and removal", 0.8)
            found = {**_result(key, best, best, final, final), "swapped": 0}
            if candidate.get("within"):
                found["within"] = candidate["within"]
        return found
    except Exception as e:  # noqa: BLE001 -- one odd commander never stops the rest
        print(f"list {key}: {e!r}", file=sys.stderr)
        _STATE["dropped"] = f"it hit an error ({type(e).__name__}: {e})"
        return None
    finally:
        _tell(slot, "Done" if found else _left_out("could not be built inside this bracket"), 1.0)


def _swapped(old: dict, new: dict) -> dict:
    """What a listed deck becomes after a round of swapping: `new` if it is faster, counted from the deck first listed."""
    rounds = (old.get("swapped") or 0) + 1
    kept = {k: old[k] for k in ("within",) if k in old}
    if new["score"] <= old["score"]:
        return {**old, "swapped": rounds, "stuck": True}
    first = ({c["name"] for c in old["cards"]} - set(old["added"])) | set(old["removed"])
    now = {c["name"] for c in new["cards"]}
    return {**new, **kept, "added": sorted(now - first), "removed": sorted(first - now), "base": old["base"], "swapped": rounds, "stuck": False}


class _Straight:
    """Takes the place of the pool's report queue when the deck is being swapped in this process."""

    def __init__(self, name: str, emit):
        self.name, self.emit = name, emit

    def put(self, report: tuple) -> None:
        _, step, share = report
        self.emit(0, 1, "Swapping cards in one deck", [{"name": self.name, "step": step, "share": round(share, 3)}])


def improve(bracket: str, data_dir: str, key: str, emit) -> dict:
    """One round of card swapping for one deck of a saved search, with every core playing its games."""
    path = results_path(data_dir, bracket, clock.BLOCKS, PAIRS, BUDGET)
    with open(path, encoding="utf-8") as f:
        saved = json.load(f)
    old = next((r for r in saved["results"] if r["key"] == key), None)
    if old is None:
        raise ValueError("That deck isn't in the results any more. Reload the page.")
    _load(data_dir, None, _Straight(old["commander"]["name"], emit))
    candidate = {"key": key, "commander": old["commander"], "cards": old["cards"], "within": old.get("within")}
    emit(0, 1, "Swapping cards in one deck", [{"name": old["commander"]["name"], "step": "Reading your cards", "share": 0.0}])
    with get_context("spawn").Pool(workers()) as pool:
        _STATE["games_pool"] = pool
        try:
            tuned = _tune_deck(candidate, bracket, 0)
        finally:
            _STATE.pop("games_pool", None)
    if not tuned:
        raise ValueError("The swapping could not be finished for this deck.")
    with open(path, encoding="utf-8") as f:     # read again: the swapping takes a while
        saved = json.load(f)
    saved["results"] = sorted((_swapped(r, tuned[0]) if r["key"] == key else r for r in saved["results"]), key=lambda r: -r["score"])
    _save(path, saved)
    return saved


def _inside(key: str, commander: dict, cards: list[dict], bracket: str) -> dict | None:
    """A starting deck brought inside the bracket, with what had to be left out; None if it can't be."""
    banned: set[str] = set()
    for _ in range(4 if pairs_allowed(bracket) else 8):    # leaving out combos takes more rebuilds: the next pair moves up
        entries = _entries(commander, cards)
        combos = _combos_in(entries, bracket)
        estimate, bad = _bracket_problems(commander, entries, combos or [], bracket)
        if not bad:
            return {"commander": commander, "cards": cards, "entries": entries, "combos": combos, "estimate": estimate, "banned": banned}
        banned |= bad
        built = None if normalize_name(commander["name"]) in banned else _build(key, bracket, banned, combos=True)
        if not built:
            return None
        commander, cards = built
    return None     # still over the bracket: not a deck to show for it


def _climb(start: dict, bracket: str, slot: int, doing: str, part: int, parts: int, passes: int = 1,
           typical: float = PASS_TYPICAL, budget: int | None = None) -> dict:
    """`start` after up to `passes` of swapping, kept inside the bracket (the start itself if the swapping can't stay
    there). `part` of `parts`: which of this deck's rounds of swapping, for the progress bar, and `typical` how long one
    round takes."""
    commander, banned = start["commander"], set(start["banned"])
    for attempt in range(2):
        began = time.time()
        label = doing + (", again to stay in the bracket" if attempt else "")

        def beat(number: int, swaps: int, tried: int = 0, began=began, label=label, attempt=attempt) -> None:
            again = f", pass {number}" if number > 1 else ""
            found = f": {swaps} faster swap{'' if swaps == 1 else 's'} so far" if swaps else ""
            seen = f" ({tried:,} tried)" if tried else ""   # grows every second, which is what shows it is working
            share = 1.0 if attempt else min(1.0, (time.time() - began) / typical)
            _tell(slot, label + again + found + seen, 0.05 + 0.75 * (part + share) / parts)

        cards = _swap_until_stuck(commander, start["cards"], bracket, banned, start["combos"] or [], beat, passes, budget)
        entries = _entries(commander, cards)
        combos = _combos_in(entries, bracket)
        estimate, bad = _bracket_problems(commander, entries, combos or [], bracket)
        if not bad:
            return {"commander": commander, "cards": cards, "entries": entries, "combos": combos, "estimate": estimate, "banned": banned}
        banned |= bad
    return start


def _listed(deck: dict) -> list[CardEntry]:
    """The deck's entries with its cards by name: the order a saved deck has. Measuring every deck this way puts two that
    were reached in different orders on the same shuffles."""
    return _entries(deck["commander"], sorted((dict(c) for c in deck["cards"]), key=lambda c: c["name"]))


def _measure(deck: dict) -> dict:
    return _measured(_listed(deck), FINAL_GAMES, deck["combos"] or [])


def _result(key: str, begun: dict, best: dict, base: dict, final: dict) -> dict:
    """What the page shows for one commander: `best` and how it differs from `begun`, with both goldfished (`base`, `final`)."""
    commander, cards, combos, estimate = (best[k] for k in ("commander", "cards", "combos", "estimate"))
    tough = clock.simulate_resilience(_listed(best), games=1200, combos_included=combos or [])
    plain = {c["name"] for c in begun["cards"]}
    tuned = {c["name"] for c in cards}
    return {
        "key": key, "commander": commander, "cards": sorted(cards, key=lambda c: c["name"]), "score": _score(final),
        "clock": {**_summary(final), "combo_wins": _combo_wins(final, commander, cards)}, "base": _summary(base),
        "added": sorted(tuned - plain), "removed": sorted(plain - tuned),
        "interaction": {"baseline": tough["baseline"], "both": tough["both"]} if tough else None,
        "bracket": estimate, "combos": [c.get("uses") for c in (combos or [])][:6], "combos_checked": combos is not None,
        "game_changers": sorted(c["name"] for c in [commander, *cards] if normalize_name(c["name"]) in _STATE["game_changers"]),
        "price": _price(_listed(best)),
    }


def _tune_deck(candidate: dict, bracket: str, slot: int) -> tuple[dict, dict] | None:
    """One finalist's first stage: get the plain build inside the bracket, give it a pass of swaps, check the bracket again
    (leaving out whatever pushed it over and swapping again), measure. In brackets 4 and 5, by way of the bracket 3 deck as well.
    Returns (its result, what a second stage needs: "begun", the deck the result is compared with, and "on", where further
    passes would carry on from, None when the pass changed nothing)."""
    key = candidate["key"]
    try:
        _tell(slot, "Checking the bracket", 0.02)
        start = _inside(key, candidate["commander"], candidate["cards"], bracket)
        if not start:
            _STATE["dropped"] = "no build of it stays inside this bracket's limits"
            return None
        within = _inside(key, *candidate["within"], "3") if candidate.get("within") else None
        parts = 3 if within else 1
        # each route: (where it began, what its last round of swapping was given, where that got to)
        budget = SWAP_SHUFFLES // (2 if within else 1)      # three rounds of swapping share a little more than one
        routes = [(start, start, _climb(start, bracket, slot, "Swapping cards", 0, parts, budget=budget))]
        swapped = list(routes)      # the routes whose last round was under the rules of this search
        if within:
            three = _climb(within, "3", slot, "Swapping its bracket 3 deck", 1, parts, budget=budget)
            routes.append((within, within, three))
            routes.append((within, three, _climb(three, bracket, slot, "Carrying on with bracket " + ("5" if bracket == "4+" else bracket) + " cards", 2, parts, budget=budget)))
            swapped.append(routes[-1])

        _tell(slot, "Measuring on fresh games", 0.82)
        measured: dict[tuple, dict] = {}

        faults: list[Exception] = []

        def measure(deck: dict) -> dict | None:
            made_of = (deck["commander"]["name"], tuple(sorted(_made_of(deck["cards"]).items())))
            if made_of not in measured:
                try:
                    measured[made_of] = _measure(deck)
                except Exception as e:  # noqa: BLE001 -- a deck the simulator can't play through is no choice; the others still are
                    faults.append(e)
                    measured[made_of] = None
            return measured[made_of]

        # the fastest on fresh games, a starting deck included: swapping doesn't always survive new shuffles
        choices = [(begun, deck) for begun, _, reached in routes for deck in (reached, begun)]
        choices = [c for c in choices if measure(c[0]) is not None and measure(c[1]) is not None]
        if not choices:
            raise faults[0]
        begun, best = max(choices, key=lambda c: _score(measure(c[1])))
        base, final = measure(begun), measure(best)
        # further passes carry on from the faster of the decks still moving
        moving = [(b, reached) for b, given, reached in swapped
                  if _made_of(reached["cards"]) != _made_of(given["cards"]) and measure(reached) is not None and measure(b) is not None]
        on = None
        if moving:
            on_from, reached = max(moving, key=lambda m: _score(measure(m[1])))
            on = {"begun": on_from, "reached": reached}
        _tell(slot, "Testing against a board wipe and removal", 0.94)
        return _result(key, begun, best, base, final), {"begun": begun, "on": on}
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print(f"tune {key}: {e!r}", file=sys.stderr)
        _STATE["dropped"] = f"it hit an error ({type(e).__name__}: {e})"
        return None


def _leaders(found: list[tuple[dict, dict]]) -> list[tuple[dict, dict]]:
    """Which finalists get the second stage: the fastest DEEPEN_COUNT."""
    return sorted(found, key=lambda f: (-f[0]["score"], f[0]["key"]))[:DEEPEN_COUNT]


def _faster(result: dict, begun: dict, from_deck: dict, reached: dict, slot: int) -> tuple[dict, dict]:
    """(result, the deck it is compared with): `reached`'s, counted from `from_deck`, if it is faster on fresh games."""
    _tell(slot, "Measuring on fresh games", 0.82)
    final = _measure(reached)
    if _score(final) <= result["score"]:
        return result, begun
    _tell(slot, "Testing against a board wipe and removal", 0.94)
    return _result(result["key"], from_deck, reached, _measure(from_deck), final), from_deck


def _deepen(job: tuple) -> dict:
    """A leader's second stage: passes until one changes nothing, then the same again from the fastest deck so far with
    its cards in another order. Each keeps the deck it had unless the new one is faster on fresh games."""
    result, further, bracket, slot = job
    begun, on = further["begun"], further["on"]
    try:
        parts = 2 if on else 1
        if on:
            reached = _climb(on["reached"], bracket, slot, "Going over it again", 0, parts, TUNE_PASSES, DEEPEN_TYPICAL, DEEPEN_SHUFFLES)
            result, begun = _faster(result, begun, on["begun"], reached, slot)
        cards = sorted((dict(c) for c in result["cards"]), key=lambda c: c["name"])
        random.Random(_OTHER_ORDER).shuffle(cards)
        entries = _entries(result["commander"], cards)
        again = {"commander": result["commander"], "cards": cards, "entries": entries, "combos": _combos_in(entries, bracket),
                 "estimate": result["bracket"], "banned": set(begun["banned"])}
        reached = _climb(again, bracket, slot, "Trying another card order", parts - 1, parts, TUNE_PASSES, DEEPEN_TYPICAL, DEEPEN_SHUFFLES)
        result, begun = _faster(result, begun, begun, reached, slot)
    except Exception as e:  # noqa: BLE001 -- the deck already found still stands
        import traceback
        traceback.print_exc()
        print(f"deepen {result['key']}: {e!r}", file=sys.stderr)
    finally:
        _tell(slot, "Done", 1.0)
    return result


def _summary(result: dict) -> dict:
    return {
        "table_by_8": result["table_by_turn"][8], "table_by_10": result["table_by_turn"][10], "table_by_12": result["table_by_turn"][12],
        "table_median": result["table_median_turn"], "first_median": result["median_turn"],
        "combo_kill_rate": result["combo_kill_rate"], "games": result["games"], "how_won": result["how_won"],
        "removal_by_8": result.get("removal_table_by_turn", {}).get(8), "removal_by_10": result.get("removal_table_by_turn", {}).get(10),
    }


def _combo_wins(result: dict, commander: dict, cards: list[dict]) -> list[dict]:
    """The combos that ended games, by the names the cards go by in the deck."""
    names = {normalize_name(c["name"]): c["name"] for c in [commander, *cards]}
    return [{"pieces": [names.get(p, p) for p in w["pieces"]], "whole": w["whole"], "pct": w["pct"]} for w in result["combo_wins"]]


# --------------------------------------------------------------------------
# The run
# --------------------------------------------------------------------------

def _save(path: str, data: dict) -> None:
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def run(bracket: str, data_dir: str, emit, commanders_limit: int | None = None, swap: bool = False) -> dict:
    started = time.time()
    _load(data_dir)
    keys = list(_STATE["commanders"])
    if bracket == "1-2":
        keys = [k for k in keys if k not in _STATE["game_changers"]]
    keys = sorted(keys)[:commanders_limit]
    out = {"bracket": bracket, "started": datetime.now(timezone.utc).isoformat(), "commanders": len(keys), "finished": False, "results": [],
           "blocks": clock.BLOCKS, "two_card": PAIRS, "budget": BUDGET}

    # card powers and loyalties not in the app's cache yet are fetched once here, not by every process at once
    wanted = [r["name"] for r in _STATE["view"] if any(t in r["type_line"] for t in ("Creature", "Planeswalker", "Vehicle", "Spacecraft"))]
    emit(0, 1, "Reading your cards")
    clock.ensure_card_stats(wanted)

    context = get_context("spawn")
    spellbook = (context.Lock(), context.Value("d", 0.0, lock=False))
    reports = context.SimpleQueue()
    with context.Pool(workers(), initializer=_load, initargs=(data_dir, spellbook, reports)) as pool:
        scores: dict[str, float] = {}
        emit(0, len(keys), "Trying every commander you own")
        for i, (key, score) in enumerate(pool.imap_unordered(_screen, [(k, bracket) for k in keys]), 1):
            if score is not None:
                scores[key] = score
            emit(i, len(keys), "Trying every commander you own")
        best = sorted(scores, key=lambda k: (-scores[k], k))[:SECOND_LOOK]
        out["buildable"] = len(scores)

        second = []
        emit(0, len(best), "Second look, with your combos")
        for i, found in enumerate(pool.imap_unordered(_second, [(k, bracket) for k in best]), 1):
            if found:
                second.append(found)
            emit(i, len(best), "Second look, with your combos")
        second.sort(key=lambda c: (-c["score"], c["key"]))
        out["unchecked"] = sum(c["unchecked"] for c in second)  # decks ranked here without their combos

        def swapping(work, jobs: list[tuple], names: list[str], stage: str, keep) -> None:
            """Runs `work` on each job (its place in the progress list added) and hands what comes back to `keep`."""
            decks = [{"name": n, "step": "Waiting for its turn", "share": 0.0} for n in names]

            def hear() -> None:
                while not reports.empty():
                    slot, step, share = reports.get()
                    decks[slot].update(step=step, share=round(max(decks[slot]["share"], share), 3))

            pending = pool.imap_unordered(work, [(*job, slot) for slot, job in enumerate(jobs)])
            done = 0
            emit(done, len(jobs), stage, decks)
            while done < len(jobs):
                try:
                    found = pending.next(timeout=1)
                except NotYet:
                    hear()
                    emit(done, len(jobs), stage, decks)
                    continue
                hear()
                done += 1
                keep(found)
                emit(done, len(jobs), stage, decks)

        def show(result: dict) -> None:
            out["results"] = [r for r in out["results"] if r["key"] != result["key"]] + [result]
            out["results"].sort(key=lambda r: -r["score"])
            _save(results_path(data_dir, bracket, clock.BLOCKS, PAIRS, BUDGET), out)

        tuned: list[tuple[dict, dict]] = []

        def first_pass(found: tuple | None) -> None:
            if found:
                tuned.append(found)
                show(found[0])

        finalists = second[:TUNE_COUNT]
        if swap:
            swapping(_tune, [(c, bracket) for c in finalists], [c["commander"]["name"] for c in finalists],
                     "Swapping cards to make the best decks faster, the long part", first_pass)
        else:    # the usual search: rank the builds as they are, and swap only the deck asked for (see improve)
            swapping(_list_deck, [(c, bracket) for c in finalists], [c["commander"]["name"] for c in finalists],
                     "Measuring the best decks", lambda found: show(found) if found else None)
        leaders = _leaders(tuned)
        if leaders:
            swapping(_deepen, [(result, further, bracket) for result, further in leaders],
                     [result["commander"]["name"] for result, _ in leaders],
                     "Looking harder for swaps in the fastest decks", show)

    out.update(finished=True, seconds=round(time.time() - started), when=datetime.now(timezone.utc).isoformat())
    _save(results_path(data_dir, bracket, clock.BLOCKS, PAIRS, BUDGET), out)
    return out


def add_how_won(bracket: str, data_dir: str) -> int:
    """Measures the decks in a saved result again with the current simulator, writes down how each one wins, and ranks them
    again (a result saved by an older simulator keeps its decks but gets new numbers; "before swapping" stays as it was).
    Returns how many decks it measured."""
    _load(data_dir)
    path = results_path(data_dir, bracket, clock.BLOCKS, PAIRS, BUDGET)
    with open(path, encoding="utf-8") as f:
        saved = json.load(f)
    done = 0
    for r in saved["results"]:
        if "combo_one" in r["clock"].get("how_won", {}) and r["clock"].get("removal_by_10") is not None:
            continue
        entries = _listed({"commander": r["commander"], "cards": r["cards"]})
        measured = _measured(entries, FINAL_GAMES, _combos_in(entries, bracket) or [])
        before = r["clock"]["table_by_10"]
        r["clock"] = {**_summary(measured), "combo_wins": _combo_wins(measured, r["commander"], r["cards"])}
        r["score"] = _score(measured)
        done += 1
        print(f"{r['commander']['name']}: {measured['how_won']} (table by 10: {measured['table_by_turn'][10]}%, was {before}%)")
    saved["results"].sort(key=lambda r: -r["score"])
    _save(path, saved)
    return done


def main() -> int:
    global PAIRS, BUDGET
    bracket, data_dir = sys.argv[1], sys.argv[2]
    if "--no-pairs" in sys.argv[3:]:    # the pool's processes read the variable
        os.environ["BREWLIST_PAIRS"] = "0"
        PAIRS = False
    if "--open" in sys.argv[3:]:    # the older search, where every attacker gets through; the pool's processes read the variable
        os.environ["BREWLIST_BLOCKS"] = "0"
        clock.BLOCKS = False
    asked = next((a.split("=", 1)[1] for a in sys.argv[3:] if a.startswith("--budget=")), None)
    if asked is not None:    # the pool's processes read the variable
        BUDGET = budget_amount(asked)
        os.environ["BREWLIST_BUDGET"] = asked
    else:
        os.environ.pop("BREWLIST_BUDGET", None)
        BUDGET = None
    if bracket not in BRACKETS or (asked is not None and BUDGET is None):
        print(json.dumps({"error": "Unknown bracket." if bracket not in BRACKETS else "The budget must be a number above 0."}), flush=True)
        return 1
    if "--how" in sys.argv[3:]:    # fill in how each saved deck wins, without searching again
        print(add_how_won(bracket, data_dir), "decks filled in")
        return 0
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))     # Stop: let the pool close its processes
    one = next((a.split("=", 1)[1] for a in sys.argv[3:] if a.startswith("--improve=")), None)
    channel = sys.stdout
    sys.stdout = sys.stderr     # nothing else may write on the progress channel

    def emit(done, total, stage, decks=None):
        print(json.dumps({"p": [done, total, stage], "decks": decks or []}), file=channel, flush=True)

    try:
        if one:
            improve(bracket, data_dir, one, emit)
        else:
            run(bracket, data_dir, emit, swap="--full" in sys.argv[3:])    # --full: swap the top ten as well (hours)
    except Exception as e:  # noqa: BLE001 -- whatever went wrong is the page's error message
        import traceback
        traceback.print_exc()
        print(json.dumps({"error": str(e) or e.__class__.__name__}), file=channel, flush=True)
        return 1
    print(json.dumps({"ok": True}), file=channel, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
