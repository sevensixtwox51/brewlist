"""The Deck Builder's price limit: a most-per-card and a most-for-the-deck, at today's prices (never what you paid).

A card you own costs the copy that goes in the deck; one you don't costs the cheapest to buy. Both are counted the way the
builder's Deck value counts them (brewlist_core.build_comparison), so the limit and the number on screen agree.

The picker itself knows nothing about money. A cap on one card is done by leaving the dear ones out before it picks
(apply_card_limit), and a total by having it pick again with a lower and lower cap, then buying the best cards back with what
is left over (fit_total).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .collection_health import CHEAP_MAX
from .brewlist_core import best_offer, normalize_name, price_for_printing, select_used_printings

LADDER = (0.1, 0.25, 0.5, 1, 1.5, 2, 3, 5, 7.5, 10, 15, 20, 30, 50, 100)   # the per-card caps tried to get a deck under a total


@dataclass
class Limit:
    card: float | None = None    # most for one card
    total: float | None = None   # most for the deck
    commander: bool = True       # whether the commander counts toward the total


def _amount(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def parse_limit(raw) -> Limit | None:
    """The Price limit settings from a saved deck or a request, or None when neither box is filled."""
    if not isinstance(raw, dict):
        return None
    limit = Limit(_amount(raw.get("card")), _amount(raw.get("total")), raw.get("commander") is not False)
    return limit if limit.card or limit.total else None


def _is_basic(type_line: str | None) -> bool:
    return "Basic" in (type_line or "") and "Land" in (type_line or "")


class Prices:
    """Today's prices: `owned` is load_collection's result, `printings` the price of each printing (scryfall_prices_in_index)
    and `by_name` the cheapest offers of each card (prices_data_in_index)."""

    def __init__(self, owned: dict, printings: dict, by_name: dict):
        self.owned, self.printings, self.by_name = owned, printings, by_name
        self._buy: dict[str, tuple] = {}   # asked once a card: a build goes through all 36,000 names

    def buy(self, name: str) -> tuple:
        """(price, link) of the cheapest copy for sale at the stores picked in Settings, or (None, None)."""
        key = normalize_name(name)
        if key not in self._buy:
            entry = self.by_name.get(key) or {}
            offer = best_offer(entry, "nonfoil") or best_offer(entry, "foil")
            self._buy[key] = (float(offer[1]), offer[2]) if offer else (None, None)
        return self._buy[key]

    def value(self, name: str, quantity: int = 1, scryfall_id: str | None = None) -> tuple[float, int]:
        """(dollars, copies with no price) for `quantity` of a card in the deck, as Deck value counts them."""
        card = self.owned.get(normalize_name(name))
        mine = min(quantity, card.total) if card else 0
        total, unpriced, bought = 0.0, 0, quantity - mine
        if mine:
            picks, loose = select_used_printings(card, mine, prefer_foil=False, want_id=scryfall_id)
            bought += loose   # a copy whose printing the export didn't name is valued like one for sale
            for printing, n in picks:
                price = price_for_printing(self.printings.get(printing.scryfall_id) or {}, printing)
                if price is None:
                    unpriced += n
                else:
                    total += price * n
        if bought:
            price = self.buy(name)[0]
            if price is None:
                unpriced += bought
            else:
                total += price * bought
        return total, unpriced

    def deck_price(self, name: str, quantity: int = 1, scryfall_id: str | None = None) -> float | None:
        total, unpriced = self.value(name, quantity, scryfall_id)
        return None if unpriced else total

    def deck_cost(self, entries) -> tuple[float, int]:
        """(dollars, copies with no price) for a list of CardEntry."""
        total, unpriced = 0.0, 0
        for e in entries:
            v, u = self.value(e.name, e.quantity, e.scryfall_id)
            total, unpriced = total + v, unpriced + u
        return total, unpriced

    def deck_total(self, limit: Limit, entries, added=()) -> tuple[float, int]:
        """(dollars, copies with no price) of the deck as it would stand: what is in it (CardEntry, the commander only when the
        limit counts it) plus `added` suggestions, each card priced for all its copies at once."""
        rows: dict[str, list] = {}
        for e in entries:
            if e.section != "commander" or limit.commander:
                rows[normalize_name(e.name)] = [e.name, e.quantity, e.scryfall_id]
        for s in added:
            row = rows.setdefault(normalize_name(s["name"]), [s["name"], 0, s.get("scryfall_id")])
            row[1] += s.get("quantity", 1)
        total, unpriced = 0.0, 0
        for name, quantity, scryfall_id in rows.values():
            value, missing = self.value(name, quantity, scryfall_id)
            total, unpriced = total + value, unpriced + missing
        return round(total, 2), unpriced

    def cheapest_copy(self, name: str) -> tuple | None:
        """(price, printing) of the cheapest copy you own, among those Deck value would count if the deck asked for it."""
        card = self.owned.get(normalize_name(name))
        best = None
        for wanted in card.printings if card else ():
            picks, _loose = select_used_printings(card, 1, prefer_foil=False, want_id=wanted.scryfall_id)
            if not picks:
                continue
            printing = picks[0][0]
            price = price_for_printing(self.printings.get(printing.scryfall_id) or {}, printing)
            if price is not None and (best is None or price < best[0]):
                best = (price, printing)
        return best


def apply_card_limit(limit: Limit, prices: Prices, view: list, all_names, in_deck, cheapest: bool = False) -> tuple[list, set]:
    """(your cards as the builder should see them, names it must not pick). A card of yours that is over the per-card cap is
    shown as a cheaper copy of yours if that is within it, and left out if not; `cheapest` shows every card as its cheapest
    copy. Cards you don't own are left out when the cheapest to buy is over. So is anything with no price. Basic lands stay in,
    and cards already in the deck (`in_deck`, normalized names) are never touched."""
    cap = limit.card
    out, left_out, mine = [], set(), set()
    for c in view:
        name = normalize_name(c["name"])
        mine.add(name)
        if name in in_deck:
            out.append(c)
            continue
        price = prices.deck_price(name, 1, c.get("scryfall_id"))
        if cheapest or price is None or (cap is not None and price > cap):
            other = prices.cheapest_copy(name)
            if other and (price is None or other[0] < price):
                price, printing = other
                c = {**c, "scryfall_id": printing.scryfall_id, "set_code": printing.set_code,
                     "collector_number": printing.collector_number, "foil": bool(printing.foil or printing.etched)}
        if not _is_basic(c.get("type_line")) and (price is None or (cap is not None and price > cap)):
            left_out.add(name)
        out.append(c)
    for name in all_names:
        if name in mine or name in in_deck:
            continue
        price = prices.buy(name)[0]
        if price is None or (cap is not None and price > cap):
            left_out.add(name)
    return out, left_out


def _as_copy(card: dict, printing) -> dict:
    return {**card, "scryfall_id": printing.scryfall_id, "set_code": printing.set_code,
            "collector_number": printing.collector_number, "foil": bool(printing.foil or printing.etched)}


def filler_price(limit: Limit) -> float:
    """The most a card to buy may cost to take the place of a slot filler of yours: cheap (as the collection health score means
    it), and never over the per-card cap."""
    return CHEAP_MAX if limit.card is None else min(CHEAP_MAX, limit.card)


def affordable(prices: Prices, card: dict, room: float | None) -> dict | None:
    """`card` with its price, as your cheaper copy when only that is within `room`; None when nothing is, or it has no price."""
    price = prices.deck_price(card["name"], 1, card.get("scryfall_id"))
    if price is None or (room is not None and price > room + 0.005):
        other = prices.cheapest_copy(card["name"])
        if other and (price is None or other[0] < price):
            price, card = other[0], _as_copy(card, other[1])
    if price is None or (room is not None and price > room + 0.005):
        return None
    return {**card, "price": price}


def swaps_within(limit: Limit, prices: Prices, entries, proposals: list) -> tuple[list, int]:
    """(the proposed swaps that keep the deck within the total, how many were dropped). They are counted one after another, as
    "Apply all" would make them; a deck already over still takes a swap that doesn't make it dearer."""
    spent = prices.deck_total(limit, entries)[0]
    kept, dropped = [], 0
    for p in proposals:
        out = prices.value(p["remove"]["name"], 1, p["remove"].get("scryfall_id"))[0]
        room = None if limit.total is None else max(limit.total - spent + out, out)
        add = affordable(prices, p["add"], room)
        if add is None:
            dropped += 1
            continue
        kept.append({**p, "add": add})
        spent += add["price"] - out
    return kept, dropped


