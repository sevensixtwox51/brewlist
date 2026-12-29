"""
Brewlist core: shared logic for comparing a Moxfield or Archidekt decklist
against a ManaBox collection export -- deck/Scryfall fetching, collection
loading, price comparison, and HTML report rendering. No terminal/UI
dependencies (no `rich`, no `input()`) so this module can be imported by both
the CLI (brewlist_cli.py) and the Flask app (app.py).
"""

from __future__ import annotations

import csv
import datetime
import glob
import gzip
import html
import json
import logging
import os
import re
from functools import lru_cache
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, field

from . import art_credit, spellbook, symbols
from .colorpips import COLOR_PIPS_CSS, COLOR_PIPS_JS, PIP_CLEAR_HTML
from .sitenav import DATA_CREDITS, LEGAL_WORDS, WORDMARK_CSS, site_nav
from .confirm import CONFIRM_JS
from .formatjs import money_text
from .pricerange import PRICE_RANGE_CSS, price_range_html
from .theme import LIGHT_CSS

__all__ = [
    "CardEntry", "CardResult", "OwnedPrinting", "OwnedCard",
    "parse_deck_ref", "deck_key", "split_deck_key", "fetch_deck", "extract_entries",
    "normalize_name", "find_collection_candidates", "load_collection", "load_overrides",
    "fetch_scryfall_prices_by_id", "price_for_printing", "select_used_printings", "check_image_versions", "cached_image_version",
    "printing_info_fetch_running", "printing_progress", "artists_for", "artists_in_cache", "flavor_names_in_cache", "surge_foil_ids", "ensure_printing_info", "colors_produced", "price_index_age_days", "price_index_built_at", "token_prices_in_index", "rebuild_price_index", "rebuild_price_index_isolated", "download_spellbook_combos_isolated", "ensure_price_index", "game_changers_in_index",
    "load_store_prefs", "save_store_prefs", "active_price_stores", "store_offers", "best_offer", "STORE_LABELS", "STORE_DISPLAY_NAMES", "update_from_git",
    "EXTRA_STORE_LABELS", "PICKABLE_STORE_LABELS",
    "commander_legality_in_index", "deck_is_commander_format",
    "find_deck_combos", "estimate_deck_bracket", "download_spellbook_combos", "spellbook_status", "bracket_flags_in_index", "BRACKET_TAG_LABELS", "scryfall_prices_in_index",
    "estimate_wotc_bracket", "WOTC_BRACKET_LABELS", "deck_wotc_bracket", "BRACKET_RULES_VERSION", "WOTC_BRACKET_FAST_MANA_MAX", "PERMANENT_FAST_MANA", "is_lock_only", "counts_as_two_card_combo", "pair_partners", "creates_loop_lock_or_win", "pending_commander_changes",
    "budget_alt_data_in_index", "BUDGET_ALT_MIN_PRICE",
    "PRICE_INDEX_PATH", "PRICE_INDEX_MAX_AGE_DAYS",
    "categorize", "is_land", "is_typed_land", "shopping_group", "shopping_group_rank",
    "best_prices", "priced_for_finish", "build_comparison",
    "render_markdown", "write_missing_csv", "render_html",
    "scryfall_image_url", "commander_eligible",
]

MOXFIELD_API = "https://api2.moxfield.com/v2/decks/all/{deck_id}"
ARCHIDEKT_API = "https://archidekt.com/api/decks/{deck_id}/"

# Card type buckets, in the order we check them against a card's type line.
# A card is placed in the first bucket whose keyword appears in its type line.
TYPE_PRECEDENCE = [
    "Planeswalker",
    "Battle",
    "Creature",
    "Sorcery",
    "Instant",
    "Artifact",
    "Enchantment",
    "Land",
]
PLURALS = {"Sorcery": "Sorceries"}
BUCKET_ORDER = ["Planeswalkers", "Battles", "Creatures", "Sorceries",
                "Instants", "Artifacts", "Enchantments", "Lands", "Basic Lands", "Other"]

# (store label, nonfoil price key, foil price key, nonfoil url key, foil url key)
STORES = [
    ("TCGP", "usd", "usd_foil", "tcgPlayerUrl", "tcgPlayerUrl"),
    ("CK", "ck", "ck_foil", "cardKingdomUrl", "cardKingdomFoilUrl"),
    ("MP", "mp", "mp_foil", "manapool_url", "manapool_url"),
]
STORE_LABELS = [s[0] for s in STORES]
# Cardmarket -- a real 4th MTGJSON price provider, but EUR-denominated (every
# other store here is USD), so it's deliberately NOT part of STORES: it never
# participates in "cheapest across stores" sorting or any dollar total, only
# shown as an extra, informational pill when the user opts in. See
# CardEntry.cardmarket_nonfoil/foil and rebuild_price_index.
EXTRA_STORE_LABELS = ["CM"]
PICKABLE_STORE_LABELS = STORE_LABELS + EXTRA_STORE_LABELS
STORE_DISPLAY_NAMES = {"TCGP": "TCGplayer", "CK": "Card Kingdom", "MP": "ManaPool", "CM": "Cardmarket"}

CARD_KINGDOM_BASE = "https://www.cardkingdom.com/"

SCRYFALL_IMAGE_BASE = "https://cards.scryfall.io"


_image_version_cache: dict = {"mtime": None, "data": {}}


def cached_image_version(scryfall_id: str | None) -> str:
    """The Scryfall image version scryfall_image_versions() last found for this
    printing ("" when unknown or the printing isn't from a recent set). Read
    from the on-disk cache only -- never a network call -- so report pages can
    use it freely; the deck builder is what keeps the cache fresh."""
    if not scryfall_id:
        return ""
    path = IMAGE_VERSIONS_PATH
    try:
        mtime = os.path.getmtime(path)
        if _image_version_cache["mtime"] != mtime:
            with open(path, encoding="utf-8") as f:
                _image_version_cache["data"] = json.load(f)
            _image_version_cache["mtime"] = mtime
    except (OSError, ValueError):
        return ""
    return (_image_version_cache["data"].get(scryfall_id) or {}).get("v", "")


_SPACECRAFT_CREATURE_LEVEL_RE = re.compile(r"(?:^|\n)\d+\+ \| (?:Flying|Vigilance|Haste|Trample|Menace|Deathtouch|First strike|Double strike|Lifelink|Hexproof|Reach|Indestructible)")
_CREATURE_OFF_BATTLEFIELD_RE = re.compile(r"isn't on the battlefield, it's an? [^.\n]*creature", re.I)


def commander_eligible(type_line: str | None, oracle_text: str | None) -> bool:
    """Whether a card can be a Commander (CR 903.3): a legendary creature; a legendary Vehicle; a legendary Spacecraft
    that becomes a creature (so it has power and toughness -- the database has no power/toughness field, so this reads
    the card text: the Station reminder says "creature at", and a few cards omit it but their top level row starts with a
    creature keyword like "8+ | Flying"); a legendary card that is a creature card while off the battlefield (Grist, the
    Hunger Tide); or any card whose own text says it can be your commander (Jace, Multiverse Architect). The one place
    this rule lives, so the builder, Commander research and Matchups can't disagree. Checked against EDHREC's list of
    every card ever played as a commander: nothing it ranks is rejected."""
    tl, text = type_line or "", oracle_text or ""
    if "Legendary" in tl:
        if "Creature" in tl or "Vehicle" in tl:
            return True
        if "Spacecraft" in tl and ("creature at" in text or _SPACECRAFT_CREATURE_LEVEL_RE.search(text)):
            return True
        if _CREATURE_OFF_BATTLEFIELD_RE.search(text):
            return True
    return "can be your commander" in text


def scryfall_image_url(scryfall_id: str | None, size: str = "normal") -> str | None:
    """Direct Scryfall CDN hotlink -- no API call needed. size: small/normal/large.
    Appends the image version for recently released printings (see
    scryfall_image_versions): the plain URL can keep serving a stale or
    wrong-language file for a while after a set releases."""
    if not scryfall_id:
        return None
    version = cached_image_version(scryfall_id)
    return f"{SCRYFALL_IMAGE_BASE}/{size}/front/{scryfall_id[0]}/{scryfall_id[1]}/{scryfall_id}.jpg" + (f"?{version}" if version else "")


def mana_img(token: str, cls: str = "", alt: str = "") -> str:
    """An <img> for one symbol with no address yet: inline_symbols(page) gives each symbol its address once, however many
    times the page uses it (a 100-card report used to carry about 280 copies of a few KB each)."""
    token = token.replace("/", "").upper()
    css = f' class="{cls}"' if cls else ""
    return f'<img{css} data-sym="{html.escape(token)}" alt="{html.escape(alt)}">'


def inline_symbols(page: str) -> str:
    """`page` with a small script that sets the address of every mana_img, from one copy of each symbol the page uses."""
    used = sorted(set(re.findall(r'data-sym="([^"]+)"', page)))
    if not used:
        return page
    table = json.dumps({t: symbols.data_uri(t) for t in used})
    script = ("<script>(function(){const S=" + table + ";document.querySelectorAll('img[data-sym]').forEach(function(i){i.src=S[i.dataset.sym];});})();</script>\n")
    end = page.rfind("</body>")
    return page if end < 0 else page[:end] + script + page[end:]


@dataclass
class CardEntry:
    name: str
    quantity: int
    type_line: str
    is_foil: bool
    section: str  # mainboard / commander / companion / sideboard / maybeboard
    prices: dict = field(default_factory=dict)
    urls: dict = field(default_factory=dict)
    scryfall_id: str | None = None
    color_identity: list = field(default_factory=list)
    set_name: str = ""
    set_code: str = ""
    collector_number: str = ""
    # Backfilled by build_comparison from gameplay_data_in_index() for
    # every entry (any format, not just Commander) -- neither Moxfield's
    # nor Archidekt's decklist JSON reliably carries mana value, and a
    # brew's cards never had it at all. Used for the mana curve/color
    # breakdown/sample-hand sections in render_html.
    cmc: float = 0.0
    mana_cost: str = ""
    # Per-store cheapest (store, price, url) found across every paper printing
    # of this card, sorted cheapest first -- see ensure_price_index. Filled in
    # by build_comparison before pricing happens, None until then / if no
    # printing of this card was found in the index.
    cheapest_nonfoil: list[tuple[str, float, str]] | None = None
    cheapest_foil: list[tuple[str, float, str]] | None = None
    # Per-store % price change over the last PRICE_TREND_LOOKBACK_DAYS (see
    # rebuild_price_index) -- {"TCGP": 3.2, "CK": -5.1, ...}. None for a
    # store/finish without that much price history yet (e.g. a very
    # recently printed card).
    price_trend_nonfoil: dict[str, float] | None = None
    price_trend_foil: dict[str, float] | None = None
    # Cardmarket's own cheapest-across-printings (price, url) -- EUR, not USD
    # like everything else here, so it's deliberately kept out of
    # cheapest_nonfoil/foil and every dollar total (deck value, cost to
    # complete). Shown informationally only when "CM" is in the user's
    # selected stores. See rebuild_price_index / EXTRA_STORE_LABELS.
    cardmarket_nonfoil: tuple[float, str] | None = None
    cardmarket_foil: tuple[float, str] | None = None
    # Functional-alternative suggestions for this (missing) card -- see
    # budget_alt_data_in_index / _compute_budget_alt_groups. cheaper_alt_tag
    # is the Scryfall Oracle Tag label used to find them (e.g. "mana rock").
    # owned_alternatives: [(display_name, scryfall_id), ...] for same-role
    # cards you already own (free -- shown regardless of their own market
    # price; scryfall_id is your actual owned printing, for a hover-preview
    # image, None if unknown). cheaper_alternatives: [(name, price,
    # scryfall_id), ...] for same-role cards you don't own, cheapest first,
    # guaranteed cheaper than this card's own price (scryfall_id here is
    # just a representative printing, not tied to any specific one you'd
    # buy). Only set for missing cards priced above BUDGET_ALT_MIN_PRICE.
    cheaper_alt_tag: str | None = None
    owned_alternatives: list[tuple[str, str | None]] | None = None
    cheaper_alternatives: list[tuple[str, float, str | None]] | None = None
    # Every owned stand-in found for this missing card (owned_alternatives is only the first few shown), names only: used to work
    # out what finishing the deck would cost if each owned card were used for one missing card at most once.
    owned_alt_pool: list[str] | None = None
    # Whether this card is on WotC's official Commander "Game Changers" list
    # -- see game_changers_in_index. Only set (and only meaningful) when
    # build_comparison was told this deck is Commander format; False otherwise.
    is_game_changer: bool = False
    # Commander legality ("Legal", "Banned", "Restricted", ...) if known --
    # see commander_legality_in_index. Only set (and only meaningful) when
    # build_comparison was told this deck is Commander format; None otherwise.
    commander_legality: str | None = None
    # From Commander Spellbook's estimate-bracket lookup (see
    # estimate_deck_bracket) -- only set when is_commander_format and that
    # lookup succeeded; False otherwise (including on lookup failure, so a
    # transient outage never falsely flags a card).
    mass_land_denial: bool = False
    extra_turn: bool = False


@dataclass
class CardResult:
    entry: CardEntry
    have: int
    shortfall: int
    best: list[tuple[str, float, str]]  # (store, price, url), cheapest first
    owned_scryfall_id: str | None = None  # the exact printing you own, if known
    owned_is_foil: bool | None = None  # whether that owned printing is foil; None if not known
    owned_set_code: str = ""  # set code of that same owned printing -- entry.set_code is whatever
    owned_collector_number: str = ""  # printing the *source* decklist referenced, which can differ
    owned_value: float = 0.0  # today's market value of the copies you're using here
    reserved: int = 0  # copies subtracted from `have` because a saved override reserves them elsewhere
    reserved_value: float = 0.0  # market value of those reserved copies (so un-reserving one can put it back into the owned value)


# --------------------------------------------------------------------------
# Deck fetching -- Moxfield and Archidekt both have plain public JSON APIs
# (no auth needed), so a deck URL is dispatched to the matching source's
# fetch/extract pair. Everything downstream (build_comparison, pricing, HTML
# rendering) only ever sees the shared CardEntry shape.
# --------------------------------------------------------------------------

def parse_deck_ref(url_or_id: str) -> tuple[str, str]:
    """Returns (source, deck_id) -- source is "moxfield" or "archidekt".
    A bare ID with no recognizable URL defaults to "moxfield" (unchanged
    behavior from before Archidekt support existed)."""
    url_or_id = url_or_id.strip()
    match = re.search(r"archidekt\.com/decks/(\d+)", url_or_id)
    if match:
        return "archidekt", match.group(1)
    match = re.search(r"moxfield\.com/decks/([A-Za-z0-9_-]+)", url_or_id)
    if match:
        return "moxfield", match.group(1)
    # Assume the user passed a bare Moxfield deck id already.
    return "moxfield", url_or_id.rstrip("/").split("/")[-1]


def deck_key(source: str, deck_id: str) -> str:
    """Storage/URL key for a deck (project files, override lookups, etc).
    Moxfield keeps its bare deck_id, unprefixed, so anything saved before
    Archidekt support existed still resolves; Archidekt gets a prefix since
    its IDs are plain numbers with no similar built-in collision avoidance."""
    return f"archidekt-{deck_id}" if source == "archidekt" else deck_id


def split_deck_key(key: str) -> tuple[str, str]:
    if key.startswith("archidekt-"):
        return "archidekt", key[len("archidekt-"):]
    return "moxfield", key


def fetch_deck(source: str, deck_id: str) -> dict:
    if source == "archidekt":
        return _fetch_archidekt_deck(deck_id)
    return _fetch_moxfield_deck(deck_id)


def extract_entries(source: str, deck: dict, include_sideboard: bool, include_maybeboard: bool) -> list[CardEntry]:
    if source == "archidekt":
        return _extract_archidekt_entries(deck, include_sideboard, include_maybeboard)
    return _extract_moxfield_entries(deck, include_sideboard, include_maybeboard)


_PASTED_LINK_RE = re.compile(r"!?\[([^\[\]\n]*)\]\([^()\n]*\)")        # "[Sol Ring](https://…)" or a picture's, as a copied web page can paste
_PASTED_BULLET_RE = re.compile(r"^[*\-•]\s+")
_PASTED_SECTION_RE = re.compile(r"^(commanders?|deck|main(?:deck|board)?|sideboard|maybeboard|companion)\s*(?:\(\d+\))?\s*:?$", re.IGNORECASE)
_PASTED_GROUP_RE = re.compile(r"^[A-Za-z][A-Za-z ,/&'\-]*\(\d+\)\s*:?$")    # "Creature (36)": a heading of the site's own
_PASTED_LINE_RE = re.compile(r"^(?:(\d+)\s*x?\s+)?(.+)$", re.IGNORECASE)
_PASTED_SUFFIX_RE = re.compile(r"\s+(?:\*[^*]{1,20}\*|\[[^\]]*\]|\^[^^]*\^|#\S+|\([A-Za-z0-9]{2,6}(?::[\w-]+)?\)(?:\s+[\w★\-]+)?)\s*$")


def _pasted_name_index(gameplay: dict) -> dict[str, str]:
    """{front face: the card's full key} for cards with two faces, so a list that writes only the front one gets the name a
    collection uses. A reversible printing ("Sol Ring // Sol Ring") is not one."""
    faces = {}
    for key in gameplay:
        front, sep, back = key.partition(" // ")
        if sep and front != back:
            faces[front] = key
    return faces


def _loose_name(name: str) -> str:
    """A card name with only its letters and numbers, as a web address writes it ("urzas saga")."""
    return re.sub(r"[^a-z0-9]+", " ", normalize_name(name).replace("'", "")).strip()


def parse_pasted_decklist(text: str) -> dict:
    """Parses a card list copied from a deck site or typed: "1 Sol Ring", "4x Opt", "2 Command Tower (LTR) 262 *F*", a
    plain name, or a web page's links, under headings ("Commander (1)", "Sideboard", "Creature (36)"). Names are resolved
    against gameplay_data_in_index() (every real card, owned or not). Returns {"entries": [CardEntry], "unresolved": [the
    lines that are no card], "commander_missing": bool, "name": the deck's name if the list carries one} -- the unread lines are reported back to the caller, never silently
    dropped; commander_missing is a Commander heading with no name under it (a site that shows the commander as a picture).

    The commander is whatever the list says it is: a Commander heading, a *CMDR* mark, or a [Commander] category."""
    gameplay = gameplay_data_in_index()
    faces = _pasted_name_index(gameplay)
    found: dict[tuple[str, str, bool], CardEntry] = {}
    unresolved: list[str] = []
    section, commanders_here = "mainboard", 0
    saw_commander_heading = False
    loose: dict[str, str] = {}    # filled the first time a name is not found as written
    deck_name, about = "", False  # a site's export can open with "About" and "Name <the deck's name>"
    for raw_line in text.splitlines():
        line = _PASTED_BULLET_RE.sub("", _PASTED_LINK_RE.sub(r"\1", raw_line.strip())).strip()
        if not line:
            if section == "commander" and commanders_here:
                section = "mainboard"
            continue
        if line.startswith("#") or line.startswith("//"):
            continue
        if line.lower() == "about" and not found:
            about = True
            continue
        if about and line.lower().startswith("name "):
            deck_name, about = line[5:].strip(), False
            continue
        heading = _PASTED_SECTION_RE.match(line)
        if heading:
            word = heading.group(1).lower()
            section = ("commander" if word.startswith("commander") else word if word in ("sideboard", "maybeboard", "companion") else "mainboard")
            commanders_here = 0
            saw_commander_heading = saw_commander_heading or section == "commander"
            continue
        if _PASTED_GROUP_RE.match(line):
            section = "mainboard"
            continue
        here = section
        if line.lower().startswith("sb:"):
            line, here = line[3:].strip(), "sideboard"
        match = _PASTED_LINE_RE.match(line)
        if not match:
            unresolved.append(raw_line)
            continue
        quantity, name, foil = int(match.group(1) or 1), match.group(2), False
        suffix = _PASTED_SUFFIX_RE.search(name)
        while suffix:
            mark = suffix.group(0).strip()
            foil = foil or mark.upper() in ("*F*", "*E*")
            if mark.upper() == "*CMDR*" or mark.lower().startswith("[commander"):
                here = "commander"
            elif mark.lower().startswith("[maybeboard"):
                here = "maybeboard"
            elif mark.lower().startswith("[sideboard"):
                here = "sideboard"
            name = name[:suffix.start()]
            suffix = _PASTED_SUFFIX_RE.search(name)
        def look_up(written: str):
            key = normalize_name(re.sub(r"\s+/{1,2}\s+", " // ", written.strip()))
            key = faces.get(key, key)
            return gameplay.get(key) or gameplay.get(key.split(" // ")[0])

        gp = look_up(name)
        if not gp and name.rstrip().lower().endswith(" flip"):    # a site's own "Flip" link beside a two-faced card
            name = name.rstrip()[:-5]
            gp = look_up(name)
        if not gp:
            if not loose:
                loose = {_loose_name(key): key for key in gameplay}
            gp = look_up(loose.get(_loose_name(name), name))
        if not gp:
            unresolved.append(raw_line)
            continue
        if here == "commander":
            commanders_here += quantity
        name = gp.get("name") or name.strip()
        entry = found.get((name, here, foil))
        if entry:
            entry.quantity += quantity
            continue
        found[(name, here, foil)] = CardEntry(
            name=name, quantity=quantity, type_line=gp.get("type_line") or "",
            is_foil=foil, section=here, scryfall_id=gp.get("scryfall_id") or None,
            color_identity=gp.get("color_identity") or [], cmc=gp.get("cmc") or 0.0, mana_cost=gp.get("mana_cost") or "",
        )
    missing = saw_commander_heading and not any(e.section == "commander" for e in found.values())
    return {"entries": list(found.values()), "unresolved": unresolved, "commander_missing": missing, "name": deck_name}


def deck_is_commander_format(source: str, deck: dict) -> bool:
    """Whether this deck is Commander/EDH, used to decide whether it makes
    sense to check cards against Commander's banned list (see
    commander_legality_in_index) -- legality warnings are only ever shown
    for this format, since that's what the rest of this tool (Game Changers,
    bracket-adjacent info) is oriented around anyway.

    Moxfield gives a clean, direct format string. Archidekt's own format
    field is an undocumented numeric enum we don't have a verified mapping
    for, so instead this looks for independent Commander-specific signals
    already present in the deck data (an "edhBracket" value, or a card
    explicitly categorized "Commander") rather than guess the enum wrong."""
    if source == "archidekt":
        if deck.get("edhBracket") is not None:
            return True
        return any("Commander" in (c.get("categories") or []) for c in deck.get("cards", []))
    return (deck.get("format") or "").strip().lower() == "commander"


# --------------------------------------------------------------------------
# Moxfield
# --------------------------------------------------------------------------

def _fetch_moxfield_deck(deck_id: str) -> dict:
    url = MOXFIELD_API.format(deck_id=deck_id)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": f"https://moxfield.com/decks/{deck_id}",
            "Origin": "https://moxfield.com",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError(f"Moxfield deck '{deck_id}' not found (404). Check the URL.")
        raise ValueError(f"Moxfield API returned HTTP {e.code}: {e.reason}")
    except urllib.error.URLError as e:
        raise ValueError(f"Could not reach Moxfield API: {e.reason}")


def _extract_moxfield_entries(deck: dict, include_sideboard: bool, include_maybeboard: bool) -> list[CardEntry]:
    sections = [
        ("mainboard", deck.get("mainboard") or {}),
        ("commander", deck.get("commanders") or {}),
        ("companion", deck.get("companions") or {}),
        ("signature spell", deck.get("signatureSpells") or {}),
    ]
    if include_sideboard:
        sections.append(("sideboard", deck.get("sideboard") or {}))
    if include_maybeboard:
        sections.append(("maybeboard", deck.get("maybeboard") or {}))

    entries: list[CardEntry] = []
    for section_name, board in sections:
        for card_name, info in board.items():
            card = info.get("card") or {}
            if card.get("isToken"):
                continue
            entries.append(
                CardEntry(
                    name=card.get("name", card_name),
                    quantity=info.get("quantity", 1),
                    type_line=card.get("type_line", ""),
                    is_foil=bool(info.get("isFoil")),
                    section=section_name,
                    prices=card.get("prices") or {},
                    urls={
                        "cardKingdomUrl": card.get("cardKingdomUrl"),
                        "cardKingdomFoilUrl": card.get("cardKingdomFoilUrl"),
                        "tcgPlayerUrl": card.get("tcgPlayerUrl"),
                        "cardMarketUrl": card.get("cardMarketUrl"),
                        "coolStuffIncUrl": card.get("coolStuffIncUrl"),
                        "coolStuffIncFoilUrl": card.get("coolStuffIncFoilUrl"),
                        "starcitygames_url": card.get("starcitygames_url"),
                        "cardTraderUrl": card.get("cardTraderUrl"),
                        "cardTraderFoilUrl": card.get("cardTraderFoilUrl"),
                        "manapool_url": card.get("manapool_url"),
                    },
                    scryfall_id=card.get("scryfall_id"),
                    color_identity=card.get("color_identity") or [],
                    set_name=card.get("set_name") or "",
                    set_code=(card.get("set") or "").upper(),
                    collector_number=str(card.get("cn") or ""),
                )
            )
    return entries


# --------------------------------------------------------------------------
# Archidekt
# --------------------------------------------------------------------------

def _fetch_archidekt_deck(deck_id: str) -> dict:
    url = ARCHIDEKT_API.format(deck_id=deck_id)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "moxfield-vs-collection-script/1.0 (personal use)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError(f"Archidekt deck '{deck_id}' not found (404). Check the URL.")
        raise ValueError(f"Archidekt API returned HTTP {e.code}: {e.reason}")
    except urllib.error.URLError as e:
        raise ValueError(f"Could not reach Archidekt API: {e.reason}")


_ARCHIDEKT_COLOR_LETTERS = {"White": "W", "Blue": "U", "Black": "B", "Red": "R", "Green": "G"}


def _extract_archidekt_entries(deck: dict, include_sideboard: bool, include_maybeboard: bool) -> list[CardEntry]:
    entries: list[CardEntry] = []
    for c in deck.get("cards", []):
        categories = c.get("categories") or []
        if c.get("companion"):
            section = "companion"
        elif "Commander" in categories:
            section = "commander"
        elif "Sideboard" in categories:
            if not include_sideboard:
                continue
            section = "sideboard"
        elif "Maybeboard" in categories:
            if not include_maybeboard:
                continue
            section = "maybeboard"
        else:
            section = "mainboard"

        card = c.get("card") or {}
        oracle = card.get("oracleCard") or {}
        edition = card.get("edition") or {}
        prices = card.get("prices") or {}
        tcg_product_id = card.get("tcgProductId")

        # Archidekt's own price blob covers CK/Cardmarket/ManaPool too, but
        # only gives raw vendor product IDs for TCGPlayer (not CK/MP), so a
        # clickable link is only reliably buildable for TCGPlayer here. This
        # is just the fast-path fallback anyway -- "Get Accurate Prices"
        # (the local MTGJSON-based price index) works identically regardless
        # of source, since it only ever needs the card name.
        entries.append(
            CardEntry(
                name=oracle.get("name", ""),
                quantity=c.get("quantity", 1),
                type_line=" ".join((oracle.get("superTypes") or []) + (oracle.get("types") or [])),
                is_foil="foil" in (c.get("modifier") or "").lower(),
                section=section,
                prices={"usd": prices.get("tcg"), "usd_foil": prices.get("tcgfoil")},
                urls={
                    "tcgPlayerUrl": f"https://www.tcgplayer.com/product/{tcg_product_id}" if tcg_product_id else None,
                },
                scryfall_id=card.get("uid"),
                color_identity=[
                    _ARCHIDEKT_COLOR_LETTERS[name]
                    for name in (oracle.get("colorIdentity") or [])
                    if name in _ARCHIDEKT_COLOR_LETTERS
                ],
                set_name=edition.get("editionname") or "",
                set_code=(edition.get("editioncode") or "").upper(),
                collector_number=str(card.get("collectorNumber") or ""),
            )
        )
    return entries


# --------------------------------------------------------------------------
# Collection loading
# --------------------------------------------------------------------------

# Set types whose printings are collector pieces or odd formats, not the card most players would picture.
_FANCY_SET_TYPES = frozenset({"memorabilia", "box", "masterpiece", "funny", "token", "minigame", "vanguard", "promo", "planechase", "archenemy", "treasure_chest"})


def printing_quality(card: dict, set_obj: dict, exact_name: bool) -> tuple:
    """How good a card's printing is as THE picture of it (higher is better): the printing under the card's own name (not a
    double-faced card's face name that another card also answers to), then a regular set and size (not a Secret Lair, masterpiece, promo or oversized card), modern frame, plain black border,
    no promo / showcase treatment, available nonfoil, and finally the newest. Used to pick the one image
    shown for cards you do not own; "first one seen" picked 1993 Unlimited or 1999 Sixth Edition art for Sol Ring and the tutors."""
    promo_types = card.get("promoTypes") or []
    regular = (set_obj.get("type") or "") not in _FANCY_SET_TYPES and not card.get("isOversized") and not card.get("isFunny")
    return (
        bool(exact_name),
        regular,
        card.get("frameVersion") in ("2015", "future"),
        card.get("borderColor") == "black",
        not promo_types and not card.get("isPromo"),
        "nonfoil" in (card.get("finishes") or ["nonfoil"]),
        set_obj.get("releaseDate") or "",
    )


@lru_cache(maxsize=200_000)
def normalize_name(name: str) -> str:
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = name.replace("’", "'").replace("‘", "'")
    name = re.sub(r"\s+", " ", name).strip().lower()
    return name


def find_collection_candidates(directory: str) -> list[str]:
    directory = os.path.expanduser(directory)
    pattern = os.path.join(directory, "*.csv")
    candidates = [
        f for f in glob.glob(pattern)
        if os.path.basename(f).lower().startswith("manabox")
    ]
    candidates.sort(key=os.path.getmtime, reverse=True)
    return candidates


@dataclass
class OwnedPrinting:
    scryfall_id: str
    foil: bool
    etched: bool
    quantity: int
    set_code: str = ""
    collector_number: str = ""
    # One entry per export row of this printing: (copies, price paid per copy or None, date added "YYYY-MM-DD" or None).
    # ManaBox records these when you add a card; the price is whatever it shows as the purchase price (often the market price that day).
    lots: list = field(default_factory=list)
    # The full timestamp of the last time you added a copy of this printing ("" when the export has none). Same-day adds stay in order.
    added_at: str = ""


@dataclass
class OwnedCard:
    total: int = 0
    foil: int = 0
    nonfoil: int = 0
    printings: list[OwnedPrinting] = field(default_factory=list)


def load_collection(source) -> dict[str, OwnedCard]:
    """Returns normalized card name -> OwnedCard, aggregated across all printings.
    ManaBox exports `Foil` (normal/foil/etched/...) and `Scryfall ID` per row --
    the exact printing you own -- so owned cards can be valued by their real
    treatment (showcase, extended art, etched foil, ...) instead of whichever
    printing the Moxfield decklist happens to reference.

    `source` is a path (str) or an already-open text-mode file-like object
    (e.g. a Flask upload stream wrapped in io.TextIOWrapper), so this works
    both reading from disk and from an in-memory upload."""
    owned: dict[str, OwnedCard] = {}

    def _read(f):
        reader = csv.DictReader(f)
        if "Name" not in (reader.fieldnames or []):
            raise ValueError(
                f"Doesn't look like a ManaBox export (no 'Name' column found). "
                f"Columns seen: {reader.fieldnames}"
            )
        for row in reader:
            name = normalize_name(row.get("Name", ""))
            if not name:
                continue
            try:
                qty = int(float(row.get("Quantity", "1") or "1"))
            except ValueError:
                qty = 1

            finish = (row.get("Foil") or "normal").strip().lower()
            is_foil = finish != "normal"
            is_etched = "etch" in finish

            card = owned.setdefault(name, OwnedCard())
            card.total += qty
            if is_foil:
                card.foil += qty
            else:
                card.nonfoil += qty

            scryfall_id = (row.get("Scryfall ID") or "").strip()
            try:
                paid = float((row.get("Purchase price") or "").strip() or 0)
            except ValueError:
                paid = 0.0
            if (row.get("Purchase price currency") or "USD").strip().upper() != "USD":
                paid = 0.0  # never mix another currency into dollar figures
            stamp = (row.get("Added") or "").strip()
            added = stamp[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp[:10]) else None
            lot = (qty, round(paid, 2) if paid > 0 else None, added)
            if scryfall_id:
                for p in card.printings:
                    if p.scryfall_id == scryfall_id and p.foil == is_foil and p.etched == is_etched:
                        p.quantity += qty
                        p.lots.append(lot)
                        if added:
                            p.added_at = max(p.added_at, stamp)
                        break
                else:
                    card.printings.append(OwnedPrinting(
                        scryfall_id, is_foil, is_etched, qty,
                        set_code=(row.get("Set code") or "").strip(),
                        collector_number=(row.get("Collector number") or "").strip(),
                        lots=[lot],
                        added_at=stamp if added else "",
                    ))

    if isinstance(source, (str, os.PathLike)):
        with open(source, newline="", encoding="utf-8-sig") as f:
            _read(f)
    else:
        _read(source)
    return owned


def load_overrides(deck_id: str, directory: str) -> tuple[dict[str, int], str | None]:
    """Looks for a previously-saved overrides file for this deck (from the HTML
    report's "Save Overrides" button, CLI mode) in `directory`, e.g. a browser
    download of `{deck_id}_overrides.json`. Picks the most recently modified
    match if there are several (browsers suffix repeat downloads with " (1)",
    etc). Returns (reserved_by_normalized_name, path_used) -- empty dict if
    none found. (The Flask app has its own server-side project store instead
    of this file-scanning approach -- see app.py.)"""
    directory = os.path.expanduser(directory)
    candidates = glob.glob(os.path.join(directory, f"*{deck_id}*overrides*.json"))
    if not candidates:
        return {}, None
    candidates.sort(key=os.path.getmtime, reverse=True)
    path = candidates[0]
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        reserved = data.get("reserved") or {}
        return {str(k): int(v) for k, v in reserved.items()}, path
    except (OSError, ValueError, TypeError):
        return {}, None


# --------------------------------------------------------------------------
# Exact-printing pricing via Scryfall (for cards you already own)
# --------------------------------------------------------------------------

SCRYFALL_CARD_API = "https://api.scryfall.com/cards/{scryfall_id}"
SCRYFALL_BULK_DATA_API = "https://api.scryfall.com/bulk-data"