@dataclass
class Fit:
    picks: list            # the builder's suggestions that were kept
    cost: float            # what they cost
    over: float            # how far the deck is above the total, 0 when it fits
    view: list             # your cards as shown to the builder for these picks
    left_out: set          # names it was told not to pick
    pools: dict = field(default_factory=dict)
    ideal: "Fit | None" = None   # the build before the total was applied


def merge_pools(fit: Fit) -> dict:
    """The step-by-step screen under a total: the picks that fit, with every card the per-card cap allows still there to
    choose by hand, the ones the total threw out first."""
    pools = dict(fit.pools)
    if fit.ideal is None or fit.ideal is fit:
        return pools
    by_role = {s["role"]: s for s in fit.ideal.pools.get("steps", [])}
    steps = []
    for step in pools.get("steps", []):
        other = by_role.get(step["role"]) or {}
        have = {normalize_name(c["name"]) for c in step["picks"]}
        owned, unowned = [], []
        for card in (other.get("picks", []) + other.get("alternates", []) + step.get("alternates", [])
                     + other.get("unowned_alternates", []) + step.get("unowned_alternates", [])):
            name = normalize_name(card["name"])
            if name not in have and card.get("basis") != "basic":
                have.add(name)
                (unowned if card.get("owned") is False else owned).append(card)
        steps.append({**step, "alternates": owned, "unowned_alternates": unowned})
    pools["steps"] = steps
    return pools