def _scryfall_bulk_download_url(bulk_type: str) -> str | None:
    """Looks up the current JSONL download URL for a Scryfall bulk-data file
    type (e.g. "oracle_tags") -- these URLs are timestamped and regenerated
    whenever Scryfall rebuilds the file, so they can't be hardcoded. Returns
    None on any failure (network, unexpected response shape, type not
    found) -- callers should treat that as "this optional data isn't
    available right now", not a hard error."""
    try:
        req = urllib.request.Request(
            SCRYFALL_BULK_DATA_API,
            headers={"User-Agent": "brewlist/1.0 (personal use)", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for entry in data.get("data") or []:
            if entry.get("type") == bulk_type:
                return entry.get("jsonl_download_uri")
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, ValueError, OSError):
        pass
    return None


def fetch_scryfall_prices_by_id(scryfall_ids: set[str], on_progress=None) -> dict[str, dict]:
    """Fetch current USD prices for specific printings (by Scryfall card ID),
    live from Scryfall's API, one request per unique ID. This is now only
    the rare fallback build_comparison uses for a scryfall_id missing from
    the local MTGJSON-derived index (see scryfall_prices_in_index) -- e.g. a
    printing released after the index's last weekly refresh. Returns
    {scryfall_id: prices_dict}; failed lookups map to {}.

    `on_progress`, if given, is called as on_progress(done, total) after each
    lookup -- callers can use this to drive a spinner/log line without this
    module needing to know about rich, Flask, or any other UI."""
    cache: dict[str, dict] = {}
    ids = sorted(scryfall_ids)
    if not ids:
        return cache

    for i, scryfall_id in enumerate(ids, 1):
        req = urllib.request.Request(
            SCRYFALL_CARD_API.format(scryfall_id=scryfall_id),
            headers={
                "User-Agent": "moxfield-vs-collection-script/1.0 (personal use)",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cache[scryfall_id] = data.get("prices") or {}
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
            cache[scryfall_id] = {}
        if on_progress:
            on_progress(i, len(ids))
        time.sleep(0.075)
    return cache


# --------------------------------------------------------------------------
# Cheapest-printing baseline pricing -- a local index built from MTGJSON's
# public bulk data (AllPrintings for card identity + official purchase
# links, AllPrices for 90 days of retail price history), reduced to the
# cheapest paper nonfoil/foil price at each of TCGPlayer, Card Kingdom, and
# ManaPool per unique card name, plus a 7-day price-trend indicator computed
# from that same history. This replaced an earlier per-card live-search
# implementation: with ~90 unique names in a typical deck, live searches
# routinely tripped Scryfall's rate limiter. A combined ~325MB download
# refreshed on a schedule (see PRICE_INDEX_MAX_AGE_DAYS) has no such risk
# and, once warm, resolves every card in a deck instantly with zero network
# calls. (An earlier version of this used Scryfall's own bulk data instead --
# smaller at ~75MB, but Scryfall only tracks TCGPlayer/Cardmarket prices, so
# it couldn't show Card Kingdom or ManaPool.)
#
# TCGPlayer and Card Kingdom links are MTGJSON's own official affiliate
# redirect links (purchaseUrls), guaranteed to resolve to the exact product.
# ManaPool isn't in that data, so its link is instead constructed from the
# (verified) https://manapool.com/card/<set>/<number>/<slug> pattern --
# best-effort, unlike the other two.
# --------------------------------------------------------------------------

MTGJSON_ALL_PRINTINGS_URL = "https://mtgjson.com/api/v5/AllPrintings.json.gz"
# 90 days of daily price history per printing (not just today's price) --
# used both for the current price and for the price-trend indicator (see
# _trend_price), since the trend needs a real reference point in the past,
# not just an artifact of how recently the index happened to last refresh.
MTGJSON_ALL_PRICES_URL = "https://mtgjson.com/api/v5/AllPrices.json.gz"
PRICE_TREND_LOOKBACK_DAYS = 7

# Budget-alternative suggestions (see _compute_budget_alternatives) use
# Scryfall's Oracle Tags -- community-curated functional tags like "mana
# rock" or "ramp", NOT anything LLM-generated. A tag's own taggings count
# is used as a rough specificity filter: too rare isn't useful (barely any
# alternatives to suggest), too common (e.g. "activated ability", "spot
# removal") is too broad a bucket to mean much.
BUDGET_ALT_MIN_TAG_COUNT = 5
BUDGET_ALT_MAX_TAG_COUNT = 1200
BUDGET_ALT_MAX_RESULTS = 3
# Missing cards cheaper than this don't get alternative suggestions shown
# -- not worth the UI noise for a $8 card.
BUDGET_ALT_MIN_PRICE = 20.0
# Tags that describe a rules mechanic, a flavor/community quirk, or print
# metadata rather than a deck-building *role* -- e.g. Mana Crypt is tagged
# both "mana rock" (its actual function) and "coin flip" (an incidental
# drawback clause with fewer total taggings, which the raw specificity
# filter alone would have wrongly preferred). Found by testing real chase
# cards (Mana Crypt, Swords to Plowshares, Demonic Tutor, Gaea's Cradle,
# Wasteland, The Tabernacle at Pendrell Vale) and checking what tag got
# picked -- not guessed. Tags with "cycle" anywhere in the label (print-
# cycle metadata, e.g. "cycle-usg-legendary-land", "supercycle-legendary-land")
# are excluded by substring match, not listed here.
BUDGET_ALT_EXCLUDED_TAGS = {
    "coin flip", "drawback", "doesn't untap", "burn-you",
    "activated ability", "triggered ability",
    "single target instant/sorcery", "meme", "bible reference", "namesake spell",
    "full refund", "creature count matters",
}
# Whole administrative branches of Scryfall's tag hierarchy to exclude (see
# _compute_budget_alt_groups, which walks every tag's full ancestor set --
# a tag can have more than one parent -- to check membership). Found after
# Mana Drain (a counterspell) got matched with Dark Ritual via its
# "interrupt" tag ("This spell was an interrupt before Sixth Edition Rules
# introduced the stack" -- a pre-6E rules-template classification, not a
# functional role); a deliberate sweep of the full tag set for similar
# "deprecated"/"obsolete" language turned up a sibling branch
# ("deprecated mechanics", 17 tags like "old lifelink"/"deprecated p/t
# counter") and a third ("type errata", creature-type correction metadata
# like "type errata hound") that would have had the exact same problem.
# Tags that are about a card's NAME, ART, FRAME or JOKE, not what it does (found by reading a random sample of real alternatives:
# Lu Su, Wu Advisor was matched with Defective Detective through "rhyming name"; Ydwen Efreet with Atog through "anagram").
# Applied when a report is built, so it works on the saved index, and added to the excluded tags above for the next rebuild.
BUDGET_ALT_META_TAGS = {
    "rhyming name", "punny name", "real life animal name", "three-letter name", "anagram", "game name", "magic term name",
    "doctor who episode name", "shares name with a format", "shares name with a set", "eponymous", "misnomer", "vanity card",
    "art matters", "card style matters", "border color matters", "sleeves matter", "set matters", "format matters", "legacy",
    "un-color", "change name", "inscryption achievement", "exo-storyline-in-cards", "planechase mechanic", "start of game",
    "rules nightmare", "you matter", "virtual legendary", "legendary team-up", "untracked indefinite effect",
    "functional reminder counter", "type errata",
}
BUDGET_ALT_EXCLUDED_TAGS |= BUDGET_ALT_META_TAGS
BUDGET_ALT_EXCLUDED_BRANCHES = {"deprecated card types", "deprecated mechanics", "type errata"}
# A short, evidence-checked list of unambiguous "this is the card's actual
# deck-building role" tags -- checked before the generic has-parent/fewest-
# taggings heuristic below, since that heuristic alone still isn't reliable
# enough: Mana Drain also carries "ritual" (67 taggings, has a parent) for
# its delayed bonus-mana clause, which beats its real "counterspell" tag
# (97 taggings) on count alone even after excluding "interrupt". Every
# label here was confirmed to actually exist in Scryfall's tag set before
# adding it, not guessed.
BUDGET_ALT_PREFERRED_TAGS = {
    "counterspell", "counterspell-soft", "protection", "recursion", "mana rock",
    "ramp", "removal-exile", "spot removal", "tutor-card", "tutor-to-hand",
    "discard", "fog", "extra turn", "sweeper", "pure draw", "draw",
}

# The project folder (the one holding app.py, data/ and static/): this module lives one level down, in brewlist/.
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CORE_DIR = PROJECT_DIR
PRICE_INDEX_PATH = os.path.join(_CORE_DIR, "data", "price_index.json")
STORE_PREFS_PATH = os.path.join(_CORE_DIR, "data", "store_prefs.json")
PRICE_INDEX_MAX_AGE_DAYS = 7
# Bumped whenever the on-disk shape of the index changes (e.g. the Scryfall ->
# MTGJSON switch, which changed "nonfoil"/"foil" from a single [price, url]
# to a list of [store, price, url]; or the AllPricesToday -> AllPrices switch,
# which added "nonfoil_trend"/"foil_trend") so a stale on-disk file from an
# older version of this code is treated as needing a rebuild rather than
# silently missing data or crashing. Also bumped for budget-alt tag-
# selection logic fixes with no shape change (v11: BUDGET_ALT_PREFERRED_TAGS;
# v12: BUDGET_ALT_EXCLUDED_BRANCHES), since this is the only lever available
# to force an immediate rebuild rather than waiting up to
# PRICE_INDEX_MAX_AGE_DAYS for stale picks to self-heal. v13: added the
# "gameplay" field (type line, mana cost/CMC, color identity, oracle text,
# full legalities dict) for the deck builder (deck_builder.py). v15: added
# the "sets" field (set name + release date per set code) for the deck
# builder's Set Selection filter. v16: added "card_count" (baseSetSize) to
# each "sets" entry, for "N / M owned" in the Set filter popups. v20: added
# "edhrec_rank" to each "gameplay" entry (Suggest's no-signal tiebreak). v21:
# added "tokens" (cheapest paper price per store for each token, keyed by
# Scryfall oracle id) for the Tokens panel's store links.
PRICE_INDEX_FORMAT_VERSION = 21


# --------------------------------------------------------------------------
# Self-update -- a plain `git pull`, run via subprocess (never a shell
# string or an OS-specific script) so it behaves identically on macOS,
# Windows, and Linux as long as git is on PATH. Requires the repo to have
# been `git clone`d (not downloaded as a ZIP) and be public so a plain
# `git pull` needs no credentials -- see README.
# --------------------------------------------------------------------------

def update_from_git(path: str = _CORE_DIR) -> dict:
    """Pulls the latest code from the repo `path` is inside (defaults to
    this module's own directory). Returns {"ok", "updated", "message"}:

    - ok=False: git isn't installed, this isn't a git checkout, or the pull
      itself failed (e.g. local edits conflict with the update) -- "message"
      explains why, safe to show directly to the user.
    - ok=True, updated=False: already on the latest version.
    - ok=True, updated=True: pulled new commits -- the running process is
      still the old code (Python doesn't hot-reload already-imported
      modules), so the app needs restarting to actually use them.
    """
    if not os.path.isdir(os.path.join(path, ".git")):
        if os.environ.get("BREWLIST_DOCKER"):
            # .dockerignore deliberately excludes .git from the image (see
            # its own comment), so this branch always triggers in Docker --
            # the generic "you downloaded a ZIP" message below would be
            # actively wrong here (a Docker user did run git clone), so a
            # Docker-specific message with the actual fix is worth this
            # one extra check.
            return {
                "ok": False, "updated": False,
                "message": "Running in Docker -- update from the host instead: 'git pull' in the "
                           "cloned repo folder, then 'docker compose up -d --build'.",
            }
        return {
            "ok": False, "updated": False,
            "message": "This doesn't look like a git checkout -- if you downloaded a ZIP instead of "
                       "running 'git clone', re-install with git to enable updates.",
        }
    try:
        result = subprocess.run(
            ["git", "pull", "--ff-only"],
            cwd=path, capture_output=True, text=True, errors="replace", timeout=30,
        )
    except FileNotFoundError:
        return {"ok": False, "updated": False, "message": "git isn't installed (or isn't on your PATH) -- install it to enable updates."}
    except subprocess.TimeoutExpired:
        return {"ok": False, "updated": False, "message": "Timed out reaching GitHub -- check your connection and try again."}

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "git pull failed").strip()
        return {"ok": False, "updated": False, "message": detail}

    output = (result.stdout or "").strip()
    updated = "up to date" not in output.lower()
    message = "Updated! Restart Brewlist to use the new version." if updated else "Already up to date."
    return {"ok": True, "updated": updated, "message": message}


def load_store_prefs(path: str = STORE_PREFS_PATH) -> list[str]:
    """Which stores (see STORE_LABELS) to show pricing from, saved from the
    web app's initial screen. Defaults to every store if nothing's been
    saved yet, the file is unreadable, or the saved list is empty/invalid --
    this is a preference, not something that should ever silently hide all
    pricing."""
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f).get("stores")
        selected = [s for s in PICKABLE_STORE_LABELS if s in (saved or [])]
        if selected:
            return selected
    except (OSError, ValueError):
        pass
    return list(STORE_LABELS)


def save_store_prefs(stores: list[str], path: str = STORE_PREFS_PATH) -> None:
    """Persists which stores to show pricing from -- see load_store_prefs."""
    selected = [s for s in PICKABLE_STORE_LABELS if s in stores]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"stores": selected}, f)


_price_stores_cache: dict = {}


def active_price_stores(path: str = STORE_PREFS_PATH) -> list[str]:
    """The USD stores whose prices count everywhere outside the Compare report's own picker (builder suggestions, Commander
    research, Matchups pills, Collection insights): the saved store preference, minus Cardmarket (EUR, never mixed into
    dollar prices). If the preference holds no USD store (only Cardmarket), all USD stores count rather than hiding every
    price. Re-read only when the preference file changes."""
    try:
        stamp = os.path.getmtime(path)
    except OSError:
        stamp = None
    if _price_stores_cache.get("stamp") != stamp or _price_stores_cache.get("path") != path:
        usd = [s for s in load_store_prefs(path) if s in STORE_LABELS]
        _price_stores_cache.update(stamp=stamp, path=path, stores=usd or list(STORE_LABELS))
    return _price_stores_cache["stores"]


def store_offers(offers: list | None) -> list:
    """The [store_label, price, url] offers from the stores the user picked (active_price_stores), cheapest first."""
    stores = active_price_stores()
    return sorted((o for o in offers or [] if o and o[0] in stores and o[1] is not None), key=lambda o: o[1])


def buy_links(entry: dict | None) -> list[dict]:
    """A card to buy as store pills (tokens_ui's tokenPills): one for each store picked in Settings that lists it, cheapest
    first, each the store's cheapest listed printing. `entry` is the card's prices_data_in_index() entry."""
    offers = store_offers((entry or {}).get("nonfoil")) or store_offers((entry or {}).get("foil"))
    return [{"label": store, "price": price, "url": url, "exact": True, "tip": f"{store}: its cheapest listed printing"}
            for store, price, url in offers]


def best_offer(entry: dict | None, finish: str = "nonfoil"):
    """The cheapest [store_label, price, url] in a price-index entry's `finish` list among the stores the user picked
    (active_price_stores), or None when none of those stores lists the card."""
    offers = store_offers((entry or {}).get(finish))
    return offers[0] if offers else None


def pictured_offer(print_info: dict | None):
    """The cheapest [store_label, price, url] among the stores the user picked for the printing in a card's PICTURE (the card
    database's gameplay[name]["print"], see printing_quality), or None when none of those stores lists that printing. Unlike
    best_offer, which takes the cheapest printing of any set, this prices and links the exact printing being shown."""
    offers = store_offers((print_info or {}).get("offers"))
    return offers[0] if offers else None


def price_index_built_at(path: str = PRICE_INDEX_PATH) -> datetime.datetime | None:
    """The local price index's build timestamp (UTC), or None if it doesn't
    exist or can't be read.

    Deliberately does NOT json.load() the whole file -- this is called on
    every Setup-page load just to show one timestamp, and the index is
    ~70MB+ (real bug, user-reported: the Setup page taking longer than
    the browser-auto-open poll's own 0.5s timeout to render caused it to
    keep retrying for the full 15s and then give up, purely from this one
    full-file parse). "built_at" is always the 2nd key written by
    rebuild_price_index() (right after "format_version", well before the
    huge "prices"/"gameplay" blobs), so a small raw prefix read + regex
    finds it without touching the rest of the file at all -- falls back
    to a real (slow) full parse only if that ever doesn't match, e.g. a
    hand-edited or differently-ordered file."""
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            prefix = f.read(2048)
        m = re.search(r'"built_at"\s*:\s*"([^"]+)"', prefix)
        if m:
            return datetime.datetime.fromisoformat(m.group(1))
        with open(path, encoding="utf-8") as f:
            built_at = json.load(f).get("built_at")
        return datetime.datetime.fromisoformat(built_at)
    except (OSError, ValueError, TypeError):
        return None


def price_index_age_days(path: str = PRICE_INDEX_PATH) -> float | None:
    """Age of the local price index in days, or None if it doesn't exist or
    can't be read (treated the same as "needs a rebuild" by callers)."""
    built = price_index_built_at(path)
    if built is None:
        return None
    return (datetime.datetime.now(datetime.timezone.utc) - built).total_seconds() / 86400


def _content_length(url: str) -> int:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "brewlist/1.0 (personal use)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return int(resp.headers.get("Content-Length") or 0)
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError):
        return 0


def _download_to_file(url: str, tmp_path: str, on_progress, offset: int, total_bytes: int) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "brewlist/1.0 (personal use)"})
    with urllib.request.urlopen(req, timeout=180) as resp, open(tmp_path, "wb") as out:
        downloaded = 0
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)
            downloaded += len(chunk)
            if on_progress:
                on_progress(offset + downloaded, total_bytes)


def _slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[’']", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def _trend_price(date_prices: dict, lookback_days: int = PRICE_TREND_LOOKBACK_DAYS) -> tuple[float | None, float | None]:
    """Given a {date_str: price} dict (a single store/finish's history),
    returns (current_price, reference_price) where reference_price is the
    price from the closest available date at least `lookback_days` before
    the most recent one -- None if there's no date that far back yet (e.g.
    a card printed within the lookback window)."""
    if not date_prices:
        return None, None
    dates = sorted(date_prices)
    current = date_prices[dates[-1]]
    target = datetime.date.fromisoformat(dates[-1]) - datetime.timedelta(days=lookback_days)
    reference = None
    for d in dates:
        if datetime.date.fromisoformat(d) <= target:
            reference = date_prices[d]
        else:
            break
    return current, reference


def _latest_price(date_prices: dict) -> float | None:
    """Given a {date_str: price} dict, returns just the most recent price."""
    if not date_prices:
        return None
    return date_prices[max(date_prices)]


def _compute_budget_alt_groups(
    oracle_id_by_name: dict[str, str], display_name_by_name: dict[str, str],
    is_land_by_name: dict[str, bool], scryfall_id_by_name: dict[str, str], tags_gz_path: str,
) -> dict[str, dict]:
    """Precomputes "which cards share a functional role" groups, using
    Scryfall's Oracle Tags bulk file (community-curated functional tags
    like "mana rock" or "ramp" -- see BUDGET_ALT_* above). Grouping only --
    no pricing or ownership here, since which alternatives are actually
    cheap or already-owned depends on a specific price index snapshot and a
    specific user's collection, both only available later in
    build_comparison. This is just "what else does the same thing."

    For each card, picks one tag to represent its role: among its tags that
    aren't excluded (BUDGET_ALT_EXCLUDED_TAGS / "cycle" anywhere in the label) and whose
    total taggings count falls in [MIN, MAX]_TAG_COUNT, tags that have a
    parent in Scryfall's tag hierarchy (e.g. "mana rock" under "ramp") are
    preferred over root-level tags, ties broken by fewest total taggings
    (more specific). This matters: raw specificity alone picks wrong --
    Mana Crypt's "coin flip" tag (an incidental drawback clause) has fewer
    total taggings than its actual "mana rock" tag, so the parent-first
    preference is what keeps the pick meaningful.

    Returns {} if the tags file can't be read -- this is a nice-to-have,
    never worth failing the whole index build over.

    Returns {"tag_by_name": {name: tag_id}, "tag_labels": {tag_id: label},
    "groups": {tag_id: [[name, display_name, is_land, scryfall_id], ...]}}
    -- "groups" only includes tag_ids that at least one card actually
    picked (via tag_by_name), not every tag in the file. is_land lets
    build_comparison restrict a land's suggested alternatives to other
    lands -- a creature or spell sharing an oracle tag with a utility land
    isn't a drop-in
    replacement for it in the mana base. scryfall_id is just for a
    hover-preview image (see scryfall_image_url) -- any printing works, so
    it's not tied to a specific one.
    """
    try:
        name_by_oracle_id: dict[str, str] = {}
        for nm, oid in oracle_id_by_name.items():
            name_by_oracle_id.setdefault(oid, nm)

        # Two passes: first collect every oracle tag's raw metadata (need the
        # full set to walk parent_ids, including tags that turn out
        # excluded), then build the filtered structures actually used below.
        all_tags_by_id: dict[str, dict] = {}
        with gzip.open(tags_gz_path, "rt", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                tag = json.loads(line)
                if tag.get("type") == "oracle":
                    all_tags_by_id[tag["id"]] = tag

        # Whole administrative branches to exclude, not just individual
        # labels -- e.g. "deprecated mechanics" alone has 17 children like
        # "old lifelink"/"deprecated p/t counter" that describe how old
        # card templating worked, not what a card does today. Found by
        # deliberately searching the full tag set for "deprecated"/
        # "obsolete" after the "interrupt" bug (see BUDGET_ALT_EXCLUDED_TAGS)
        # turned out to be one card type branch among several similar ones.
        # A tag can have more than one parent_id, so this walks the full
        # ancestor set, not just a single chain.
        branch_root_ids = {
            tid for tid, t in all_tags_by_id.items()
            if (t.get("label") or "") in BUDGET_ALT_EXCLUDED_BRANCHES
        }
        branch_memo: dict[str, bool] = {}

        def _under_excluded_branch(tag_id: str) -> bool:
            if tag_id in branch_memo:
                return branch_memo[tag_id]
            branch_memo[tag_id] = False  # cycle guard while this id is in progress
            tag = all_tags_by_id.get(tag_id)
            result = False
            if tag:
                for pid in (tag.get("parent_ids") or []):
                    if pid in branch_root_ids or _under_excluded_branch(pid):
                        result = True
                        break
            branch_memo[tag_id] = result
            return result

        taggings_by_tag: dict[str, list[str]] = {}  # tag_id -> [oracle_id, ...]
        tag_labels: dict[str, str] = {}
        tag_has_parent: dict[str, bool] = {}
        for tag_id, tag in all_tags_by_id.items():
            label = tag.get("label") or tag_id
            if label in BUDGET_ALT_EXCLUDED_TAGS or "cycle" in label or _under_excluded_branch(tag_id):
                continue
            oids = [t["oracle_id"] for t in (tag.get("taggings") or []) if t.get("oracle_id")]
            if oids:
                taggings_by_tag[tag_id] = oids
                tag_labels[tag_id] = label
                tag_has_parent[tag_id] = bool(tag.get("parent_ids"))

        tags_by_oracle_id: dict[str, list[tuple[str, int]]] = {}
        for tag_id, oids in taggings_by_tag.items():
            count = len(oids)
            for oid in oids:
                tags_by_oracle_id.setdefault(oid, []).append((tag_id, count))

        tag_by_name: dict[str, str] = {}
        for nm, oid in oracle_id_by_name.items():
            candidate_tags = [
                (tag_id, count) for tag_id, count in tags_by_oracle_id.get(oid, [])
                if BUDGET_ALT_MIN_TAG_COUNT <= count <= BUDGET_ALT_MAX_TAG_COUNT
            ]
            if not candidate_tags:
                continue
            # Prefer a known-unambiguous role tag (BUDGET_ALT_PREFERRED_TAGS)
            # first; then a tag with a parent (a specific sub-category, e.g.
            # "mana rock") over a root-level tag; within each tier, prefer
            # the fewest total taggings (more specific/useful).
            tag_id, _count = min(
                candidate_tags,
                key=lambda t: (tag_labels[t[0]] not in BUDGET_ALT_PREFERRED_TAGS, not tag_has_parent[t[0]], t[1]),
            )
            tag_by_name[nm] = tag_id

        needed_tag_ids = set(tag_by_name.values())
        groups: dict[str, list[list]] = {}
        for tag_id in needed_tag_ids:
            seen = set()
            members = []
            for oid in taggings_by_tag.get(tag_id, []):
                nm = name_by_oracle_id.get(oid)
                if nm and nm not in seen:
                    seen.add(nm)
                    members.append([
                        nm, display_name_by_name.get(nm, nm), is_land_by_name.get(nm, False),
                        scryfall_id_by_name.get(nm),
                    ])
            if members:
                groups[tag_id] = members

        return {"tag_by_name": tag_by_name, "tag_labels": tag_labels, "groups": groups}
    except (OSError, ValueError, KeyError, gzip.BadGzipFile):
        return {}


# Commander Spellbook marks a card as mass land denial or an extra turn when it carries this Scryfall tag, or one below it
_BRACKET_FLAG_TAGS = {"massLandDenial": "mass-land-denial", "extraTurn": "extra-turn"}


def _bracket_flag_names(oracle_id_by_name: dict[str, str], tags_gz_path: str) -> dict | None:
    """{"massLandDenial": [normalized names], "extraTurn": [...]} from Scryfall's tag file, or None when it can't be read
    or either tag isn't in it (better to ask Spellbook than to decide no card is flagged)."""
    try:
        with gzip.open(tags_gz_path, "rt", encoding="utf-8") as f:
            tags = {t["id"]: t for t in (json.loads(line) for line in f if line.strip()) if t.get("type") == "oracle"}
        out = {}
        for flag, slug in _BRACKET_FLAG_TAGS.items():
            roots = {i for i, t in tags.items() if slug in
                     (str(w).lower().replace(" ", "-") for w in (t.get("slug"), t.get("label"), *(t.get("aliases") or [])) if w)}
            if not roots:
                return None
            below = set(roots)
            while True:  # every tag beneath, however deep
                more = {i for i, t in tags.items() if i not in below and below & set(t.get("parent_ids") or [])}
                if not more:
                    break
                below |= more
            ids = {x["oracle_id"] for i in below for x in tags[i].get("taggings") or [] if x.get("oracle_id")}
            out[flag] = sorted(name for name, oracle_id in oracle_id_by_name.items() if oracle_id in ids)
        return out
    except (OSError, ValueError, KeyError, TypeError, gzip.BadGzipFile):
        return None


def bracket_flags_in_index(path: str = PRICE_INDEX_PATH) -> dict | None:
    """The flagged card names (see _bracket_flag_names), or None for a database built without them."""
    return _hot_index_section("bracket_flags", path) or None


def rebuild_price_index(path: str = PRICE_INDEX_PATH, on_progress=None) -> dict[str, dict]:
    """Downloads MTGJSON's AllPrintings + AllPrices (90-day history) bulk
    data and reduces them to {normalized_name: {"nonfoil": [[store, price,
    url], ...] sorted cheapest first, "foil": [...], "nonfoil_trend": {store:
    pct_change, ...}, "foil_trend": {...}}}, writing the result to `path`.
    Double-faced/split cards are indexed under both their combined name and
    their front-face name, since decklists typically reference only the
    front face.

    The price-trend percentages compare each store's current price for
    whichever printing ends up cheapest against its own price from
    PRICE_TREND_LOOKBACK_DAYS ago -- omitted for a store/finish without that
    much history yet (e.g. a card printed within the lookback window).

    `on_progress(bytes_done, bytes_total, stage=None)`, if given, reports
    combined byte progress across both downloads (stage=None), then two
    more best-effort stage markers with no byte counts: "processing" once
    both downloads finish and the (multi-second, CPU-bound) JSON parsing
    and per-card indexing starts, and "tags" once that's done and the
    separate Oracle Tags download/processing begins.

    Raises ValueError on any network failure (nothing is written in that
    case, so a prior index -- if any -- is left untouched)."""
    printings_size = _content_length(MTGJSON_ALL_PRINTINGS_URL)
    prices_size = _content_length(MTGJSON_ALL_PRICES_URL)
    total_bytes = printings_size + prices_size

    os.makedirs(os.path.dirname(path), exist_ok=True)
    printings_tmp = path + ".printings.download"
    prices_tmp = path + ".prices.download"
    try:
        _download_to_file(MTGJSON_ALL_PRINTINGS_URL, printings_tmp, on_progress, 0, total_bytes)
        _download_to_file(MTGJSON_ALL_PRICES_URL, prices_tmp, on_progress, printings_size, total_bytes)
    except (urllib.error.URLError, urllib.error.HTTPError) as e:
        for p in (printings_tmp, prices_tmp):
            if os.path.exists(p):
                os.remove(p)
        raise ValueError(f"Could not download MTGJSON's price data: {e}")

    if on_progress:
        on_progress(0, 0, "processing")

    try:
        with gzip.open(prices_tmp, "rt", encoding="utf-8") as f:
            prices_by_uuid = (json.load(f) or {}).get("data") or {}
        with gzip.open(printings_tmp, "rt", encoding="utf-8") as f:
            all_printings = (json.load(f) or {}).get("data") or {}

        # json.load() above (gzip decompression + full JSON parse of both
        # files) is a single blocking call with no way to report progress
        # through it -- but the per-card loop just below is the bulk of
        # "processing"'s actual wall-clock time (100k+ cards, real per-card
        # work), and *is* instrumentable: count the total up front (cheap,
        # all_printings is already fully in memory) and report every 2000
        # cards, so "Processing downloaded card data..." isn't a silent
        # multi-second black box.
        total_cards = sum(len(set_obj.get("cards", [])) for set_obj in all_printings.values())
        cards_seen = 0

        # The daily price series of the printings you own are kept (price_history.py) -- the index itself only keeps today's price.
        from . import price_history as _price_history
        history_dir = os.path.dirname(os.path.abspath(path))
        history_ids = _price_history.owned_scryfall_ids(history_dir)
        history_found: dict = {}

        working: dict[str, dict] = {}
        token_prices: dict[str, dict] = {}
        # Cards on WotC's official Commander "Game Changers" list, by name --
        # tracked unconditionally for every paper card (not just ones with
        # price data), since bracket-level info shouldn't depend on whether
        # a printing happened to be priced.
        game_changers: set[str] = set()
        # Commander-legality per name (Legal/Banned/Restricted/etc, straight
        # from MTGJSON) -- legality is a name-level fact for essentially all
        # real cards, so whichever printing we see last for a name is fine;
        # also tracked unconditionally, same reasoning as Game Changers.
        commander_legality: dict[str, str] = {}
        # Exact-printing USD prices keyed by Scryfall ID (TCGPlayer-sourced,
        # same fields Scryfall's own /cards/<id> used to provide) -- this is
        # what lets owned-card pricing (matching your ManaBox collection's
        # recorded Scryfall ID to the exact printing you hold) be a local
        # lookup instead of a live per-card Scryfall API call.
        by_scryfall_id: dict[str, dict] = {}
        # Scryfall oracle_id per name -- MTGJSON already carries this in
        # identifiers.scryfallOracleId, so no extra download is needed just
        # to get it. Used to cross-reference against Scryfall's Oracle Tags
        # for budget-alternative suggestions (see _compute_budget_alt_groups).
        oracle_id_by_name: dict[str, str] = {}
        # Proper-cased display name per normalized name -- the index itself
        # is keyed by normalize_name() (lowercased), which is right for
        # lookups but wrong to show a user directly (see the same fix
        # elsewhere for e.name vs normalized keys).
        display_name_by_name: dict[str, str] = {}
        # Whether a name is a Land -- budget-alternative suggestions for a
        # land should only ever suggest other lands (a creature or spell
        # that shares an oracle tag with a utility land isn't actually a
        # drop-in replacement for it in the mana base). See
        # _compute_budget_alt_groups / the is_land filter in build_comparison.
        is_land_by_name: dict[str, bool] = {}
        # One representative printing's Scryfall ID per name -- just for a
        # hover-preview image on budget-alternative suggestions (see
        # scryfall_image_url), so it doesn't matter which printing; first
        # one seen wins, same as display_name_by_name.
        scryfall_id_by_name: dict[str, str] = {}
        best_print: dict[str, tuple] = {}  # name -> (printing_quality, scryfall id, SET, number): the printing shown as the card's picture
        best_print_offers: dict[str, list] = {}  # name -> that printing's own nonfoil offers [store, price, url], once seen
        # Gameplay data (type line, mana cost/CMC, color identity, oracle
        # text, and every format's legality, not just Commander's) per
        # name -- name-level facts, first printing seen wins, same
        # reasoning as display_name_by_name. Not used by the compare flow
        # at all; exists so the deck builder (see deck_builder.py) can
        # browse/filter the owned collection by color/type/curve and
        # check legality without a live Scryfall call per card, reusing
        # this same AllPrintings download instead of a second one.
        gameplay_by_name: dict[str, dict] = {}
        # Set name + release date per set code (from AllPrintings' own set-
        # level fields, not per-card) -- lets the deck builder's Set
        # Selection filter list the user's owned sets sorted chronologically
        # without a separate Scryfall /sets call. Every set is recorded
        # (not just ones with owned cards), same "unconditional, name/code-
        # level fact" reasoning as game_changers/commander_legality above --
        # cheap to keep all of them, and load_collection() alone can't tell
        # us which set codes the user owns without this data.
        # Names of single-faced cards. A face of a double-faced card that shares one of these names is a DIFFERENT card (Emeritus of
        # Woe // Demonic Tutor is not Demonic Tutor), so it must not feed prices, links or pictures into that name: it used to, and
        # 22 cards (Demonic Tutor, Swords to Plowshares, Ancestral Recall, Brainstorm, Reanimate...) linked to, and took the price of, the newer card.
        standalone_names = {normalize_name(c.get("name") or "") for so in all_printings.values() for c in so.get("cards", [])
                            if " // " not in (c.get("name") or "") and "paper" in (c.get("availability") or []) and c.get("borderColor") != "gold"}
        standalone_names.discard("")
        sets_by_code: dict[str, dict] = {}
        for set_code, set_obj in all_printings.items():
            sets_by_code[set_code.upper()] = {
                "name": set_obj.get("name") or set_code,
                "release_date": set_obj.get("releaseDate") or "",
                # The set's own baseSetSize -- the "how many cards are in
                # this set" figure a player would actually recognize (e.g.
                # Modern Horizons 3 is 303). Deliberately not len(cards) or
                # totalSetSize: both run higher than baseSetSize for sets
                # with a bonus sheet (MH3: baseSetSize 303 vs totalSetSize
                # 524 vs 564 card objects -- the gap is "The List"-style
                # reprints and extra art-variant objects, not real new
                # cards in the set), which would make "N / M owned" read
                # as a much larger, less meaningful denominator.
                "card_count": set_obj.get("baseSetSize") or len(set_obj.get("cards", [])),
            }
            for card in set_obj.get("cards", []):
                cards_seen += 1
                if on_progress and cards_seen % 2000 == 0:
                    on_progress(cards_seen, total_cards, "processing")
                if "paper" not in (card.get("availability") or []):
                    continue
                # Gold-bordered printings (World Championship deck promos,
                # 1996-2004) are real, oracle-legal cards by the rules, but
                # they're collector pieces, not something anyone actually
                # sources/buys to build a deck -- treated here as if they
                # don't exist at all (not just excluded from pricing) so a
                # cheapest-price search can never link out to one (real
                # bug, user-reported: Volrath's Stronghold's cheapest
                # ManaPool price/link pointed at a WC99 gold-border copy)
                # and a gold-border printing's scryfall_id can never become
                # a card's "representative" image either.
                if card.get("borderColor") == "gold":
                    continue

                name = card.get("name") or ""
                names = {normalize_name(name)}
                face_name = card.get("faceName")
                if face_name and face_name != name and normalize_name(face_name) not in standalone_names:
                    names.add(normalize_name(face_name))
                names.discard("")
                if not names:
                    continue

                is_land = "Land" in (card.get("types") or [])
                card_scryfall_id = (card.get("identifiers") or {}).get("scryfallId")
                for nm in names:
                    display_name_by_name.setdefault(nm, face_name if (face_name and normalize_name(face_name) == nm) else name)
                    is_land_by_name.setdefault(nm, is_land)
                    if card_scryfall_id:
                        scryfall_id_by_name.setdefault(nm, card_scryfall_id)
                        quality = printing_quality(card, set_obj, normalize_name(name) == nm)
                        if nm not in best_print or quality > best_print[nm][0]:
                            best_print[nm] = (quality, card_scryfall_id, (card.get("setCode") or "").upper(), card.get("number") or "")
                            best_print_offers.pop(nm, None)
                    gameplay_by_name.setdefault(nm, {
                        "name": display_name_by_name[nm],
                        "type_line": card.get("type") or "",
                        "mana_cost": card.get("manaCost") or "",
                        "cmc": card.get("manaValue", 0),
                        "color_identity": card.get("colorIdentity") or [],
                        "oracle_text": card.get("text") or "",
                        "legalities": card.get("legalities") or {},
                        # EDHREC's overall popularity rank for the card
                        # (1 = most played; MTGJSON's own `edhrecRank`,
                        # identical across printings). Not commander-
                        # specific -- deck_builder.py uses it only as the
                        # tiebreak among cards with no per-commander
                        # EDHREC data, instead of falling back to A-Z.
                        "edhrec_rank": card.get("edhrecRank"),
                        # One representative printing's Scryfall ID, same
                        # "first one seen wins, doesn't matter which"
                        # reasoning as scryfall_id_by_name above -- lets
                        # ai_builder.py's full-card-database search (see
                        # _full_card_pool) render a real image for a card
                        # the player doesn't own, which owned_view's own
                        # scryfall_id (tied to an actual owned printing)
                        # can't provide.
                        "scryfall_id": card_scryfall_id or "",
                        # "transform"/"modal_dfc" genuinely have a second,
                        # separate card image (Scryfall serves it at the
                        # same URL with /back/ swapped in for /front/) --
                        # "adventure"/"split"/"aftermath" also join two
                        # names with " // " but are single-sided, ONE
                        # image, no back face to show at all. Verified
                        # live against the real MTGJSON data for both:
                        # Archangel Avacyn // Avacyn, the Purifier is
                        # "transform" (real back image, confirmed 200);
                        # My Precious // Allure of Power is "adventure"
                        # (confirmed 404 on /back/) -- so the name alone
                        # can't tell these apart, only this field can.
                        "layout": card.get("layout") or "",
                    })

                if card.get("isGameChanger"):
                    game_changers.update(names)

                legality = (card.get("legalities") or {}).get("commander")
                if legality:
                    for nm in names:
                        commander_legality[nm] = legality

                scryfall_oracle_id = (card.get("identifiers") or {}).get("scryfallOracleId")
                if scryfall_oracle_id:
                    for nm in names:
                        oracle_id_by_name.setdefault(nm, scryfall_oracle_id)

                uuid = card.get("uuid")
                price_entry = prices_by_uuid.get(uuid) if uuid else None
                if not price_entry:
                    continue
                paper = price_entry.get("paper") or {}
                purchase_urls = card.get("purchaseUrls") or {}

                scryfall_id = (card.get("identifiers") or {}).get("scryfallId")
                _price_history.capture(scryfall_id, paper, history_ids, history_found)
                if scryfall_id:
                    tcg_retail = (paper.get("tcgplayer") or {}).get("retail") or {}
                    by_scryfall_id[scryfall_id] = {
                        "usd": _latest_price(tcg_retail.get("normal") or {}),
                        "usd_foil": _latest_price(tcg_retail.get("foil") or {}),
                        "usd_etched": _latest_price(tcg_retail.get("etched") or {}),
                    }

                set_code = (card.get("setCode") or "").lower()
                number = card.get("number") or ""
                manapool_url = (
                    f"https://manapool.com/card/{set_code}/{number}/{_slugify(name)}"
                    if set_code and number and name else None
                )

                stores = [
                    ("TCGP", "tcgplayer", purchase_urls.get("tcgplayer"), purchase_urls.get("tcgplayer")),
                    ("CK", "cardkingdom", purchase_urls.get("cardKingdom"), purchase_urls.get("cardKingdomFoil")),
                    ("MP", "manapool", manapool_url, manapool_url),
                ]
                this_print_offers: list = []  # this printing's own nonfoil listings, kept if it turns out to be the card's picture
                for label, price_key, nonfoil_url, foil_url in stores:
                    retail = (paper.get(price_key) or {}).get("retail") or {}
                    nonfoil_price, nonfoil_ref = _trend_price(retail.get("normal") or {})
                    foil_price, foil_ref = _trend_price(retail.get("foil") or {})
                    if nonfoil_price and nonfoil_url:
                        this_print_offers.append([label, float(nonfoil_price), nonfoil_url])

                    for nm in names:
                        entry = working.setdefault(nm, {"nonfoil": {}, "foil": {}})
                        if nonfoil_price and nonfoil_url:
                            p = float(nonfoil_price)
                            cur = entry["nonfoil"].get(label)
                            if cur is None or p < cur[0]:
                                entry["nonfoil"][label] = [p, nonfoil_url, nonfoil_ref]
                        if foil_price and foil_url:
                            p = float(foil_price)
                            cur = entry["foil"].get(label)
                            if cur is None or p < cur[0]:
                                entry["foil"][label] = [p, foil_url, foil_ref]

                for nm in names:
                    if card_scryfall_id and best_print.get(nm, (None, None))[1] == card_scryfall_id:
                        best_print_offers[nm] = sorted(this_print_offers, key=lambda o: o[1])

                # Cardmarket -- EUR, kept separate from the stores loop above
                # (see EXTRA_STORE_LABELS): still "cheapest across every
                # printing of this name", just in its own currency, never
                # blended into cheapest_nonfoil/foil or any dollar total.
                cm_url = purchase_urls.get("cardmarket")
                if cm_url:
                    cm_retail = (paper.get("cardmarket") or {}).get("retail") or {}
                    cm_nonfoil_price, _ = _trend_price(cm_retail.get("normal") or {})
                    cm_foil_price, _ = _trend_price(cm_retail.get("foil") or {})
                    for nm in names:
                        entry = working.setdefault(nm, {"nonfoil": {}, "foil": {}})
                        if cm_nonfoil_price:
                            p = float(cm_nonfoil_price)
                            cur = entry.get("cardmarket_nonfoil")
                            if cur is None or p < cur[0]:
                                entry["cardmarket_nonfoil"] = (p, cm_url)
                        if cm_foil_price:
                            p = float(cm_foil_price)
                            cur = entry.get("cardmarket_foil")
                            if cur is None or p < cur[0]:
                                entry["cardmarket_foil"] = (p, cm_url)
        # Tokens are not cards in MTGJSON: each set carries them in its own "tokens" list, with their own prices. Only the
        # cheapest nonfoil paper price per store is kept, for every distinct token (Scryfall's oracle id: all 100+ printings
        # of a Treasure are one token), with the printing it came from -- the Tokens panel (tokens.py) turns that into links.
        for set_obj in all_printings.values():
            for tok in set_obj.get("tokens") or []:
                ids = tok.get("identifiers") or {}
                oracle_id, tok_sid = ids.get("scryfallOracleId"), ids.get("scryfallId")
                paper = (prices_by_uuid.get(tok.get("uuid")) or {}).get("paper") or {}
                if not oracle_id or not tok_sid or not paper:
                    continue
                best = token_prices.setdefault(oracle_id, {})
                for label, price_key in (("TCGP", "tcgplayer"), ("CK", "cardkingdom"), ("MP", "manapool")):
                    p = _latest_price(((paper.get(price_key) or {}).get("retail") or {}).get("normal") or {})
                    if p and (label not in best or float(p) < best[label][0]):
                        best[label] = [float(p), tok_sid] + ([ids.get("tcgplayerProductId")] if label == "TCGP" else [])
        if history_found:
            try:
                _price_history.merge(history_dir, history_found)
            except OSError:
                pass  # the history is a bonus: a full disk must not fail the rebuild
    finally:
        for p in (printings_tmp, prices_tmp):
            if os.path.exists(p):
                os.remove(p)

    if on_progress:
        on_progress(total_cards, total_cards, "processing")

    # The picture shown for a card you do not own: the best printing (see printing_quality), not the first one in the file.
    for nm, (_q, best_id, best_set, best_num) in best_print.items():
        scryfall_id_by_name[nm] = best_id
        if nm in gameplay_by_name:
            gameplay_by_name[nm]["scryfall_id"] = best_id
            # the pictured printing's own set, number and listings, so a card shown from this picture can be priced and linked to
            # the exact printing in it (the cheapest printing of any set is in "prices")
            gameplay_by_name[nm]["print"] = {"set": best_set, "num": best_num, "offers": best_print_offers.get(nm, [])}

    def _trends(current_by_store: dict) -> dict[str, float] | None:
        trend = {}
        for label, (p, _u, ref) in current_by_store.items():
            if ref:
                trend[label] = (p - ref) / ref * 100
        return trend or None

    index: dict[str, dict] = {}
    for nm, entry in working.items():
        nonfoil_list = sorted(([label, p, u] for label, (p, u, _ref) in entry["nonfoil"].items()), key=lambda t: t[1])
        foil_list = sorted(([label, p, u] for label, (p, u, _ref) in entry["foil"].items()), key=lambda t: t[1])
        index[nm] = {
            "nonfoil": nonfoil_list or None,
            "foil": foil_list or None,
            "nonfoil_trend": _trends(entry["nonfoil"]),
            "foil_trend": _trends(entry["foil"]),
            "cardmarket_nonfoil": list(entry["cardmarket_nonfoil"]) if entry.get("cardmarket_nonfoil") else None,
            "cardmarket_foil": list(entry["cardmarket_foil"]) if entry.get("cardmarket_foil") else None,
        }

    # Budget-alternative groupings -- a separate, best-effort download
    # (Scryfall's Oracle Tags, ~6MB) after the main MTGJSON pull above. Never
    # allowed to fail the whole index build: any problem here just means no
    # alternative suggestions this time, everything else is unaffected.
    budget_alt_groups: dict[str, dict] = {}
    bracket_flags = None  # read from the same file
    tags_tmp = path + ".tags.download"
    tags_url = _scryfall_bulk_download_url("oracle_tags")
    if tags_url:
        if on_progress:
            on_progress(0, 0, "tags")
        try:
            # Real byte progress for this download too (previously passed
            # None -- silent) -- wrapped so it keeps reporting stage="tags"
            # explicitly rather than falling back to on_progress's own
            # stage=None default on every tick, which would otherwise read
            # to the client as "back to the main download" mid-tags-fetch.
            tags_size = _content_length(tags_url)
            tags_on_progress = (lambda done, total: on_progress(done, total, "tags")) if on_progress else None
            _download_to_file(tags_url, tags_tmp, tags_on_progress, 0, tags_size)
            budget_alt_groups = _compute_budget_alt_groups(
                oracle_id_by_name, display_name_by_name, is_land_by_name, scryfall_id_by_name, tags_tmp
            )
            bracket_flags = _bracket_flag_names(oracle_id_by_name, tags_tmp)
        except (urllib.error.URLError, urllib.error.HTTPError, OSError):
            pass
        finally:
            if os.path.exists(tags_tmp):
                os.remove(tags_tmp)

    payload = {
        "format_version": PRICE_INDEX_FORMAT_VERSION,
        "built_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "card_count": len(index),
        "prices": index,
        "game_changers": sorted(game_changers),
        "commander_legality": commander_legality,
        "gameplay": gameplay_by_name,
        "sets": sets_by_code,
        "scryfall_prices": by_scryfall_id,
        "tokens": token_prices,
        "budget_alt_tag_by_name": budget_alt_groups.get("tag_by_name") or {},
        "budget_alt_tag_labels": budget_alt_groups.get("tag_labels") or {},
        "budget_alt_groups": budget_alt_groups.get("groups") or {},
        "bracket_flags": bracket_flags,
    }
    _save_whole(path, payload)
    return index


def _save_whole(path: str, payload: dict) -> None:
    """Write the database beside the old one and swap it in, so anything reading it (the web server, while the rebuild runs
    in its own process) sees the old database or the new one, never half of one. A half-written file reads as no database,
    which showed pages full of zeros."""
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        for attempt in range(40):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:      # Windows refuses while somebody is reading the old file: wait and try again
                if attempt == 39:
                    raise
                time.sleep(0.25)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def scryfall_prices_in_index(path: str = PRICE_INDEX_PATH) -> dict[str, dict]:
    """Returns {scryfall_id: {"usd", "usd_foil", "usd_etched"}} for exact-
    printing pricing, read from the local price index (see
    rebuild_price_index/ensure_price_index -- call that first to make sure
    the index is actually present/fresh). Empty dict if the index doesn't
    exist or predates this field. Used for owned-card pricing (matching
    ManaBox's recorded Scryfall ID to the exact printing you hold) --
    fetch_scryfall_prices_by_id() falls back to a live lookup only for IDs
    missing here (e.g. a printing too new for the last index build)."""
    return _hot_index_section("scryfall_prices", path) or {}


# The price index is ~70 MB of JSON, and every accessor below used to re-read
# and re-parse the whole file on each call (~0.35 s apiece; the Deck Builder's
# first page load made several at once and they fought over the interpreter,
# which is the 3-4 s "Loading your collection..." wait). The sections the
# builder and reports read on every request are parsed ONCE per file version
# and kept; the two bulk price sections (prices, scryfall_prices) are not
# worth holding in memory and are still read on demand.
_HOT_INDEX_KEYS = (
    "gameplay", "sets", "commander_legality", "game_changers", "scryfall_prices",
    "budget_alt_tag_by_name", "budget_alt_tag_labels", "budget_alt_groups", "bracket_flags", "tokens",
)
_hot_index_cache: dict = {"key": None, "data": {}}
_hot_index_lock = threading.Lock()


def _hot_index_section(name: str, path: str):
    """One cached section of the price index, or None if the file can't be
    read. Re-parses only when the file's mtime/size change (i.e. after a
    rebuild); concurrent first callers wait for a single parse."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (path, st.st_mtime_ns, st.st_size)
    with _hot_index_lock:
        if _hot_index_cache["key"] != key:
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                return None
            _hot_index_cache["data"] = {k: data.get(k) for k in _HOT_INDEX_KEYS}
            _hot_index_cache["key"] = key
            del data
        return _hot_index_cache["data"].get(name)


def budget_alt_data_in_index(path: str = PRICE_INDEX_PATH) -> dict:
    """Returns {"tag_by_name": {name: tag_id}, "tag_labels": {tag_id: label},
    "groups": {tag_id: [[name, display_name], ...]}} -- "which cards share a
    functional role" groupings, read from the local price index (see
    _compute_budget_alt_groups). build_comparison uses this plus a live
    price index / owned-collection lookup to decide, per missing card,
    which group members are already owned vs. cheaper to buy -- that split
    can't be precomputed at index-build time since it depends on a specific
    user's collection. All three keys default to {} if the index doesn't
    have this data yet (predates this field, or the Oracle Tags download
    failed the last time the index was built -- best-effort, see
    rebuild_price_index)."""
    return {
        "tag_by_name": _hot_index_section("budget_alt_tag_by_name", path) or {},
        "tag_labels": _hot_index_section("budget_alt_tag_labels", path) or {},
        "groups": _hot_index_section("budget_alt_groups", path) or {},
    }


def commander_legality_in_index(path: str = PRICE_INDEX_PATH) -> dict[str, str]:
    """Returns {normalized_name: legality} (e.g. "Legal", "Banned",
    "Restricted") for the Commander format, read from the local price index
    (see rebuild_price_index/ensure_price_index -- call that first to make
    sure the index is actually present/fresh). Empty dict if the index
    doesn't exist or predates this field."""
    found = dict(_hot_index_section("commander_legality", path) or {})
    if found and path == PRICE_INDEX_PATH:  # announced unbans the database does not show yet
        for name in pending_commander_changes().get("unbanned") or []:
            if found.get(normalize_name(name)) == "Banned":
                found[normalize_name(name)] = "Legal"
    return found


def game_changers_in_index(path: str = PRICE_INDEX_PATH) -> set[str]:
    """Returns the set of normalized card names on WotC's official Commander
    "Game Changers" list, read from the local price index (see
    rebuild_price_index/ensure_price_index -- call that first to make sure
    the index is actually present/fresh). Empty set if the index doesn't
    exist or predates this field."""
    found = set(_hot_index_section("game_changers", path) or [])
    if not found or path != PRICE_INDEX_PATH:
        return found
    pending = pending_commander_changes()  # WotC's announced changes the database does not show yet
    return (found | {normalize_name(n) for n in pending.get("game_changers_add") or []}) - {normalize_name(n) for n in pending.get("game_changers_remove") or []}


PENDING_CHANGES_PATH = os.path.join(_CORE_DIR, "brewlist", "pending_commander_changes.json")


def pending_commander_changes() -> dict:
    """WotC's announced Game Changers and legality changes that MTGJSON and Scryfall have not caught up with yet
    (brewlist/pending_commander_changes.json: a dated list with links to the announcements; the file is there only while
    something is pending, and no file means nothing is). Empty once the card
    database already shows every announced addition as a Game Changer: from then on the database is the only source, so a
    later change by WotC is never fought. Until then each change is applied on top of the database, and a change the
    database already agrees with does nothing."""
    try:
        with open(PENDING_CHANGES_PATH, encoding="utf-8") as f:
            pending = json.load(f)
    except (OSError, ValueError):
        return {}
    added = {normalize_name(n) for n in pending.get("game_changers_add") or []}
    if added and added <= set(_hot_index_section("game_changers", PRICE_INDEX_PATH) or []):
        return {}
    return pending


# --------------------------------------------------------------------------
# Scryfall image versions. A card image lives at a plain, unversioned CDN URL,
# but for a while after a set releases Scryfall keeps replacing the files, and
# the plain URL can keep serving a stale copy -- real, user-reported case:
# Tenured Tethermage (Reality Fracture, owned in English) showed the French
# image, while the same URL with the version Scryfall's API reports
# ("...jpg?1789385792") is the correct English one. 73 of the 391 owned
# printings from the three newest sets differed. The version is one number per
# printing (identical for every image size), so for printings from recently
# released sets we ask the API for it, cache it for a day, and the page
# appends it to image URLs. Everything older keeps the plain URL.
# --------------------------------------------------------------------------
IMAGE_VERSIONS_PATH = os.path.join(_CORE_DIR, "data", "image_versions.json")
IMAGE_VERSION_RECENT_DAYS = 60
IMAGE_VERSION_REFRESH_SECONDS = 24 * 3600


IMAGE_VERSION_SYNC_SECONDS = 1.0   # how long a page load will wait on Scryfall for printings it has never looked up
_image_version_lock = threading.Lock()
_image_version_refreshing = False


def _fetch_image_versions(ids: list[str], path: str, budget: float | None = None) -> list[str]:
    """Look the given printings up on Scryfall and merge them into the cache
    file. Stops after `budget` seconds (None = no limit) or on a network
    failure; returns the ids it did not get to."""
    import time as _time
    started = _time.time()
    for i in range(0, len(ids), 75):
        if budget is not None and _time.time() - started > budget:
            return ids[i:]
        chunk = ids[i:i + 75]
        try:
            req = urllib.request.Request(
                "https://api.scryfall.com/cards/collection",
                data=json.dumps({"identifiers": [{"id": sid} for sid in chunk]}).encode(),
                headers={"User-Agent": "brewlist/1.0 (personal use)", "Accept": "application/json", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                found = json.loads(resp.read().decode("utf-8")).get("data") or []
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            return ids[i:]
        with _image_version_lock:
            try:
                with open(path, encoding="utf-8") as f:
                    cache = json.load(f)
            except (OSError, ValueError):
                cache = {}
            now = _time.time()
            for card in found:
                uris = card.get("image_uris") or ((card.get("card_faces") or [{}])[0].get("image_uris")) or {}
                uri = uris.get("small") or ""
                cache[card["id"]] = {"v": uri.split("?", 1)[1] if "?" in uri else "", "t": now}
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                tmp = f"{path}.{os.getpid()}.tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(cache, f)
                os.replace(tmp, path)
            except OSError:
                pass
        _time.sleep(0.11)  # Scryfall asks for <=10 requests/second
    return []


def _refresh_image_versions_async(ids: list[str], path: str) -> None:
    global _image_version_refreshing
    if not ids or _image_version_refreshing:
        return
    _image_version_refreshing = True

    def _run() -> None:
        global _image_version_refreshing
        try:
            _fetch_image_versions(ids, path)
        finally:
            _image_version_refreshing = False

    threading.Thread(target=_run, daemon=True).start()


def _recent_printing_ids(printings: list[tuple[str, str]]) -> set[str]:
    """The (scryfall_id, set_code) printings whose picture is still likely to be replaced on Scryfall: released within
    IMAGE_VERSION_RECENT_DAYS by the set's release date or by the card's own. Secret Lair is one set dated 2019, and each drop's
    cards are new for weeks after it comes out; the card's own date is known once its printing info has been fetched (see
    ensure_printing_info)."""
    import datetime as _dt
    sets = sets_data_in_index()
    info = _read_printing_info()
    cutoff = (_dt.date.today() - _dt.timedelta(days=IMAGE_VERSION_RECENT_DAYS)).isoformat()
    return {
        sid for sid, code in printings
        if sid and max((sets.get((code or "").upper()) or {}).get("release_date", ""), (info.get(sid) or {}).get("rel", "")) >= cutoff
    }


def check_image_versions(printings: list[tuple[str, str]], path: str = IMAGE_VERSIONS_PATH) -> dict:
    """The daily picture check, now: asks Scryfall for the current version of every recent printing (see _recent_printing_ids)
    whatever the cache says about how fresh it is. Returns {"checked": how many were looked up, "changed": the ids whose
    picture Scryfall has replaced since the last check, "offline": True when Scryfall couldn't be reached for some}. A page
    loaded afterwards asks for the new version and so gets the new picture (see card_image in app.py)."""
    ids = sorted(_recent_printing_ids(printings))
    try:
        with open(path, encoding="utf-8") as f:
            before = json.load(f)
    except (OSError, ValueError):
        before = {}
    left = _fetch_image_versions(ids, path) if ids else []
    try:
        with open(path, encoding="utf-8") as f:
            after = json.load(f)
    except (OSError, ValueError):
        after = {}
    changed = [sid for sid in ids if (before.get(sid) or {}).get("v") and (after.get(sid) or {}).get("v") not in ("", None, (before.get(sid) or {}).get("v"))]
    return {"checked": len(ids) - len(left), "changed": changed, "offline": bool(left)}


def learn_image_versions(printings: list[tuple[str, str]], path: str = IMAGE_VERSIONS_PATH) -> None:
    """Looks up, and waits for, the image version of every recently released printing not looked up yet, so a download of
    all the pictures saves each one under the name the pages will ask for."""
    recent = _recent_printing_ids(printings)
    try:
        with open(path, encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    missing = [sid for sid in recent if sid not in cache]
    if missing:
        _fetch_image_versions(missing, path)


def scryfall_image_versions(printings: list[tuple[str, str]], path: str = IMAGE_VERSIONS_PATH) -> dict[str, str]:
    """{scryfall_id: version} for the given (scryfall_id, set_code) printings
    that belong to sets released within IMAGE_VERSION_RECENT_DAYS. Never raises
    and never makes a page wait long: versions already cached are used even
    when a day old (they are refreshed in the background), and printings never
    looked up before get a few seconds of the page load, the rest finishing in
    the background."""
    import datetime as _dt
    import time as _time
    recent = _recent_printing_ids(printings)
    if not recent:
        return {}

    def _read() -> dict:
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    cache = _read()
    now = _time.time()
    missing = [sid for sid in recent if sid not in cache]
    stale = [sid for sid in recent if sid in cache and now - (cache[sid] or {}).get("t", 0) > IMAGE_VERSION_REFRESH_SECONDS]
    leftover = _fetch_image_versions(missing, path, IMAGE_VERSION_SYNC_SECONDS) if missing else []
    if missing:
        cache = _read()
    _refresh_image_versions_async(leftover + stale, path)
    return {sid: cache[sid]["v"] for sid in recent if (cache.get(sid) or {}).get("v")}


# --------------------------------------------------------------------------
# Printing art. A card owned in several printings (Vraska, Soul of Stone as the
# regular and the borderless one) was always shown as whichever the collection
# listed first. Scryfall says how each printing looks (border, full art, frame
# effects, language); that never changes for a printing, so it is fetched once
# and cached, and the "nicer" printing is shown.
# --------------------------------------------------------------------------

PRINTING_INFO_PATH = os.path.join(_CORE_DIR, "data", "printing_info.json")
_printing_info_cache: dict = {"mtime": None, "data": {}}


def _read_printing_info() -> dict:
    try:
        mtime = os.path.getmtime(PRINTING_INFO_PATH)
    except OSError:
        return {}
    if _printing_info_cache["mtime"] != mtime:
        try:
            with open(PRINTING_INFO_PATH, encoding="utf-8") as f:
                _printing_info_cache["data"] = json.load(f)
            _printing_info_cache["mtime"] = mtime
        except (OSError, ValueError):
            return {}
    return _printing_info_cache["data"]


def printing_art_score(scryfall_id: str | None) -> int:
    """How striking this printing's art treatment is, from cached Scryfall
    data only (0 when unknown or plain): borderless and full-art frames,
    showcase / extended-art / inverted frames; a non-English card scores low
    so it never beats a readable one."""
    info = _read_printing_info().get(scryfall_id or "") or {}
    if not info:
        return 0
    score = 0
    if info.get("b") == "borderless":
        score += 4
    if info.get("fa"):
        score += 3
    effects = set(info.get("fe") or [])
    if "showcase" in effects:
        score += 3
    if "extendedart" in effects:
        score += 2
    if "inverted" in effects:
        score += 1
    if info.get("l") and info["l"] != "en":
        score -= 3
    return score


def best_printing(printings: list, prices: dict | None = None) -> "OwnedPrinting | None":
    """The owned printing to show: the one with the most striking art
    treatment (borderless / full art / showcase, from cached Scryfall data), a
    foil one next, then the pricier one -- price is a good stand-in for
    "the nicer printing" and is what decides while the art data is still being
    fetched -- then the collection's own order. `prices` is the per-printing
    price table (scryfall_prices_in_index) if the caller already has it."""
    if not printings:
        return None
    if len(printings) == 1:
        return printings[0]
    if prices is None:
        prices = scryfall_prices_in_index()

    def price(p) -> float:
        v = price_for_printing(prices.get(p.scryfall_id) or {}, p)
        return v if v is not None else 0.0

    return max(
        enumerate(printings),
        key=lambda ip: (printing_art_score(ip[1].scryfall_id), 1 if (ip[1].foil or ip[1].etched) else 0, price(ip[1]), -ip[0]),
    )[1]


def _printing_info_missing(cache: dict, sid: str, need_pt: bool = False, need_rel: bool = False, need_ar: bool = False) -> bool:
    """True when a printing still needs fetching: never seen, or cached before flavor names were kept (a looked-up printing
    with no "fn" key), or, when need_pt, cached before promo types ("pt": surge foil and the like) were kept, or, when
    need_rel, cached before the card's own release date ("rel") was kept, or, when need_ar, before the artist ("ar") was. A printing Scryfall didn't know is cached as {}
    and not asked about again."""
    entry = cache.get(sid)
    return entry is None or (bool(entry) and ("fn" not in entry or (need_pt and "pt" not in entry) or (need_rel and "rel" not in entry) or (need_ar and "ar" not in entry)))


def printing_info_fetch_running() -> bool:
    return _printing_fetch_running


def surge_foil_ids(scryfall_ids) -> set[str]:
    """Which of these printings are surge foils, from cached Scryfall promo types (see ensure_printing_info need_pt)."""
    cache = _read_printing_info()
    return {sid for sid in scryfall_ids if "surgefoil" in ((cache.get(sid) or {}).get("pt") or [])}


def flavor_names_in_cache() -> dict[str, str]:
    """{scryfall_id: flavor name} for every cached printing that has one."""
    return {sid: e["fn"] for sid, e in _read_printing_info().items() if e.get("fn")}


_printing_progress = {"running": False, "done": 0, "total": 0}


def printing_progress() -> dict:
    """How far ensure_printing_info is through its Scryfall lookups (for a page's progress bar)."""
    return dict(_printing_progress)


def ensure_printing_info(scryfall_ids, max_fetch: int = 450, need_pt: bool = False, need_rel: bool = False, need_ar: bool = False,
                         progress: bool = True, timeout: float = 20) -> int:
    """Fetch and cache art data for printings not seen yet (Scryfall's
    75-per-request collection endpoint). At most `max_fetch` ids per call so a
    first load stays quick -- the rest are picked up on the next one. Network
    failures just leave the cache as it was; never raises. Returns how many
    ids were fetched."""
    import time as _time
    cache = dict(_read_printing_info())
    need = [sid for sid in dict.fromkeys(scryfall_ids) if sid and _printing_info_missing(cache, sid, need_pt, need_rel, need_ar)][:max_fetch]
    fetched = 0
    found_now: dict = {}
    if need and progress:
        _printing_progress.update(running=True, done=0, total=len(need))
    for i in range(0, len(need), 75):
        chunk = need[i:i + 75]
        try:
            req = urllib.request.Request(
                "https://api.scryfall.com/cards/collection",
                data=json.dumps({"identifiers": [{"id": sid} for sid in chunk]}).encode(),
                headers={"User-Agent": "brewlist/1.0 (personal use)", "Accept": "application/json", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                found = json.loads(resp.read().decode("utf-8")).get("data") or []
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            break
        for card in found:
            faces = card.get("card_faces") or [{}]
            found_now[card["id"]] = {
                "b": card.get("border_color"), "fa": bool(card.get("full_art")),
                "fe": card.get("frame_effects") or [], "l": card.get("lang"),
                "fn": card.get("flavor_name") or "",   # the crossover name ("Chekov, Young Wayfinder" on a Tatyova)
                "pt": card.get("promo_types") or [],   # "surgefoil", "boosterfun", ...
                "rel": card.get("released_at") or "",  # when this card came out (a Secret Lair drop's date, not the set's 2019)
                "ar": faces[0].get("artist") or card.get("artist") or "",   # of the front, which is the side that is cropped
            }
        for sid in chunk:
            if sid not in found_now and sid not in cache:
                found_now[sid] = {}  # not found: remember, don't ask again
        fetched += len(chunk)
        if progress:
            _printing_progress["done"] = fetched
        _time.sleep(0.11)  # Scryfall asks for <=10 requests/second
    if progress:
        _printing_progress["running"] = False
    if fetched:
        with _printing_write_lock:      # read again first: another lookup may have saved its own since this one started
            merged = {**_read_printing_info(), **found_now}
            try:
                os.makedirs(os.path.dirname(PRINTING_INFO_PATH), exist_ok=True)
                tmp = f"{PRINTING_INFO_PATH}.{os.getpid()}.{threading.get_ident()}.tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(merged, f)
                os.replace(tmp, PRINTING_INFO_PATH)
            except OSError:
                pass
    return fetched


def artists_in_cache() -> dict[str, str]:
    """{scryfall_id: artist} for every printing whose artist is saved."""
    return {sid: e["ar"] for sid, e in _read_printing_info().items() if e.get("ar")}


def artists_for(scryfall_ids, timeout: float = 8) -> dict[str, str]:
    """{scryfall_id: artist} for these printings, looking up the ones not saved yet (two requests at most). A printing that
    can't be looked up right now is left out."""
    ids = [sid for sid in dict.fromkeys(scryfall_ids) if sid]
    ensure_printing_info(ids, max_fetch=150, need_ar=True, progress=False, timeout=timeout)
    cache = _read_printing_info()
    return {sid: cache[sid]["ar"] for sid in ids if (cache.get(sid) or {}).get("ar")}


_printing_fetch_lock = threading.Lock()
_printing_write_lock = threading.Lock()
_printing_fetch_running = False


def ensure_printing_info_async(scryfall_ids, need_pt: bool = False) -> None:
    """Start fetching any missing printing art data on a background thread and
    return immediately -- the first run needs ~10 Scryfall requests, which
    must not hold up the page. Printings are picked up as the cache fills, on
    the next load. At most one fetch runs at a time."""
    global _printing_fetch_running
    ids = list(scryfall_ids)
    cache = _read_printing_info()
    if not any(sid and _printing_info_missing(cache, sid, need_pt=need_pt, need_rel=True, need_ar=True) for sid in ids):
        return
    with _printing_fetch_lock:
        if _printing_fetch_running:
            return
        _printing_fetch_running = True

    def _work():
        global _printing_fetch_running
        try:
            while ensure_printing_info(ids, max_fetch=150, need_pt=need_pt, need_rel=True, need_ar=True):
                pass
        finally:
            with _printing_fetch_lock:
                _printing_fetch_running = False

    threading.Thread(target=_work, daemon=True).start()


def gameplay_data_in_index(path: str = PRICE_INDEX_PATH) -> dict[str, dict]:
    """Returns {normalized_name: {"name", "type_line", "mana_cost", "cmc",
    "color_identity", "oracle_text", "legalities", "scryfall_id"}}, read
    from the local price index (see rebuild_price_index/ensure_price_index
    -- call that first to make sure the index is actually present/fresh).
    Empty dict if the index doesn't exist or predates this field. Covers
    every real paper card MTGJSON knows about, not just owned ones -- the
    deck builder (deck_builder.py) narrows this down to the owned
    collection itself (see owned_collection_gameplay_view), but
    ai_builder.py's "Build with AI" import/improve mode reads it
    unfiltered to search/reason about cards the player doesn't own. See
    gameplay_by_name in rebuild_price_index for how this is populated."""
    return _hot_index_section("gameplay", path) or {}


def prices_data_in_index(path: str = PRICE_INDEX_PATH) -> dict[str, dict]:
    """Returns {normalized_name: {"nonfoil": [[store_label, price, url],
    ...] or None, "foil": [...] or None, ...}}, cheapest-per-store-first,
    read from the local price index -- see the `working`/`index` dicts in
    rebuild_price_index for how this is built (same data ensure_price_index
    returns, just a read-only local-file accessor with the same "empty
    dict if stale/missing" convention as gameplay_data_in_index/
    game_changers_in_index, rather than ensure_price_index's own
    network-refresh-if-stale behavior). Works for ANY card name, owned or
    not -- used by ai_builder.py's full-card-database mode to show a
    rough price on cards it's suggesting as a new purchase."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("prices") or {}
    except (OSError, ValueError):
        return {}


def token_prices_in_index(path: str = PRICE_INDEX_PATH) -> dict[str, dict]:
    """{Scryfall oracle id of a token: {"TCGP": [price, scryfall id of that printing, TCGplayer product id], "CK": [price,
    scryfall id], "MP": [price, scryfall id]}}: the cheapest nonfoil paper price per store across every printing of the token
    (see rebuild_price_index). Empty dict when the index predates v21."""
    return _hot_index_section("tokens", path) or {}


def sets_data_in_index(path: str = PRICE_INDEX_PATH) -> dict[str, dict]:
    """Returns {set_code (upper): {"name", "release_date"}}, read from the
    local price index -- see sets_by_code in rebuild_price_index. Empty
    dict if the index doesn't exist or predates this field. Used by the
    deck builder's Set Selection filter to label/sort the sets the user
    actually owns cards from."""
    return _hot_index_section("sets", path) or {}


def download_spellbook_combos_isolated(on_progress=None) -> None:
    """download_spellbook_combos in a process of its own, like the database rebuild below and for the same reason."""
    _run_index_worker(["--combos", SPELLBOOK_DB_PATH], on_progress, "The combo download stopped unexpectedly")


def rebuild_price_index_isolated(path: str = PRICE_INDEX_PATH, on_progress=None, history_only: bool = False) -> None:
    """rebuild_price_index in a separate process (see index_worker.py), so the parsing it does cannot stall the web server's
    other requests. Same progress callback; raises ValueError with the worker's message when the rebuild fails."""
    log = logging.getLogger("brewlist")
    started = time.time()
    log.info("DATABASE rebuild started%s", " (price history only)" if history_only else "")
    try:
        _rebuild_price_index_isolated(path, on_progress, history_only)
    except Exception as e:  # noqa: BLE001 -- logged, then raised as before
        log.error("DATABASE rebuild failed after %.0fs: %s", time.time() - started, e)
        raise
    log.info("DATABASE rebuild finished in %.0fs", time.time() - started)


def _rebuild_price_index_isolated(path: str, on_progress, history_only: bool) -> None:
    _run_index_worker(["--history", os.path.dirname(os.path.abspath(path))] if history_only else [path], on_progress,
                      "The card database rebuild stopped unexpectedly")


def _run_index_worker(arguments: list[str], on_progress, stopped: str) -> None:
    worker = os.environ.get("BREWLIST_INDEX_WORKER")
    launch = [sys.executable, worker] if worker else [sys.executable, "-m", "brewlist.index_worker"]
    proc = subprocess.Popen(
        launch + arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
        cwd=_CORE_DIR,
    )
    error, tail = None, []
    try:
        for line in proc.stdout:
            line = line.strip()
            try:
                msg = json.loads(line)
            except ValueError:
                if line:
                    tail = (tail + [line])[-5:]
                continue
            if "p" in msg and on_progress:
                on_progress(*msg["p"])
            elif "error" in msg:
                error = msg["error"]
    finally:
        rc = proc.wait()
    if error or rc != 0:
        raise ValueError(error or (stopped + (": " + " ".join(tail) if tail else ".")))


def ensure_price_index(path: str = PRICE_INDEX_PATH, on_progress=None, force_refresh: bool = False) -> dict[str, dict]:
    """Returns the local {name: {"nonfoil":..., "foil":...}} price index,
    rebuilding it (a real download) only if it's missing, older than
    PRICE_INDEX_MAX_AGE_DAYS, or force_refresh is set. A warm index returns
    instantly with no network calls."""
    if not force_refresh:
        age = price_index_age_days(path)
        if age is not None and age < PRICE_INDEX_MAX_AGE_DAYS:
            try:
                with open(path, encoding="utf-8") as f:
                    payload = json.load(f)
                if payload.get("format_version") != PRICE_INDEX_FORMAT_VERSION:
                    raise ValueError("stale index format")
                if on_progress:
                    on_progress(1, 1)
                return payload.get("prices") or {}
            except (OSError, ValueError):
                pass  # corrupt or outdated cache file -- fall through and rebuild
    return rebuild_price_index(path, on_progress=on_progress)


# --------------------------------------------------------------------------
# Commander Spellbook -- the public combo database. Setup can download its
# combo list (see spellbook.py), and the two mass-land-denial/extra-turn tags
# come with the card database; without them each is asked of their server,
# backend.commanderspellbook.com. Two Commander-specific enrichments:
#
# 1. Which known combos this deck already has all the pieces for, and which
#    it's exactly one card away from completing.
# 2. Per-card mass-land-denial/extra-turn flags, which MTGJSON's data
#    doesn't have (see PRICE_INDEX_FORMAT_VERSION's history) but WotC's
#    bracket criteria do care about.
#
# Note: the "bracketTag" this API returns (Ruthless/Spicy/Powerful/Oddball/
# Core/Exhibition/Banned) is Commander Spellbook's own community power/style
# rating, NOT the official WotC Bracket 1-5 system -- only "Core" and
# "Exhibition" happen to share a name with WotC's brackets. Surface it
# labeled as theirs, not as an official bracket number.
#
# Both lookups are best-effort: any failure (network, timeout, bad response)
# returns None rather than raising, since this is a small volunteer-run
# service and its unavailability shouldn't break the rest of the report.
# --------------------------------------------------------------------------

COMMANDER_SPELLBOOK_API = "https://backend.commanderspellbook.com"
SPELLBOOK_DB_PATH = os.path.join(_CORE_DIR, "data", "spellbook_combos.sqlite")
SPELLBOOK_RATING_TIMEOUT = 6   # their rating is only a badge, so a deck doesn't wait long for it

BRACKET_TAG_LABELS = {
    "E": "Exhibition", "C": "Core", "P": "Powerful", "O": "Oddball",
    "S": "Spicy", "R": "Ruthless", "B": "Banned",
}


def _commander_spellbook_deck_payload(entries: list[CardEntry]) -> dict:
    main = [{"card": e.name, "quantity": e.quantity} for e in entries if e.section != "commander"]
    commanders = [{"card": e.name, "quantity": e.quantity} for e in entries if e.section == "commander"]
    return {"main": main, "commanders": commanders}


# A long job that asks many times in a row (the fastest-deck search) sets these: a call that waits for its turn to ask, and
# how long to wait before each retry when the service is busy or failing. A page request does neither.
SPELLBOOK_GATE = None
SPELLBOOK_RETRY_WAITS: tuple = ()
_SPELLBOOK_BUSY = (429, 500, 502, 503, 504)
_spellbook_gave_up = False  # after a question fails every retry, the next ones get one try until one is answered


def _combo_card_key(name: str) -> str:
    return normalize_name(name.split(" // ")[0])


def download_spellbook_combos(path: str = SPELLBOOK_DB_PATH, on_progress=None) -> int:
    """Setup's "Download Combos": saves Commander Spellbook's combo list on this computer; returns how many it holds."""
    started = time.time()
    count = spellbook.build(path, _combo_card_key, on_progress=on_progress)
    logging.getLogger("brewlist").info("COMBOS saved %d in %.0fs", count, time.time() - started)
    return count


def spellbook_status(path: str = SPELLBOOK_DB_PATH) -> dict | None:
    return spellbook.status(path)


def _find_saved_combos(entries: list[CardEntry], max_almost: int, path: str) -> dict | None:
    """find_deck_combos answered from the downloaded combo list; None when there isn't one."""
    if not os.path.exists(path):
        return None
    gameplay = gameplay_data_in_index()
    have: Counter = Counter()
    commanders, commander_colors, all_colors = set(), set(), set()
    for e in entries:
        key = _combo_card_key(e.name)
        have[key] += e.quantity
        colors = (gameplay.get(normalize_name(e.name)) or {}).get("color_identity") or e.color_identity or []
        all_colors |= set(colors)
        if e.section == "commander":
            commanders.add(key)
            commander_colors |= set(colors)
    found = spellbook.find_combos(path, have, commanders, commander_colors if commanders else all_colors)
    if found is None:
        return None

    def shaped(combo: dict, missing: bool) -> dict:
        out = {
            "uses": [p[0] for p in combo["pieces"]], "requires": [], "produces": combo["produces"], "notes": combo["notes"],
            "back_faces": [p[0] for p in combo["pieces"] if p[4] == 2],
            "url": f"https://commanderspellbook.com/combo/{combo['id']}/", "popularity": combo["pop"],
        }
        if missing:
            out["missing"] = combo["missing"]
        return out

    included, almost = found
    return {"included": [shaped(c, False) for c in included], "almost_included": [shaped(c, True) for c in almost[:max_almost]],
            "almost_total": len(almost)}


def pair_partners(name: str, entries: list[CardEntry], counts=None) -> set[str]:
    """Normalized names of the cards that make a two-card combo (one that loops, locks or wins) with `name`, for a deck like `entries`
    (its commander's colors, and its commanders). `counts`: which combos to count, if not the bracket rule's. Empty when the saved combo list isn't there: no per-card lookup is made online."""
    if not os.path.exists(SPELLBOOK_DB_PATH):
        return set()
    gameplay = gameplay_data_in_index()
    commanders, commander_colors, all_colors = set(), set(), set()
    for e in entries:
        colors = (gameplay.get(normalize_name(e.name)) or {}).get("color_identity") or e.color_identity or []
        all_colors |= set(colors)
        if e.section == "commander":
            commanders.add(_combo_card_key(e.name))
            commander_colors |= set(colors)
    found = spellbook.pair_partners(SPELLBOOK_DB_PATH, _combo_card_key(name), commander_colors if commanders else all_colors, commanders)
    return {other for other, produces in (found or []) if (counts or counts_as_two_card_combo)({"uses": [name, other], "produces": produces})}


def _commander_spellbook_post(endpoint: str, payload: dict, timeout: float = 15) -> dict | None:
    global _spellbook_gave_up
    for wait in (*(() if _spellbook_gave_up else SPELLBOOK_RETRY_WAITS), None):
        if SPELLBOOK_GATE is not None:
            SPELLBOOK_GATE()
        asked = None
        try:
            answer = _commander_spellbook_send(endpoint, payload, timeout)
            _spellbook_gave_up = False
            return answer
        except urllib.error.HTTPError as e:
            failed, again = f"HTTPError {e.code}", e.code in _SPELLBOOK_BUSY
            asked = e.headers.get("Retry-After") if e.headers else None
        except TimeoutError:
            failed, again = "TimeoutError", True
        except (urllib.error.URLError, json.JSONDecodeError, ValueError, OSError) as e:
            failed, again = e.__class__.__name__, False
        if not again or wait is None:
            _spellbook_gave_up = again and bool(SPELLBOOK_RETRY_WAITS)
            break
        time.sleep(min(int(asked), 120) if asked and asked.isdigit() else wait)
    logging.getLogger("brewlist").warning("Commander Spellbook %s failed: %s", endpoint, failed)
    return None


def _commander_spellbook_send(endpoint: str, payload: dict, timeout: float = 15) -> dict:
    req = urllib.request.Request(
        f"{COMMANDER_SPELLBOOK_API}/{endpoint}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "brewlist/1.0 (personal use)"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _simplify_combo(raw: dict, deck_names: set[str] | None = None) -> dict:
    uses = [u["card"]["name"] for u in raw.get("uses", [])]
    produces = [p["feature"]["name"] for p in raw.get("produces", [])]
    # Real, user-reported gap: "uses" is only ever the *named* cards --
    # plenty of real combos also need a generic template slot ("Permanent
    # Castable for {C}", "Creature with power 4 or greater", etc.), a real
    # extra card that just isn't a specific one. Confirmed live against
    # Commander Spellbook's own page for a combo this app proposed
    # (Hullbreaker Horror + Sol Ring): its own title is literally
    # "Hullbreaker Horror | Sol Ring (and one other card)", and the real
    # steps need that third, template-matched permanent in hand for the
    # loop to work at all -- something `uses` alone never discloses.
    requires = [
        r["template"]["name"] for r in raw.get("requires") or []
        if r.get("template", {}).get("name")
    ]
    # raw["id"] here is this specific card-combination's *variant* ID (e.g.
    # "513-5034--46") -- what commanderspellbook.com/combo/<id>/ actually
    # expects. raw["of"][0]["id"] looks similar but is the abstract combo
    # *template* this variant realizes (a plain int, e.g. 26516); visiting
    # /combo/<that>/ redirects to the site's own canonical variant for that
    # template, which is very often a *different* card pairing than the one
    # this deck actually has -- confirmed by comparing the two live.
    combo_id = raw.get("id")
    result = {
        "uses": uses,
        "requires": requires,
        "produces": produces,
        "notes": raw.get("notablePrerequisites") or "",
        # pieces that have to be on their other side first (Kefka, Ruler of Ruin)
        "back_faces": [u["card"]["name"] for u in raw.get("uses", []) if u.get("usedFace") == 2],
        "url": f"https://commanderspellbook.com/combo/{combo_id}/" if combo_id else None,
        "popularity": raw.get("popularity") or 0,
    }
    if deck_names is not None:
        result["missing"] = [nm for nm in uses if normalize_name(nm) not in deck_names]
    return result


def find_deck_combos(entries: list[CardEntry], max_almost: int = 8) -> dict | None:
    """Looks up (in the downloaded combo list, else on Commander Spellbook's
    server) the combos this deck already has all the
    pieces for ("included"), and the most notable combos it's exactly one
    card away from ("almost_included", ranked by popularity and capped at
    `max_almost` -- a real deck can be "one card away" from dozens of
    obscure combos via generic staples like Sol Ring, so this keeps the
    result focused on ones actually worth surfacing). Returns None on any
    failure (see module note above)."""
    saved = _find_saved_combos(entries, max_almost, SPELLBOOK_DB_PATH)
    if saved is not None:
        return saved
    payload = _commander_spellbook_deck_payload(entries)
    data = _commander_spellbook_post("find-my-combos", payload)
    if data is None:
        return None
    results = data.get("results") or {}
    deck_names = {normalize_name(e.name) for e in entries}
    # Real, user-caught gap, and it applied to BOTH buckets, not just
    # "almost included": Commander Spellbook's own "included" (this deck
    # has every piece) only ever checks the specific *named* cards --
    # a combo that also needs a generic template slot (e.g. "Permanent
    # Castable for {C}") can show up as "included" the moment its named
    # cards are both in the deck, even though nothing here confirms the
    # deck actually has a real card satisfying that template too.
    # Confirmed live: after adding Hullbreaker Horror and Sol Ring, that
    # exact combo appeared under "Already in your deck" -- genuinely
    # untrue as a claim of "you have this combo," for the same reason it
    # was untrue as an Optimize proposal. There's no general way to
    # verify an arbitrary Scryfall-style template against this app's own
    # card data, so -- for the same reason optimize_builder_combos
    # excludes these from its swap proposals -- both "included" and
    # "almost_included" exclude any combo with a `requires` entry here,
    # at the shared source, so every consumer (Optimize, the Analyze
    # modal's Combo Reference, the static report, the battle card) stays
    # consistent automatically rather than needing the same fix in four
    # separate places.
    included = [c for c in (_simplify_combo(c) for c in results.get("included") or []) if not c.get("requires")]
    almost_raw = sorted(results.get("almostIncluded") or [], key=lambda c: c.get("popularity") or 0, reverse=True)
    almost_simplified = [_simplify_combo(c, deck_names) for c in almost_raw]
    almost_simplified = [c for c in almost_simplified if not c.get("requires")]
    almost_total = len(almost_simplified)
    almost = almost_simplified[:max_almost]
    return {"included": included, "almost_included": almost, "almost_total": almost_total}


# Cards Commander Spellbook flags as mass land denial that Brewlist doesn't count (normalized names). WotC's wording is
# cards that "regularly" destroy or deny four or more lands per player (Introducing Commander Brackets Beta); Liliana,
# Dreadhorde General only does it with her -9 ultimate, once, after turns of building up.
NOT_MASS_LAND_DENIAL = {"liliana, dreadhorde general"}


def _local_bracket_flags(entries: list[CardEntry]) -> dict | None:
    """The two flags per card from the card database's Scryfall tags (the same tags Commander Spellbook sets them from);
    None when the database was built without them."""
    flagged = bracket_flags_in_index()
    if not flagged:
        return None
    denial, turns = set(flagged["massLandDenial"]), set(flagged["extraTurn"])
    return {
        key: {"massLandDenial": key in denial and key not in NOT_MASS_LAND_DENIAL, "extraTurn": key in turns}
        for key in (normalize_name(e.name) for e in entries)
    }


def estimate_deck_bracket(entries: list[CardEntry], rating: bool = False) -> dict | None:
    """{"cards": normalized_name -> {"massLandDenial": bool, "extraTurn": bool}, "tag": Commander Spellbook's own
    power/style rating (see BRACKET_TAG_LABELS) or None}. The flags come from the card database when it has them, and
    then their server is only asked when the rating is wanted; otherwise both come from the server. None when the flags
    can't be had (see module note above)."""
    local = _local_bracket_flags(entries)
    if local is not None and not rating:
        return {"tag": None, "cards": local}
    payload = _commander_spellbook_deck_payload(entries)
    data = _commander_spellbook_post("estimate-bracket", payload, SPELLBOOK_RATING_TIMEOUT if local is not None else 15)
    answered = data is not None and "bracketTag" in data
    if local is not None:
        return {"tag": data["bracketTag"] if answered else None, "cards": local}
    if not answered:
        return None
    cards = {}
    for c in data.get("cards") or []:
        name = (c.get("card") or {}).get("name")
        if name:
            cards[normalize_name(name)] = {
                "massLandDenial": bool(c.get("massLandDenial")) and normalize_name(name) not in NOT_MASS_LAND_DENIAL,
                "extraTurn": bool(c.get("extraTurn")),
            }
    return {"tag": data["bracketTag"], "cards": cards}


# WotC's published deck-building rules per bracket, as of the December 14, 2026 Brackets Beta Update and the Commander
# format page (magic.wizards.com/en/formats/commander), both read directly, not paraphrased from memory:
#   Bracket 1 (Exhibition) / Bracket 2 (Battlecruiser): no Game Changers, no intent to take multiple extra turns, no
#     two-card combos, no mass land denial. The two aren't otherwise distinguishable from a decklist (the difference is
#     theme and polish, not a rule), so this estimator reports "1-2".
#   Bracket 3 (Clash): up to 3 Game Changers, none from the Permanent Fast Mana category; the same extra-turn,
#     two-card-combo and mass-land-denial limits as above.
#   Bracket 4 (High-Power): up to 6 Game Changers, at most 3 of them Permanent Fast Mana; extra turns and combos are
#     allowed; no mass land denial.
#   Bracket 5 (Unlimited): no restrictions. A deck that fits Bracket 4's limits can still be played as a 5 by intent,
#     which a decklist can't show, so "4" here means "fits Bracket 4 or any bracket above it".
# Extra turns are judged by intent: "do you intend to take more than one additional turn?" WotC's own rule of thumb is
# no more than one extra-turn card per deck, which is what the count below uses. Two-card combos and extra turns count
# only when a deck is built to do them; the estimator can't tell, so it counts every one it finds.
BRACKET_RULES_VERSION = 4   # 4: a pair that only makes a lock (no infinite loop, no win) no longer counts as a two-card combo
WOTC_BRACKET_GAME_CHANGER_MAX = {1: 0, 2: 0, 3: 3, 4: 6}
WOTC_BRACKET_FAST_MANA_MAX = {1: 0, 2: 0, 3: 0, 4: 3}
EXTRA_TURN_LOW_QUANTITY_MAX = 1
# The Game Changers in the "Permanent Fast Mana" category (normalized names), copied from the Commander format page on
# 2026-12-14. MTGJSON and Scryfall don't carry the categories. Sol Ring is deliberately not one of them.
PERMANENT_FAST_MANA = frozenset({
    "serra's sanctum", "gaea's cradle", "ancient tomb", "chrome mox", "gemstone caverns", "grim monolith", "lion's eye diamond",
    "mana vault", "mishra's workshop", "mox amber", "mox diamond", "mox opal",
})
WOTC_BRACKET_LABELS = {
    "1-2": "Exhibition / Battlecruiser", "3": "Clash", "4": "High-Power", "5": "Unlimited", "4+": "High-Power / Unlimited",
}


def estimate_wotc_bracket(
    game_changers_count: int, has_two_card_combo: bool, has_mass_land_denial: bool, extra_turn_count: int,
    fast_mana_count: int = 0,
) -> tuple[str, str] | None:
    """The lowest of WotC's Commander Brackets whose published limits (see the notes above) a deck fits, as
    (short label, name): "1-2", "3", "4" or "5". Every input is data build_comparison already has (Game Changers and how
    many of them are Permanent Fast Mana, the mass-land-denial and extra-turn flags, and completed combos, all from the
    Commander Spellbook calls it already makes), so it costs no extra request. Brackets 1 and 2 can't be told apart from a
    decklist, and a Bracket 4 deck can be played as a 5 by intent."""
    def label(key):
        return (key, WOTC_BRACKET_LABELS[key])

    if has_mass_land_denial:
        return label("5")
    if game_changers_count == 0 and not has_two_card_combo and extra_turn_count <= EXTRA_TURN_LOW_QUANTITY_MAX:
        return label("1-2")
    if (game_changers_count <= WOTC_BRACKET_GAME_CHANGER_MAX[3] and fast_mana_count <= WOTC_BRACKET_FAST_MANA_MAX[3]
            and not has_two_card_combo and extra_turn_count <= EXTRA_TURN_LOW_QUANTITY_MAX):
        return label("3")
    if game_changers_count <= WOTC_BRACKET_GAME_CHANGER_MAX[4] and fast_mana_count <= WOTC_BRACKET_FAST_MANA_MAX[4]:
        return label("4")
    return label("5")


_LOOP_LOCK_WIN_RE = re.compile(r"infinite|\block\b|win the game|loses? the game", re.I)


def creates_loop_lock_or_win(combo: dict) -> bool:
    """Whether a combo makes an infinite (or near-infinite) loop, a lock, or wins the game: the kind of two-card combo
    Brackets 1 to 3 bar. A pair whose only result is something smaller (a draw, a one-off effect) isn't one."""
    return any(_LOOP_LOCK_WIN_RE.search(p) for p in combo.get("produces") or [])


_ENDS_THE_GAME_RE = re.compile(r"infinite|win the game|loses? the game", re.I)


def is_lock_only(combo: dict) -> bool:
    """A combo whose results are a lock and nothing that ends the game: no infinite loop, no win. Commander Spellbook tags many
    stalls and protection engines "Lock" (Glacial Chasm with Icetill Explorer, say). They match the rule's word "lock" but can't
    win or loop, so the bracket estimate treats them as a softer case: shown as a warning, not counted as a two-card combo."""
    return not any(_ENDS_THE_GAME_RE.search(str(p)) for p in combo.get("produces") or [])


def counts_as_two_card_combo(combo: dict) -> bool:
    return len(combo.get("uses") or []) <= 2 and creates_loop_lock_or_win(combo) and not is_lock_only(combo)


def _has_two_card_combo(combos: dict) -> bool:
    return any(counts_as_two_card_combo(c) for c in (combos.get("included") or []))


def deck_wotc_bracket(entries: list[CardEntry]) -> tuple[str, str] | None:
    """The bracket build_comparison would report for a Commander deck, without pricing it (the Decks page tiles). None when
    it can't be said: Commander Spellbook unreachable, or no Game Changers list because the card database isn't built."""
    game_changers = game_changers_in_index()
    if not game_changers:
        return None
    combos = find_deck_combos(entries)
    estimate = estimate_deck_bracket(entries) if combos is not None else None
    if estimate is None:
        return None
    flags = [estimate["cards"].get(normalize_name(e.name)) or {} for e in entries]
    return estimate_wotc_bracket(
        sum(1 for e in entries if normalize_name(e.name) in game_changers),
        _has_two_card_combo(combos),
        any(f.get("massLandDenial") for f in flags),
        sum(1 for f in flags if f.get("extraTurn")),
        sum(1 for e in entries if normalize_name(e.name) in game_changers and normalize_name(e.name) in PERMANENT_FAST_MANA),
    )


def price_for_printing(scryfall_prices: dict, printing: OwnedPrinting) -> float | None:
    """Pick the right price field for a specific owned printing/finish, falling
    back to whatever finish that printing *does* have priced rather than nothing."""
    if printing.etched and scryfall_prices.get("usd_etched"):
        return float(scryfall_prices["usd_etched"])
    if printing.foil and scryfall_prices.get("usd_foil"):
        return float(scryfall_prices["usd_foil"])
    if scryfall_prices.get("usd"):
        return float(scryfall_prices["usd"])
    if scryfall_prices.get("usd_foil"):
        return float(scryfall_prices["usd_foil"])
    if scryfall_prices.get("usd_etched"):
        return float(scryfall_prices["usd_etched"])
    return None


def select_used_printings(
    owned_card: OwnedCard, owned_used: int, prefer_foil: bool, want_id: str | None = None
) -> tuple[list[tuple[OwnedPrinting, int]], int]:
    """Pick which specific owned printings cover the `owned_used` copies that
    go into this deck. First the exact printing the decklist names (`want_id`,
    in the finish it wants), so a card you own just as the deck lists it shows
    and counts as that very card; then the finish the decklist wants. Returns
    (picks, remainder) where remainder is copies not covered by any printing
    that has a Scryfall ID on file (e.g. a row that failed to match on import)."""
    printings = sorted(owned_card.printings, key=lambda p: (not (want_id and p.scryfall_id == want_id and p.foil == prefer_foil),
                                                            p.foil != prefer_foil, -printing_art_score(p.scryfall_id)))
    remaining = owned_used
    picks: list[tuple[OwnedPrinting, int]] = []
    for p in printings:
        if remaining <= 0:
            break
        take = min(p.quantity, remaining)
        if take > 0:
            picks.append((p, take))
            remaining -= take
    return picks, remaining


# --------------------------------------------------------------------------
# Categorization, pricing & comparison
# --------------------------------------------------------------------------

def _front_types(type_line: str | None) -> set[str]:
    """The card types on the front face: "Artifact Land" -> {"Artifact", "Land"}. A back face ("Sorcery // Land") and
    subtypes ("Creature \u2014 Lander") are left out."""
    return set((type_line or "").split("//")[0].split("\u2014")[0].split())


def is_land(type_line: str | None) -> bool:
    """Whether the card is a land: Artifact, Enchantment and Creature lands are; a spell with a land on its back isn't."""
    return "Land" in _front_types(type_line)


def is_typed_land(type_line: str | None) -> bool:
    """A land that is also an artifact, enchantment or creature (Great Furnace, Urza's Saga, Dryad Arbor). It fills a land
    slot, but what it does as that other type (an artifact count, a tutor) still counts."""
    types = _front_types(type_line)
    return "Land" in types and bool(types & {"Artifact", "Enchantment", "Creature"})


def categorize(type_line: str) -> str:
    if is_land(type_line):  # first: a land counts as a land whatever else it is
        return "Lands"
    for bucket in TYPE_PRECEDENCE:
        if bucket in type_line:
            return PLURALS.get(bucket, bucket if bucket.endswith("s") else bucket + "s")
    return "Other"


# --------------------------------------------------------------------------
# Shopping-list grouping (by color, the way a store's binders are organized)
# --------------------------------------------------------------------------

WUBRG = ["W", "U", "B", "R", "G"]
COLOR_NAMES = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green"}
_GROUP_RANK = {"Colors": 0, "Artifacts": 1, "Lands": 2}
_SUBGROUP_RANK = {"Multicolor": 0, "White": 1, "Blue": 2, "Black": 3, "Red": 4, "Green": 5, "Colorless": 99}


# --------------------------------------------------------------------------
# Deck analysis -- mana curve, color/mana-source breakdown, sample hand.
# Pure functions over a list[CardEntry] (post-build_comparison, so
# .cmc/.mana_cost/.color_identity are populated) -- no UI dependencies,
# consumed by render_html.
# --------------------------------------------------------------------------

def parse_mana_pips(mana_cost: str) -> list[str]:
    """Splits a mana cost string like "{2}{W/U}{W}" into its ordered pip
    tokens ["2", "W/U", "W"] (braces stripped, "/" kept) -- see
    mana_img for turning one token into an icon."""
    return re.findall(r"\{([^}]+)\}", mana_cost or "")



def mana_curve_data(entries: list[CardEntry]) -> list[dict]:
    """Buckets `entries` by rounded mana value (0..6, with a "7+" catch-
    all), excluding lands, split into permanent vs instant/sorcery counts
    per bucket -- the same "Permanents vs Spells" split Moxfield's own
    Cost Analysis chart uses. Quantities are weighted by
    CardEntry.quantity. Always returns all 8 buckets (0 to "7+"), zero-
    filled, so the chart has a stable shape to render."""
    buckets: dict[int, dict[str, int]] = {}
    for e in entries:
        cat = categorize(e.type_line)
        if cat in ("Lands", "Basic Lands"):
            continue
        cmc_bucket = min(round(e.cmc), 7)
        b = buckets.setdefault(cmc_bucket, {"permanents": 0, "spells": 0})
        if cat in ("Instants", "Sorceries"):
            b["spells"] += e.quantity
        else:
            b["permanents"] += e.quantity
    return [
        {
            "cmc": i, "label": "7+" if i == 7 else str(i),
            "permanents": buckets.get(i, {}).get("permanents", 0),
            "spells": buckets.get(i, {}).get("spells", 0),
        }
        for i in range(8)
    ]


def color_pip_breakdown(entries: list[CardEntry]) -> dict[str, int]:
    """{"W": n, "U": n, ...} counts of mana-cost pips across the deck
    (non-land entries only, weighted by quantity) -- a hybrid symbol like
    {W/U} counts toward both colors, same caveat Moxfield's own Color
    Analysis states ("the percentages will not add up to 100% if you
    have multi-color cards")."""
    counts = {c: 0 for c in WUBRG}
    for e in entries:
        if categorize(e.type_line) in ("Lands", "Basic Lands"):
            continue
        for token in parse_mana_pips(e.mana_cost):
            for c in WUBRG:
                if c in token:
                    counts[c] += e.quantity
    return counts


_MANA_ADD_CLAUSE_RE = re.compile(r"\bAdd\b([^.\n]*)")
_BASIC_LAND_TYPES = (("Plains", "W"), ("Island", "U"), ("Swamp", "B"), ("Mountain", "R"), ("Forest", "G"))


def colors_produced(type_line: str | None, oracle_text: str | None) -> set[str]:
    """The colors of mana a card can make: the basic land types on a land (each gives its own mana) plus every colored
    symbol after an "Add" in its text, and all five for "any color". Used so a budget alternative to a dual land or mana
    rock has to fix at least the same colors."""
    out: set[str] = set()
    tl = type_line or ""
    if "Land" in tl:
        subtypes = tl.split("\u2014", 1)[1] if "\u2014" in tl else ""
        out |= {c for t, c in _BASIC_LAND_TYPES if re.search(r"\b" + t + r"\b", subtypes)}
    for m in _MANA_ADD_CLAUSE_RE.finditer(oracle_text or ""):
        seg = m.group(1)
        out |= set(re.findall(r"\{([WUBRG])\}", seg))
        if re.search(r"any (?:one )?color|any type|mana of any", seg, re.I):
            out |= set(WUBRG)
    return out


_MANA_SOURCE_RE = {c: re.compile(r"Add(?:[^.]*?)\{" + c + r"\}") for c in WUBRG}
_MANA_SOURCE_ANY_COLOR_RE = re.compile(r"add one mana of any color", re.IGNORECASE)


def mana_source_counts(entries: list[CardEntry], gameplay: dict[str, dict]) -> dict[str, int]:
    """Best-effort heuristic count of "mana sources" per color -- lands
    whose color_identity includes that color (color_identity for a land
    is itself derived from its actual mana abilities, so this is reliable
    for lands specifically), plus any other permanent whose oracle text
    (from gameplay_data_in_index) contains an "Add {X}"-style mana
    ability for that color. Cards worded as "add one mana of any color"
    (Command Tower, Arcane Signet, City of Brass, ...) -- extremely common
    in Commander and NOT caught by a literal {X} search -- are special-
    cased to count as a source for every color actually in the deck
    (color_identity across all entries). This is a heuristic, not a
    rules-accurate mana-base analyzer -- it won't catch every unusual
    wording -- same non-AI-guess framing already used for budget-
    alternative suggestions and the deck builder's suggest engine."""
    deck_colors: set[str] = set()
    for e in entries:
        deck_colors.update(e.color_identity or [])

    counts = {c: 0 for c in WUBRG}
    for e in entries:
        is_land = categorize(e.type_line) in ("Lands", "Basic Lands")
        oracle_text = (gameplay.get(normalize_name(e.name)) or {}).get("oracle_text") or ""
        colors = {c for c in WUBRG if is_land and c in (e.color_identity or [])}
        colors |= {c for c in WUBRG if _MANA_SOURCE_RE[c].search(oracle_text)}
        if _MANA_SOURCE_ANY_COLOR_RE.search(oracle_text):
            colors |= deck_colors
        for c in colors:
            counts[c] += e.quantity
    return counts


def shopping_group(entry: CardEntry) -> tuple[str, str]:
    """Groups a card the way a physical store organizes its binders: Lands and
    Artifacts are their own top-level groups; everything else falls under
    Colors, subdivided into the five single-color bins, one Multicolor bin (a
    store keeps one gold binder, not one per exact color pair), and Colorless.
    Returns (group, subgroup) -- subgroup is "" for Lands/Artifacts."""
    if is_land(entry.type_line):
        return "Lands", ""
    if "Artifact" in entry.type_line:
        return "Artifacts", ""
    colors = [c for c in WUBRG if c in entry.color_identity]
    if not colors:
        subgroup = "Colorless"
    elif len(colors) == 1:
        subgroup = COLOR_NAMES[colors[0]]
    else:
        subgroup = "Multicolor"
    return "Colors", subgroup


def shopping_group_rank(group: str, subgroup: str) -> str:
    """Zero-padded sort key so a plain string comparison in JS orders groups
    correctly: Colors (mono x5, Multicolor, Colorless), Artifacts, Lands."""
    g = _GROUP_RANK.get(group, 9)
    s = _SUBGROUP_RANK.get(subgroup, 50)
    return f"{g:02d}{s:03d}"


def best_prices(entry: CardEntry, foil: bool | None = None, max_results: int = 3,
                 strict: bool = False, stores: set[str] | None = None) -> list[tuple[str, float, str]]:
    """Returns up to max_results (store, price, url) tuples, cheapest first.

    `foil` picks which finish to price -- defaults to the finish the decklist entry
    itself specifies (entry.is_foil). Foil and nonfoil prices come from separate
    fields and can differ a lot, so pass foil=True/False explicitly to price the
    other finish.

    Prefers the cheapest price found across *every* printing of the card at
    each of TCGPlayer/Card Kingdom/ManaPool (see ensure_price_index /
    entry.cheapest_nonfoil/foil) -- a true baseline, since whichever single
    printing the source decklist entry happens to reference can be a rare,
    dramatically more expensive alt-art. Falls back to the decklist's own
    referenced-printing price/link data if no baseline price was found for
    this finish (e.g. the lookup failed or the card couldn't be resolved).

    By default, if the requested finish has no listed price, we fall back to
    whatever finish *is* priced (better than showing nothing). Pass
    strict=True to disable that fallback -- used when a caller wants to know
    specifically whether that finish is priced (e.g. the HTML foil/nonfoil toggle).

    `stores`, if given, restricts results to those store labels (see
    STORE_LABELS) -- only matters for the raw decklist-price fallback below,
    since entry.cheapest_nonfoil/foil is already filtered by store preference
    when build_comparison sets it.
    """
    want_foil = entry.is_foil if foil is None else foil

    cheapest = entry.cheapest_foil if want_foil else entry.cheapest_nonfoil
    if not cheapest and not strict:
        cheapest = entry.cheapest_nonfoil if want_foil else entry.cheapest_foil
    if cheapest:
        return cheapest[:max_results]

    results = []
    for label, nonfoil_key, foil_key, nonfoil_url_key, foil_url_key in STORES:
        if stores is not None and label not in stores:
            continue
        key = foil_key if want_foil else nonfoil_key
        price = entry.prices.get(key)
        if price in (None, 0) and not strict:
            other_key = nonfoil_key if want_foil else foil_key
            price = entry.prices.get(other_key)
        if price in (None, 0):
            continue

        url_key = foil_url_key if want_foil else nonfoil_url_key
        url = entry.urls.get(url_key)
        if not url:
            continue
        if label == "CK" and not url.startswith("http"):
            url = CARD_KINGDOM_BASE + url

        results.append((label, float(price), url))

    results.sort(key=lambda r: r[1])
    return results[:max_results]


def priced_for_finish(entry: CardEntry, want_foil: bool, max_results: int = 3):
    """Prefer `want_foil`'s pricing; if that finish isn't listed anywhere, fall
    back to the other finish rather than showing nothing. Returns
    (price_list, used_foil) -- used_foil tells you which finish the prices
    actually reflect, in case that differs from what was requested."""
    results = best_prices(entry, foil=want_foil, max_results=max_results, strict=True)
    if results:
        return results, want_foil
    fallback = best_prices(entry, foil=not want_foil, max_results=max_results, strict=True)
    return fallback, (not want_foil)


def build_comparison(
    entries: list[CardEntry], owned_collection: dict[str, OwnedCard], ignore_basics: bool,
    overrides: dict[str, int] | None = None, on_progress=None,
    is_commander_format: bool = False, stores: list[str] | None = None,
) -> tuple[list[str], dict[str, list[CardResult]], dict]:
    # Which stores (TCGP/CK/MP) to show pricing from -- see load_store_prefs.
    # Defaults to the saved preference (every store, until the user narrows
    # it from the web app's initial screen) when the caller doesn't pass one
    # explicitly.
    selected_stores = set(stores) if stores is not None else set(load_store_prefs())
    # Pass 1: figure out have/shortfall per entry, and which exact owned
    # printings (by Scryfall ID) cover the copies that go into this deck.
    # `overrides` reserves copies for other decks (saved from a previous HTML
    # report run) -- they're subtracted from `have` before anything else, so a
    # reserved card behaves exactly like a genuinely-missing one.
    per_entry = []
    needed_ids: set[str] = set()
    for e in entries:
        owned_card = owned_collection.get(normalize_name(e.name))
        raw_have = owned_card.total if owned_card else 0
        reserved_qty = (overrides or {}).get(normalize_name(e.name), 0)
        have = max(0, raw_have - reserved_qty)
        shortfall = max(0, e.quantity - have)
        owned_used = e.quantity - shortfall

        picks: list[tuple[OwnedPrinting, int]] = []
        remainder = 0
        if owned_card and owned_used:
            picks, remainder = select_used_printings(owned_card, owned_used, prefer_foil=e.is_foil, want_id=e.scryfall_id)
            needed_ids.update(p.scryfall_id for p, _ in picks)

        if owned_card and reserved_qty:  # price the reserved copies too (they are worth something if un-reserved)
            held = min(reserved_qty, max(0, e.quantity - owned_used), owned_card.total)
            if held:
                needed_ids.update(p.scryfall_id for p, _ in select_used_printings(owned_card, held, prefer_foil=e.is_foil, want_id=e.scryfall_id)[0])

        per_entry.append((e, have, shortfall, owned_used, picks, remainder, reserved_qty))

    # Every card already in this decklist, by normalized name -- a budget
    # alternative (see the owned_alternatives/cheaper_alternatives pass
    # below) has to actually be something you could *add*, not a card
    # that's already committed to the deck itself (real bug, user-
    # reported: a "You already own" alternative for one missing card
    # pointed at a totally different card that was already in the same
    # deck -- since it's already in, it isn't a real substitution option
    # for anything).
    deck_names = {normalize_name(e.name) for e in entries}

    # Pass 2: price everything from the local MTGJSON-derived index (see
    # ensure_price_index) -- this covers owned-card exact-printing pricing
    # (matched by Scryfall ID), cheapest-across-printings pricing for every
    # card, and (for Commander decks) Game Changers/legality, all as local
    # lookups once the index is warm. The index only triggers a real
    # download when it's missing or older than a week (see
    # PRICE_INDEX_MAX_AGE_DAYS) -- that's the only case this pass is
    # genuinely slow; otherwise every card in a deck resolves instantly with
    # zero network calls.
    by_name = ensure_price_index(on_progress=on_progress)
    scryfall_prices = scryfall_prices_in_index()
    price_cache: dict[str, dict] = {}
    live_fallback_ids = set()
    for sid in needed_ids:
        hit = scryfall_prices.get(sid)
        if hit:
            price_cache[sid] = hit
        else:
            live_fallback_ids.add(sid)
    if live_fallback_ids:
        # Rare: a printing too new for the last index build (MTGJSON's data
        # is only as fresh as the last weekly refresh). A live per-ID lookup
        # for just these stragglers, not the common case.
        price_cache.update(fetch_scryfall_prices_by_id(live_fallback_ids))

    game_changers_count = 0
    fast_mana_count = 0
    game_changers_names: list[str] = []
    banned_count = 0
    # Game Changers/legality are Commander-bracket concepts -- meaningless
    # (and misleading) outside that format, so both are gated on it.
    game_changers = game_changers_in_index() if is_commander_format else set()
    commander_legality = commander_legality_in_index() if is_commander_format else {}
    # Mana value/cost, unlike the above, is meaningful for every format --
    # used by render_html's mana curve/color breakdown/sample-hand
    # sections regardless of is_commander_format. Neither Moxfield's nor
    # Archidekt's decklist JSON reliably carries this, and a brew's cards
    # never had it at all, so it always comes from here.
    gameplay = gameplay_data_in_index()
    for e in entries:
        hit = by_name.get(normalize_name(e.name)) or {}
        nonfoil_list = [tuple(t) for t in hit["nonfoil"]] if hit.get("nonfoil") else []
        foil_list = [tuple(t) for t in hit["foil"]] if hit.get("foil") else []
        e.cheapest_nonfoil = [t for t in nonfoil_list if t[0] in selected_stores] or None
        e.cheapest_foil = [t for t in foil_list if t[0] in selected_stores] or None
        e.price_trend_nonfoil = hit.get("nonfoil_trend")
        e.price_trend_foil = hit.get("foil_trend")
        if "CM" in selected_stores:
            e.cardmarket_nonfoil = tuple(hit["cardmarket_nonfoil"]) if hit.get("cardmarket_nonfoil") else None
            e.cardmarket_foil = tuple(hit["cardmarket_foil"]) if hit.get("cardmarket_foil") else None
        gp = gameplay.get(normalize_name(e.name))
        if gp:
            e.cmc = gp.get("cmc") or 0.0
            e.mana_cost = gp.get("mana_cost") or ""
            if not e.color_identity:
                e.color_identity = gp.get("color_identity") or []
        if is_commander_format:
            e.is_game_changer = normalize_name(e.name) in game_changers
            if e.is_game_changer:
                game_changers_count += 1
                fast_mana_count += normalize_name(e.name) in PERMANENT_FAST_MANA
                game_changers_names.append(e.name)
            e.commander_legality = commander_legality.get(normalize_name(e.name))
            if e.commander_legality and e.commander_legality != "Legal":
                banned_count += 1

    # Commander Spellbook lookups (answered from this computer's copies when
    # there are any), only for Commander decks (both the combos and the bracket tag are
    # Commander-specific concepts). Best-effort: either call can return None
    # (network hiccup, service down) without affecting anything else here.
    combos = None
    bracket_estimate = None
    if is_commander_format:
        if on_progress:
            on_progress(0, 0, "combos")
        combos = find_deck_combos(entries)
        bracket_estimate = estimate_deck_bracket(entries, rating=True)
        if bracket_estimate:
            for e in entries:
                info = bracket_estimate["cards"].get(normalize_name(e.name))
                if info:
                    e.mass_land_denial = info["massLandDenial"]
                    e.extra_turn = info["extraTurn"]

    # Our own estimate of WotC's official Bracket (1-5), from their own
    # published rules -- see estimate_wotc_bracket. Needs both Commander
    # Spellbook calls above to have actually succeeded (mass-land-denial/
    # extra-turn flags come from bracket_estimate, two-card-combo detection
    # from combos) -- if either failed, we don't have a full enough signal
    # to estimate responsibly, so this stays None rather than risk an
    # under-informed (and likely too-low) guess.
    # Computed unconditionally (default False/0 when the Spellbook calls
    # above didn't succeed, matching CardEntry.mass_land_denial/extra_turn's
    # own defaults) so the builder's Analyze modal can show these as plain
    # rule-0 facts even on the rare request where wotc_bracket itself stays
    # None -- see totals below.
    has_mass_land_denial = any(e.mass_land_denial for e in entries)
    extra_turn_count = sum(1 for e in entries if e.extra_turn)
    wotc_bracket = None
    if is_commander_format and bracket_estimate and combos is not None:
        wotc_bracket = estimate_wotc_bracket(game_changers_count, _has_two_card_combo(combos), has_mass_land_denial, extra_turn_count, fast_mana_count)

    budget_alt = budget_alt_data_in_index()
    gameplay_lookup = gameplay_data_in_index()
    # The deck's colors (its commander's color identity), when it has a commander: a mana source that makes "any color" only
    # has to be matched in the colors this deck can actually use.
    deck_identity = {c for e in entries if e.section == "commander" for c in (e.color_identity or [])}

    buckets: dict[str, list[CardResult]] = {}
    totals = {
        "owned": 0, "missing": 0,
        "cost_nonfoil": 0.0, "cost_foil": 0.0,
        "deck_value": 0.0, "owned_value": 0.0,
        "unpriced_count": 0,  # cards (owned or missing) we couldn't find any price for
        "game_changers": game_changers_count,  # only meaningful when is_commander_format was set
        "game_changers_names": sorted(game_changers_names),
        "banned_count": banned_count,  # only meaningful when is_commander_format was set
        "combos": combos,  # {"included": [...], "almost_included": [...], "almost_total": N} or None
        "bracket_tag": bracket_estimate["tag"] if bracket_estimate else None,
        "wotc_bracket": wotc_bracket,  # (short_label, full_name) e.g. ("3", "Clash"), or None
        "mass_land_denial": has_mass_land_denial,  # only meaningful when is_commander_format was set
        "flags_unknown": bool(is_commander_format and bracket_estimate is None),  # then the two flags aren't "no"
        "mass_land_denial_names": sorted({e.name for e in entries if e.mass_land_denial}),
        "extra_turn_names": sorted({e.name for e in entries if e.extra_turn}),
        "extra_turn_count": extra_turn_count,  # only meaningful when is_commander_format was set
    }

    swap_candidates: list[tuple[float, float, CardEntry, int]] = []  # missing cards that have an owned stand-in
    for e, have, shortfall, owned_used, picks, remainder, reserved_qty in per_entry:
        if ignore_basics and "Basic" in e.type_line and "Land" in e.type_line:
            bucket = "Basic Lands"
        else:
            bucket = categorize(e.type_line)

        prices = best_prices(e, stores=selected_stores) if shortfall else []

        if shortfall and prices and prices[0][1] >= BUDGET_ALT_MIN_PRICE:
            self_price = prices[0][1]
            self_norm = normalize_name(e.name)
            self_is_land = is_land(e.type_line)
            # An alternative to a dual land or a mana rock has to make at least the same colors (Tundra's tag holds every
            # dual land of every color pair; only the ones that also make white and blue are real alternatives).
            self_info = gameplay_lookup.get(self_norm) or {}
            self_colors = colors_produced(e.type_line, self_info.get("oracle_text")) & (deck_identity or set(WUBRG))
            # ...and it has to be something that deck could actually play: inside the deck's colors (the card's own colors when
            # there is no commander), and a creature only stands in for a creature.
            self_ci = set(self_info.get("color_identity") or e.color_identity or [])
            allowed_ci = deck_identity or self_ci
            self_is_creature = "Creature" in e.type_line.split("\u2014")[0]
            tag_id = budget_alt["tag_by_name"].get(self_norm)
            group = budget_alt["groups"].get(tag_id) if tag_id else None
            if (budget_alt["tag_labels"].get(tag_id) or "").lower() in BUDGET_ALT_META_TAGS:
                group = None  # a name/art/joke tag says nothing about what the card does
            if group:
                owned_alts: list[tuple[str, str | None]] = []
                cheap_candidates: list[tuple[str, float, str | None]] = []
                for member_norm, member_display, member_is_land, member_scryfall_id in group:
                    if member_norm == self_norm or member_is_land != self_is_land or member_norm in deck_names:
                        continue
                    member_info = gameplay_lookup.get(member_norm) or {}
                    if member_info:
                        if not set(member_info.get("color_identity") or []) <= allowed_ci:
                            continue
                        if ("Creature" in (member_info.get("type_line") or "").split("\u2014")[0]) != self_is_creature:
                            continue
                        if self_colors and not self_colors <= colors_produced(member_info.get("type_line"), member_info.get("oracle_text")):
                            continue
                    member_owned = owned_collection.get(member_norm)
                    if member_owned and member_owned.total > 0:
                        # Show *your* printing's art, not a generic one --
                        # same reasoning as _display_scryfall_id for owned
                        # card tiles.
                        owned_id = member_owned.printings[0].scryfall_id if member_owned.printings else member_scryfall_id
                        owned_alts.append((member_display, owned_id))
                        continue
                    member_hit = by_name.get(member_norm) or {}
                    member_prices = [p for _label, p, _url in (member_hit.get("nonfoil") or [])]
                    if member_prices:
                        cheapest = min(member_prices)
                        if cheapest < self_price:
                            cheap_candidates.append((member_display, cheapest, member_scryfall_id))
                if owned_alts or cheap_candidates:
                    e.cheaper_alt_tag = budget_alt["tag_labels"].get(tag_id)
                    e.owned_alt_pool = [name for name, _id in owned_alts]
                    if owned_alts:
                        e.owned_alternatives = owned_alts[:BUDGET_ALT_MAX_RESULTS]
                    if cheap_candidates:
                        cheap_candidates.sort(key=lambda c: c[1])
                        e.cheaper_alternatives = cheap_candidates[:BUDGET_ALT_MAX_RESULTS]

        owned_value = 0.0
        for printing, qty in picks:
            price = price_for_printing(price_cache.get(printing.scryfall_id) or {}, printing)
            if price is not None:
                owned_value += price * qty
            else:
                totals["unpriced_count"] += 1
        if remainder:
            # Copies with no identified printing (e.g. missing Scryfall ID on
            # import) -- fall back to the deck's own reference-printing price.
            fallback = best_prices(e, stores=selected_stores)
            if fallback:
                owned_value += fallback[0][1] * remainder
            else:
                totals["unpriced_count"] += 1

        # The copies this deck wanted but a saved reservation took away, valued as the owned copies they are, so the report can
        # offer "un-reserve" and move the numbers back correctly.
        reserved_value = 0.0
        held_back = min(reserved_qty, max(0, e.quantity - owned_used)) if reserved_qty else 0
        if held_back:
            oc = owned_collection.get(normalize_name(e.name))
            if oc and oc.printings:
                for printing, qty in select_used_printings(oc, min(held_back, oc.total), prefer_foil=e.is_foil, want_id=e.scryfall_id)[0]:
                    price = price_for_printing(price_cache.get(printing.scryfall_id) or {}, printing)
                    if price is not None:
                        reserved_value += price * qty

        totals["owned_value"] += owned_value
        totals["deck_value"] += owned_value

        if shortfall:
            totals["owned"] += owned_used
            totals["missing"] += shortfall
            nonfoil_prices = best_prices(e, foil=False, stores=selected_stores)
            foil_prices = best_prices(e, foil=True, stores=selected_stores)
            if nonfoil_prices:
                totals["cost_nonfoil"] += nonfoil_prices[0][1] * shortfall
            if foil_prices:
                totals["cost_foil"] += foil_prices[0][1] * shortfall
            if e.owned_alt_pool and nonfoil_prices:
                swap_candidates.append((nonfoil_prices[0][1], foil_prices[0][1] if foil_prices else nonfoil_prices[0][1], e, shortfall))
            if prices:
                totals["deck_value"] += prices[0][1] * shortfall
            else:
                totals["unpriced_count"] += 1
        else:
            totals["owned"] += e.quantity

        owned_scryfall_id = picks[0][0].scryfall_id if picks else None
        owned_is_foil = picks[0][0].foil if picks else None
        owned_set_code = picks[0][0].set_code if picks else ""
        owned_collector_number = picks[0][0].collector_number if picks else ""
        buckets.setdefault(bucket, []).append(
            CardResult(
                e, have, shortfall, prices, owned_scryfall_id, owned_is_foil,
                owned_set_code, owned_collector_number, owned_value, reserved_qty, reserved_value,
            )
        )

    # What finishing the deck would cost if the owned stand-ins were used instead: each owned card fills at most one missing
    # copy, and the priciest missing cards pick first, so the saving is real rather than one owned card counted several times.
    used_alts: set[str] = set()
    swap_pairs: list[tuple[str, str]] = []
    swap_save_nonfoil = swap_save_foil = 0.0
    for price_nf, price_foil, e, shortfall in sorted(swap_candidates, key=lambda c: -c[0]):
        covered = 0
        for alt in e.owned_alt_pool or []:
            if covered >= shortfall:
                break
            if alt in used_alts:
                continue
            used_alts.add(alt)
            swap_pairs.append((e.name, alt))
            covered += 1
        swap_save_nonfoil += price_nf * covered
        swap_save_foil += price_foil * covered
    totals["swap_savings_nonfoil"] = swap_save_nonfoil
    totals["swap_savings_foil"] = swap_save_foil
    totals["swap_pairs"] = swap_pairs

    for cards in buckets.values():
        # Commander first in whatever bucket its type line lands it in
        # (e.g. "Creatures"), everything else alphabetical after it --
        # not a separate bucket of its own, just the lead card within
        # its natural one.
        cards.sort(key=lambda r: (r.entry.section != "commander", r.entry.name))

    bucket_names = sorted(buckets.keys(), key=lambda b: BUCKET_ORDER.index(b) if b in BUCKET_ORDER else len(BUCKET_ORDER))
    return bucket_names, buckets, totals


# --------------------------------------------------------------------------
# Rendering: markdown report + CSV
# --------------------------------------------------------------------------

def render_markdown(deck_name: str, deck_url: str, bucket_names: list[str],
                     buckets: dict[str, list[CardResult]], totals: dict) -> tuple[str, list[dict]]:
    lines: list[str] = [f"# {deck_name}", f"Source: {deck_url}", "",
                         f"Cards owned: **{totals['owned']}** &nbsp;|&nbsp; "
                         f"Cards missing: **{totals['missing']}** &nbsp;|&nbsp; "
                         f"Est. cost to complete (cheapest store per card): "
                         f"**${totals['cost_nonfoil']:.2f}** non-foil / **${totals['cost_foil']:.2f}** foil",
                         "",
                         f"Total deck value (today's market, priced by the finish you actually own): "
                         f"**${totals['deck_value']:.2f}** &nbsp;|&nbsp; "
                         f"owned portion: **${totals['owned_value']:.2f}**",
                         ""]
    missing_rows: list[dict] = []

    for bucket in bucket_names:
        cards = buckets[bucket]
        lines.append(f"## {bucket} ({len(cards)})")
        lines.append("")

        owned_lines, missing_lines = [], []
        for r in cards:
            e = r.entry
            commander_str = " (Commander)" if e.section == "commander" else ""
            if r.shortfall == 0:
                owned_lines.append(f"- [x] {e.name}{commander_str} (need {e.quantity}, have {r.have})")
            else:
                price_str = ""
                if r.best:
                    parts = [f"[{label} ${price:.2f}]({url})" for label, price, url in r.best]
                    price_str = " | " + " · ".join(parts)
                have_str = f", have {r.have}" if r.have else ""
                foil_str = " (foil)" if e.is_foil else ""
                missing_lines.append(
                    f"- [ ] {e.name}{commander_str}{foil_str} — need {r.shortfall} more "
                    f"(deck wants {e.quantity}{have_str}){price_str}"
                )
                missing_rows.append({
                    "name": e.name,
                    "bucket": bucket,
                    "needed": r.shortfall,
                    "foil": e.is_foil,
                    "cheapest_price": f"{r.best[0][1]:.2f}" if r.best else "",
                    "cheapest_store": r.best[0][0] if r.best else "",
                    "cheapest_url": r.best[0][2] if r.best else "",
                })

        if owned_lines:
            lines.append(f"**Already own ({len(owned_lines)}):**")
            lines.extend(owned_lines)
            lines.append("")
        if missing_lines:
            lines.append(f"**Need to acquire ({len(missing_lines)}):**")
            lines.extend(missing_lines)
            lines.append("")

    return "\n".join(lines), missing_rows


def write_missing_csv(path: str, rows: list[dict]) -> None:
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["name", "bucket", "needed", "foil", "cheapest_price",
                        "cheapest_store", "cheapest_url"],
        )
        writer.writeheader()
        writer.writerows(rows)


# --------------------------------------------------------------------------
# Rendering: standalone HTML report
# --------------------------------------------------------------------------

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>{title}</title>
<style>
:root {{
  --bg: #14110f;
  --bg-elevated: #1e1a17;
  --card-bg: #241f1b;
  --card-border: #3a322a;
  --text: #ece3d0;
  --text-dim: #9b8f7a;
  --accent: #e9c46a;
  --owned: #6fcf8a;
  --missing: #e8776a;
  --gold: #e9c46a;
  --shadow: 0 4px 16px rgba(0,0,0,0.4);
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif;
  --series-a: #6fa8c9;
  --scroll-thumb: #8a7d68;
  --scroll-track: #221d19;
}}
{light_css}a {{ color: var(--accent); }}
:root {{ scrollbar-color: var(--scroll-thumb) var(--scroll-track); }}
::-webkit-scrollbar {{ width: 13px; height: 13px; }}
::-webkit-scrollbar-track {{ background: var(--scroll-track); }}
::-webkit-scrollbar-thumb {{ background: var(--scroll-thumb); border-radius: 8px; border: 3px solid var(--scroll-track); }}
::-webkit-scrollbar-thumb:hover {{ background: var(--text-dim); }}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.4;
  min-height: 100vh;
}}
body::before {{
  content: "";
  position: fixed;
  inset: 0;
  background-image: var(--commander-bg-url, none);
  background-size: cover;
  background-position: center top;
  background-repeat: no-repeat;
  z-index: -2;
  pointer-events: none;
  opacity: 0;
  transition: opacity .9s ease;   /* faded in once the picture has loaded (the script at the end of the page) */
}}
body.has-backdrop::before {{ opacity: 1; }}
@media (prefers-reduced-motion: reduce) {{ body::before {{ transition: none; }} }}
body::after {{
  content: "";
  position: fixed;
  inset: 0;
  background: color-mix(in srgb, var(--bg) 80%, transparent);
  z-index: -1;
  pointer-events: none;
}}
header {{ max-width: 1560px; margin: 0 auto; padding: 40px 24px 0; }}
.header-top {{
  display: flex;
  align-items: flex-start;
  gap: 10px 16px;
}}
.header-title {{ min-width: 0; }}
h1 {{ font-family: var(--serif); font-weight: 600; font-size: 2rem; letter-spacing: 0.02em; color: var(--accent); margin: 0 0 4px; line-height: 1.1; }}
{wordmark_css}p.subtitle {{ color: var(--text-dim); margin: 0; }}
p.subtitle a {{ color: inherit; overflow-wrap: anywhere; }}
/* the filters stay on screen while the list scrolls under them */
.filter-bar {{ position: sticky; top: 0; z-index: 10; width: calc(100% - 48px); max-width: 1512px; margin: 0 auto; padding: 14px 18px;
  background: var(--bg-elevated); border: 1px solid var(--card-border); border-radius: 14px; box-shadow: var(--shadow); }}
.header-actions {{
  margin-left: auto;
  flex-shrink: 0;
  display: flex;
  gap: 8px;
}}
.kofi-link {{ display: flex; align-items: center; border-radius: 8px; overflow: hidden; }}
.kofi-link img {{ display: block; height: 30px; width: auto; }}
.kofi-link:hover {{ opacity: 0.85; }}
h2, .modal h2 {{ font-family: var(--serif); font-weight: 600; letter-spacing: 0.01em; }}
.stats {{
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  margin-top: 14px;
  align-items: center;
}}
.stat {{ font-size: 0.95rem; }}
.stat b {{ font-size: 1.1rem; }}
.stat.value {{ cursor: pointer; }}
#value-pie-modal {{ max-width: 620px; }}
#pie-tooltip {{
  position: fixed;
  pointer-events: none;
  z-index: 110;
  display: none;
  background: var(--bg-elevated);
  border: 1px solid var(--card-border);
  border-radius: 8px;
  box-shadow: var(--shadow);
  padding: 8px 10px;
  font-size: 0.8rem;
  white-space: pre-line;
  max-width: 220px;
}}
#pie-tooltip.show {{ display: block; }}
#value-pie-modal .pie-legend {{ display: flex; gap: 18px; font-size: 0.85rem; margin-top: 14px; justify-content: center; }}
#value-pie-modal .pie-legend span {{ display: inline-flex; align-items: center; gap: 6px; }}
#value-pie-modal .pie-swatch {{ width: 12px; height: 12px; border-radius: 2px; display: inline-block; }}
#value-pie-modal .pie-hint {{ margin: 0 0 12px; }}
.stat.owned b {{ color: var(--owned); }}
.stat.missing b {{ color: var(--missing); }}
.stat.cost b {{ color: var(--gold); }}
.stat.value b {{ color: var(--accent); }}
.stat.game-changers b {{ color: var(--gold); }}
.has-tooltip {{ position: relative; cursor: help; }}
.has-tooltip .tooltip-popup {{
  display: none;
  position: absolute;
  bottom: 100%;
  left: 0;
  margin-bottom: 8px;
  background: var(--bg-elevated);
  border: 1px solid var(--card-border);
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 0.8rem;
  font-weight: 400;
  color: var(--text);
  white-space: normal;
  width: max-content;
  max-width: 320px;
  box-shadow: var(--shadow);
  z-index: 20;
}}
.has-tooltip:hover .tooltip-popup {{ display: block; }}
.stat.banned b {{ color: var(--missing); }}
.stat-sub {{ color: var(--text-dim); font-size: 0.8rem; }}
.price-basis-note {{ color: var(--text-dim); font-size: 0.8rem; }}
.progress-labeled {{
  flex: 1 1 200px;
  min-width: 160px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}}
.progress-label {{ color: var(--text-dim); font-size: 0.8rem; }}
.progress {{
  height: 8px;
  background: var(--card-border);
  border-radius: 4px;
  overflow: hidden;
}}
.progress > div {{
  height: 100%;
  background: linear-gradient(90deg, var(--owned), var(--accent));
}}
.controls {{
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  align-items: center;
}}
#search {{
  flex: 1 1 240px;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid var(--card-border);
  background: var(--bg);
  color: var(--text);
  font-size: 0.9rem;
}}
#search:focus {{ outline: 2px solid var(--accent); }}
label.toggle {{
  font-size: 0.85rem;
  color: var(--text-dim);
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  user-select: none;
}}
.segmented {{
  display: inline-flex;
  border: 1px solid var(--card-border);
  border-radius: 8px;
  overflow: hidden;
}}
.segmented .seg-btn {{
  padding: 8px 14px;
  font-size: 0.85rem;
  font-family: inherit;
  background: var(--bg);
  color: var(--text-dim);
  border: none;
  cursor: pointer;
}}
.segmented .seg-btn:first-child {{ border-right: 1px solid var(--card-border); }}
.segmented .seg-btn:hover {{ color: var(--text); }}
.segmented .seg-btn.active {{
  background: var(--accent);
  color: #0f1117;
  font-weight: 600;
}}
{price_range_css}
.price-note {{ flex-basis: 100%; font-size: 0.78rem; color: var(--text-dim); }}
main {{ padding: 20px 24px 60px; max-width: 1560px; margin: 0 auto; }}
details.bucket {{ margin-bottom: 20px; }}
details.bucket > summary {{
  cursor: pointer;
  padding: 6px 0 10px;
  font-family: var(--serif);
  color: var(--accent);
  font-size: 1.25rem;
  font-weight: 600;
  list-style: none;
  display: flex;
  align-items: center;
  gap: 10px;
}}
details.bucket > summary::-webkit-details-marker {{ display: none; }}
details.bucket > summary::before {{
  content: "▸";
  color: var(--text-dim);
  transition: transform 0.15s ease;
}}
details.bucket[open] > summary::before {{ transform: rotate(90deg); }}
.bucket-count {{ color: var(--text-dim); font-weight: 400; font-size: 0.85rem; }}
/* Same look as details.bucket, but deliberately NOT that class/selector --
   the search/filter JS below hides any details.bucket with zero visible
   .card children, which would silently hide this panel (it has
   .combo-item children instead, not .card). */