def _count(picks: list) -> int:
    return sum(p.get("quantity", 1) for p in picks)


def fit_total(limit: Limit, prices: Prices, view: list, left_out: set, all_names, in_deck, base: float, build,
              first: tuple | None = None, want_pools: bool = True) -> Fit:
    """A build whose cards, with `base` (what is already in the deck), come to no more than limit.total.
    `build(view, left_out, pools)` runs the picker and returns its suggestions, filling `pools` (when not None) for the
    step-by-step screen. The trial builds skip that: it is most of a build's time. `first` is (suggestions, pools) when the
    caller has already built with `view` and `left_out`; `want_pools` False when nobody will read them.

    In order: the picks as they are; the same cards as your cheapest copies; a lower cap on each card until it fits (searched
    by halving); and then the best of the cards that cap threw out are bought back with what is left. A total too low for any
    of it gets the cheapest build, with `over` saying by how much."""
    def made(picks, seen, out_set, pools) -> Fit:
        cost = sum(prices.value(p["name"], p.get("quantity", 1), p.get("scryfall_id"))[0] for p in picks)
        return Fit(picks, round(cost, 2), round(max(0.0, base + cost - limit.total), 2), seen, out_set, pools)

    def run(seen, out_set, pools: dict | None = None) -> Fit:
        return made(build(seen, out_set, pools), seen, out_set, pools or {})

    if first:
        ideal = made(first[0], view, set(left_out), first[1])
    else:
        ideal = run(view, set(left_out), {} if want_pools else None)
    if not ideal.over:
        return ideal

    def done(f: Fit) -> Fit:
        if want_pools:   # the trial that won, built again with the lists the screen shows
            f = run(f.view, f.left_out, {})
        f.ideal = ideal
        return f

    wanted = _count(ideal.picks) - 2   # a build that got cheap by leaving slots empty doesn't count as fitting

    def fits(f: Fit) -> bool:
        return not f.over and _count(f.picks) >= wanted

    full: list[Fit] = [ideal]   # builds that filled the deck, to fall back on when none fits

    cheap_view, cheap_out = apply_card_limit(limit, prices, view, all_names, in_deck, cheapest=True)
    cheap_out |= set(left_out)
    plain = run(cheap_view, cheap_out)
    if fits(plain):
        return done(plain)
    full.append(plain)

    price_of: dict[str, float] = {}
    shown = {normalize_name(c["name"]): c for c in cheap_view}
    basics = {name for name, c in shown.items() if _is_basic(c.get("type_line"))}
    for name in set(all_names) | set(shown):
        if name in cheap_out or name in in_deck or name in basics:
            continue
        price = prices.deck_price(name, 1, (shown.get(name) or {}).get("scryfall_id"))
        if price is not None:
            price_of[name] = price

    def capped(rung: float) -> set:
        return cheap_out | {name for name, price in price_of.items() if price > rung}

    rungs = [r for r in LADDER if limit.card is None or r < limit.card]
    low, high, best = 0, len(rungs) - 1, None
    while low <= high:
        middle = (low + high) // 2
        tried = run(cheap_view, capped(rungs[middle]))
        if _count(tried.picks) < wanted:
            low = middle + 1          # so low a cap that there is nothing left to fill the deck with
            continue
        full.append(tried)
        if fits(tried):
            best, low = tried, middle + 1
        else:
            high = middle - 1
    if best is None:
        return done(min(full, key=lambda f: f.cost))

    order = [normalize_name(p["name"]) for p in ideal.picks]
    for _ in range(2):   # the second go spends what the first one's displaced cards freed
        slack = limit.total - base - best.cost
        have = {normalize_name(p["name"]) for p in best.picks}
        back = []
        for name in order:
            price = price_of.get(name)
            if name not in have and name in best.left_out and price is not None and price <= slack:
                back.append(name)
                slack -= price
        kept = False
        while back and not kept:
            trial = run(cheap_view, best.left_out - set(back))
            if fits(trial):
                best, kept = trial, True
            else:
                back = back[:len(back) // 2]
        if not kept:
            break
    return done(best)