details.combos-panel {{
  margin-bottom: 14px;
  border: 1px solid var(--card-border);
  border-radius: 12px;
  background: var(--bg-elevated);
  overflow: hidden;
}}
details.combos-panel > summary {{
  cursor: pointer;
  padding: 12px 16px;
  font-weight: 600;
  list-style: none;
  display: flex;
  align-items: center;
  gap: 10px;
}}
details.combos-panel > summary::-webkit-details-marker {{ display: none; }}
details.combos-panel > summary::before {{
  content: "▸";
  color: var(--text-dim);
  transition: transform 0.15s ease;
}}
details.combos-panel[open] > summary::before {{ transform: rotate(90deg); }}
.grid {{
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(300px, 100%), 1fr));
  gap: 10px;
}}
.card {{
  display: flex;
  flex-direction: column;
  gap: 6px;
  border-radius: 10px;
  border-left: 3px solid var(--card-border);
  background: var(--card-bg);
  padding: 9px 10px 10px;
  box-shadow: var(--shadow);
  position: relative;
}}
.card-main {{ display: flex; gap: 10px; position: relative; }}
.card.owned {{ border-left-color: var(--owned); }}
.card.missing {{ border-left-color: var(--missing); }}
.card.foil {{ overflow: hidden; --mx: 50%; --my: 50%; }}
.card.foil::before {{
  content: "";
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background: radial-gradient(
    circle at var(--mx) var(--my),
    rgba(255, 255, 255, 0.22) 0%,
    rgba(120, 200, 255, 0.14) 25%,
    rgba(255, 80, 220, 0.12) 45%,
    transparent 70%
  );
  mix-blend-mode: soft-light;
  opacity: 0;
  transition: opacity 0.7s ease;
}}
.card.foil:hover::before {{ opacity: 1; }}
.card.foil > * {{ position: relative; z-index: 1; }}
.card-thumb {{
  width: 48px;
  height: 67px;
  border-radius: 5px;
  object-fit: cover;
  flex-shrink: 0;
  background: var(--card-border);
  cursor: zoom-in;
}}
#hover-preview {{
  position: fixed;
  pointer-events: none;
  z-index: 100;
  display: none;
  width: 240px;
  border-radius: 4.75% / 3.5%;
  box-shadow: 0 12px 32px rgba(0,0,0,0.5), 0 0 0 1px var(--card-border);
}}
#hover-preview.show {{ display: block; }}
.card-body {{
  flex: 1;
  min-width: 0;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}}
.card-info {{ flex: 1; min-width: 0; }}
.card-prices {{
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  max-width: 50%;
}}
/* Card view: store pills stay in the right-hand column, but stacked one per
   line at a uniform width (the widest pill's) so they form a neat column
   instead of wrapping into a ragged right edge, and at a smaller size so the
   column stays narrow and the card text keeps its room. Compact view keeps
   its single-row layout. */
body:not(.compact) .card-prices {{ max-width: none; }}
body:not(.compact) .prices {{
  display: grid;
  grid-template-columns: max-content;
  justify-items: stretch;
  gap: 4px;
}}
body:not(.compact) .price-pill {{ font-size: 0.68rem; padding: 2px 8px; text-align: center; }}
body:not(.compact) .trend {{ font-size: 0.62rem; }}
.card-name {{
  font-weight: 700;
  font-size: 0.9rem;
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}}
.color-icons {{
  display: inline-flex;
  gap: 2px;
  align-items: center;
  flex-shrink: 0;
}}
.mana-icon {{
  width: 14px;
  height: 14px;
  display: block;
}}
.foil-star {{ color: var(--accent); font-size: 0.95rem; line-height: 1; }}
.badge {{
  font-size: 0.65rem;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--card-border);
  color: var(--text-dim);
  text-decoration: none;
}}
a.badge:hover {{ text-decoration: underline; }}
.badge.game-changer {{
  background: color-mix(in srgb, var(--gold) 22%, var(--card-bg));
  color: var(--gold);
  text-transform: none;
  letter-spacing: normal;
}}
.badge.banned {{
  background: color-mix(in srgb, var(--missing) 22%, var(--card-bg));
  color: var(--missing);
  text-transform: none;
  letter-spacing: normal;
}}
.badge.commander {{
  background: var(--gold);
  color: #1a1200;
  text-transform: none;
  letter-spacing: normal;
  font-weight: 700;
  padding: 1px 8px;
}}
.commander-sticker {{
  position: absolute;
  top: -4px;
  left: -4px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--bg-elevated);
  border: 2px solid var(--gold);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.8rem;
  line-height: 1;
  box-shadow: 0 2px 6px rgba(0,0,0,0.55);
  transform: rotate(-14deg);
  z-index: 2;
  pointer-events: none;
}}
.flip-btn {{
  position: absolute;
  top: 45px;
  left: 26px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  border: 1px solid var(--card-border);
  background: var(--bg-elevated);
  color: var(--text);
  font-size: 0.85rem;
  line-height: 1;
  padding: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 2px 5px rgba(0,0,0,0.5);
  z-index: 2;
}}
.flip-btn:hover {{ color: var(--accent); border-color: var(--accent); }}
.combos-note {{ color: var(--text-dim); font-size: 0.85rem; margin: 4px 0 14px; }}
.combo-list {{
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(340px, 100%), 1fr));
  gap: 10px;
  padding: 4px 16px 16px;
}}
.combo-item {{
  border-radius: 10px;
  border-left: 3px solid var(--gold);
  background: var(--card-bg);
  padding: 10px 14px;
  box-shadow: var(--shadow);
}}
.combo-item.almost {{ border-left-color: var(--accent); }}
.combo-title {{ font-weight: 600; font-size: 0.95rem; margin-bottom: 4px; }}
.combo-produces {{ color: var(--text-dim); font-size: 0.85rem; margin-bottom: 4px; }}
.combo-missing {{ color: var(--missing); font-size: 0.85rem; margin-bottom: 6px; }}
.combo-link {{ color: var(--accent); font-size: 0.8rem; text-decoration: none; }}
.combo-link:hover {{ text-decoration: underline; }}
.combo-toggle {{
  display: block;
  padding: 10px 16px;
  font-size: 0.8rem;
  color: var(--text-dim);
  cursor: pointer;
  user-select: none;
  border-top: 1px solid var(--card-border);
}}
.combo-toggle input {{ margin-right: 6px; cursor: pointer; }}
#almost-combos-list {{ display: none; }}

.deck-analysis-body {{ padding: 4px 16px 16px; display: grid; gap: 20px; }}
@media (min-width: 900px) {{ .deck-analysis-body {{ grid-template-columns: 1.3fr 1fr; }} }}
.ai-summary-note {{
  grid-column: 1 / -1; color: var(--text-dim); font-size: 0.85rem; line-height: 1.5;
  background: var(--bg-elevated); border: 1px solid var(--card-border); border-radius: 8px; padding: 10px 14px;
}}
.ai-summary-note b {{ color: var(--text); }}
.analysis-stat-line {{ color: var(--text-dim); font-size: 0.85rem; margin: 0 0 10px; }}
.curve-chart {{ display: flex; align-items: flex-end; gap: 6px; height: 140px; }}
.curve-col {{ flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; }}
.curve-bar-wrap {{ flex: 1; width: 100%; display: flex; flex-direction: column-reverse; align-items: stretch; min-height: 0; }}
.curve-bar {{ width: 100%; }}
.curve-bar.permanents {{ background: var(--series-a); }}
.curve-bar.spells {{ background: var(--gold); }}
.curve-label {{ font-size: 0.75rem; color: var(--text-dim); margin-top: 4px; }}
.chart-legend {{ display: flex; gap: 14px; font-size: 0.75rem; color: var(--text-dim); margin-top: 8px; flex-wrap: wrap; }}
.chart-legend span {{ display: inline-flex; align-items: center; gap: 5px; }}
.chart-legend .swatch {{ width: 10px; height: 10px; border-radius: 2px; display: inline-block; }}
.chart-legend .swatch.permanents {{ background: var(--series-a); }}
.chart-legend .swatch.spells {{ background: var(--gold); }}
.chart-legend .swatch.pips {{ background: var(--accent); }}
.chart-legend .swatch.sources {{ background: var(--owned); }}

.color-breakdown {{ display: flex; flex-direction: column; gap: 8px; }}
.color-row {{ display: flex; align-items: center; gap: 10px; }}
.color-row .mana-icon {{ width: 18px; height: 18px; flex-shrink: 0; }}
.color-bars {{ flex: 1; display: flex; flex-direction: column; gap: 3px; }}
.color-bar-track {{ height: 8px; border-radius: 4px; background: var(--card-border); overflow: hidden; }}
.color-bar {{ height: 100%; border-radius: 4px; }}
.color-bar.pips {{ background: var(--accent); }}
.color-bar.sources {{ background: var(--owned); }}

.sample-hand {{ grid-column: 1 / -1; }}
.sample-hand-cards {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0; }}
.sample-hand-thumb {{ width: 100px; height: 140px; border-radius: 6px; object-fit: cover; background: var(--card-border); cursor: zoom-in; }}
.sample-hand-card {{ position: relative; width: 100px; height: 140px; }}
.sample-hand-card .br-surge {{ opacity: 1; border-radius: 6px; }}
.sample-hand-card .hand-star {{ position: absolute; top: 4px; left: 5px; z-index: 3; color: var(--accent); font-size: 1rem; line-height: 1; text-shadow: 0 0 3px #000, 0 0 6px #000; pointer-events: none; }}
.sample-hand-card .flip-btn {{ top: auto; bottom: 4px; left: 4px; }}
.sample-hand-actions {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}

.mana-cost-pips {{ display: none; align-items: center; gap: 1px; }}
.mana-cost-pips .mana-icon {{ width: 13px; height: 13px; }}

body.compact .card {{ padding: 4px 10px; gap: 0; }}
body.compact .card .card-thumb {{ display: none; }}
body.compact .commander-sticker {{ display: none; }}
body.compact .flip-btn {{ display: none; }}
body.compact .override-toggle {{ display: none; }}
body.compact .qty {{ display: none; }}
body.compact .budget-alt-note {{ display: none; }}
body.compact .card-main {{ align-items: center; gap: 8px; }}
body.compact .card-body {{ align-items: center; }}
body.compact .card-name {{ font-size: 0.85rem; }}
body.compact .color-icons {{ display: none; }}
body.compact .mana-cost-pips {{ display: inline-flex; }}
body.compact .card-prices {{ flex-direction: row; max-width: none; }}
body.compact .grid {{ display: block; columns: 340px; column-gap: 10px; }}   /* reads down each column, in order */
body.compact .grid .card {{ break-inside: avoid; margin-bottom: 6px; }}
.qty {{
  color: var(--text-dim);
  font-size: 0.8rem;
  margin: 3px 0 6px;
}}
.qty span {{ white-space: nowrap; }}   /* store pills leave it little room: break at the dot, not inside a phrase */
.card.owned .qty-missing {{ display: none; }}
.card.missing .qty-owned {{ display: none; }}
.card.owned .card-prices {{ display: none; }}
.override-toggle {{
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding-bottom: 5px;
  margin-bottom: 1px;
  border-bottom: 1px solid var(--card-border);
  font-size: 0.7rem;
  color: var(--text-dim);
  cursor: pointer;
  user-select: none;
}}
.override-toggle input {{ accent-color: var(--missing); cursor: pointer; flex-shrink: 0; }}
.card.missing .override-toggle {{ color: var(--missing); border-bottom-color: color-mix(in srgb, var(--missing) 35%, var(--card-border)); }}
.prices {{
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 6px;
}}
.price-pill {{
  font-size: 0.75rem;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--bg);
  border: 1px solid var(--card-border);
  color: var(--text);
  text-decoration: none;
  white-space: nowrap;
}}
.price-pill:hover {{ border-color: var(--accent); color: var(--accent); }}
.price-pill.best {{
  background: color-mix(in srgb, var(--gold) 18%, var(--card-bg));
  border-color: var(--gold);
  color: var(--gold);
  font-weight: 600;
}}
.price-pill.cardmarket {{
  border-style: dashed;
  color: var(--text-dim);
}}
.trend {{
  font-size: 0.68rem;
  font-weight: 600;
  white-space: nowrap;
}}
.trend-up {{ color: var(--missing); }}
.trend-down {{ color: var(--owned); }}
.no-price {{ color: var(--text-dim); font-size: 0.75rem; font-style: italic; text-align: right; }}
.finish-note {{ color: var(--text-dim); font-size: 0.7rem; font-style: italic; margin-bottom: 3px; text-align: right; }}
.prices-foil {{ display: none; }}
body.show-foil-prices .prices-foil {{ display: block; }}
body.show-foil-prices .prices-nonfoil {{ display: none; }}
.budget-alt-note {{
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--card-border);
  font-size: 0.75rem;
  color: var(--text-dim);
  display: flex;
  flex-direction: column;
  gap: 4px;
}}
.budget-alt-note a {{ color: var(--accent); text-decoration: none; }}
.budget-alt-note a:hover {{ text-decoration: underline; }}
footer {{
  text-align: center;
  color: var(--text-dim);
  font-size: 0.75rem;
  padding: 20px;
}}
.card.hidden {{ display: none; }}
.btn {{
  cursor: pointer;
  border: none;
  border-radius: 8px;
  padding: 8px 14px;
  font-size: 0.85rem;
  font-weight: 600;
  font-family: inherit;
}}
.btn.small {{ padding: 7px 14px; font-size: 0.85rem; }}
.btn.danger {{ background: transparent; font-weight: 500; white-space: nowrap; color: color-mix(in srgb, var(--missing) 55%, var(--text-dim));
  border: 1px solid color-mix(in srgb, var(--missing) 45%, var(--card-border)); }}
.btn.danger:hover {{ color: var(--missing); border-color: var(--missing); }}
.btn.primary {{ background: var(--gold); color: #241f00; }}
.btn.primary:hover {{ filter: brightness(1.08); }}
.back-link {{ flex: none; text-decoration: none; white-space: nowrap; }}
.btn.ghost {{
  background: transparent;
  border: 1px solid var(--card-border);
  color: var(--text);
}}
.btn.ghost:hover {{ border-color: var(--accent); color: var(--accent); }}
.modal-overlay {{
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.6);
  z-index: 50;
  align-items: center;
  justify-content: center;
  padding: 20px;
}}
.modal-overlay.open {{ display: flex; }}
.modal {{
  background: var(--bg-elevated);
  border: 1px solid var(--card-border);
  border-radius: 12px;
  padding: 20px;
  max-width: 460px;
  width: 100%;
  box-shadow: var(--shadow);
}}
.modal h2 {{ margin: 0 0 4px; font-size: 1.1rem; }}
.modal p.hint {{ margin: 0 0 12px; color: var(--text-dim); font-size: 0.8rem; }}
.modal textarea {{
  width: 100%;
  height: 320px;
  background: var(--bg);
  color: var(--text);
  border: 1px solid var(--card-border);
  border-radius: 8px;
  padding: 10px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.85rem;
  resize: vertical;
}}
.modal-actions {{
  display: flex;
  gap: 10px;
  margin-top: 12px;
  justify-content: flex-end;
}}

/* ---- Report restyle: hero + stat tiles, richer card tiles, gallery view, colour pips, analysis panels ---- */
.hero {{ max-width: 1560px; margin: 0 auto; padding: 14px 24px 0; }}
.hero-banner {{ position: relative; overflow: hidden; border-radius: 14px; border: 1px solid var(--card-border); min-height: 104px; margin-bottom: 14px; background: var(--bg-elevated) var(--hero-art, none) no-repeat right 22% / auto 310%; }}
.hero-banner::before {{ content: ""; position: absolute; inset: 0; background: linear-gradient(90deg, color-mix(in srgb, var(--bg) 94%, transparent) calc(100% - 560px), color-mix(in srgb, var(--bg) 22%, transparent)); }}
.hero-banner > * {{ position: relative; }}
.hero-text {{ padding: 16px 20px; }}
.hero-label {{ font-size: 0.66rem; text-transform: uppercase; letter-spacing: 0.12em; color: var(--accent); }}
.hero-name {{ font-family: var(--serif); font-size: 1.9rem; font-weight: 600; line-height: 1.1; margin: 3px 0 8px; }}
.hero-banner .mana-icon {{ width: 20px; height: 20px; }}
.hero-stripe {{ position: absolute; left: 0; right: 0; bottom: 0; height: 4px; display: flex; }}
.hero-stripe span {{ flex: 1; }}
.stat-tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }}
@media (max-width: 560px) {{ .stat-tile.cost, .stat-tile.value {{ grid-column: 1 / -1; }} }}
.filter-bar .btn:not([hidden]), .filter-bar .price-range input[type=number] {{ height: 38px; box-sizing: border-box; }}
.filter-bar .btn:not([hidden]) {{ padding-top: 0; padding-bottom: 0; display: inline-flex; align-items: center; justify-content: center; gap: 4px; }}
.stat-tile {{ background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 12px; padding: 12px 14px 13px; box-shadow: var(--shadow); min-width: 0; container-type: inline-size; }}
.stat-tile .stat-value {{ font-family: var(--serif); font-size: clamp(1.3rem, 17cqi, 2.1rem); white-space: nowrap; font-weight: 600; line-height: 1.05; font-variant-numeric: tabular-nums; }}
.stat-tile.owned .stat-value {{ color: var(--owned); }}
.stat-tile.missing .stat-value {{ color: var(--missing); }}
.stat-tile.cost .stat-value {{ color: var(--gold); }}
.stat-sub.swap-line {{ margin-top: 6px; padding-top: 6px; border-top: 1px dashed var(--card-border); color: var(--text-dim); }}
.stat-sub.swap-line b {{ color: var(--owned); font-variant-numeric: tabular-nums; }}
.info-bubble {{ position: relative; display: inline-flex; vertical-align: middle; margin-left: 4px; outline: none; }}
.info-i {{ display: inline-flex; align-items: center; justify-content: center; width: 14px; height: 14px; border: 1px solid var(--text-dim); border-radius: 50%; font-size: 0.62rem; font-weight: 700; font-style: normal; line-height: 1; color: var(--text-dim); cursor: help; }}
.info-bubble:hover .info-i, .info-bubble:focus .info-i {{ color: var(--accent); border-color: var(--accent); }}
.info-pop {{ display: none; position: absolute; z-index: 60; top: calc(100% + 8px); left: 50%; transform: translateX(-50%); width: min(290px, 72vw); padding: 10px 12px; background: var(--bg-elevated); border: 1px solid var(--card-border); border-radius: 10px; box-shadow: var(--shadow); color: var(--text); font-size: 0.78rem; line-height: 1.4; text-align: left; font-weight: 400; }}
.info-bubble:hover .info-pop, .info-bubble:focus .info-pop {{ display: block; }}
.info-pop b {{ color: var(--owned); }}
.info-pop .swap-list {{ margin: 6px 0 0; padding-left: 16px; color: var(--text-dim); font-size: 0.74rem; }}
.stat-tile.value .stat-value, .stat-tile.completion .stat-value {{ color: var(--accent); }}
.stat-tile.value {{ cursor: pointer; transition: transform .15s ease, border-color .15s ease; }}
.stat-tile.value:hover {{ transform: translateY(-2px); border-color: var(--accent); }}
.stat-tile .stat-label {{ margin-top: 5px; font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-dim); }}
.stat-tile .stat-sub {{ margin-top: 2px; font-size: 0.74rem; color: var(--text-dim); }}
.stat-tile .progress {{ margin-top: 8px; }}
.hero-badges {{ display: flex; flex-wrap: wrap; gap: 8px 18px; align-items: center; margin-top: 14px; }}
{color_pips_css}
.card {{ transition: transform .15s ease, box-shadow .15s ease; }}
.card:hover {{ transform: translateY(-2px); box-shadow: 0 8px 22px rgba(0,0,0,0.4); }}
body:not(.compact):not(.gallery) .card .card-thumb {{ width: 58px; height: 81px; border-radius: 4.75% / 3.4%; box-shadow: 0 3px 10px rgba(0,0,0,0.45); transition: transform .18s ease, box-shadow .18s ease; }}
body:not(.compact):not(.gallery) .card:hover .card-thumb {{ transform: scale(1.06); box-shadow: 0 8px 18px rgba(0,0,0,0.55); }}
.card.missing .qty {{ color: var(--missing); }}
.card .override-toggle {{ position: absolute; top: 6px; right: 8px; z-index: 3; width: auto; margin: 0; padding: 2px 9px; border: 1px solid var(--card-border); border-radius: 999px; background: var(--bg-elevated); opacity: 0; transition: opacity .15s ease; }}
.card:hover .override-toggle, .card .override-toggle:focus-within, .card .override-toggle:has(input:checked) {{ opacity: 1; }}
@media (hover: none) {{ .card .override-toggle {{ opacity: 1; }} }}
/* On a phone the title, tabs and every filter are over half the screen: the header scrolls away with the page instead of staying pinned
   over it, its buttons wrap instead of running off the edge, and the lists use the width there is. */
@media (max-width: 700px) {{
  .filter-bar {{ position: static; width: calc(100% - 24px); padding: 12px; }}
  header {{ padding: 14px 12px 0; }}
  .hero {{ padding-left: 12px; padding-right: 12px; }}
  .header-top {{ flex-wrap: wrap; }}
  .header-actions {{ margin-left: 0; flex-shrink: 1; flex-wrap: wrap; }}
  main {{ padding-left: 12px; padding-right: 12px; }}
  .combo-list {{ padding-left: 6px; padding-right: 6px; }}
}}
body.gallery .grid {{ grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 18px 14px; padding: 4px 0 8px; }}
body.gallery .card {{ padding: 0; gap: 0; background: none; box-shadow: none; border-left: none; border-radius: 0; }}
body.gallery .card:hover {{ box-shadow: none; }}
body.gallery .card-main {{ display: block; }}
body.gallery .thumb-wrap {{ display: block; }}
.thumb-wrap {{ position: relative; display: inline-flex; flex-shrink: 0; line-height: 0; }}
.thumb-wrap .br-surge {{ opacity: 1; }}
body.compact .thumb-wrap {{ display: none; }}
body.gallery .card .card-thumb {{ display: block; width: 100%; height: auto; aspect-ratio: 488 / 680; border-radius: 4.75% / 3.4%; box-shadow: 0 4px 12px rgba(0,0,0,0.5); }}
body.gallery .card:hover .card-thumb {{ transform: translateY(-4px) scale(1.04); box-shadow: 0 14px 26px rgba(0,0,0,0.55), 0 0 0 2px var(--accent); }}
body.gallery .card.missing .card-thumb {{ outline: 2px solid var(--missing); outline-offset: -2px; filter: brightness(0.75); }}
body.gallery .card-body {{ position: absolute; left: 0; right: 0; bottom: 0; padding: 36px 9px 9px; border-radius: 0 0 5% 5% / 0 0 3.6% 3.6%; background: linear-gradient(transparent, rgba(0,0,0,0.92)); color: #fff; opacity: 0; transition: opacity .15s ease; flex-direction: column; align-items: stretch; gap: 6px; pointer-events: none; }}
body.gallery .card:hover .card-body {{ opacity: 1; pointer-events: auto; transform: translateY(-4px) scale(1.04); transform-origin: bottom center; }}
body.gallery .card-name {{ font-size: 0.82rem; }}
body.gallery .qty {{ color: #d8d0c0; margin: 2px 0 0; font-size: 0.72rem; }}
body.gallery .card.missing .qty {{ color: #ffb4a8; }}
body.gallery .color-icons, body.gallery .mana-cost-pips, body.gallery .budget-alt-note, body.gallery .commander-sticker, body.gallery .flavor-name, body.compact .flavor-name {{ display: none; }}
.flavor-name {{ margin: 0 0 3px; font-size: 0.78rem; font-style: italic; color: var(--accent); }}
/* The flip button sits on the thumbnail's bottom-right corner: its original spot (top 45px, left 26px) was for the 48px thumbnail. */
body:not(.compact):not(.gallery) .card-main > .flip-btn {{ top: 59px; left: 42px; z-index: 4; }}
body.gallery .card-main > .flip-btn {{ top: auto; left: auto; right: 6px; bottom: 6px; z-index: 4; opacity: 0; transition: opacity .15s ease; }}
body.gallery .card:hover .card-main > .flip-btn, body.gallery .card-main > .flip-btn:focus-visible {{ opacity: 1; }}
body.gallery .card-prices {{ align-items: stretch; max-width: none; }}
.an-panel {{ background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 12px; padding: 14px 16px 16px; }}
.an-panel > h4 {{ margin: 0 0 12px; padding-bottom: 7px; border-bottom: 1px solid var(--card-border); font-family: var(--serif); font-size: 1.05rem; font-weight: 600; color: var(--accent); }}
.deck-analysis-body {{ grid-template-columns: 1fr; }}
@media (min-width: 900px) {{ .deck-analysis-body {{ grid-template-columns: 1fr 1fr; }} .deck-analysis-body > .span-all, .deck-analysis-body > .ai-summary-note {{ grid-column: 1 / -1; }} }}
.sample-hand.an-panel {{ grid-column: 1 / -1; }}
details.combos-panel > summary {{ font-family: var(--serif); font-size: 1.08rem; }}
{analysis_css}
</style>
</head>
<body{body_attrs}>
<header>
  <div class="header-top">
    {back_html}
    <div class="header-title">{header_title_html}</div>
    {header_actions_html}
  </div>
  {site_nav_html}
</header>
<div class="filter-bar">
  <div class="controls">
    <input id="search" type="search" placeholder="Filter cards by name...">
    <span class="color-pips" id="color-pips" title="Click a color to allow it, click again to require it (every card shown has it), a third time to clear">{color_pips_html}{pip_clear_html}</span>
    <label class="exact-color-toggle" title="Only cards whose color identity is exactly the selected colors, not also smaller ones that fit inside them"><input type="checkbox" id="exact-colors"> Exact colors</label>
    <label class="toggle"><input type="checkbox" id="missing-only"> Show only missing</label>
    <div class="segmented" id="price-finish-toggle" title="Switches the buy links on missing cards between foil and non-foil pricing">
      <button type="button" class="seg-btn active" data-value="nonfoil">Non-foil</button>
      <button type="button" class="seg-btn" data-value="foil">Foil</button>
    </div>
    <div class="segmented" id="view-density-toggle" title="Switches between card tiles, a gallery of card images, and a compact text list with mana-cost pips">
      <button type="button" class="seg-btn active" data-value="cards">Cards</button>
      <button type="button" class="seg-btn" data-value="gallery">Gallery</button>
      <button type="button" class="seg-btn" data-value="compact">Compact</button>
    </div>
    {price_range}
    {shopping_button}
    {instore_button}
    <button class="btn ghost" id="copy-decklist-btn" title="Copies a plain-text decklist (with exact set/collector number) of every card in this comparison -- owned and missing alike -- to paste into Moxfield or Archidekt">&#128203; Copy Decklist</button>
    <button class="btn ghost" id="save-overrides-btn" title="{save_overrides_title}">&#128190; Save Overrides</button>
    {cheapest_pricing_html}
    <span class="price-note" id="cr-price-note" hidden>With a price filter on, cards you own and ones with no price are left out.</span>
  </div>
</div>
<section class="hero">
  {hero_banner_html}
  <div class="stat-tiles">
    <div class="stat-tile owned"><div class="stat-value" id="stat-owned">{owned}</div><div class="stat-label">Owned</div></div>
    <div class="stat-tile missing"><div class="stat-value" id="stat-missing">{missing}</div><div class="stat-label">Missing</div></div>
    <div class="stat-tile cost"><div class="stat-value" id="stat-cost-nonfoil">${cost_nonfoil:,.2f}</div><div class="stat-label">To complete</div><div class="stat-sub">non-foil &middot; <span id="stat-cost-foil">${cost_foil:,.2f}</span> foil</div>{swap_line_html}</div>
    <div class="stat-tile value" id="deck-value-stat" title="Click for a per-card breakdown"><div class="stat-value" id="stat-deck-value">${deck_value:,.2f}</div><div class="stat-label">Deck value</div><div class="stat-sub">today&#39;s market &middot; owned <span id="stat-owned-value">${owned_value:,.2f}</span></div></div>
    <div class="stat-tile completion" title="Share of this deck you already own"><div class="stat-value" id="progress-pct">{pct:.0f}%</div><div class="stat-label">Complete</div><div class="progress"><div id="progress-bar" style="width:{pct:.1f}%"></div></div></div>
  </div>
  <div class="hero-badges">
    {game_changers_html}
    {legality_html}
    {bracket_tag_html}
    {wotc_bracket_html}
  </div>
</section>
<main>
{combos_html}
{deck_analysis_html}
{buckets_html}
<p class="legal-note" style="max-width:760px;margin:28px auto 0;text-align:center;font-size:0.7rem;line-height:1.5;color:var(--text-dim);">{legal_words}<br>{data_credits}</p>
</main>
<footer>Generated {generated} &middot; {deck_name}</footer>

<img id="hover-preview" alt="">
{cardbox_html}
<div id="pie-tooltip"></div>

<div class="modal-overlay" id="value-pie-modal-overlay">
  <div class="modal" id="value-pie-modal">
    <h2>Deck value by card</h2>
    <p class="hint pie-hint">Hover a slice for that card's name and price.</p>
    <div id="value-pie-content"></div>
    <div class="modal-actions">
      <button class="btn ghost" id="value-pie-modal-close">Close</button>
    </div>
  </div>
</div>

<div class="modal-overlay" id="modal-overlay">
  <div class="modal">
    <h2>Shopping list</h2>
    <p class="hint">One line per missing card currently shown (respects your search/price filters), "qty name" &mdash; paste into a store's bulk/mass-entry search box.</p>
    <textarea id="shopping-list-text" readonly></textarea>
    <div class="modal-actions">
      <button class="btn ghost" id="modal-close">Close</button>
      <button class="btn primary" id="modal-copy">Copy to Clipboard</button>
    </div>
  </div>
</div>

<script>
const ORIGINAL_OWNED = {owned};
const ORIGINAL_MISSING = {missing};
const ORIGINAL_COST_NONFOIL = {cost_nonfoil:.4f};
const ORIGINAL_COST_FOIL = {cost_foil:.4f};
const SWAP_SAVE_NONFOIL = {swap_save_nonfoil:.4f};
const SWAP_SAVE_FOIL = {swap_save_foil:.4f};
const ORIGINAL_DECK_VALUE = {deck_value:.4f};
const ORIGINAL_OWNED_VALUE = {owned_value:.4f};
const DECK_ID = {deck_id_json};
const DECK_NAME = {deck_name_json};
window.ANALYSIS_DECK = {analysis_deck_json};

{analysis_js}

const search = document.getElementById('search');
const missingOnly = document.getElementById('missing-only');
const priceMinBox = document.getElementById('cr-pmin'), priceMaxBox = document.getElementById('cr-pmax');
const boxPrice = (box) => box.value === '' ? null : Number(box.value);
// A price to buy: with either box filled, cards you own (nothing to buy) and ones with no price are left out.
function priceAllows(owned, price, min, max) {{
  if (min == null && max == null) return true;
  if (owned || price == null) return false;
  return (min == null || price >= min) && (max == null || price <= max);
}}

function updateOverrideCounts() {{
  document.querySelectorAll('details.bucket').forEach(section => {{
    const total = section.querySelectorAll('.card').length;
    const missingN = section.querySelectorAll('.card.missing').length;
    const countEl = section.querySelector('.bucket-count');
    if (countEl) countEl.textContent = '(' + total + ' · ' + missingN + ' missing)';
  }});

  // ORIGINAL_* already reflect any overrides loaded from a saved JSON file (the
  // Python side computed them with those reservations applied), so a checkbox
  // that came pre-checked needs NO delta -- only a checkbox whose current state
  // *differs* from what it started as should move the numbers, and in whichever
  // direction that change implies (checking new ones subtracts, unchecking a
  // pre-existing reservation adds back).
  let owned = ORIGINAL_OWNED, missing = ORIGINAL_MISSING;
  let costNonfoil = ORIGINAL_COST_NONFOIL, costFoil = ORIGINAL_COST_FOIL;
  let deckValue = ORIGINAL_DECK_VALUE, ownedValue = ORIGINAL_OWNED_VALUE;

  document.querySelectorAll('.need-override').forEach(cb => {{
    const card = cb.closest('.card');
    const wasPreexisting = card.dataset.reservedQty === '1';
    if (cb.checked === wasPreexisting) return;  // matches baked-in baseline, no delta

    const sign = cb.checked ? 1 : -1;
    const qty = Number(card.dataset.reservedCount || card.dataset.qty) || 0;
    const priceNonfoil = card.dataset.priceNonfoil ? Number(card.dataset.priceNonfoil) : 0;
    const priceFoil = card.dataset.priceFoil ? Number(card.dataset.priceFoil) : 0;
    const ownedVal = card.dataset.ownedValue ? Number(card.dataset.ownedValue) : 0;
    owned -= sign * qty;
    missing += sign * qty;
    costNonfoil += sign * priceNonfoil * qty;
    costFoil += sign * priceFoil * qty;
    deckValue += sign * ((priceNonfoil * qty) - ownedVal);
    ownedValue -= sign * ownedVal;
  }});

  document.getElementById('stat-owned').textContent = owned;
  document.getElementById('stat-missing').textContent = missing;
  document.getElementById('stat-cost-nonfoil').textContent = money(costNonfoil);
  document.getElementById('stat-cost-foil').textContent = money(costFoil);
  const swapNonfoil = document.getElementById('stat-swap-nonfoil'), swapFoil = document.getElementById('stat-swap-foil');
  if (swapNonfoil) swapNonfoil.textContent = money(Math.max(0, costNonfoil - SWAP_SAVE_NONFOIL));
  if (swapFoil) swapFoil.textContent = money(Math.max(0, costFoil - SWAP_SAVE_FOIL));
  document.getElementById('stat-deck-value').textContent = money(deckValue);
  document.getElementById('stat-owned-value').textContent = money(ownedValue);
  const total = owned + missing;
  const pct = total ? (owned / total * 100) : 100;
  document.getElementById('progress-bar').style.width = pct.toFixed(1) + '%';
  document.getElementById('progress-pct').textContent = pct.toFixed(0) + '%';
}}

document.querySelectorAll('.need-override').forEach(cb => {{
  cb.addEventListener('change', () => {{
    const card = cb.closest('.card');
    card.classList.toggle('missing', cb.checked);
    card.classList.toggle('owned', !cb.checked);
    updateOverrideCounts();
    applyFilter();
  }});
}});

function updateShoppingButtonLabel() {{
  const btn = document.getElementById('shopping-list-btn');
  if (!btn) return;
  const count = document.querySelectorAll('.card.missing:not(.hidden)').length;
  btn.textContent = '\U0001f6d2 Shopping List (' + count + (count === 1 ? ' card)' : ' cards)');
}}

{color_pips_js}
const colorState = {{ pips: {{ W: 0, U: 0, B: 0, R: 0, G: 0 }}, colorless: false }};
const exactColors = document.getElementById('exact-colors');
const colorGems = [...document.querySelectorAll('#color-pips .color-pip')];
function applyFilter() {{
  const q = search.value.trim().toLowerCase();
  const onlyMissing = missingOnly.checked;
  const showFoilPrices = document.body.classList.contains('show-foil-prices');
  const minPrice = boxPrice(priceMinBox), maxPrice = boxPrice(priceMaxBox);
  document.getElementById('cr-price-note').hidden = minPrice == null && maxPrice == null;

  document.querySelectorAll('.card').forEach(card => {{
    const name = card.dataset.name;
    const isMissing = card.classList.contains('missing');
    const matchesText = !q || name.includes(q) || (card.dataset.flavor || '').includes(q);
    const matchesMissing = !onlyMissing || isMissing;
    const ci = card.dataset.ci || '';
    const matchesColor = bwColorMatch(ci.split(''), colorState, exactColors.checked);

    const priceStr = showFoilPrices ? card.dataset.priceFoil : card.dataset.priceNonfoil;
    const matchesPrice = priceAllows(!isMissing, priceStr ? Number(priceStr) : null, minPrice, maxPrice);

    card.classList.toggle('hidden', !(matchesText && matchesMissing && matchesPrice && matchesColor));
  }});
  document.querySelectorAll('details.bucket').forEach(section => {{
    const visible = section.querySelectorAll('.card:not(.hidden)').length;
    section.style.display = visible ? '' : 'none';
  }});
  updateShoppingButtonLabel();
}}
search.addEventListener('input', applyFilter);
missingOnly.addEventListener('change', applyFilter);

priceMinBox.addEventListener('input', applyFilter);
priceMaxBox.addEventListener('input', applyFilter);

const priceSegBtns = document.querySelectorAll('#price-finish-toggle .seg-btn');
priceSegBtns.forEach(btn => {{
  btn.addEventListener('click', () => {{
    priceSegBtns.forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    document.body.classList.toggle('show-foil-prices', btn.dataset.value === 'foil');
    applyFilter();
  }});
}});

const viewDensityBtns = document.querySelectorAll('#view-density-toggle .seg-btn');
viewDensityBtns.forEach(btn => {{
  btn.addEventListener('click', () => {{
    viewDensityBtns.forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    document.body.classList.toggle('compact', btn.dataset.value === 'compact');
    document.body.classList.toggle('gallery', btn.dataset.value === 'gallery');
  }});
}});

// The color gems, worked as on the other pages: a click allows a color, a second requires it, a third clears it.
colorGems.forEach(btn => btn.addEventListener('click', () => {{
  if (bwPipClick(colorState, btn.dataset.c)) {{ bwPipShow(colorGems, exactColors, colorState); applyFilter(); }}
}}));
document.querySelector('#color-pips .pip-clear').addEventListener('click', () => {{ bwPipClear(colorState); bwPipShow(colorGems, exactColors, colorState); applyFilter(); }});
exactColors.addEventListener('change', applyFilter);

const hoverPreview = document.getElementById('hover-preview');
// Slow connections: show the thumbnail already on screen at once, request the full image only
// once the mouse settles (one request at a time, a new one cancels the old), remember what was seen.
let hoverWant = null, hoverTimer = null;
const hoverSeen = new Set();
const hoverLoader = new Image();
function cancelHoverLoad() {{
  clearTimeout(hoverTimer);
  hoverLoader.onload = null; hoverLoader.onerror = null;
  hoverWant = null;
}}
function wantHoverImage(full, placeholder) {{
  if (full === hoverWant) return;
  cancelHoverLoad();
  hoverWant = full;
  if (hoverSeen.has(full)) {{ hoverPreview.src = full; hoverPreview.classList.add('show'); return; }}
  if (placeholder) {{ hoverPreview.src = placeholder; hoverPreview.classList.add('show'); }}
  else hoverPreview.classList.remove('show');
  hoverTimer = setTimeout(() => {{
    hoverLoader.onload = () => {{
      hoverSeen.add(full);
      if (hoverWant === full) {{ hoverPreview.src = full; hoverPreview.classList.add('show'); }}
    }};
    hoverLoader.src = full;
  }}, 120);
}}
function bindHoverPreview(img) {{
  img.addEventListener('mouseenter', () => {{
    hoverPreview.src = img.dataset.full;
    hoverPreview.classList.add('show');
  }});
  img.addEventListener('mousemove', (e) => {{
    const pad = 18, w = 240, h = Math.round(w * 1.4);
    let x = e.clientX + pad;
    let y = e.clientY + pad;
    if (x + w > window.innerWidth) x = e.clientX - w - pad;
    if (y + h > window.innerHeight) y = window.innerHeight - h - pad;
    hoverPreview.style.left = x + 'px';
    hoverPreview.style.top = Math.max(0, y) + 'px';
  }});
  img.addEventListener('mouseleave', () => {{
    hoverPreview.classList.remove('show');
  }});
}}
// Delegated (not bound per-image) so it still works in Compact view,
// where .card-thumb is display:none (see body.compact CSS) and so can
// never itself receive a mouseenter -- a hidden element gets no pointer
// events at all. Each .card tile also carries its own data-full (see
// card_full_attr in render_html) as a Compact-view fallback: match the
// visible .card-thumb image first, and only fall back to the tile's own
// data-full when that specific tile's own thumb is the hidden one --
// same fix already applied once this session to the Deck Builder's card
// grid, needed again here since this is a separate page/template.
document.body.addEventListener('mousemove', (e) => {{
  const thumb = e.target.closest('.card-thumb[data-full], .alt-link[data-full]');
  let full = thumb ? thumb.dataset.full : null;
  if (!full) {{
    const tile = e.target.closest('[data-full]');
    const tileThumb = tile && tile.querySelector('.card-thumb');
    if (tile && tileThumb && getComputedStyle(tileThumb).display === 'none') {{
      full = tile.dataset.full;
    }}
  }}
  if (!full) {{ cancelHoverLoad(); hoverPreview.classList.remove('show'); return; }}
  wantHoverImage(full, (thumb && thumb.complete && thumb.naturalWidth) ? thumb.currentSrc || thumb.src : null);
  const pad = 18, w = 240, h = Math.round(w * 1.4);
  let x = e.clientX + pad;
  let y = e.clientY + pad;
  if (x + w > window.innerWidth) x = e.clientX - w - pad;
  if (y + h > window.innerHeight) y = window.innerHeight - h - pad;
  hoverPreview.style.left = x + 'px';
  hoverPreview.style.top = Math.max(0, y) + 'px';
}});

const SAMPLE_HAND_LIBRARY = {sample_hand_json};
const DFC_LAYOUTS = ['transform', 'modal_dfc'];
function scryfallImg(id, size, face, version) {{
  if (!id) return null;
  return 'https://cards.scryfall.io/' + size + '/' + (face || 'front') + '/' + id[0] + '/' + id[1] + '/' + id + '.jpg' + (version ? '?' + version : '');
}}
function drawSampleHand() {{
  const pool = SAMPLE_HAND_LIBRARY.slice();
  for (let i = pool.length - 1; i > 0; i--) {{
    const j = Math.floor(Math.random() * (i + 1));
    const tmp = pool[i]; pool[i] = pool[j]; pool[j] = tmp;
  }}
  const container = document.getElementById('sample-hand-cards');
  if (!container) return;
  container.innerHTML = pool.slice(0, 7).map(c => {{
    const small = scryfallImg(c.scryfall_id, 'small', undefined, c.v);
    const full = scryfallImg(c.scryfall_id, 'normal', undefined, c.v);
    if (!small) return `<div class="sample-hand-card"><div class="sample-hand-thumb" title="${{c.name}}"></div></div>`;
    const star = c.foil ? '<span class="hand-star" title="Foil">&#10022;</span>' : '';
    const surge = c.surge ? '<span class="br-surge"><i></i><i></i><i></i></span>' : '';
    if (DFC_LAYOUTS.includes(c.layout)) {{
      const backSmall = scryfallImg(c.scryfall_id, 'small', 'back', c.v);
      const backFull = scryfallImg(c.scryfall_id, 'normal', 'back', c.v);
      return `<div class="sample-hand-card">`
        + `<img class="sample-hand-thumb card-thumb" src="${{small}}" data-full="${{full}}" `
        + `data-front-small="${{small}}" data-front-full="${{full}}" data-back-small="${{backSmall}}" `
        + `data-back-full="${{backFull}}" alt="${{c.name}}" loading="lazy">`
        + `<button type="button" class="flip-btn" title="Show the other face">&#8635;</button>`
        + surge + star
        + `</div>`;
    }}
    return `<div class="sample-hand-card"><img class="sample-hand-thumb card-thumb" src="${{small}}" data-full="${{full}}" alt="${{c.name}}" loading="lazy">${{surge}}${{star}}</div>`;
  }}).join('');
  container.querySelectorAll('.card-thumb[data-full]').forEach(bindHoverPreview);
}}
const drawHandBtn = document.getElementById('draw-hand-btn');
if (drawHandBtn) {{
  drawHandBtn.addEventListener('click', drawSampleHand);
  if (SAMPLE_HAND_LIBRARY.length) drawSampleHand();
}}

// Click the "Total deck value" stat for a per-card pie chart in its own
// modal -- built entirely from data already on the page (data-owned-value
// for owned cards, data-price-nonfoil/foil * shortfall for missing ones),
// no server round trip. Owned and missing each get their own color family
// (same --owned/--missing variables the rest of the page already uses)
// and sort into two contiguous arcs, with fill-opacity varied per wedge
// (not a distinct hue per card -- with 80+ cards that's illegible) so
// individual cards are still visually distinguishable within their
// category; the real per-card breakdown is the native SVG <title>
// tooltip on hovering a slice, name + exact dollar amount.
const valueStat = document.getElementById('deck-value-stat');
const valuePieModalOverlay = document.getElementById('value-pie-modal-overlay');
const valuePieContent = document.getElementById('value-pie-content');
const valuePieModalClose = document.getElementById('value-pie-modal-close');
const valuePieTooltip = document.getElementById('pie-tooltip');
const valuePieTooltips = [];
function bindPieTooltips() {{
  valuePieContent.querySelectorAll('[data-tip-idx]').forEach(el => {{
    el.addEventListener('mouseenter', () => {{
      valuePieTooltip.textContent = valuePieTooltips[el.dataset.tipIdx] || '';
      valuePieTooltip.classList.add('show');
    }});
    el.addEventListener('mousemove', (e) => {{
      const pad = 14, w = 220;
      let x = e.clientX + pad;
      let y = e.clientY + pad;
      if (x + w > window.innerWidth) x = e.clientX - w - pad;
      const h = valuePieTooltip.offsetHeight || 40;
      if (y + h > window.innerHeight) y = window.innerHeight - h - pad;
      valuePieTooltip.style.left = x + 'px';
      valuePieTooltip.style.top = Math.max(0, y) + 'px';
    }});
    el.addEventListener('mouseleave', () => {{
      valuePieTooltip.classList.remove('show');
    }});
  }});
}}
if (valueStat && valuePieModalOverlay) {{
  function buildValuePieHtml() {{
    const slices = [];
    document.querySelectorAll('.card').forEach(el => {{
      const owned = el.classList.contains('owned');
      let value;
      if (owned) {{
        value = Number(el.dataset.ownedValue || 0);
      }} else {{
        // Matches totals["deck_value"]'s own server-side math exactly --
        // best_prices(e) with no explicit foil argument defaults to that
        // *specific* entry's own is_foil (reflected here by the .foil
        // class on this exact tile), not the page's foil/nonfoil toggle
        // (that toggle only controls cost_nonfoil/cost_foil, a different
        // stat -- confirmed live these can genuinely disagree, which is
        // what first surfaced this).
        const price = Number((el.classList.contains('foil') ? el.dataset.priceFoil : el.dataset.priceNonfoil) || 0);
        value = price * Number(el.dataset.qty || 0);
      }}
      if (value > 0) slices.push({{ name: el.dataset.displayName, value, owned }});
    }});
    if (!slices.length) return '<div class="hint" style="margin:0;">No priced cards to show.</div>';
    const total = slices.reduce((s, c) => s + c.value, 0);
    // Cards under ~1% of total value each render as a sliver too thin to
    // see or hover reliably (a real deck can have 40+ of these) -- group
    // them into one "N other owned/missing cards" wedge per category
    // instead, keeping their individual names/prices in that wedge's own
    // tooltip (still plain, native multi-line SVG <title>, capped so it
    // doesn't turn into a wall of text for a deck with a very long tail).
    const threshold = total * 0.01;
    // Kept individual slices, sorted big-to-small within each category;
    // the group wedge (built below) always goes AFTER these regardless
    // of its own aggregate value -- it represents a pile of tiny things,
    // so it belongs at the small end of the arc even if the pile adds up
    // to more than some individually-kept card.
    const ownedKept = slices.filter(s => s.owned && s.value >= threshold).sort((a, b) => b.value - a.value);
    const missingKept = slices.filter(s => !s.owned && s.value >= threshold).sort((a, b) => b.value - a.value);
    const grouped = slices.filter(s => s.value < threshold);
    function groupWedge(owned) {{
      const members = grouped.filter(s => s.owned === owned).sort((a, b) => b.value - a.value);
      if (!members.length) return [];
      const groupValue = members.reduce((s, c) => s + c.value, 0);
      const label = members.length === 1 ? members[0].name : `${{members.length}} other ${{owned ? 'owned' : 'missing'}} card(s)`;
      return [{{ name: label, value: groupValue, owned, members: members.length > 1 ? members : null }}];
    }}
    const slicesFinal = [...ownedKept, ...groupWedge(true), ...missingKept, ...groupWedge(false)];
    const style = getComputedStyle(document.documentElement);
    const ownedColor = style.getPropertyValue('--owned').trim();
    const missingColor = style.getPropertyValue('--missing').trim();
    const cx = 70, cy = 70, r = 65;
    let angle = -Math.PI / 2, ownedCount = 0, missingCount = 0;
    // Text lives in this array, looked up by index at hover time (see
    // bindPieTooltips below) -- not embedded as a <title> child (native
    // browser tooltips have a fixed, unconfigurable show delay, too slow
    // for scrubbing across dozens of thin wedges) and not an HTML
    // attribute either (would need its own quote-safe escaping for no
    // benefit; a plain JS array sidesteps that entirely).
    valuePieTooltips.length = 0;
    const paths = slicesFinal.map(s => {{
      const frac = s.value / total;
      const startAngle = angle;
      const endAngle = angle + frac * Math.PI * 2;
      angle = endAngle;
      const idx = s.owned ? ownedCount++ : missingCount++;
      const opacity = Math.max(0.5, 1 - idx * 0.04);
      const color = s.owned ? ownedColor : missingColor;
      let tipText;
      if (s.members) {{
        const shown = s.members.slice(0, 15).map(m => `${{m.name}}: ${{money(m.value)}}`);
        if (s.members.length > 15) shown.push(`+${{s.members.length - 15}} more`);
        tipText = `${{s.name}} (${{money(s.value)}} total)\\n` + shown.join('\\n');
      }} else {{
        tipText = `${{s.name}}: ${{money(s.value)}}`;
      }}
      const tipIdx = valuePieTooltips.push(tipText) - 1;
      const tipAttr = `data-tip-idx="${{tipIdx}}"`;
      if (frac >= 0.999) {{
        return `<circle cx="${{cx}}" cy="${{cy}}" r="${{r}}" fill="${{color}}" fill-opacity="${{opacity.toFixed(2)}}" ${{tipAttr}}></circle>`;
      }}
      const x1 = cx + r * Math.cos(startAngle), y1 = cy + r * Math.sin(startAngle);
      const x2 = cx + r * Math.cos(endAngle), y2 = cy + r * Math.sin(endAngle);
      const largeArc = (endAngle - startAngle) > Math.PI ? 1 : 0;
      const d = `M ${{cx}},${{cy}} L ${{x1.toFixed(2)}},${{y1.toFixed(2)}} A ${{r}},${{r}} 0 ${{largeArc}},1 ${{x2.toFixed(2)}},${{y2.toFixed(2)}} Z`;
      return `<path d="${{d}}" fill="${{color}}" fill-opacity="${{opacity.toFixed(2)}}" stroke="var(--bg-elevated)" stroke-width="1" ${{tipAttr}}></path>`;
    }}).join('');
    const ownedTotal = slices.filter(s => s.owned).reduce((s, c) => s + c.value, 0);
    const missingTotal = total - ownedTotal;
    return `<svg viewBox="0 0 140 140" width="380" height="380" style="display:block;margin:0 auto;">${{paths}}</svg>
      <div class="pie-legend">
        <span><span class="pie-swatch" style="background:${{ownedColor}};"></span>Owned ${{money(ownedTotal)}}</span>
        <span><span class="pie-swatch" style="background:${{missingColor}};"></span>Missing ${{money(missingTotal)}}</span>
      </div>`;
  }}
  function openValuePieModal() {{
    valuePieContent.innerHTML = buildValuePieHtml();
    bindPieTooltips();
    valuePieModalOverlay.classList.add('open');
  }}
  function closeValuePieModal() {{ valuePieModalOverlay.classList.remove('open'); valuePieTooltip.classList.remove('show'); }}
  valueStat.addEventListener('click', openValuePieModal);
  if (valuePieModalClose) valuePieModalClose.addEventListener('click', closeValuePieModal);
  valuePieModalOverlay.addEventListener('click', (e) => {{ if (e.target === valuePieModalOverlay) closeValuePieModal(); }});
  document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape') closeValuePieModal(); }});
}}

// Flips a double-faced card's thumbnail between its two faces --
// updates data-full in place too, so the existing delegated hover-
// preview (see the mousemove listener above) picks up whichever face
// is currently showing with no changes of its own needed. Delegated on
// document.body (not bound per-button at load) so it also covers
// flip-btns the sample-hand draw creates later via innerHTML.
document.body.addEventListener('click', (e) => {{
  const btn = e.target.closest('.flip-btn');
  if (!btn) return;
  e.preventDefault();
  e.stopPropagation();
  let thumb = btn.previousElementSibling;
  if (thumb && thumb.classList.contains('thumb-wrap')) thumb = thumb.querySelector('img');   // a surge foil's picture sits in a wrapper
  if (!thumb) return;
  const showingBack = thumb.dataset.showingBack === '1';
  thumb.src = showingBack ? thumb.dataset.frontSmall : thumb.dataset.backSmall;
  thumb.dataset.full = showingBack ? thumb.dataset.frontFull : thumb.dataset.backFull;
  thumb.dataset.showingBack = showingBack ? '0' : '1';
}});

// Lightbox: clicking a card picture opens the Browse cards lightbox (report_lightbox.py): the card held in the
// hand, the printings you own with their value, the price history, and the arrow keys to step through the section.
{cardbox_js}

document.querySelectorAll('.card.foil').forEach(card => {{
  card.addEventListener('mousemove', (e) => {{
    const rect = card.getBoundingClientRect();
    card.style.setProperty('--mx', ((e.clientX - rect.left) / rect.width * 100) + '%');
    card.style.setProperty('--my', ((e.clientY - rect.top) / rect.height * 100) + '%');
  }});
}});

const shoppingBtn = document.getElementById('shopping-list-btn');
const modalOverlay = document.getElementById('modal-overlay');
const modalClose = document.getElementById('modal-close');
const modalCopy = document.getElementById('modal-copy');
const shoppingText = document.getElementById('shopping-list-text');

function buildShoppingListText() {{
  const cards = Array.from(document.querySelectorAll('.card.missing:not(.hidden)'));
  const lines = cards.map(el => el.dataset.qty + ' ' + el.dataset.displayName);
  lines.sort((a, b) => a.localeCompare(b));
  return lines.join('\\n');
}}

function openModal() {{
  shoppingText.value = buildShoppingListText();
  modalOverlay.classList.add('open');
  shoppingText.focus();
  shoppingText.select();
}}
function closeModal() {{ modalOverlay.classList.remove('open'); }}

if (shoppingBtn) shoppingBtn.addEventListener('click', openModal);
modalClose.addEventListener('click', closeModal);
modalOverlay.addEventListener('click', (e) => {{ if (e.target === modalOverlay) closeModal(); }});
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape') closeModal(); }});

modalCopy.addEventListener('click', () => bwCopyBox(shoppingText, modalCopy));

function csvEscape(value) {{
  const s = String(value ?? '');
  if (/["\\n,]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
  return s;
}}

function buildInStoreRows() {{
  const cards = Array.from(document.querySelectorAll('.card.missing:not(.hidden)'));
  const showFoilPrices = document.body.classList.contains('show-foil-prices');
  const rows = cards.map(el => {{
    const price = showFoilPrices ? el.dataset.priceFoil : el.dataset.priceNonfoil;
    const store = showFoilPrices ? el.dataset.storeFoil : el.dataset.storeNonfoil;
    return {{
      sortKey: el.dataset.groupRank + '|' + el.dataset.displayName,
      group: el.dataset.group,
      subgroup: el.dataset.subgroup,
      qty: el.dataset.qty,
      name: el.dataset.displayName,
      type: el.dataset.type,
      setName: el.dataset.setName,
      setCode: el.dataset.setCode,
      cn: el.dataset.cn,
      finish: showFoilPrices ? 'Foil' : 'Non-foil',
      price: price ? Number(price).toFixed(2) : '',
      store: store || '',
    }};
  }});
  rows.sort((a, b) => a.sortKey.localeCompare(b.sortKey));
  return rows;
}}

function downloadInStoreCsv() {{
  const rows = buildInStoreRows();
  const header = ['Group', 'Subgroup', 'Qty', 'Name', 'Type', 'Set', 'Set Code', 'Collector #', 'Finish', 'Price', 'Store'];
  const lines = [header.map(csvEscape).join(',')];
  rows.forEach(r => {{
    lines.push([r.group, r.subgroup, r.qty, r.name, r.type, r.setName, r.setCode, r.cn, r.finish, r.price, r.store]
      .map(csvEscape).join(','));
  }});
  const csv = lines.join('\\r\\n');
  const blob = new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = (document.title || 'deck').replace(/[^A-Za-z0-9_-]+/g, '_') + '_shopping_list.csv';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}}

const instoreBtn = document.getElementById('instore-list-btn');
if (instoreBtn) instoreBtn.addEventListener('click', downloadInStoreCsv);

// Every card in the comparison, owned and missing alike -- deliberately
// ALL `.card` elements regardless of any active hide/price filter, since
// the point is a complete decklist to paste back into Moxfield/Archidekt,
// not a snapshot of whatever the filters currently show. Uses
// data-deck-qty (the deck's own full needed count) rather than data-qty,
// which on a `.card.missing` tile is only the shortfall still left to
// buy -- a partially-owned card would otherwise export short by however
// many copies you already have. Same `qty Name (SET) CollectorNumber`
// format the Deck Builder's own Copy Decklist already uses.
function buildFullDecklistText() {{
  const cards = Array.from(document.querySelectorAll('.card'));
  return cards.map(el => {{
    const qty = el.dataset.deckQty || el.dataset.qty;
    const name = el.dataset.displayName;
    const printing = (el.dataset.setCode && el.dataset.cn) ? ` (${{el.dataset.setCode.toUpperCase()}}) ${{el.dataset.cn}}` : '';
    return `${{qty}} ${{name}}${{printing}}`;
  }}).join('\\n');
}}

const copyDecklistBtn = document.getElementById('copy-decklist-btn');
if (copyDecklistBtn) {{
  copyDecklistBtn.addEventListener('click', () => {{
    const text = buildFullDecklistText();
    if (!text) return;
    const original = copyDecklistBtn.textContent;
    bwCopyText(text, 'Deck list').then((copied) => {{
      if (!copied) return;    // the list is open in a box to copy by hand
      copyDecklistBtn.textContent = 'Copied!';
      setTimeout(() => {{ copyDecklistBtn.textContent = original; }}, 1600);
    }});
  }});
}}

const showAlmostCombos = document.getElementById('show-almost-combos');
const almostCombosList = document.getElementById('almost-combos-list');
if (showAlmostCombos && almostCombosList) {{
  showAlmostCombos.addEventListener('change', () => {{
    almostCombosList.style.display = showAlmostCombos.checked ? 'grid' : 'none';
  }});
}}

{save_overrides_js}

applyFilter();
</script>
<script>
// The commander picture behind the page waits until it has loaded, then fades in.
(function () {{
  const m = /([^'"()]+[.]jpg[^'"()]*)/.exec(document.body.style.getPropertyValue('--commander-bg-url'));
  if (!m) return;
  const img = new Image();
  img.onload = () => {{ getComputedStyle(document.body, '::before').opacity; document.body.classList.add('has-backdrop'); }};   // (the read makes the start of the fade count)
  img.src = m[1];
}})();
</script>
<noscript><style>body::before {{ opacity: 1; }}</style></noscript>
</body>
</html>
"""


def _download_overrides_js() -> str:
    return """function downloadOverrides() {
  const reserved = {};
  document.querySelectorAll('.need-override:checked').forEach(cb => {
    const card = cb.closest('.card');
    reserved[card.dataset.normName] = Number(card.dataset.qty) || 1;
  });
  const payload = {
    deck_id: DECK_ID,
    deck_name: DECK_NAME,
    updated: new Date().toISOString(),
    reserved: reserved,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = DECK_ID + '_overrides.json';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
const saveOverridesBtn = document.getElementById('save-overrides-btn');
if (saveOverridesBtn) saveOverridesBtn.addEventListener('click', downloadOverrides);"""


def _post_overrides_js(overrides_endpoint: str) -> str:
    endpoint_json = json.dumps(overrides_endpoint)
    return f"""const saveOverridesBtn = document.getElementById('save-overrides-btn');
if (saveOverridesBtn) {{
  saveOverridesBtn.addEventListener('click', () => {{
    const reserved = {{}};
    document.querySelectorAll('.need-override:checked').forEach(cb => {{
      const card = cb.closest('.card');
      reserved[card.dataset.normName] = Number(card.dataset.qty) || 1;
    }});
    const original = saveOverridesBtn.textContent;
    saveOverridesBtn.textContent = 'Saving...';
    fetch({endpoint_json}, {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ reserved: reserved }}),
    }})
      .then(r => {{ if (!r.ok) throw new Error('save failed'); return r.json(); }})
      .then(() => {{
        saveOverridesBtn.textContent = 'Saved!';
        setTimeout(() => {{ saveOverridesBtn.textContent = original; }}, 1600);
      }})
      .catch(() => {{
        saveOverridesBtn.textContent = 'Save failed';
        setTimeout(() => {{ saveOverridesBtn.textContent = original; }}, 1600);
      }});
  }});
}}

{CONFIRM_JS}
const shutdownBtn = document.getElementById('shutdown-btn');
if (shutdownBtn) {{
  shutdownBtn.addEventListener('click', async () => {{
    const busy = await fetch('/shutdown/check', {{ cache: 'no-store', signal: AbortSignal.timeout(3000) }}).then(r => r.json()).then(j => j.warning || '').catch(() => '');
    if (!await bwConfirm({{ title: 'Shut down the server?', text: (busy ? busy + '\\n\\n' : '') + 'You will need to relaunch it to use this again.', ok: 'Shut down' }})) return;
    fetch('/shutdown', {{ method: 'POST' }}).catch(() => {{}});
    document.body.innerHTML =
      '<main style="max-width:640px;margin:0 auto;padding:40px 24px;">'
      + '<p style="color:var(--text-dim);">Server stopped. You can close this tab.</p></main>';
  }});
}}"""


_HERO_MANA_HEX = {"W": "#e8dfb8", "U": "#4a90c8", "B": "#6b5a7a", "R": "#d1553a", "G": "#4f9a5a", "C": "#9b9689"}


def render_html(deck_name: str, deck_url: str, deck_id: str, bucket_names: list[str],
                 buckets: dict[str, list[CardResult]], totals: dict,
                 overrides_endpoint: str | None = None, is_commander_format: bool = False,
                 ai_summary: str = "", further_optimizations: list[str] | None = None,
                 maybeboard: list[dict] | None = None, pitch: str = "", house_rules: str = "") -> str:
    """Renders the full standalone HTML report. Every price/enrichment here
    reflects build_comparison's single always-accurate pass (see its
    docstring) -- there's no separate "fast vs. accurate" mode to reconcile.

    `overrides_endpoint`, if given (e.g. "/api/overrides/abc123" for the Flask
    app), makes the "Save Overrides" button POST there via fetch() instead of
    the CLI's default behavior of downloading a `{deck_id}_overrides.json`
    file for you to drop into your ManaBox export folder.

    `is_commander_format` decides whether Commander-specific enrichment
    (Game Changers, legality, combos, bracket rating) is shown at all --
    CardResult.entry.commander_legality/is_game_changer/etc. are only
    meaningful when it's true (see build_comparison's own param of the same
    name).

    `ai_summary`, if given, is the strategy explanation Claude wrote when
    this brew was built/improved via "Build with AI" (ai_builder.py) --
    persisted on the saved project (see app.py's /builder/save) purely so
    it survives past the builder's own transient suggestions panel and
    shows up here too, not just in the moment right after a build.
    `further_optimizations`, if given, is a list of one-line descriptions
    of swaps applied via the deterministic (non-AI) Optimize Deck button
    after the AI summary was written -- keeps the AI's own narrative from
    silently going stale relative to what's actually in the deck now.
    `maybeboard`, if given, is a list of {"name", "reason", "replaces",
    ...card fields} the import/improve AI flagged as worth considering
    without committing to a specific swap -- see ai_builder.py's
    suggest_maybeboard_card tool. Purely informational here, same as the
    other two.
    """
    further_optimizations = further_optimizations or []
    # Loaded once, up front -- reused for both the flip-button layout
    # check (_thumb_html, right below) and the mana-source heuristic
    # further down (Deck Analysis section). This is a full parse of the
    # whole price index file (gameplay is itself a huge nested dict, no
    # way around deserializing it), so paying that cost twice in one
    # render_html() call would be wasteful.
    gameplay = gameplay_data_in_index()
    total_cards = totals["owned"] + totals["missing"]
    pct = (totals["owned"] / total_cards * 100) if total_cards else 100.0

    game_changers_html = ""
    if is_commander_format:
        gc_names = totals.get("game_changers_names") or []
        tooltip_text = (
            "Game Changers in this deck: " + ", ".join(gc_names)
            if gc_names else "None found in this deck"
        )
        game_changers_html = (
            '<div class="stat game-changers has-tooltip" '
            'title="On WotC\'s official Commander Game Changers list">'
            f'&#9889; Game Changers <b>{len(gc_names)}</b>'
            f'<div class="tooltip-popup">{html.escape(tooltip_text)}</div></div>'
        )

    legality_html = ""
    if is_commander_format:
        banned_count = totals.get("banned_count", 0)
        if banned_count:
            legality_html = (
                '<div class="stat banned" title="Cards not legal in Commander (banned/restricted)">'
                f'&#9940; Not Legal in Commander <b>{banned_count}</b></div>'
            )
        else:
            legality_html = '<div class="stat-sub">&#10003; No Commander-banned cards found</div>'

    bracket_tag_html = ""
    bracket_tag = totals.get("bracket_tag")
    if is_commander_format and bracket_tag:
        label = BRACKET_TAG_LABELS.get(bracket_tag, bracket_tag)
        # Same URL shape as commanderspellbook.com/find-my-combos/ itself
        # uses for its own "paste your decklist url" field (confirmed live,
        # not guessed) -- lets a user see Spellbook's own fuller breakdown
        # (an estimated WotC bracket *number*, plus why) for this exact deck.
        spellbook_url = "https://commanderspellbook.com/find-my-combos/?deckUrl=" + urllib.parse.quote(deck_url, safe="")
        bracket_tag_html = (
            '<div class="stat-sub" title="Commander Spellbook\'s own power/style rating for this deck -- '
            'not the official WotC Bracket 1-5 system, click to see their full breakdown">'
            'Commander Spellbook rating: '
            f'<a href="{html.escape(spellbook_url)}" target="_blank" rel="noopener noreferrer">'
            f'<b>{html.escape(label)}</b></a></div>'
        )

    wotc_bracket_html = ""
    wotc_bracket = totals.get("wotc_bracket")
    if is_commander_format and wotc_bracket:
        short_label, full_name = wotc_bracket
        wotc_bracket_html = (
            '<div class="stat-sub" title="Our own estimate from WotC\'s own published Bracket rules '
            '(Game Changers count, mass land denial, two-card combos, extra-turn cards) -- brackets 1/2 and '
            '4/5 aren\'t distinguishable from a decklist alone, so this reports the narrowest honest range. '
            'Click to read WotC\'s own criteria.">'
            'Estimated Bracket: '
            '<a href="https://magic.wizards.com/en/news/announcements/introducing-commander-brackets-beta" '
            f'target="_blank" rel="noopener noreferrer"><b>{html.escape(short_label)}</b> '
            f'({html.escape(full_name)})</a></div>'
        )

    combos_html = ""
    if is_commander_format:
        combos_data = totals.get("combos")
        if combos_data is None:
            combos_html = (
                '<div class="combos-note">Combo lookup unavailable right now (Commander Spellbook may be '
                'down) -- everything else in this report is unaffected.</div>'
            )
        else:
            included = combos_data.get("included") or []
            almost = combos_data.get("almost_included") or []
            almost_total = combos_data.get("almost_total") or 0

            def _combo_item(c, show_missing=False):
                # "uses" is only ever the specific named cards -- some real
                # combos also need a generic template slot (e.g. "Permanent
                # Castable for {C}"), a real extra card that just isn't a
                # fixed one; shown here too so this static report doesn't
                # repeat the same "looks like 2 cards, actually needs 3"
                # gap already fixed in the Deck Builder's own combo views.
                title = " + ".join(html.escape(n) for n in c["uses"] + (c.get("requires") or []))
                produces = ", ".join(html.escape(p) for p in c["produces"]) or "an effect"
                link_html = (
                    f'<a href="{html.escape(c["url"])}" target="_blank" rel="noopener noreferrer" '
                    f'class="combo-link">View on Commander Spellbook &rarr;</a>' if c.get("url") else ""
                )
                missing_html = ""
                if show_missing and c.get("missing"):
                    names = ", ".join(html.escape(n) for n in c["missing"])
                    missing_html = f'<div class="combo-missing">Missing: <b>{names}</b></div>'
                cls = "combo-item almost" if show_missing else "combo-item"
                return (
                    f'<div class="{cls}"><div class="combo-title">{title}</div>'
                    f'<div class="combo-produces">&rarr; {produces}</div>{missing_html}{link_html}</div>'
                )

            if included or almost:
                included_html = (
                    "".join(_combo_item(c) for c in included) if included
                    else '<div class="combos-note">No combos fully in this deck yet.</div>'
                )
                toggle_html = ""
                almost_section_html = ""
                if almost:
                    almost_label = (
                        f'Show {almost_total} "almost there" combos (showing top {len(almost)} most popular)'
                        if almost_total > len(almost) else f'Show {almost_total} "almost there" combos'
                    )
                    toggle_html = (
                        '<label class="combo-toggle">'
                        '<input type="checkbox" id="show-almost-combos"> '
                        f'{html.escape(almost_label)}</label>'
                    )
                    almost_items_html = "".join(_combo_item(c, show_missing=True) for c in almost)
                    almost_section_html = f'<div class="combo-list" id="almost-combos-list">{almost_items_html}</div>'

                combos_html = (
                    '<details class="combos-panel">'
                    f'<summary>&#128279; Combos <span class="bucket-count">({len(included)} in deck)</span></summary>'
                    f'<div class="combo-list">{included_html}</div>'
                    f'{toggle_html}'
                    f'{almost_section_html}'
                    '</details>'
                )
            else:
                combos_html = '<div class="combos-note">&#10003; No known combos found in this deck (via Commander Spellbook)</div>'

    def _display_scryfall_id(r: CardResult) -> str | None:
        # Show *your* printing's art for owned cards, not whichever printing
        # the decklist happens to reference.
        if r.shortfall == 0 and r.owned_scryfall_id:
            return r.owned_scryfall_id
        return r.entry.scryfall_id

    # Flavor / crossover names ("Chekov, Young Wayfinder" on a Tatyova) of the printings shown, so the filter finds either name.
    # Looked up in the background for printings not cached yet -- a report never waits on Scryfall for it.
    _shown_ids = [_display_scryfall_id(x) for cards_ in buckets.values() for x in cards_]
    ensure_printing_info_async(_shown_ids)
    flavor_by_id = flavor_names_in_cache()

    # "transform"/"modal_dfc" genuinely have a second, separate card image
    # (Scryfall's CDN serves it at the same URL with /back/ swapped in for
    # /front/) -- "adventure"/"split"/"aftermath" ALSO join two names with
    # " // " but are single-sided, one image, no back face at all. Verified
    # live against real cards, not guessed: Archangel Avacyn // Avacyn, the
    # Purifier is "transform" (a real 200 on /back/); My Precious // Allure
    # of Power is "adventure" (a real 404 on /back/) -- so the name alone
    # can't tell these apart, only MTGJSON's own layout field can
    # (previously not captured at all -- see gameplay_by_name).
    _DFC_LAYOUTS = ("transform", "modal_dfc")

    def _thumb_html(scryfall_id: str | None, css_class: str = "card-thumb", name: str = "", surge: bool = False) -> str:
        img_url = scryfall_image_url(scryfall_id, size="normal")
        thumb_url = scryfall_image_url(scryfall_id, size="small")
        if not thumb_url:
            return f'<div class="{css_class}"></div>'
        layout = (gameplay.get(normalize_name(name)) or {}).get("layout", "") if name else ""
        if layout in _DFC_LAYOUTS:
            back_thumb = thumb_url.replace("/front/", "/back/")
            back_full = img_url.replace("/front/", "/back/")
            dfc_img = (
                f'<img class="{css_class}" src="{html.escape(thumb_url)}" '
                f'data-full="{html.escape(img_url)}" data-front-small="{html.escape(thumb_url)}" '
                f'data-front-full="{html.escape(img_url)}" data-back-small="{html.escape(back_thumb)}" '
                f'data-back-full="{html.escape(back_full)}" alt="" loading="lazy" decoding="async">'
            )
            if surge:
                # The bands lie over the picture whichever face shows; the flip button stays beside the wrapper, where it was.
                dfc_img = f'<span class="thumb-wrap surge-on">{dfc_img}<span class="br-surge"><i></i><i></i><i></i></span></span>'
            return dfc_img + '<button type="button" class="flip-btn" title="Show the other face">&#8635;</button>'
        img = (
            f'<img class="{css_class}" src="{html.escape(thumb_url)}" '
            f'data-full="{html.escape(img_url)}" alt="" loading="lazy" decoding="async">'
        )
        if surge:
            # A surge foil's picture gets the same moving bands as in Browse and the lightbox (cardbox.py's .br-surge).
            return f'<span class="thumb-wrap surge-on">{img}<span class="br-surge"><i></i><i></i><i></i></span></span>'
        return img

    # A foil in the opening hand and in the commander picture wears the same star and, for a surge foil, the same moving bands as everywhere else.
    _all_cards = [r for cards in buckets.values() for r in cards]
    def _hand_foil(r) -> bool:
        return bool(r.owned_is_foil if r.shortfall == 0 and r.owned_is_foil is not None else r.entry.is_foil)
    hand_surge_ids = surge_foil_ids({_display_scryfall_id(r) for r in _all_cards if _display_scryfall_id(r) and _hand_foil(r)})
    commanders = [r for cards in buckets.values() for r in cards if r.entry.section == "commander"]

    hero_banner_html = ""
    if commanders:
        c0 = commanders[0]
        hero_sid = _display_scryfall_id(c0)
        hero_art = scryfall_image_url(hero_sid, size="art_crop")
        hero_colors = [c for c in WUBRG if c in c0.entry.color_identity] or ["C"]
        hero_style = f' style="--hero-art: url(\'{html.escape(hero_art)}\');"' if hero_art else ""
        hero_pips = "".join(mana_img(c, "mana-icon", c) for c in hero_colors)
        hero_stripe = "".join(f'<span style="background:{_HERO_MANA_HEX[c]}"></span>' for c in hero_colors)
        artist = artists_for([hero_sid]).get(hero_sid) if hero_art else None
        credit = art_credit.line(hero_sid, artist) if artist else ""
        hero_banner_html = (
            f'<style>{art_credit.CSS}</style><div class="hero-banner"{hero_style}><div class="hero-text"><div class="hero-label">Commander</div>'
            f'<div class="hero-name">{" &amp; ".join(html.escape(r.entry.name) for r in commanders)}</div><span class="color-icons">{hero_pips}</span></div>'
            f'<div class="hero-stripe">{hero_stripe}</div>{credit}</div>'
        )
    color_pips_html = "".join(
        f'<button type="button" class="color-pip" data-c="{c}" aria-label="{n}">{mana_img(c)}</button>'
        for c, n in (("W", "White"), ("U", "Blue"), ("B", "Black"), ("R", "Red"), ("G", "Green"), ("C", "Colorless"))
    )

    body_attrs = ""
    if commanders:
        bg_url = scryfall_image_url(_display_scryfall_id(commanders[0]), size="art_crop")
        if bg_url:
            body_attrs = f' style="--commander-bg-url: url(\'{html.escape(bg_url)}\');"'

    # ----------------------------------------------------------------
    # Deck analysis -- mana curve, color/mana-source breakdown, sample
    # hand. Meaningful for any format, not gated on is_commander_format.
    # See mana_curve_data/color_pip_breakdown/mana_source_counts.
    # ----------------------------------------------------------------
    all_results = [r for cards in buckets.values() for r in cards]
    all_entries = [r.entry for r in all_results]

    def _median(values: list[float]) -> float:
        if not values:
            return 0.0
        s = sorted(values)
        n = len(s)
        mid = n // 2
        return s[mid] if n % 2 else (s[mid - 1] + s[mid]) / 2

    all_cmcs = [e.cmc for e in all_entries for _ in range(e.quantity)]
    nonland_cmcs = [
        e.cmc for e in all_entries if categorize(e.type_line) not in ("Lands", "Basic Lands")
        for _ in range(e.quantity)
    ]
    total_mana_value = sum(e.cmc * e.quantity for e in all_entries)
    avg_with_lands = (sum(all_cmcs) / len(all_cmcs)) if all_cmcs else 0.0
    avg_without_lands = (sum(nonland_cmcs) / len(nonland_cmcs)) if nonland_cmcs else 0.0
    median_with_lands = _median(all_cmcs)
    median_without_lands = _median(nonland_cmcs)

    curve = mana_curve_data(all_entries)
    max_curve_count = max((b["permanents"] + b["spells"] for b in curve), default=0) or 1
    curve_bars_html = "".join(
        f'<div class="curve-col" title="Mana value {b["label"]}: {b["permanents"] + b["spells"]} card(s)">'
        f'<div class="curve-bar-wrap">'
        f'<div class="curve-bar spells" style="height:{b["spells"] / max_curve_count * 100:.1f}%"></div>'
        f'<div class="curve-bar permanents" style="height:{b["permanents"] / max_curve_count * 100:.1f}%"></div>'
        f'</div><div class="curve-label">{b["label"]}</div></div>'
        for b in curve
    )

    pip_counts = color_pip_breakdown(all_entries)
    source_counts = mana_source_counts(all_entries, gameplay)
    total_pips = sum(pip_counts.values()) or 1
    total_sources = sum(source_counts.values()) or 1
    color_rows_html = "".join(
        f'<div class="color-row">'
        f'{mana_img(c, "mana-icon", c)}'
        f'<div class="color-bars">'
        f'<div class="color-bar-track" title="{pip_counts[c]} pip(s) &middot; '
        f'{pip_counts[c] / total_pips * 100:.0f}% of all symbols">'
        f'<div class="color-bar pips" style="width:{pip_counts[c] / total_pips * 100:.1f}%"></div></div>'
        f'<div class="color-bar-track" title="{source_counts[c]} source(s) &middot; '
        f'{source_counts[c] / total_sources * 100:.0f}% of mana sources">'
        f'<div class="color-bar sources" style="width:{source_counts[c] / total_sources * 100:.1f}%"></div></div>'
        f'</div></div>'
        for c in WUBRG
    )

    library_results = [r for r in all_results if r.entry.section != "commander"]
    library_size = sum(r.entry.quantity for r in library_results)
    land_count = sum(
        r.entry.quantity for r in library_results
        if categorize(r.entry.type_line) in ("Lands", "Basic Lands")
    )
    avg_lands_in_hand = (7 * land_count / library_size) if library_size else 0.0
    sample_hand_pool = [
        {
            "name": r.entry.name,
            "scryfall_id": _display_scryfall_id(r),
            "v": cached_image_version(_display_scryfall_id(r)),
            "layout": (gameplay.get(normalize_name(r.entry.name)) or {}).get("layout", ""),
            "foil": _hand_foil(r),
            "surge": _hand_foil(r) and _display_scryfall_id(r) in hand_surge_ids,
        }
        for r in library_results for _ in range(r.entry.quantity)
    ]
    sample_hand_json = json.dumps(sample_hand_pool)

    # The full analysis (analysis_ui.py) works on the deck's cards, so it needs a commander and the web app to answer.
    from .analysis_ui import ANALYSIS_CSS, ANALYSIS_JS, ANALYSIS_STATUS_HTML, panel as analysis_panel
    from .landscape import LANDSCAPE_CSS, LANDSCAPE_JS
    from .report_lightbox import REPORT_LIGHTBOX_CSS, REPORT_LIGHTBOX_HTML, REPORT_LIGHTBOX_JS
    from .focal import FOCAL_JS
    cmd_entry = next((r.entry for r in all_results if r.entry.section == "commander"), None)

    def _analysis_card(e):
        return {
            "name": e.name, "quantity": e.quantity, "scryfall_id": _display_scryfall_id(next(r for r in all_results if r.entry is e)),
            "type_line": e.type_line, "color_identity": list(e.color_identity or []), "category": categorize(e.type_line),
            "cmc": e.cmc, "mana_cost": e.mana_cost, "set_code": e.set_code, "collector_number": e.collector_number,
        }

    analysis_deck = None
    if cmd_entry is not None and library_size:
        analysis_deck = {
            "commander": _analysis_card(cmd_entry),
            "cards": [_analysis_card(r.entry) for r in library_results],
        }
    analysis_deck_json = json.dumps(analysis_deck).replace("</", "<\\/")
    # The builder's Analyze layout: a status line, a full-width Rule 0 panel, then the titled panels in two columns (they stay
    # hidden until their numbers arrive). Without a commander there is nothing to run, so only the static panels show.
    analysis_status_html = ANALYSIS_STATUS_HTML if analysis_deck else ""
    rule0_panel_html = analysis_panel("fa-rule0", "&#9878;&#65039;", "Rule 0 summary") if analysis_deck else ""
    analysis_panels_html = (
        analysis_panel("fa-shape", "&#9878;&#65039;", "Deck Shape")
        + analysis_panel("fa-synergy", "&#129513;", "Synergy Packages")
        + analysis_panel("fa-mana", "&#127922;", "Mana Simulation")
        + analysis_panel("fa-clock", "&#9201;&#65039;", "Turn Clock")
        + analysis_panel("fa-resilience", "&#128737;&#65039;", "Resilience")
        + analysis_panel("fa-matchups", "&#9876;&#65039;", "Matchups")
        + analysis_panel("fa-tokens", "&#129689;", "Tokens You May Need")
    ) if analysis_deck else ""

    swap_pairs = totals.get("swap_pairs") or []
    swap_save_nonfoil = totals.get("swap_savings_nonfoil") or 0.0
    swap_save_foil = totals.get("swap_savings_foil") or 0.0
    if swap_pairs and swap_save_nonfoil > 0:
        swap_items = "".join(f"<li>{html.escape(missing)} &rarr; {html.escape(alt)}</li>" for missing, alt in swap_pairs[:10])
        swap_more = f"<li>and {len(swap_pairs) - 10} more</li>" if len(swap_pairs) > 10 else ""
        swap_line_html = (
            '<div class="stat-sub swap-line" id="swap-line">With your own cards: '
            f'<b id="stat-swap-nonfoil">{money_text(max(0.0, totals["cost_nonfoil"] - swap_save_nonfoil))}</b>'
            '<span class="info-bubble" tabindex="0" aria-label="How this is worked out"><i class="info-i">i</i><span class="info-pop">'
            'What finishing the deck would cost if you used cards you already own in place of the missing ones that show a '
            '&ldquo;You already own&rdquo; suggestion. Each owned card is used for one missing card at most, and the priciest '
            f'cards choose first.<br><br>Foil: <b id="stat-swap-foil">{money_text(max(0.0, totals["cost_foil"] - swap_save_foil))}</b><br>'
            f'Saves <b>{money_text(swap_save_nonfoil)}</b> across {len(swap_pairs)} card{"s" if len(swap_pairs) != 1 else ""}'
            f'<ul class="swap-list">{swap_items}{swap_more}</ul></span></span></div>'
        )
    else:
        swap_line_html = ""

    ai_summary_html = (
        f'<div class="ai-summary-note"><b>&#10024; AI Summary</b> -- {html.escape(ai_summary)}</div>'
        if ai_summary else ""
    )
    pitch_html = (
        '<div class="ai-summary-note"><b>&#127908; Rule 0 pitch</b> -- '
        + html.escape(pitch.strip()).replace("\n", "<br>")
        + "</div>"
        if pitch and pitch.strip() else ""
    )
    house_rules_html = (
        '<div class="ai-summary-note"><b>&#129309; House rules &amp; asks</b> -- '
        + html.escape(house_rules.strip()).replace("\n", "<br>")
        + "</div>"
        if house_rules and house_rules.strip() else ""
    )
    further_optimizations_html = (
        '<div class="ai-summary-note"><b>&#10003; Optimizations applied</b><ul class="rule0-list" style="margin-top:6px;">'
        + "".join(f"<li>&#10003; {html.escape(t)}</li>" for t in further_optimizations)
        + "</ul></div>"
        if further_optimizations else ""
    )
    maybeboard = maybeboard or []
    maybeboard_html = (
        '<div class="ai-summary-note"><b>&#128064; Maybeboard</b> -- candidates the AI found but wasn\'t '
        'confident enough to commit as a direct swap; not part of the deck, consider them yourself.'
        '<ul class="rule0-list" style="margin-top:6px;">'
        + "".join(
            f"<li><b>{html.escape(c['name'])}</b> -- {html.escape(c['reason'])}"
            + (f" (could replace {html.escape(c['replaces'])})" if c.get("replaces") else "")
            + "</li>"
            for c in maybeboard
        )
        + "</ul></div>"
        if maybeboard else ""
    )
    deck_analysis_html = f"""<details class="combos-panel">
<summary>&#128202; Deck Analysis</summary>
<div class="deck-analysis-body">
  {pitch_html}
  {house_rules_html}
  {ai_summary_html}
  {further_optimizations_html}
  {maybeboard_html}
  {analysis_status_html}
  {rule0_panel_html}
  <div class="an-grid">
    {analysis_panels_html}
    <div class="an-panel">
      <h4 class="analysis-heading">&#128202; Mana Curve &amp; Colors</h4>
      <div class="analysis-stat-line">
        Average mana value: <b>{avg_with_lands:.2f}</b> with lands / <b>{avg_without_lands:.2f}</b> without &middot;
        Median: <b>{median_with_lands:.2f}</b> with lands / <b>{median_without_lands:.2f}</b> without &middot;
        Total mana value: <b>{total_mana_value:.0f}</b>
      </div>
      <div class="curve-chart">{curve_bars_html}</div>
      <div class="chart-legend">
        <span><span class="swatch permanents"></span>Permanents</span>
        <span><span class="swatch spells"></span>Instants/Sorceries</span>
      </div>
      <div class="color-breakdown" style="margin-top:14px;">{color_rows_html}</div>
      <div class="chart-legend">
        <span><span class="swatch pips"></span>% of mana-cost symbols</span>
        <span><span class="swatch sources"></span>% of mana sources (heuristic)</span>
      </div>
    </div>
    <div class="sample-hand an-panel">
      <h4 class="analysis-heading">&#127183; Sample Opening Hand</h4>
      <div class="analysis-stat-line">Average number of lands in opening hand: <b>{avg_lands_in_hand:.2f}</b></div>
      <div class="sample-hand-actions">
        <button type="button" class="btn ghost" id="draw-hand-btn">&#127183; Draw / Deal Another Hand</button>
      </div>
      <div class="sample-hand-cards" id="sample-hand-cards"></div>
    </div>
  </div>
</div>
</details>""" if library_size else ""

    def _trend_span(label, trend):
        pct = (trend or {}).get(label)
        if pct is None or abs(pct) < 2:
            return ''
        arrow, cls = ('▲', 'trend-up') if pct > 0 else ('▼', 'trend-down')
        direction = 'up' if pct > 0 else 'down'
        return (
            f' <span class="trend {cls}" title="{label} price {direction} {abs(pct):.0f}% '
            f'over the last {PRICE_TREND_LOOKBACK_DAYS} days">{arrow}{abs(pct):.0f}%</span>'
        )

    def _pills(price_list, note=None, trend=None, cardmarket=None):
        if not price_list and not cardmarket:
            return '<div class="no-price">no price found</div>'
        note_html = f'<div class="finish-note">{html.escape(note)}</div>' if note else ''
        pills_html = "".join(
            f'<a class="price-pill{" best" if i == 0 else ""}" '
            f'href="{html.escape(url)}" target="_blank" rel="noopener noreferrer">'
            f'{html.escape(label)} {money_text(price)}{_trend_span(label, trend)}</a>'
            for i, (label, price, url) in enumerate(price_list)
        )
        if cardmarket:
            cm_price, cm_url = cardmarket
            pills_html += (
                f'<a class="price-pill cardmarket" href="{html.escape(cm_url)}" '
                'target="_blank" rel="noopener noreferrer" '
                'title="Cardmarket, in EUR -- informational only, not used for cheapest-price picks or deck totals">'
                f'CM &euro;{cm_price:.2f}</a>'
            )
        return note_html + '<div class="prices">' + pills_html + '</div>'

    # Which of the foils shown are surge foils (promo types cached from Scryfall, see surge_foil_ids).
    surge_ids = surge_foil_ids({
        _display_scryfall_id(r) for cards in buckets.values() for r in cards
        if _display_scryfall_id(r) and (r.owned_is_foil if r.shortfall == 0 and r.owned_is_foil is not None else r.entry.is_foil)
    })

    bucket_blocks = []
    for bucket in bucket_names:
        cards = buckets[bucket]
        missing_count = sum(1 for r in cards if r.shortfall > 0)
        card_tiles = []
        for r in cards:
            e = r.entry
            name_esc = html.escape(e.name)
            flavor = flavor_by_id.get(_display_scryfall_id(r) or "", "")
            flavor_attr = f' data-flavor="{html.escape(flavor.lower())}"' if flavor else ""
            flavor_html = f'<div class="flavor-name">{html.escape(flavor)}</div>' if flavor else ""
            # For an owned card, whether it's actually foil depends on which
            # printing you own (r.owned_is_foil), not the decklist's own foil
            # flag (e.entry.is_foil is just what finish the decklist entry
            # itself references, e.g. when shopping to fill a shortfall).
            is_foil = r.owned_is_foil if r.shortfall == 0 and r.owned_is_foil is not None else e.is_foil
            badges = ""
            commander_sticker_html = ""
            if e.section == "commander":
                badges += '<span class="badge commander">Commander</span>'
                # A gold emoji on a gold badge has near-zero contrast (real
                # bug, user-reported) -- pulled out into its own corner
                # "sticker" instead: a neutral circular chip peeking off
                # the tile's edge, so the crown itself reads clearly
                # rather than blending into the pill behind it.
                commander_sticker_html = '<span class="commander-sticker" title="Commander">&#128081;</span>'
            if is_foil:
                badges += '<span class="foil-star" title="Foil">&#10022;</span>'
            if e.is_game_changer:
                badges += (
                    '<a class="badge game-changer" target="_blank" rel="noopener noreferrer" '
                    'href="https://magic.wizards.com/en/news/announcements/introducing-commander-brackets-beta" '
                    'title="On WotC\'s official Commander Game Changers list -- click to read their reasoning">'
                    '&#9889; Game Changer</a>'
                )
            if e.commander_legality and e.commander_legality != "Legal":
                badges += (
                    f'<span class="badge banned" title="Commander legality: {html.escape(e.commander_legality)}">'
                    f'&#9940; {html.escape(e.commander_legality)}</span>'
                )
            if e.mass_land_denial:
                badges += '<span class="badge banned" title="Flagged as mass land denial (Commander Spellbook)">&#9940; Mass Land Denial</span>'
            if e.extra_turn:
                badges += '<span class="badge game-changer" title="Extra-turn effect (Commander Spellbook)">&#9203; Extra Turn</span>'

            card_colors = [c for c in WUBRG if c in e.color_identity]
            color_icons_html = ""
            if card_colors:
                color_icons_html = '<span class="color-icons">' + "".join(
                    mana_img(c, "mana-icon", c)
                    for c in card_colors
                ) + '</span>'

            # Hidden in the normal card-tile view (color_icons_html above
            # already shows color identity there); shown instead of it in
            # Compact view (see body.compact CSS), where the full ordered
            # mana-cost pip sequence reads better than just color letters.
            mana_pips = parse_mana_pips(e.mana_cost)
            mana_cost_pips_html = ""
            if mana_pips:
                mana_cost_pips_html = '<span class="mana-cost-pips">' + "".join(
                    mana_img(p, "mana-icon", p)
                    for p in mana_pips
                ) + '</span>'

            thumb_html = _thumb_html(_display_scryfall_id(r), name=e.name, surge=bool(is_foil and _display_scryfall_id(r) in surge_ids))
            # Same image URL the inner .card-thumb img already carries in
            # its own data-full -- duplicated onto the outer tile too, so
            # Compact view (where .card-thumb is display:none, see
            # body.compact CSS) still has something hoverable for the
            # image preview. A hidden element can't receive pointer
            # events at all, so binding hover only to .card-thumb itself
            # (as this page used to) left Compact view's hover preview
            # dead -- same bug/fix as the Deck Builder's card grid earlier
            # this session, just needed separately here since this is a
            # different page/template.
            card_full_url = scryfall_image_url(_display_scryfall_id(r), size="normal")
            card_full_attr = f' data-full="{html.escape(card_full_url)}"' if card_full_url else ""

            best_nonfoil, nonfoil_used_foil = priced_for_finish(e, want_foil=False)
            best_foil, foil_used_foil = priced_for_finish(e, want_foil=True)
            nonfoil_note = "not sold non-foil — showing foil price" if best_nonfoil and nonfoil_used_foil else None
            foil_note = "not sold as foil — showing non-foil price" if best_foil and not foil_used_foil else None
            nonfoil_trend = e.price_trend_foil if nonfoil_used_foil else e.price_trend_nonfoil
            foil_trend = e.price_trend_foil if foil_used_foil else e.price_trend_nonfoil
            prices_nonfoil_html = f'<div class="prices-nonfoil">{_pills(best_nonfoil, nonfoil_note, nonfoil_trend, e.cardmarket_nonfoil)}</div>'
            prices_foil_html = f'<div class="prices-foil">{_pills(best_foil, foil_note, foil_trend, e.cardmarket_foil)}</div>'

            budget_alt_html = ""
            if e.owned_alternatives or e.cheaper_alternatives:
                tag_label = html.escape(e.cheaper_alt_tag or "")
                title_attr = (
                    f'title="Other cards tagged &quot;{tag_label}&quot; on Scryfall '
                    '(community-curated function tags, not an AI guess)"'
                )

                def _scryfall_search_url(card_name: str) -> str:
                    return "https://scryfall.com/search?q=" + urllib.parse.quote(f'!"{card_name}"')

                def _alt_link(name: str, scryfall_id: str | None, label: str) -> str:
                    # Reuses the same hover-preview mechanism as the main
                    # card thumbnails (#hover-preview, see the shared JS
                    # listener below) -- data-full is just omitted when no
                    # scryfall_id is known, leaving a plain link.
                    full_url = scryfall_image_url(scryfall_id) if scryfall_id else None
                    full_attr = f' data-full="{html.escape(full_url)}"' if full_url else ""
                    return (
                        f'<a class="alt-link" href="{_scryfall_search_url(name)}"{full_attr} '
                        f'target="_blank" rel="noopener noreferrer">{label}</a>'
                    )

                # title_attr scoped to just the label <span>, not the whole
                # row -- it used to wrap the alt-link cards too, so hovering
                # a specific card to see its #hover-preview image also
                # fired this native tooltip at the same time, and the
                # native one visually covered the image (real bug,
                # user-reported).
                owned_row_html = ""
                if e.owned_alternatives:
                    owned_links = " &middot; ".join(
                        _alt_link(name, scryfall_id, html.escape(name))
                        for name, scryfall_id in e.owned_alternatives
                    )
                    owned_row_html = (
                        f'<div><span {title_attr}>&#9989; You already own (tagged &quot;{tag_label}&quot;)</span>: {owned_links}</div>'
                    )

                cheap_row_html = ""
                if e.cheaper_alternatives:
                    cheap_links = " &middot; ".join(
                        _alt_link(name, scryfall_id, f'{html.escape(name)} ({money_text(price)})')
                        for name, price, scryfall_id in e.cheaper_alternatives
                    )
                    cheap_row_html = (
                        f'<div><span {title_attr}>&#128161; Cheaper to buy (tagged &quot;{tag_label}&quot;)</span>: {cheap_links}</div>'
                    )

                budget_alt_html = f'<div class="budget-alt-note">{owned_row_html}{cheap_row_html}</div>'

            nonfoil_cheapest = best_nonfoil[0][1] if best_nonfoil else None
            foil_cheapest = best_foil[0][1] if best_foil else None
            price_nonfoil_attr = f'{nonfoil_cheapest:.2f}' if nonfoil_cheapest is not None else ''
            price_foil_attr = f'{foil_cheapest:.2f}' if foil_cheapest is not None else ''
            store_nonfoil_attr = html.escape(best_nonfoil[0][0]) if best_nonfoil else ''
            store_foil_attr = html.escape(best_foil[0][0]) if best_foil else ''

            foil_class = " foil" if is_foil else ""

            group, subgroup = shopping_group(e)
            group_rank = shopping_group_rank(group, subgroup)
            norm_name_attr = html.escape(normalize_name(e.name))
            # For an OWNED card, e.set_code/e.collector_number is whatever
            # printing the *source* decklist referenced -- not necessarily
            # anything you actually have (a Moxfield/Archidekt deck built
            # by someone else can reference a totally different printing
            # of a card you happen to own from a different set). Prefer
            # the real owned printing (r.owned_set_code/collector_number,
            # set alongside owned_scryfall_id above) so Copy Decklist
            # exports what's actually in your binder, not what the
            # original decklist happened to point at -- confirmed live as
            # a real bug (a user's export said "Sol Ring (SLD) 2560" when
            # every copy they actually own is EOC/FDC/FIC/LTC). Missing
            # cards have no owned printing to prefer, so keep using the
            # decklist's own reference there -- a reasonable default for
            # something you're about to go buy anyway.
            display_set_code = (r.owned_set_code if r.shortfall == 0 and r.owned_set_code else e.set_code)
            display_cn = (r.owned_collector_number if r.shortfall == 0 and r.owned_collector_number else e.collector_number)
            shop_data_attrs = (
                f'data-price-nonfoil="{price_nonfoil_attr}" data-price-foil="{price_foil_attr}" '
                f'data-store-nonfoil="{store_nonfoil_attr}" data-store-foil="{store_foil_attr}" '
                f'data-group="{html.escape(group)}" data-subgroup="{html.escape(subgroup)}" data-group-rank="{group_rank}" '
                f'data-set-name="{html.escape(e.set_name)}" data-set-code="{html.escape(display_set_code)}" '
                f'data-cn="{html.escape(display_cn)}" data-type="{html.escape(bucket)}" '
                f'data-norm-name="{norm_name_attr}" data-deck-qty="{e.quantity}" data-type-line="{html.escape(e.type_line or "")}"'
            )

            if r.shortfall == 0:
                reserved_checked = ' checked' if r.reserved > 0 else ''
                reserved_flag = '1' if r.reserved > 0 else '0'
                reserved_note = (
                    f' &middot; {r.reserved} reserved for another deck' if r.reserved > 0 else ''
                )
                card_tiles.append(f"""
<div class="card owned{foil_class}" data-ci="{''.join(card_colors)}" data-name="{name_esc.lower()}"{flavor_attr} data-qty="{e.quantity}" data-display-name="{name_esc}" data-owned-value="{r.owned_value:.2f}" data-reserved-qty="{reserved_flag}" {shop_data_attrs}{card_full_attr}>
  <label class="override-toggle">
    <input type="checkbox" class="need-override"{reserved_checked}> Need another copy (used elsewhere)
  </label>
  <div class="card-main">
    {commander_sticker_html}
    {thumb_html}
    <div class="card-body">
      <div class="card-info">
        <div class="card-name">
          {name_esc}{color_icons_html}{mana_cost_pips_html}{badges}
        </div>
        {flavor_html}
        <div class="qty qty-owned">need {e.quantity} &middot; have {r.have}{reserved_note}</div>
        <div class="qty qty-missing"><span>need {e.quantity} more</span> &middot; <span>marked as used in another deck</span></div>
      </div>
      <div class="card-prices">
        {prices_nonfoil_html}
        {prices_foil_html}
      </div>
    </div>
  </div>
</div>""")
            else:
                have_str = f" &middot; <span>have {r.have}</span>" if r.have else ""
                # A card you own but reserved for another deck (a saved override) is "missing" here, and has to stay
                # un-reservable: the same toggle as on an owned tile, ticked, with what the owned copy is worth.
                if r.reserved > 0:
                    reserved_attrs = f' data-owned-value="{r.reserved_value:.2f}" data-reserved-qty="1" data-reserved-count="{min(r.reserved, r.shortfall)}"'
                    reserved_toggle = '<label class="override-toggle"><input type="checkbox" class="need-override" checked> Need another copy (used elsewhere)</label>'
                    have_str += f" &middot; <span>{r.reserved} reserved for another deck</span>"
                else:
                    reserved_attrs, reserved_toggle = "", ""
                card_tiles.append(f"""
<div class="card missing{foil_class}" data-ci="{''.join(card_colors)}" data-name="{name_esc.lower()}"{flavor_attr} data-qty="{r.shortfall}" data-display-name="{name_esc}"{reserved_attrs} {shop_data_attrs}{card_full_attr}>
  {reserved_toggle}
  <div class="card-main">
    {commander_sticker_html}
    {thumb_html}
    <div class="card-body">
      <div class="card-info">
        <div class="card-name">{name_esc}{color_icons_html}{mana_cost_pips_html}{badges}</div>
        {flavor_html}
        <div class="qty"><span>need {r.shortfall} more</span> &middot; <span>deck wants {e.quantity}</span>{have_str}</div>
      </div>
      <div class="card-prices">
        {prices_nonfoil_html}
        {prices_foil_html}
      </div>
    </div>
  </div>
  {budget_alt_html}
</div>""")

        bucket_blocks.append(f"""<details class="bucket" open>
<summary>{html.escape(bucket)} <span class="bucket-count">({len(cards)} &middot; {missing_count} missing)</span></summary>
<div class="grid">{''.join(card_tiles)}</div>
</details>""")

    any_missing = totals["missing"] > 0
    deck_id_json = json.dumps(deck_id)
    deck_name_json = json.dumps(deck_name)

    if any_missing:
        shopping_button = '<button class="btn primary" id="shopping-list-btn">&#128722; Shopping List</button>'
        instore_button = (
            '<button class="btn ghost" id="instore-list-btn" '
            'title="Download a CSV of what\'s currently shown, grouped like a store\'s binders">'
            '&#127978; Export In-Store CSV</button>'
        )
    else:
        shopping_button = ""
        instore_button = ""

    kofi_html = (
        '<a class="kofi-link" href="https://ko-fi.com/imtotallymeh" target="_blank" '
        'rel="noopener noreferrer" title="Support Brewlist on Ko-fi">'
        '<img src="https://storage.ko-fi.com/cdn/kofi5.png?v=3" alt="Support me on Ko-fi" loading="lazy"></a>'
    )
    if overrides_endpoint:
        save_overrides_js = _post_overrides_js(overrides_endpoint)
        site_nav_html = site_nav("decks")    # a report served by the app is one of the decks; the downloaded file has no pages to go to
        save_overrides_title = "Save which owned cards are reserved for other decks -- remembered automatically for this deck"
        # A report made from a brew needs a way back to that brew, not just to the deck list. It is a solid button, first
        # in the header: as a dim link among the donate and Shut Down buttons it was missed altogether.
        back_html = (
            f'<a class="btn primary back-link" href="/builder?id={html.escape(deck_id)}" title="Back to this deck in the Deck Builder">'
            '&larr; Back to builder</a>'
            if str(deck_id).startswith("brew-") else ""
        )
        header_actions_html = (
            '<div class="header-actions">'
            f'{kofi_html}'
            '<button type="button" class="btn small danger" id="shutdown-btn" title="Stops the local server">&#9209; Shut Down</button>'
            '</div>'
        )
    else:
        save_overrides_js = _download_overrides_js()
        save_overrides_title = (
            "Download a JSON file remembering which owned cards are reserved for other decks -- "
            "drop it in your ManaBox export folder and future runs will account for it automatically"
        )
        header_actions_html = f'<div class="header-actions">{kofi_html}</div>'
        site_nav_html = back_html = ""    # a downloaded file has nowhere to go back to

    deck_link = (f' <a href="{html.escape(deck_url)}" target="_blank" rel="noopener noreferrer">{html.escape(deck_url)}</a>'
                 if re.match(r"(?i)https?://", deck_url or "") else "")
    if overrides_endpoint:   # served by the app: the same logo and name as every page, the deck's name under it
        said = (f"Full report for <b>{html.escape(deck_name)}</b>." if str(deck_id).startswith("brew-")
                else f"Compare: <b>{html.escape(deck_name)}</b>, against the cards you own.")
        header_title_html = ('<a class="wordmark" href="/" title="Back to the Brewlist home page" style="text-decoration:none;">'
                             '<img class="logo" src="/static/logo.svg" alt=""><h1>Brewlist</h1></a>'
                             f'<p class="subtitle">{said}{deck_link}</p>')
    else:                    # a downloaded file has no logo to load and no home page to go to
        header_title_html = f'<h1>{html.escape(deck_name)}</h1><p class="subtitle">{deck_link.strip()}</p>'

    cheapest_pricing_html = (
        '<span class="price-basis-note" title="Every price reflects the cheapest paper printing found for that card">'
        '&#10003; Accurate pricing</span>'
    )

    return inline_symbols(HTML_TEMPLATE.format(
        title=html.escape(deck_name),
        deck_name=html.escape(deck_name),
        deck_url=html.escape(deck_url),
        owned=totals["owned"],
        missing=totals["missing"],
        cost_nonfoil=totals["cost_nonfoil"],
        swap_line_html=swap_line_html,
        swap_save_nonfoil=swap_save_nonfoil if swap_line_html else 0.0,
        swap_save_foil=swap_save_foil if swap_line_html else 0.0,
        cost_foil=totals["cost_foil"],
        deck_value=totals["deck_value"],
        owned_value=totals["owned_value"],
        game_changers_html=game_changers_html,
        legality_html=legality_html,
        bracket_tag_html=bracket_tag_html,
        wotc_bracket_html=wotc_bracket_html,
        combos_html=combos_html,
        deck_analysis_html=deck_analysis_html,
        light_css=LIGHT_CSS,
        legal_words=LEGAL_WORDS,
        data_credits=DATA_CREDITS,
        analysis_css=ANALYSIS_CSS + LANDSCAPE_CSS + REPORT_LIGHTBOX_CSS,
        cardbox_html=REPORT_LIGHTBOX_HTML,
        cardbox_js=REPORT_LIGHTBOX_JS,
        analysis_js=LANDSCAPE_JS + "\nbwUpright(document.getElementById('hover-preview'));\n" + FOCAL_JS + "\nbwFocal.auto('.hero-banner');\n" + (ANALYSIS_JS if analysis_deck else ""),
        analysis_deck_json=analysis_deck_json,
        sample_hand_json=sample_hand_json,
        pct=pct,
        buckets_html="\n".join(bucket_blocks),
        generated=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        shopping_button=shopping_button,
        instore_button=instore_button,
        header_title_html=header_title_html,
        wordmark_css=WORDMARK_CSS,
        color_pips_css=COLOR_PIPS_CSS,
        color_pips_js=COLOR_PIPS_JS,
        hero_banner_html=hero_banner_html,
        color_pips_html=color_pips_html,
        pip_clear_html=PIP_CLEAR_HTML,
        price_range=price_range_html("cr", "Price to buy", "What a card you are missing costs at your cheapest ticked store, in the finish shown"),
        price_range_css=PRICE_RANGE_CSS,
        body_attrs=body_attrs,
        deck_id_json=deck_id_json,
        deck_name_json=deck_name_json,
        save_overrides_js=save_overrides_js,
        save_overrides_title=save_overrides_title,
        header_actions_html=header_actions_html,
        back_html=back_html,
        site_nav_html=site_nav_html,
        cheapest_pricing_html=cheapest_pricing_html,
    ))
