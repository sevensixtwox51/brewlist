#!/usr/bin/env python3
"""
Flask web app for comparing a Moxfield or Archidekt decklist against your
ManaBox collection -- paste the deck URL, upload your ManaBox export once,
and it remembers both your collection and any "reserved for another deck"
overrides per project (deck) between visits. No terminal required.

Run it with:
    python3 app.py

It finds a free port automatically and opens your browser to it -- same
behavior on macOS, Windows, and Linux (see _find_free_port/_open_browser_when_ready
below). Set PORT to force a specific one instead.
"""

from __future__ import annotations

import atexit
import gzip
import datetime as _dt
import hashlib
import json
import os
import socket
import subprocess
import sys
import threading
import time
import base64
import urllib.error
import urllib.parse
import urllib.request
import re
import uuid
import webbrowser
from datetime import datetime, timezone

from flask import Flask, Response, abort, jsonify, make_response, redirect, request, send_file

from brewlist.art_credit import add_art_credit
from brewlist.built_decks import BUILT_JS, front as built_front, taken as built_taken
from brewlist.confirm import CONFIRM_JS
from brewlist.price_limit import Prices, affordable, apply_card_limit, fit_total, merge_pools, parse_limit, swaps_within
from brewlist.pricerange import PRICE_RANGE_CSS, price_max_html
from brewlist.theme import LIGHT_CSS, add_theme
from brewlist import looks
from brewlist.webapp import MANIFEST, PUBLIC_PATHS, SERVICE_WORKER, add_app_head
from brewlist.brewlist_core import (
    BRACKET_RULES_VERSION,
    categorize,
    PRICE_INDEX_PATH,
    commander_eligible,
    scryfall_image_versions,
    learn_image_versions,
    check_image_versions,
    cached_image_version,
    artists_for,
    artists_in_cache,
    BUCKET_ORDER,
    PICKABLE_STORE_LABELS,
    STORE_DISPLAY_NAMES,
    CardEntry,
    build_comparison,
    deck_is_commander_format,
    deck_key,
    deck_wotc_bracket,
    ensure_price_index,
    flavor_names_in_cache,
    game_changers_in_index,
    printing_info_fetch_running,
    printing_progress,
    rebuild_price_index_isolated,
    download_spellbook_combos_isolated,
    spellbook_status,
    bracket_flags_in_index,
    ensure_printing_info_async,
    ensure_printing_info,
    surge_foil_ids,
    extract_entries,
    fetch_deck,
    gameplay_data_in_index,
    load_collection,
    active_price_stores,
    buy_links,
    load_store_prefs,
    normalize_name,
    parse_deck_ref,
    price_index_built_at,
    render_html,
    save_store_prefs,
    sets_data_in_index,
    update_from_git,
    prices_data_in_index,
    scryfall_prices_in_index,
)
from brewlist.mana_sim import land_count_curve, simulate_mana
from brewlist.synergy import deck_synergy_packages
from brewlist.turn_clock import hold_early_combos, simulate_fight_clock, simulate_resilience, simulate_turn_clock
from brewlist import fastest, pasted_list, sim_pool
from brewlist.pasted_list import PASTE_CSS, PASTE_HTML, PASTE_JS
from brewlist.fastest_page import render_fastest_page
from brewlist.legalizer import check_deck, measure_bracket, replacement_options
from brewlist.legalizer_page import render_legalizer_page
from brewlist.hub_page import art_names as hub_art_names, random_art as random_hub_art, render_hub_page
from brewlist import access, card_list, legalizer_work, printings
from brewlist.formatjs import FORMAT_JS, loader_img
from brewlist import picture_store
from brewlist.cardbox import JOB_PROGRESS_CSS
from brewlist.sitenav import DATA_CREDITS, LEGAL_WORDS, site_nav, WORDMARK_CSS
from brewlist.colorpips import COLOR_PIPS_CSS
from brewlist import duel
from brewlist.deck_builder import (
    is_common_staple,
    deck_pitch_draft,
    edhrec_commander_view,
    KARSTEN_BASE,
    KARSTEN_PER_CHEAP,
    KARSTEN_PER_MV,
    LANDS_MATTER_TYPES,
    auto_deck_mix,
    karsten_correction,
    deck_color_sources,
    mana_fixes,
    deck_karsten,
    commander_deck_shape_targets,
    deck_shape_targets_with_mix,
    deck_templates,
    brew_to_card_entries,
    list_theme_options,
    optimize_builder_combos,
    owned_collection_gameplay_view,
    owned_set_options,
    role_counts_for_entries,
    suggest_builder_cards,
    suggest_replacements,
    new_card_upgrades,
)
from brewlist import tag_synergy
from brewlist import price_history
from brewlist.edhrec_data import bulk_commander_popularity, commander_data_problem, commander_profile, commander_theme_page, theme_shares
from brewlist.edhrec_data import refresh_all as edhrec_refresh_all
from brewlist.collection_insights import browse_cards, get_insights, cards_for, missing_for, missing_page, progress as insights_progress
from brewlist.collection_health import CHEAP_MAX, FIX_MAX_RANK, cheap_fixes, compute_health, owned_in_colors, pack_decks, viable_in_order
from brewlist.matchups import analyze_matchups
from brewlist.landscape import LANDSCAPE_CSS, LANDSCAPE_JS
from brewlist.cardbox import CARDBOX_CSS, CARDBOX_HTML
from brewlist.thumb_lightbox import THUMB_LIGHTBOX_JS
from brewlist.clearable import CLEARABLE_CSS, CLEARABLE_JS
from brewlist.searchsyntax import SEARCH_SYNTAX_CSS, SEARCH_SYNTAX_JS
from brewlist.matchups_ui import MATCHUPS_CSS, MATCHUPS_JS
from brewlist.tokens_ui import TOKENS_CSS, TOKENS_JS
from brewlist.focal import FOCAL_JS
from brewlist import applog
import logging
from brewlist import tokens as deck_token_data
from brewlist.research import archetypes as research_archetypes, commander_list, commander_rank, commander_summary, painted_commanders, popular_in_colors, search_commanders, typical_deck
from brewlist.research_page import render_research_page
from brewlist.collection_page import JOB_PROGRESS_JS, render_collection_page
from brewlist.edhrec_data import top_list_status as edhrec_top_list_status

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(APP_DIR, "data")
PROJECTS_DIR = os.path.join(DATA_DIR, "projects")
COLLECTION_PATH = os.path.join(DATA_DIR, "collection.csv")
COLLECTION_META_PATH = os.path.join(DATA_DIR, "collection_meta.json")
BUILT_PREFS_PATH = os.path.join(DATA_DIR, "built_prefs.json")
LOOK_PATH = os.path.join(DATA_DIR, "look.json")    # the theme picked in Settings

os.makedirs(PROJECTS_DIR, exist_ok=True)

app = Flask(__name__)


# --------------------------------------------------------------------------
# Project persistence -- one JSON file per deck, remembering the
# reserved-card overrides and last-used options so you never have to redo
# either after the first visit.
# --------------------------------------------------------------------------

def _project_path(deck_id: str) -> str:
    safe = "".join(c for c in deck_id if c.isalnum() or c in "_-")
    return os.path.join(PROJECTS_DIR, f"{safe}.json")


def load_project(deck_id: str) -> dict:
    path = _project_path(deck_id)
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


_PROJECT_LOCK = threading.Lock()    # the Decks page fills tiles in while the builder may be saving the same file


def save_project(deck_id: str, _touch: bool = True, **fields) -> None:
    """Writes a project's fields; `_touch=False` is for background fill-ins: it leaves the "updated" time alone (so the
    deck doesn't move up the Recent list) and never brings back a deck deleted in the meantime."""
    with _PROJECT_LOCK:
        path = _project_path(deck_id)
        if not _touch and not os.path.isfile(path):
            return
        project = load_project(deck_id)
        project.update(fields)
        project["deck_id"] = deck_id
        if _touch or not project.get("updated"):
            project["updated"] = datetime.now(timezone.utc).isoformat()
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(project, f, indent=2)
        os.replace(path + ".tmp", path)


def list_projects() -> list[dict]:
    projects = []
    for name in os.listdir(PROJECTS_DIR):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(PROJECTS_DIR, name), encoding="utf-8") as f:
                projects.append(json.load(f))
        except (OSError, ValueError):
            continue
    projects.sort(key=lambda p: p.get("updated", ""), reverse=True)
    return projects


def delete_project(deck_id: str) -> bool:
    """Removes a saved deck's JSON file (the Recent decks list entry and,
    for a brew, the deck itself). Returns whether a file was actually
    there to remove -- deleting an already-gone/unknown id is not an
    error, just a no-op, since the UI's own list is the only thing that
    could ever hand back a stale id."""
    with _PROJECT_LOCK:
        path = _project_path(deck_id)
        if not os.path.isfile(path):
            return False
        os.remove(path)
        return True


# A deck's tile shows its estimated bracket. It is kept with the project as {"value": [short, name] or None, "sig": which
# cards it was worked out from, "until": when to ask again}: combos and the Game Changers list change over time.
_BRACKET_KEEP_SECONDS = 30 * 86400


def _bracket_record(value, sig: str, keep: float = _BRACKET_KEEP_SECONDS) -> dict:
    return {"value": list(value) if value else None, "sig": sig, "rules": BRACKET_RULES_VERSION, "until": time.time() + keep}


def _deck_signature(project: dict) -> str:
    """Changes when a brew's cards do. A comparison's list lives on the other site, so it is only re-read with time."""
    if project.get("type") != "brew":
        return ""
    cards = sorted((c.get("name") or "", int(c.get("quantity") or 1)) for c in project.get("cards") or [])
    commander = (project.get("commander") or {}).get("name") or ""
    return hashlib.sha1(json.dumps([commander, cards]).encode("utf-8")).hexdigest()[:16]


def _known_bracket(project: dict) -> tuple[list | None, bool]:
    """(the bracket to show now or None, whether it should be worked out again)."""
    if project.get("type") == "brew" and not (project.get("commander") and project.get("cards")):
        return None, False
    record = project.get("bracket") or {}
    if record.get("sig") != _deck_signature(project) or record.get("rules") != BRACKET_RULES_VERSION:
        return None, True       # never estimated, or the cards changed since: don't show an outdated number
    return record.get("value"), time.time() >= (record.get("until") or 0)


def _bracket_badge(value: list | None, project: dict) -> dict | None:
    if not value:
        return None
    short, name = value
    title = f"Bracket {short} ({name}), estimated from WotC's published rules: Game Changers, combos, mass land denial, extra turns."
    aim = project.get("intended_bracket")
    if aim and aim != short:
        title += f" You aim for {aim}."
    return {"text": f"B{short}", "title": title}


def collection_meta() -> dict | None:
    if not os.path.isfile(COLLECTION_PATH):
        return None
    if os.path.isfile(COLLECTION_META_PATH):
        try:
            with open(COLLECTION_META_PATH, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    return {"filename": "collection.csv", "uploaded": None}


# --------------------------------------------------------------------------
# Comparison jobs -- pricing owned cards via Scryfall is a series of
# rate-limited network calls that can take several seconds for a full deck,
# so it runs in a background thread while the page polls for live progress
# instead of blocking on one long request with no feedback.
# --------------------------------------------------------------------------

_JOBS_LOCK = threading.Lock()
JOBS: dict[str, dict] = {}

# Populated once by a background check kicked off at server startup (see
# __main__) -- the home page reads this to show a banner if an update was
# actually pulled. Left at "checked": False if the check hasn't finished
# yet (or the process wasn't started via `python3 app.py`, e.g. tests
# importing this module directly).
_STARTUP_UPDATE_LOCK = threading.Lock()
STARTUP_UPDATE: dict = {"checked": False, "ok": None, "updated": None, "message": None}


def _check_for_updates_on_launch() -> None:
    result = update_from_git(APP_DIR)
    with _STARTUP_UPDATE_LOCK:
        STARTUP_UPDATE.update(checked=True, **result)


def _read_collection_ahead() -> None:
    """Read the collection as the server starts, in the background: the first time takes a few seconds, and the first
    card opened (or the first random commander) shouldn't have to wait for it."""
    try:
        with app.app_context():
            collection_browse_data()
    except Exception:
        app.logger.warning("Could not read the collection ahead of time", exc_info=True)


def _commander_summary(entries) -> dict | None:
    """The deck's commander as the Decks page tile needs it (name, art id, colour identity), from a list of CardEntry."""
    cmd = next((e for e in entries if e.section == "commander"), None)
    if not cmd:
        return None
    row = gameplay_data_in_index().get(normalize_name(cmd.name)) or {}
    return {"name": cmd.name, "scryfall_id": row.get("scryfall_id"), "color_identity": row.get("color_identity") or []}


def _card_list_of(entries: list) -> list[dict]:
    return [{"name": e.name, "quantity": e.quantity} for e in entries if e.section not in ("sideboard", "maybeboard")]


def _taken_cards(exclude: str = "") -> dict[str, list[str]]:
    """{collection name: [built decks]} for the cards with no free copy (see built_decks.py)."""
    projects = list_projects()
    if not any(p.get("built") for p in projects) or not os.path.isfile(COLLECTION_PATH):
        return {}
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError:
        return {}
    return built_taken(projects, owned, gameplay_data_in_index(), exclude)


def _use_built() -> bool:
    try:
        with open(BUILT_PREFS_PATH, encoding="utf-8") as f:
            return bool(json.load(f).get("use_built"))
    except (OSError, ValueError, AttributeError):
        return False


def _held_back(deck_id: str) -> set[str]:
    """The cards suggestions leave out because a built deck holds them."""
    return set() if _use_built() else set(_taken_cards(deck_id))


def _project_entries(project: dict, deck_id: str) -> list:
    """A saved comparison's cards: from the list it keeps if it was pasted, else asked from its deck site again."""
    if project.get("list_text"):
        got = pasted_list.read_list(project["list_text"], project.get("list_commander") or "")
        return [e for e in got["entries"] if e.section not in ("sideboard", "maybeboard")]
    source, ref = parse_deck_ref(project.get("deck_url") or deck_id)
    return extract_entries(source, fetch_deck(source, ref), False, False)


def _run_compare_job(job_id, entries, owned, break_out_basics, reserved,
                      deck_id, deck_name, deck_url, options, is_commander_format=False, stores=None, keep=None, notice=""):
    def _on_progress(done, total, stage=None):
        with _JOBS_LOCK:
            job = JOBS.get(job_id)
            if job:
                job["done"] = done
                job["total"] = total
                job["stage"] = stage

    try:
        bucket_names, buckets, totals = build_comparison(
            entries, owned, ignore_basics=not break_out_basics, overrides=reserved,
            on_progress=_on_progress, is_commander_format=is_commander_format, stores=stores,
        )
        save_project(deck_id, deck_name=deck_name, deck_url=deck_url, options=options, reserved=reserved,
                     commander=_commander_summary(entries) or load_project(deck_id).get("commander"), **(keep or {}))
        PICTURES.top_up()
        if load_project(deck_id).get("built"):      # a built deck's card list follows what was just compared
            save_project(deck_id, _touch=False, built_cards=_card_list_of(entries))
        # The tile's bracket is for the deck itself, so a run that counted the side or maybe board doesn't set it.
        if totals.get("wotc_bracket") and not (options.get("include_sideboard") or options.get("include_maybeboard")):
            save_project(deck_id, _touch=False, bracket=_bracket_record(totals["wotc_bracket"], ""))
        html_report = render_html(
            deck_name, deck_url, deck_id, bucket_names, buckets, totals,
            overrides_endpoint=f"/api/overrides/{deck_id}",
            is_commander_format=is_commander_format,
        )
        html_report = html_report.replace("</header>", "</header>" + notice, 1)
        with _JOBS_LOCK:
            job = JOBS.get(job_id)
            if job:
                job["status"] = "done"
                job["html"] = html_report
    except Exception as e:  # noqa: BLE001 -- surface any failure to the polling client
        with _JOBS_LOCK:
            job = JOBS.get(job_id)
            if job:
                job["status"] = "error"
                job["error"] = str(e)


def _run_brew_report_job(job_id, entries, owned, deck_id, deck_name, is_commander_format, ai_summary="", further_optimizations=None, maybeboard=None, pitch="", house_rules=""):
    """Same job shape as _run_compare_job, for the deck builder's "View
    full report" button -- reuses the exact same /compare/progress and
    /compare/result polling routes, so a brew's report is a saved decklist
    with 100% ownership (every card in `entries` is, by construction, one
    the builder only let you add because you own it)."""
    def _on_progress(done, total, stage=None):
        with _JOBS_LOCK:
            job = JOBS.get(job_id)
            if job:
                job["done"] = done
                job["total"] = total
                job["stage"] = stage

    try:
        bucket_names, buckets, totals = build_comparison(
            entries, owned, ignore_basics=False, on_progress=_on_progress,
            is_commander_format=is_commander_format,
        )
        html_report = render_html(
            deck_name, "", deck_id, bucket_names, buckets, totals,
            overrides_endpoint=f"/api/overrides/{deck_id}",
            is_commander_format=is_commander_format, ai_summary=ai_summary, pitch=pitch, house_rules=house_rules,
            further_optimizations=further_optimizations, maybeboard=maybeboard,
        )
        with _JOBS_LOCK:
            job = JOBS.get(job_id)
            if job:
                job["status"] = "done"
                job["html"] = html_report
    except Exception as e:  # noqa: BLE001 -- surface any failure to the polling client
        with _JOBS_LOCK:
            job = JOBS.get(job_id)
            if job:
                job["status"] = "error"
                job["error"] = str(e)


# --------------------------------------------------------------------------
# Home page
# --------------------------------------------------------------------------

PAGE_STYLE = """
/* A loading bar: add class "ind" when the wait has no steps to report (it slides back and forth); otherwise set the width of its <i>. */
.load-bar { height: 6px; background: var(--card-border); border-radius: 999px; overflow: hidden; max-width: 340px; margin: 12px auto 0; position: relative; }
.load-bar > i { display: block; height: 100%; background: var(--accent); width: 0; transition: width .3s; }
.load-bar.ind > i { position: absolute; width: 38%; animation: load-slide 1.2s ease-in-out infinite; }
@keyframes load-slide { 0% { left: -40%; } 100% { left: 102%; } }
@media (prefers-reduced-motion: reduce) { .load-bar.ind > i { animation: none; width: 100%; opacity: 0.45; } }
:root {
  --bg: #14110f; --bg-elevated: #1e1a17; --card-bg: #241f1b; --card-border: #3a322a;
  --text: #ece3d0; --text-dim: #9b8f7a; --accent: #e9c46a; --owned: #6fcf8a;
  --missing: #e8776a; --gold: #e9c46a; --shadow: 0 4px 16px rgba(0,0,0,0.4);
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif;
  --series-a: #6fa8c9;
  --scroll-thumb: #8a7d68; --scroll-track: #221d19;
}
/*light-palette*/
a { color: var(--accent); }
/* Scrollbars in the app's own colors -- the default dark one disappears into the dark theme. */
:root { scrollbar-color: var(--scroll-thumb) var(--scroll-track); }
::-webkit-scrollbar { width: 13px; height: 13px; }
::-webkit-scrollbar-track { background: var(--scroll-track); }
::-webkit-scrollbar-thumb { background: var(--scroll-thumb); border-radius: 8px; border: 3px solid var(--scroll-track); }
::-webkit-scrollbar-thumb:hover { background: var(--text-dim); }
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--bg) radial-gradient(ellipse 80% 320px at 50% 0, color-mix(in srgb, var(--gold) 9%, transparent), transparent) no-repeat;
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.5;
}
main { max-width: 640px; margin: 0 auto; padding: 0 24px 80px; }
main.wide { max-width: 1560px; }   /* every tab shares this, so the header and the tab row don't jump when you switch */
h1 { font-family: var(--serif); font-weight: 600; font-size: 2rem; letter-spacing: 0.02em; color: var(--accent); margin: 0 0 4px; line-height: 1.1; }
/*wordmark*/
p.subtitle { color: var(--text-dim); margin-top: 0; }
.card {
  background: var(--bg-elevated); border: 1px solid var(--card-border);
  border-radius: 12px; padding: 20px; margin-bottom: 20px; box-shadow: var(--shadow);
}
label { display: block; font-weight: 600; font-size: 0.9rem; margin-bottom: 6px; }
input[type="text"], input[type="url"], input[type="file"] {
  width: 100%; padding: 10px 12px; border-radius: 8px; border: 1px solid var(--card-border);
  background: var(--bg); color: var(--text); font-size: 0.95rem; margin-bottom: 16px;
}
.checkbox-row { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; font-size: 0.9rem; color: var(--text-dim); }
.checkbox-row input { width: auto; margin: 0; }
.store-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 16px; }
.store-grid .checkbox-row { margin-bottom: 4px; }
.hint-inline { color: var(--text-dim); font-size: 0.75rem; }
.hint { color: var(--text-dim); font-size: 0.8rem; margin-top: -10px; margin-bottom: 16px; }
.btn {
  cursor: pointer; border: none; border-radius: 8px; padding: 10px 18px;
  font-size: 0.95rem; font-weight: 600; font-family: inherit;
  background: var(--gold); color: #241f00;
}
.btn:hover { filter: brightness(1.08); }
.btn:disabled { opacity: 0.6; cursor: default; }
.btn.small { padding: 7px 14px; font-size: 0.85rem; }
.btn.danger {
  background: transparent; color: color-mix(in srgb, var(--missing) 55%, var(--text-dim));
  border: 1px solid color-mix(in srgb, var(--missing) 45%, var(--card-border)); font-weight: 500;
}
.btn.danger:hover { color: var(--missing); border-color: var(--missing); filter: none; }
.btn.ghost {
  background: transparent; color: var(--text);
  border: 1px solid var(--card-border); font-weight: 500;
}
.btn.ghost:hover { color: var(--accent); border-color: var(--accent); filter: none; }
.page-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px 16px; flex-wrap: wrap; }
.sticky-top {
  position: sticky; top: 0; z-index: 50;
  margin: 0 -24px; padding: 40px 24px 4px;
}
/* Nothing is painted behind the title until the page has scrolled under it: a box there showed as a dark rectangle over the
   page's glow, only as wide as that page's column. Once it is pinned over content, the paint runs the width of the window
   (a box-shadow, so it adds no sideways scrolling). */
.sticky-top.stuck { background: var(--bg); box-shadow: 0 0 0 100vmax var(--bg); clip-path: inset(0 -100vmax); }
.header-actions { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
/* On a phone the title, buttons and tabs are a third of the screen: they scroll away with the page instead of staying pinned over it. */
@media (max-width: 700px) { .sticky-top { position: static; backdrop-filter: none; } .header-actions { flex-shrink: 1; flex-wrap: wrap; } }
.kofi-link { display: flex; align-items: center; border-radius: 8px; overflow: hidden; }
.kofi-link img { display: block; height: 30px; width: auto; }
.kofi-link:hover { opacity: 0.85; }
.collection-status { font-size: 0.85rem; color: var(--text-dim); margin-bottom: 12px; }
.collection-status b { color: var(--owned); }
/* A card's button with its "last updated" line beside it (underneath when there isn't room). */
.btn-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; }
.btn-row > .collection-status { flex: 1 1 150px; min-width: 0; margin: 0; line-height: 1.35; overflow-wrap: anywhere; }
.project-list { list-style: none; padding: 0; margin: 0; }
.project-list li {
  padding: 10px 0; border-bottom: 1px solid var(--card-border);
  display: flex; justify-content: space-between; align-items: center; gap: 10px;
}
.project-list li:last-child { border-bottom: none; }
.project-list a { color: var(--text); text-decoration: none; font-weight: 600; }
.project-list a:hover { color: var(--accent); }
.project-list .deck-meta { display: flex; align-items: center; gap: 10px; }
.project-list .when { color: var(--text-dim); font-size: 0.8rem; white-space: nowrap; text-align: right; }
.error { color: var(--missing); background: color-mix(in srgb, var(--missing) 12%, var(--bg-elevated));
  border: 1px solid var(--missing); border-radius: 8px; padding: 12px 16px; margin-bottom: 20px; }
.update-banner { color: var(--owned); background: color-mix(in srgb, var(--owned) 12%, var(--bg-elevated));
  border: 1px solid var(--owned); border-radius: 8px; padding: 12px 16px; margin-bottom: 20px; }
#progress-wrap { display: none; margin-top: 14px; }
.progress-track { height: 8px; background: var(--card-border); border-radius: 4px; overflow: hidden; }
.progress-fill { height: 100%; width: 0%; background: linear-gradient(90deg, var(--owned), var(--accent)); transition: width 0.2s ease; }
#progress-label { color: var(--text-dim); font-size: 0.85rem; margin-top: 8px; }
.dropzone { position: relative; display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 26px 16px; margin: 0 0 16px; text-align: center;
  border: 2px dashed color-mix(in srgb, var(--gold) 40%, var(--card-border)); border-radius: 12px; cursor: pointer; font-weight: 400;
  transition: border-color .15s ease, background .15s ease; }
.dropzone:hover, .dropzone.drag { border-color: var(--gold); background: color-mix(in srgb, var(--gold) 7%, transparent); }
.dropzone input[type=file] { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; padding: 0; opacity: 0; cursor: pointer; }
.dz-icon { font-size: 1.6rem; line-height: 1; color: var(--accent); }
.dz-title { font-family: var(--serif); font-size: 1.1rem; font-weight: 600; }
.dz-sub { font-size: 0.8rem; color: var(--text-dim); }
.dropzone.has-file .dz-icon { color: var(--owned); }
.section-head { display: flex; align-items: center; justify-content: flex-start; flex-wrap: wrap; gap: 8px; margin: 8px 0 14px; }
.section-head .hint-inline { margin-left: 0; }
.section-head h2 { font-family: var(--serif); font-weight: 600; font-size: 1.25rem; margin: 0; letter-spacing: 0.01em; }
.deck-grid { list-style: none; padding: 0; margin: 0 0 28px; display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); }
.deck-tile { position: relative; border-radius: 12px; background: var(--bg-elevated); border: 1px solid var(--card-border); overflow: hidden;
  box-shadow: var(--shadow); transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease; animation: tile-in .35s ease both; }
.deck-tile:nth-child(2) { animation-delay: .03s; } .deck-tile:nth-child(3) { animation-delay: .06s; } .deck-tile:nth-child(4) { animation-delay: .09s; }
.deck-tile:nth-child(5) { animation-delay: .12s; } .deck-tile:nth-child(6) { animation-delay: .15s; } .deck-tile:nth-child(n+7) { animation-delay: .18s; }
/* The hover effects are for a pointer that can hover only. On a phone a tile that changes on hover (the delete button appearing, the lift)
   makes the first tap count as the hover and swallows the click, so opening a deck took two taps. */
@media (hover: hover) {
  .deck-tile:hover { transform: translateY(-3px); border-color: var(--tile-glow, var(--gold));
    box-shadow: 0 10px 26px rgba(0,0,0,0.45), 0 0 0 1px var(--tile-glow, var(--gold)), 0 0 22px -6px var(--tile-glow, var(--gold)); }
  .deck-tile:hover .deck-commander { color: var(--accent); }
  .deck-tile:hover .delete-deck-btn { opacity: 1; }
  .deck-tile.compare-deck:hover .deck-art { filter: none; }
}
@keyframes tile-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
@media (prefers-reduced-motion: reduce) { .deck-tile { animation: none; transition: none; } .deck-tile:hover { transform: none; } }
.deck-tile a.deck-link { display: block; color: inherit; text-decoration: none; }
.deck-art { height: 116px; background-color: var(--tile-base, var(--card-border)); background-size: cover; background-position: center 22%; position: relative; }
.deck-art::after { content: ""; position: absolute; inset: 0; background: linear-gradient(to bottom, transparent 45%, var(--bg-elevated)); }
.deck-art .no-art { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; font-family: var(--serif); font-size: 2.2rem; color: color-mix(in srgb, var(--text) 30%, transparent); }
.deck-stripe { height: 4px; display: flex; }
.deck-stripe span { flex: 1; }
.deck-body { padding: 10px 14px 8px; }
.deck-commander { font-family: var(--serif); font-size: 1.12rem; font-weight: 600; line-height: 1.2; color: var(--text); }
.deck-name { font-size: 0.8rem; color: var(--text-dim); margin: 2px 0 10px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.deck-foot { display: flex; align-items: center; gap: 8px; font-size: 0.75rem; color: var(--text-dim); }
.deck-foot .pips { display: inline-flex; gap: 3px; }
.deck-foot .pips img { width: 18px; height: 18px; display: block; }
.deck-date { height: 14px; margin-top: 4px; font-size: 0.66rem; line-height: 14px; color: var(--text-dim); opacity: .8; white-space: nowrap; overflow: hidden; }
/* a tile stretched by a taller neighbour keeps its foot row and date at the bottom, where the checkbox is */
.deck-tile:not(.new-deck) { display: flex; flex-direction: column; }
.deck-tile:not(.new-deck) a.deck-link, .deck-tile:not(.new-deck) .deck-body { flex: 1; display: flex; flex-direction: column; }
.deck-tile:not(.new-deck) .deck-foot { margin-top: auto; }
/* over the foot row, outside the link: the padding makes it easier to tap */
.deck-built { position: absolute; right: 8px; bottom: 18px; height: 34px; margin: 0; padding: 0 6px; display: flex; align-items: center; gap: 5px; font-size: 0.75rem;
  color: var(--text-dim); cursor: pointer; user-select: none; }
.deck-built input { margin: 0; cursor: pointer; }
.deck-built:has(:checked) { color: var(--text); font-weight: 600; }
.deck-tile .delete-deck-btn { position: absolute; top: 8px; right: 8px; padding: 2px 9px; font-size: 1rem; line-height: 1.3; opacity: 0; transition: opacity .15s;
  background: color-mix(in srgb, var(--bg) 85%, transparent); }
.deck-tile .delete-deck-btn:focus-visible { opacity: 1; }
@media (hover: none) { .deck-tile .delete-deck-btn { opacity: .85; } }   /* always there on a touch screen (it asks before deleting) */
.deck-tile.new-deck { background: transparent; border: 1.5px dashed color-mix(in srgb, var(--gold) 45%, var(--card-border)); box-shadow: none; display: flex; }
.deck-tile.new-deck a.deck-link { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; width: 100%; min-height: 190px; color: var(--accent); text-align: center; padding: 16px; }
.deck-tile.new-deck .plus { font-size: 2rem; line-height: 1; }
.deck-tile.new-deck .t { font-family: var(--serif); font-size: 1.1rem; }
.deck-tile.new-deck .s { font-size: 0.78rem; color: var(--text-dim); }
.deck-tile.compare-deck .deck-art { height: 116px; }
.kind-badge { position: absolute; top: 9px; left: 9px; z-index: 2; padding: 2px 9px; border-radius: 999px; font-size: 0.66rem; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; }
.bracket-badge { position: absolute; right: 9px; bottom: 9px; z-index: 2; padding: 2px 9px; border-radius: 999px; font-size: 0.7rem; font-weight: 700; letter-spacing: 0.03em;
  background: color-mix(in srgb, var(--bg) 82%, transparent); color: var(--text); border: 1px solid var(--card-border); }
.deck-tile.compare-deck:hover .bracket-badge, .bracket-badge { filter: none; }
.kind-badge.brew { background: color-mix(in srgb, var(--gold) 88%, #000); color: #241f00; }
.kind-badge.compare { background: color-mix(in srgb, var(--series-a) 88%, #000); color: #04202e; }
.deck-tile.compare-deck { border-color: color-mix(in srgb, var(--series-a) 45%, var(--card-border)); border-style: dashed; }
.deck-tile.compare-deck .deck-art { filter: brightness(0.78); }
.deck-tile.compare-deck .deck-name { color: var(--series-a); }
.deck-search { flex: 0 1 290px; min-width: 180px; margin-left: 10px; }
.deck-search input[type="text"] { margin: 0; height: 32px; box-sizing: border-box; padding-top: 0; padding-bottom: 0; font-size: 0.85rem; border-radius: 999px; }
.deck-search .clr-wrap { display: block; }
@media (max-width: 640px) { .deck-search { flex: 1 0 100%; margin-left: 0; } .section-head .kind-filter { margin-left: 0; } }
.no-deck-match { margin: -12px 0 28px; }
.kind-filter { height: 32px; box-sizing: border-box; display: inline-flex; border: 1px solid var(--card-border); border-radius: 999px; overflow: hidden; margin-left: auto; margin-right: 14px; }
.kf-btn { border: none; background: transparent; color: var(--text-dim); padding: 5px 14px; font: inherit; font-size: 0.8rem; cursor: pointer; }
.kf-btn span { opacity: 0.65; margin-left: 3px; font-variant-numeric: tabular-nums; }
.kf-btn:hover { color: var(--text); }
.kf-btn.active { background: color-mix(in srgb, var(--gold) 16%, transparent); color: var(--accent); font-weight: 600; }
.kf-btn.compare.active { background: color-mix(in srgb, var(--series-a) 18%, transparent); color: var(--series-a); }
.deck-tile.kind-hidden, .deck-tile.more-hidden { display: none; }
.show-more { text-align: center; margin: -10px 0 30px; }
.compare-panel { background: var(--bg-elevated); border: 1px solid var(--card-border); border-top: 3px solid var(--gold); border-radius: 14px; padding: 18px 22px 16px; margin: 0 0 30px; box-shadow: var(--shadow); }
.compare-title h2 { font-family: var(--serif); font-weight: 600; font-size: 1.25rem; margin: 0 0 2px; }
.compare-title p { margin: 0 0 14px; color: var(--text-dim); font-size: 0.85rem; }
.compare-title a.cmp-bm { display: inline-block; padding: 2px 9px; border: 1px dashed var(--gold); border-radius: 8px; color: var(--gold); text-decoration: none; cursor: grab; }
.compare-row { display: flex; gap: 10px; align-items: stretch; }
.compare-row input[type="url"] { flex: 1; margin: 0; padding: 12px 14px; font-size: 1rem; }
.compare-row .btn { padding: 0 28px; font-size: 1rem; }
.compare-options { display: flex; flex-wrap: wrap; gap: 8px 10px; align-items: center; margin-top: 12px; }
.opt-chip { display: inline-flex; align-items: center; gap: 7px; margin: 0; padding: 5px 13px; border: 1px solid var(--card-border); border-radius: 999px; font-size: 0.82rem; font-weight: 400; color: var(--text-dim); cursor: pointer; user-select: none; transition: border-color .12s ease, color .12s ease, background .12s ease; }
.opt-chip input { width: auto; margin: 0; accent-color: var(--gold); }
.opt-chip:hover { color: var(--text); border-color: color-mix(in srgb, var(--gold) 55%, var(--card-border)); }
.opt-chip:has(input:checked) { color: var(--text); border-color: var(--gold); background: color-mix(in srgb, var(--gold) 10%, transparent); }
.store-pick { margin-left: auto; font-size: 0.82rem; color: var(--text-dim); }
.store-pick > summary { cursor: pointer; list-style: none; padding: 5px 0; user-select: none; }
.store-pick > summary::-webkit-details-marker { display: none; }
.store-pick > summary::after { content: " ▾"; }
.store-pick[open] > summary { color: var(--accent); }
.store-pick .store-body { flex-basis: 100%; }
.compare-options:has(.store-pick[open]) .store-pick { flex-basis: 100%; margin-left: 0; }
.store-pick .store-body { margin-top: 8px; padding: 12px 14px 6px; background: var(--bg); border: 1px solid var(--card-border); border-radius: 10px; }
.store-pick .store-grid { grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); }
.store-pick .hint { margin: 4px 0 6px; }
@media (max-width: 640px) { .compare-row { flex-direction: column; } .compare-row .btn { padding: 11px 0; } .store-pick { margin-left: 0; } }

#compare-form.flash { animation: form-flash 1.2s ease; }
@keyframes form-flash { 0%, 60% { box-shadow: 0 0 0 2px var(--gold), 0 0 24px -4px var(--gold); } 100% { box-shadow: var(--shadow); } }
@media (prefers-reduced-motion: reduce) { #compare-form.flash { animation: none; } }
/* After a saved comparison is picked, the form flashes once and the Compare button then pulses until it is pressed (or the link is edited). */
#submit-btn.needs-click { animation: compare-pulse 1.5s ease-in-out infinite; }
@keyframes compare-pulse {
  0%, 100% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--gold) 65%, transparent), 0 0 10px -2px var(--gold); }
  50% { box-shadow: 0 0 0 8px color-mix(in srgb, var(--gold) 0%, transparent), 0 0 28px 2px var(--gold); }
}
@media (prefers-reduced-motion: reduce) { #submit-btn.needs-click { animation: none; box-shadow: 0 0 0 3px var(--gold), 0 0 18px -2px var(--gold); } }
.ai-disclosure { display: flex; justify-content: center; align-items: center; gap: 14px; margin-top: 32px; }
.ai-disclosure img { height: 24px; width: auto; display: block; }
.legal-note { max-width: 760px; margin: 10px auto 0; text-align: center; color: var(--text-dim); font-size: 0.7rem; line-height: 1.5; }
.card-part { margin-top: 18px; padding-top: 16px; border-top: 1px solid var(--card-border); }
/* Setup: one column on a phone, in the order written; two once there's room, so a laptop shows every tile without
   scrolling. */
@media (min-width: 760px) {
  main.setup { max-width: 1560px; padding-bottom: 24px; }
  main.setup .sticky-top { padding-top: 22px; }
  main.setup .ai-disclosure { margin-top: 0; }
  .setup-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; margin-bottom: 20px; }
  .setup-grid > .card { margin-bottom: 0; }
  #collection-form { display: flex; flex-direction: column; }
  #collection-form .dropzone { flex: 1; justify-content: center; padding-top: 16px; padding-bottom: 16px; }
  #continue-card { display: flex; flex-direction: column; justify-content: center; }
}
/*color-pips*/
/* A lowest and highest price (Collection's Browse cards, Find a commander). The two boxes stay together. */
/*price-range*/
""".replace("/*light-palette*/", LIGHT_CSS).replace("/*color-pips*/", COLOR_PIPS_CSS).replace("/*wordmark*/", WORDMARK_CSS).replace("/*price-range*/", PRICE_RANGE_CSS)


_MANA_COLORS = {"W": "#e8dfb8", "U": "#4a90c8", "B": "#6b5a7a", "R": "#d1553a", "G": "#4f9a5a", "C": "#9b9689"}


def _esc(s) -> str:
    import html as _html
    return _html.escape(str(s or ""))


# --------------------------------------------------------------------------
# Two-step home flow: Setup (/, collection upload + card database + app
# updates) then Decks (/decks, Recent decks + Compare-a-decklist). Split
# this way (rather than one page with everything) so uploading a fresh
# collection is its own immediate action with its own submit button --
# it used to live inside the Compare form, sharing its submit, so
# selecting a new file and then clicking "+ New deck" (a plain link, not
# that form's submit) silently abandoned the upload: the file was chosen
# but never actually sent to the server, and the Deck Builder went on
# using whatever collection was already on file. Header (title/ko-fi/
# shutdown/error-box/update-banner) and the AI-disclosure footer are
# identical chrome on both pages -- see _page_chrome -- so ko-fi/shutdown/
# update-checking stay reachable no matter which page you're on, even
# though collection/price-index setup itself only lives on Setup now.
# --------------------------------------------------------------------------

def _update_banner_html() -> str:
    with _STARTUP_UPDATE_LOCK:
        startup_update = dict(STARTUP_UPDATE)
    if startup_update.get("checked") and startup_update.get("ok") and startup_update.get("updated"):
        return (
            '<div class="update-banner">&#9889; Brewlist was just updated to the latest version -- '
            'restart the app to use it.</div>'
        )
    return ""


LEGAL_NOTE_HTML = f'<p class="legal-note">{LEGAL_WORDS}<br>{DATA_CREDITS}</p>'


# Marks the header once it is pinned over scrolled content (never where it scrolls away with the page: a phone, the hub).
HEADER_BAR_SCRIPT = """<script>
(() => {
  const bar = document.currentScript.previousElementSibling;
  const mark = () => bar.classList.toggle('stuck', scrollY > 0 && getComputedStyle(bar).position === 'sticky');
  addEventListener('scroll', mark, { passive: true });
  addEventListener('resize', mark);
  addEventListener('pageshow', mark);
  mark();
})();
</script>"""


def _page_chrome(subtitle: str, error: str | None, active: str | None = None) -> tuple[str, str]:
    """(header_html, footer_html) shared by the pages. `active` lights that tab in the row under the title (the launch screen
    passes none and has no row)."""
    header = f"""
  <div class="sticky-top">
    <div class="page-header">
      <div>
        <a class="wordmark" href="/" title="Back to the Brewlist home page" style="text-decoration:none;"><img class="logo" src="/static/logo.svg" alt=""><h1>Brewlist</h1></a>
        <p class="subtitle">{subtitle}</p>
      </div>
      <div class="header-actions">
        <a class="kofi-link" href="https://ko-fi.com/imtotallymeh" target="_blank" rel="noopener noreferrer" title="Support Brewlist on Ko-fi">
          <img src="https://storage.ko-fi.com/cdn/kofi5.png?v=3" alt="Support me on Ko-fi" loading="lazy">
        </a>
        <button type="button" class="btn small danger" id="shutdown-btn" title="Stops the local server">&#9209; Shut Down</button>
      </div>
    </div>
    {site_nav(active) if active else ""}
    {_update_banner_html()}
    <div id="error-box" class="error" style="display:{"block" if error else "none"};">{_esc(error) if error else ""}</div>
  </div>
  {HEADER_BAR_SCRIPT}"""
    footer = """
  <div class="ai-disclosure">
    <a href="https://github.com/sevensixtwox51/brewlist/blob/main/AI-DECLARATION.md" target="_blank" rel="noopener noreferrer" title="Brewlist is built almost entirely by AI (Claude Code) -- see AI-DECLARATION.md">
      <img src="https://img.shields.io/badge/%E4%B7%BC%20AI--DECLARATION-auto-ede9fe?labelColor=ede9fe" alt="AI-DECLARATION: auto">
    </a>
    <a href="https://www.realgoodai.org/real-rating" target="_blank" rel="noopener noreferrer" title="REAL Rating: Level 5, Full AI">
      <img src="https://images.squarespace-cdn.com/content/v1/677c1269fe60517a0976d6fc/fbf2122d-5b3f-474d-8466-bc18298c15e2/5+REAL+rating%404x.png" alt="REAL Rating: Level 5, Full AI">
    </a>
  </div>""" + LEGAL_NOTE_HTML
    return header, footer


SHUTDOWN_BTN_SCRIPT = CONFIRM_JS + """
document.getElementById('shutdown-btn').addEventListener('click', async () => {
  const busy = await fetch('/shutdown/check', { cache: 'no-store', signal: AbortSignal.timeout(3000) }).then(r => r.json()).then(j => j.warning || '').catch(() => '');
  if (!await bwConfirm({ title: 'Shut down the server?', text: (busy ? busy + '\\n\\n' : '') + 'You will need to relaunch it to use this again.', ok: 'Shut down' })) return;
  window.__serverWatchStop = true;
  fetch('/shutdown', { method: 'POST' }).catch(() => {});
  document.body.innerHTML =
    '<main><p style="color:var(--text-dim);padding-top:40px;">Server stopped. You can close this tab.</p></main>';
});
"""


# Page-side server watcher (home, Decks and Deck Builder pages): pings /health every 10 s and,
# after two missed pings, shows a banner so a dead server isn't discovered only when the
# next Save/Suggest fails. Also notices when the server was restarted under an open page.
SERVER_WATCH_SCRIPT = """
(function () {
  const INTERVAL_MS = 10000, TIMEOUT_MS = 4000, MISSES_BEFORE_BANNER = 2, ACTIVE_WINDOW_MS = 5 * 60 * 1000;
  let misses = 0, startedAt = null, banner = null, lastTouch = Date.now(), idleWarning = false, lastPokeAt = 0;
  // A person at the keyboard keeps the server up; an open but untouched tab does not. The ping says whether the page was
  // touched recently (and whether it holds unsaved work, which earns a longer grace), and the server decides.
  const touch = () => {
    lastTouch = Date.now();
    if (idleWarning && lastTouch - lastPokeAt > 2000) { lastPokeAt = lastTouch; ping(false); }
  };
  ['mousemove', 'mousedown', 'keydown', 'wheel', 'touchstart', 'scroll'].forEach(ev => window.addEventListener(ev, touch, { passive: true, capture: true }));
  function show(kind, html) {
    if (window.__serverWatchStop) return;
    if (!banner) {
      banner = document.createElement('div');
      banner.id = 'server-watch-banner';
      banner.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:600;padding:9px 16px;text-align:center;font-size:0.85rem;line-height:1.4;box-shadow:0 2px 10px rgba(0,0,0,.4);';
      document.body.appendChild(banner);
    }
    const bad = kind === 'down';
    banner.style.background = bad ? 'var(--missing, #fb7185)' : 'var(--gold, #facc15)';
    banner.style.color = bad ? '#2a0509' : '#241f00';
    banner.innerHTML = html;
    banner.style.display = 'block';
    const btn = banner.querySelector('button');
    if (btn) btn.onclick = () => { btn.textContent = 'Checking...'; ping(true); };
  }
  function hide() { if (banner) banner.style.display = 'none'; }
  async function ping(manual) {
    if (window.__serverWatchStop) return;
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
      const active = Date.now() - lastTouch < ACTIVE_WINDOW_MS ? 1 : 0;
      const dirty = (typeof window.serverWatchDirty === 'function' && window.serverWatchDirty()) ? 1 : 0;
      const r = await fetch('/health?active=' + active + '&dirty=' + dirty, { cache: 'no-store', signal: ctrl.signal });
      clearTimeout(timer);
      if (!r.ok) throw new Error('bad status');
      const j = await r.json();
      misses = 0;
      if (startedAt && j.started && j.started !== startedAt) {
        show('restarted', 'The server was restarted since this page loaded. Your deck here is still intact -- <button type="button" style="margin-left:6px;">Reload page</button>');
        const btn = banner.querySelector('button');
        if (btn) btn.onclick = () => location.reload();
      } else if (typeof j.idle_exit_in === 'number' && j.idle_exit_in < 120) {
        idleWarning = true;
        show('idle', 'Brewlist will stop in about ' + Math.max(1, Math.ceil(j.idle_exit_in / 60)) + ' min because nothing has been touched. Move the mouse or click to keep it running.');
      } else {
        idleWarning = false;
        hide();
      }
      if (!startedAt) startedAt = j.started;
    } catch (e) {
      misses += 1;
      if (misses >= MISSES_BEFORE_BANNER || manual) {
        show('down', '<b>Server not responding</b> -- it may have been shut down or have crashed. Anything you haven\\u2019t saved is only in this tab: on the Deck Builder, <b>Copy Decklist</b> keeps your deck (Import Decklist restores it). <button type="button" style="margin-left:6px;">Check again</button>');
      }
    }
  }
  window.serverWatch = { ping };
  setInterval(() => ping(false), INTERVAL_MS);
  ping(false);
  window.addEventListener('online', () => ping(false));
  document.addEventListener('visibilitychange', () => { if (!document.hidden) ping(false); });
})();
"""
SERVER_WATCH_SCRIPT += BUILT_JS      # the "In <deck>" labels ride with the script every page has


# Added to a report when this server serves it (see compare_result): the same instant tooltips the builder has
# (the browser's own title tooltip waits about a second) and the server watcher. Skipped when the page is
# opened from a saved file, where there is no server to talk to.
REPORT_EXTRAS = """
<style>
#fast-tip { position:fixed; z-index:500; display:none; max-width:340px; width:max-content; padding:7px 10px; border-radius:8px;
  background:var(--bg-elevated); border:1px solid var(--card-border); color:var(--text); font-size:0.78rem; line-height:1.4;
  box-shadow:var(--shadow); pointer-events:none; }
</style>
<div id="fast-tip" role="tooltip"></div>
<script>
if (location.protocol.indexOf('http') === 0) {
  const fastTip = document.getElementById('fast-tip');
  let owner = null, timer = null;
  const hide = () => { clearTimeout(timer); timer = null; owner = null; fastTip.style.display = 'none'; };
  const show = (el) => {
    const text = el.dataset.tip;
    if (!text || !document.body.contains(el)) return;
    fastTip.textContent = text;
    fastTip.style.display = 'block';
    const r = el.getBoundingClientRect(), m = 8, w = fastTip.offsetWidth, h = fastTip.offsetHeight;
    let top = r.bottom + 6;
    if (top + h > window.innerHeight - m) top = Math.max(m, r.top - 6 - h);
    fastTip.style.top = top + 'px';
    fastTip.style.left = Math.max(m, Math.min(r.left, window.innerWidth - w - m)) + 'px';
  };
  document.addEventListener('mouseover', (e) => {
    const el = e.target.closest ? e.target.closest('[title], [data-tip]') : null;
    if (el && el.hasAttribute('title')) { el.dataset.tip = el.getAttribute('title'); el.removeAttribute('title'); }
    if (el === owner) return;
    hide();
    if (!el || !el.dataset.tip) return;
    owner = el;
    timer = setTimeout(() => show(el), 80);
  });
  document.addEventListener('mouseout', (e) => { if (owner && !owner.contains(e.relatedTarget)) hide(); });
  ['mousedown', 'scroll', 'keydown', 'resize'].forEach(ev => window.addEventListener(ev, hide, true));
""" + SERVER_WATCH_SCRIPT + """
}
</script>
"""


def _combo_status_text(combos: dict | None) -> str:
    if not combos:
        return "Not downloaded \u2014 combos are asked of Commander Spellbook's server, one deck at a time."
    # the same words as the card database's line; anything more only when there is something to do
    text = f"Updated {combos['built_at'].strftime('%Y-%m-%d %H:%M UTC')}."
    age = (datetime.now(timezone.utc) - combos["built_at"]).days
    if age >= 30:
        text += f" That was {age} days ago, so newer combos are missing."
    if price_index_built_at() is not None and not bracket_flags_in_index():
        text += " Refresh the card database once too, so bracket estimates don't need their server."
    return text


def _job_to_resume(kind: str) -> str:
    """The id of a database or combo download that is still going (or failed with nobody watching), for Setup to pick its
    progress back up after you have been on another page; "" when there is none."""
    with _JOBS_LOCK:
        return next((i for i, j in JOBS.items() if j.get("kind") == kind and j.get("status") in ("running", "error")), "")


def render_setup_page(error: str | None = None) -> str:
    meta = collection_meta()
    if meta and meta.get("uploaded"):
        collection_html = (
            f'<div class="collection-status">Using <b>{_esc(meta["filename"])}</b>, '
            f'uploaded {_esc(meta["uploaded"])}.</div>'
        )
    elif meta:
        collection_html = '<div class="collection-status">Using a previously uploaded collection.</div>'
    else:
        collection_html = '<div class="collection-status">No collection uploaded yet &mdash; required the first time.</div>'

    index_built_at = price_index_built_at()
    if index_built_at is None:
        index_status = 'Not built yet — first use downloads it (~325MB from MTGJSON, one-time, refreshed weekly after).'
    else:
        index_status = f'Updated {index_built_at.strftime("%Y-%m-%d %H:%M UTC")}.'

    combos = spellbook_status()
    combo_status = _combo_status_text(combos)

    header_html, footer_html = _page_chrome(
        "Set up your ManaBox collection and card database, then head to Decks to compare or build.", error, "setup"
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>Brewlist -- Setup</title>
<style>{PAGE_STYLE}{looks.PICKER_CSS}{JOB_PROGRESS_CSS}</style>
</head>
<body>
<main class="setup">
  {header_html}
  <div class="setup-grid">
  <form class="card" id="collection-form">
    <label for="manabox_csv">ManaBox collection export (.csv)</label>
    <label class="dropzone" id="dropzone" for="manabox_csv">
      <span class="dz-icon">&#8679;</span>
      <span class="dz-title" id="dz-title">Drop your ManaBox export here</span>
      <span class="dz-sub" id="dz-sub">or click to choose a .csv file</span>
      <input type="file" id="manabox_csv" name="manabox_csv" accept=".csv" required>
    </label>
    <div class="btn-row">
      <button type="submit" class="btn" id="collection-submit-btn">Upload Collection</button>
      {collection_html}
    </div>
    <div id="collection-upload-label" class="hint" style="display:none;margin-top:8px;"></div>
  </form>
  <div class="card" id="data-card">
    <label>Card database</label>
    <div class="hint" style="margin-top:-8px;margin-bottom:8px;">Pricing, price trends, Game Changers, and Commander legality all come from this local MTGJSON-based database.</div>
    <div class="btn-row">
      <button type="button" class="btn ghost small" id="refresh-index-btn">&#128260; Refresh Database</button>
      <div class="collection-status" id="price-index-status">{_esc(index_status)}</div>
    </div>
    <div id="refresh-index-label" class="hint" style="display:none;margin-top:8px;"></div>
    <div class="card-part">
      <label>Combo list</label>
      <div class="hint" style="margin-top:-8px;margin-bottom:8px;">Commander Spellbook's combos, kept on this computer so combos and bracket estimates still work when their server is down. About 34 MB; download it again now and then for newer combos.</div>
      <div class="btn-row">
        <button type="button" class="btn ghost small" id="combo-download-btn">&#11015; {"Update" if combos else "Download"} Combos</button>
        <div class="collection-status" id="combo-status">{_esc(combo_status)}</div>
      </div>
      <div id="combo-download-label" class="hint" style="display:none;margin-top:8px;"></div>
    </div>
    <div class="card-part">
      <label>Card pictures</label>
      <div class="hint" style="margin-top:-8px;margin-bottom:8px;">Scryfall sometimes replaces a new card's picture (a photo of a foil gets swapped for a cleaner scan). Brewlist looks for that once a day on its own for cards released in the last 60 days; this does it now.</div>
      <div class="btn-row">
        <button type="button" class="btn ghost small" id="pictures-check-btn">&#128444; Check for new card pictures</button>
      </div>
      <div id="pictures-check-label" class="hint" style="display:none;margin-top:8px;"></div>
      {picture_store.SAVE_PANEL_HTML}
    </div>
  </div>
  <div class="card" id="continue-card" style="text-align:center;">
    <a href="/" class="btn" id="continue-btn" style="display:block;">Done &mdash; back to Brewlist &rarr;</a>
  </div>
  <div class="card" id="update-card">
    <label>App updates</label>
    <div class="hint" style="margin-top:-8px;margin-bottom:8px;">Pulls the latest Brewlist code from GitHub -- only works if this was installed with 'git clone'.</div>
    <button type="button" class="btn ghost small" id="check-updates-btn">&#8635; Check for Updates</button>
    <div id="update-label" class="hint" style="margin-top:8px;"></div>
  </div>
  {looks.picker_html(looks.current(LOOK_PATH))}
  </div>
  {footer_html}
</main>
<script>
{looks.PICKER_JS}
const errorBox = document.getElementById('error-box');

const dropzone = document.getElementById('dropzone');
const csvInput = document.getElementById('manabox_csv');
function showChosenFile() {{
  const f = csvInput.files && csvInput.files[0];
  dropzone.classList.toggle('has-file', !!f);
  document.getElementById('dz-title').textContent = f ? f.name : 'Drop your ManaBox export here';
  document.getElementById('dz-sub').textContent = f ? (f.size < 1024 ? '<1' : (f.size / 1024).toFixed(0)) + ' KB \u2014 click Upload Collection to use it' : 'or click to choose a .csv file';
}}
csvInput.addEventListener('change', showChosenFile);
['dragenter', 'dragover'].forEach(ev => dropzone.addEventListener(ev, () => dropzone.classList.add('drag')));
['dragleave', 'drop'].forEach(ev => dropzone.addEventListener(ev, () => dropzone.classList.remove('drag')));
const collectionForm = document.getElementById('collection-form');
const collectionSubmitBtn = document.getElementById('collection-submit-btn');
const collectionUploadLabel = document.getElementById('collection-upload-label');
collectionForm.addEventListener('submit', (e) => {{
  e.preventDefault();
  collectionSubmitBtn.disabled = true;
  collectionUploadLabel.style.display = 'block';
  collectionUploadLabel.textContent = 'Uploading\\u2026';
  fetch('/collection/upload', {{ method: 'POST', body: new FormData(collectionForm) }})
    .then(r => r.json())
    .then(data => {{
      collectionSubmitBtn.disabled = false;
      if (data.error) {{ collectionUploadLabel.textContent = data.error; return; }}
      collectionUploadLabel.textContent = `Uploaded ${{data.filename}} (${{data.uploaded}}).`;
      const statusEl = collectionForm.querySelector('.collection-status');
      if (statusEl) {{
        statusEl.innerHTML = `Using <b>${{data.filename}}</b>, uploaded ${{data.uploaded}}.`;
      }}
    }})
    .catch(() => {{ collectionSubmitBtn.disabled = false; collectionUploadLabel.textContent = 'Could not reach the server.'; }});
}});

const refreshIndexBtn = document.getElementById('refresh-index-btn');
const refreshIndexLabel = document.getElementById('refresh-index-label');
const refreshIndexStatus = document.getElementById('price-index-status');

function fmtIndexProgress(done, total) {{
  if (total > 100000) {{
    return (done / 1048576).toFixed(1) + ' / ' + (total / 1048576).toFixed(1) + ' MB';
  }}
  return done + '/' + total;
}}

function pollIndexRefresh(jobId) {{
  fetch('/compare/progress/' + jobId)
    .then(r => r.json())
    .then(data => {{
      if (data.status === 'running') {{
        if (data.stage === 'processing') {{
          refreshIndexLabel.textContent = data.total > 0
            ? 'Processing downloaded card data\\u2026 (' + data.done.toLocaleString() + ' / ' + data.total.toLocaleString() + ' cards)'
            : 'Processing downloaded card data\\u2026';
        }} else if (data.stage === 'tags') {{
          refreshIndexLabel.textContent = data.total > 0
            ? 'Finding budget-alternative tags\\u2026 (' + fmtIndexProgress(data.done, data.total) + ')'
            : 'Finding budget-alternative tags\\u2026';
        }} else {{
          refreshIndexLabel.textContent = data.total > 0
            ? 'Downloading\\u2026 (' + fmtIndexProgress(data.done, data.total) + ')'
            : 'Starting\\u2026';
        }}
        setTimeout(() => pollIndexRefresh(jobId), 400);
      }} else if (data.status === 'done') {{
        refreshIndexLabel.textContent = 'Done!';
        const now = new Date();
        const pad = n => String(n).padStart(2, '0');
        const stamp = now.getUTCFullYear() + '-' + pad(now.getUTCMonth() + 1) + '-' + pad(now.getUTCDate())
          + ' ' + pad(now.getUTCHours()) + ':' + pad(now.getUTCMinutes()) + ' UTC';
        refreshIndexStatus.textContent = 'Updated ' + stamp + '.';
        fetch('/combos/status').then(r => r.json()).then(s => {{ document.getElementById('combo-status').textContent = s.text; }}).catch(() => {{}});
        refreshIndexBtn.disabled = false;
        setTimeout(() => {{ refreshIndexLabel.style.display = 'none'; }}, 2000);
      }} else {{
        refreshIndexLabel.textContent = data.error || 'Something went wrong.';
        refreshIndexBtn.disabled = false;
      }}
    }})
    .catch(() => {{
      refreshIndexLabel.textContent = 'Lost contact with the server.';
      refreshIndexBtn.disabled = false;
    }});
}}

refreshIndexBtn.addEventListener('click', () => {{
  refreshIndexBtn.disabled = true;
  refreshIndexLabel.style.display = 'block';
  refreshIndexLabel.textContent = 'Starting\\u2026';
  fetch('/price-index/refresh', {{ method: 'POST' }})
    .then(r => r.json())
    .then(data => {{
      if (data.error) {{ refreshIndexLabel.textContent = data.error; refreshIndexBtn.disabled = false; return; }}
      pollIndexRefresh(data.job_id);
    }})
    .catch(() => {{
      refreshIndexLabel.textContent = 'Could not reach the server.';
      refreshIndexBtn.disabled = false;
    }});
}});

const comboBtn = document.getElementById('combo-download-btn');
const comboLabel = document.getElementById('combo-download-label');
const comboStatus = document.getElementById('combo-status');
function comboFailed(message) {{
  comboLabel.textContent = message;
  comboBtn.disabled = false;
}}
function pollCombos(jobId) {{
  fetch('/compare/progress/' + jobId)
    .then(r => r.json())
    .then(data => {{
      if (data.status === 'running') {{
        if (data.stage === 'processing') comboLabel.textContent = 'Reading combos\u2026 (' + data.done.toLocaleString() + ' so far)';
        else comboLabel.textContent = data.total > 0 ? 'Downloading\u2026 (' + fmtIndexProgress(data.done, data.total) + ')' : 'Starting\u2026';
        setTimeout(() => pollCombos(jobId), 400);
      }} else if (data.status === 'done') {{
        fetch('/combos/status').then(r => r.json()).then(s => {{ comboStatus.textContent = s.text; }}).catch(() => {{}});
        comboLabel.textContent = 'Done!';
        comboBtn.innerHTML = '&#11015; Update Combos';
        comboBtn.disabled = false;
        setTimeout(() => {{ comboLabel.style.display = 'none'; }}, 2000);
      }} else {{
        comboFailed(data.error || 'Something went wrong.');
      }}
    }})
    .catch(() => comboFailed('Lost contact with the server.'));
}}
comboBtn.addEventListener('click', () => {{
  comboBtn.disabled = true;
  comboLabel.style.display = 'block';
  comboLabel.textContent = 'Starting\u2026';
  fetch('/combos/download', {{ method: 'POST' }})
    .then(r => r.json())
    .then(data => {{ if (data.error) comboFailed(data.error); else pollCombos(data.job_id); }})
    .catch(() => comboFailed('Could not reach the server.'));
}});

// A download started before you left this page is still going on the server: show its progress again.
const resumeDatabase = {json.dumps(_job_to_resume("database"))};
if (resumeDatabase) {{
  refreshIndexBtn.disabled = true;
  refreshIndexLabel.style.display = 'block';
  refreshIndexLabel.textContent = 'Updating\u2026';
  pollIndexRefresh(resumeDatabase);
}}
const resumeCombos = {json.dumps(_job_to_resume("combos"))};
if (resumeCombos) {{
  comboBtn.disabled = true;
  comboLabel.style.display = 'block';
  comboLabel.textContent = 'Downloading\u2026';
  pollCombos(resumeCombos);
}}
// the Back button can bring this page back as it was left, its progress frozen: load it afresh
window.addEventListener('pageshow', (e) => {{ if (e.persisted) location.reload(); }});

{FORMAT_JS}
{JOB_PROGRESS_JS}
{picture_store.SAVE_PANEL_JS}
const picturesBtn = document.getElementById('pictures-check-btn');
const picturesLabel = document.getElementById('pictures-check-label');
picturesBtn.addEventListener('click', () => {{
  picturesBtn.disabled = true;
  picturesLabel.style.display = 'block';
  picturesLabel.textContent = 'Asking Scryfall\u2026';
  fetch('/images/check', {{ method: 'POST' }})
    .then(r => r.json())
    .then(data => {{ picturesLabel.textContent = data.error || data.text; picturesBtn.disabled = false; }})
    .catch(() => {{ picturesLabel.textContent = 'Could not reach the server.'; picturesBtn.disabled = false; }});
}});

const checkUpdatesBtn = document.getElementById('check-updates-btn');
const updateLabel = document.getElementById('update-label');
checkUpdatesBtn.addEventListener('click', () => {{
  checkUpdatesBtn.disabled = true;
  updateLabel.textContent = 'Checking\\u2026';
  fetch('/update/check', {{ method: 'POST' }})
    .then(r => r.json())
    .then(data => {{
      updateLabel.textContent = data.message;
      checkUpdatesBtn.disabled = false;
    }})
    .catch(() => {{
      updateLabel.textContent = 'Could not reach the server.';
      checkUpdatesBtn.disabled = false;
    }});
}});

{SHUTDOWN_BTN_SCRIPT}
{SERVER_WATCH_SCRIPT}
</script>
</body>
</html>
"""


def render_decks_page(error: str | None = None, prefill_url: str = "") -> str:
    projects = list_projects()

    def _project_item(p: dict) -> str:
        is_brew = p.get("type") == "brew"
        deck_id = p.get("deck_id", "")
        raw_name = p.get("deck_name") or deck_id or "unknown"
        when = _esc((p.get("updated") or "")[:10])
        delete_btn = (
            f'<button type="button" class="btn danger small delete-deck-btn" '
            f'data-deck-id="{_esc(deck_id)}" data-deck-name="{_esc(raw_name)}" title="Delete this deck">&times;</button>'
        )
        value, stale = _known_bracket(p)
        badge = _bracket_badge(value, p)
        bracket_html = f'<span class="bracket-badge" title="{_esc(badge["title"])}">{_esc(badge["text"])}</span>' if badge else ""
        bracket_attrs = f' data-deck-id="{_esc(deck_id)}"' + (' data-need-bracket="1"' if stale else "")
        built_html = (f'<label class="deck-built" title="This deck is built: its cards are taken"><input type="checkbox" class="built-box" '
                      f'data-deck-id="{_esc(deck_id)}"{" checked" if p.get("built") else ""}> Built</label>')
        if not is_brew:
            commander = p.get("commander") or {}
            colors = [c for c in "WUBRG" if c in (commander.get("color_identity") or [])] or ["C"]
            cid = commander.get("scryfall_id") or ""
            art = (f"https://cards.scryfall.io/art_crop/front/{cid[0]}/{cid[1]}/{cid}.jpg" if len(cid) > 2 else "")
            art_style = f"background-image:url('{art}');" if art else ""
            stripe = "".join(f'<span style="background:{_MANA_COLORS[c]}"></span>' for c in colors) if commander else '<span style="background:var(--card-border)"></span>'
            pips = "".join(f'<img src="/static/mana/{c}.svg" alt="{c}">' for c in colors) if commander else ""
            glow = _MANA_COLORS[colors[len(colors) // 2]] if commander else "var(--gold)"
            deck_url = p.get("deck_url", deck_id)
            source = "Archidekt" if "archidekt" in deck_url.lower() else "Moxfield"
            what, again = f"A {source} deck", f'data-url="{_esc(deck_url)}"'
            label = f"{source} deck"
            if p.get("list_text"):      # pasted: the tile keeps the list, to load it back into the form
                source = urllib.parse.urlparse(deck_url).hostname or "list"
                source = source.removeprefix("www.")
                what = "A pasted card list"
                label = "Pasted list" if source == "list" else f"{source} deck"
                again += (f' data-list-id="{_esc(deck_id)}" data-list="{_esc(p["list_text"])}" data-name="{_esc(raw_name)}"'
                          f' data-commander="{_esc(p.get("list_commander") or "")}"')
            return (
                f'<li class="deck-tile compare-deck" data-kind="compare" data-source="{source}"{bracket_attrs} data-need-art="{"" if art else "1"}" style="--tile-glow:{glow}">'
                f'<a href="#" class="deck-link recent-deck-link" data-type="compare" {again} title="{_esc(what)} compared against your collection -- click to load it into the Compare form above">'
                f'<div class="deck-art" style="{art_style}"><span class="kind-badge compare">&#8644; Comparison</span>{"" if art else "<div class=no-art>&#10070;</div>"}{bracket_html}</div><div class="deck-stripe">{stripe}</div>'
                f'<div class="deck-body"><div class="deck-commander">{_esc(raw_name)}</div>'
                f'<div class="deck-name">{_esc(label)}{" &middot; " + _esc(commander.get("name")) if commander else ""}</div>'
                f'<div class="deck-foot"><span class="pips">{pips}</span></div><div class="deck-date">compared {when}</div></div></a>{built_html}{delete_btn}</li>'
            )
        commander = p.get("commander") or {}
        colors = [c for c in "WUBRG" if c in (commander.get("color_identity") or [])] or ["C"]
        cid = commander.get("scryfall_id") or ""
        art = (f"https://cards.scryfall.io/art_crop/front/{cid[0]}/{cid[1]}/{cid}.jpg" if len(cid) > 2 else "")
        art_style = f"background-image:url('{art}');" if art else ""
        count = sum(int(c.get("quantity") or 1) for c in (p.get("cards") or [])) + (1 if commander else 0)
        stripe = "".join(f'<span style="background:{_MANA_COLORS[c]}"></span>' for c in colors)
        pips = "".join(f'<img src="/static/mana/{c}.svg" alt="{c}">' for c in colors)
        glow = _MANA_COLORS[colors[0]] if len(colors) == 1 else _MANA_COLORS[colors[len(colors) // 2]]
        commander_name = _esc(commander.get("name") or raw_name)
        deck_label = _esc(raw_name) if commander and raw_name != commander.get("name") else ""
        return (
            f'<li class="deck-tile brew-deck" data-kind="brew"{bracket_attrs} style="--tile-glow:{glow};--tile-base:{_MANA_COLORS[colors[0]]}55">'
            f'<a href="/builder?id={_esc(deck_id)}" class="deck-link recent-deck-link" data-type="brew" title="Your brew -- click to open it in the Deck Builder">'
            f'<div class="deck-art" style="{art_style}"><span class="kind-badge brew">&#9874; Brew</span>{"" if art else f"<div class=no-art>{commander_name[:1]}</div>"}{bracket_html}</div>'
            f'<div class="deck-stripe">{stripe}</div>'
            f'<div class="deck-body"><div class="deck-commander">{commander_name}</div>'
            f'<div class="deck-name">{deck_label or "&nbsp;"}</div>'
            f'<div class="deck-foot"><span class="pips">{pips}</span></div><div class="deck-date">{count} cards &middot; {when}</div></div></a>{built_html}'
            f'{delete_btn}</li>'
        )

    new_tile = (
        '<li class="deck-tile new-deck"><a href="/builder" class="deck-link">'
        '<span class="plus">&#43;</span><span class="t">Brew something new</span><span class="s">Pick a commander to begin</span></a></li>'
    )
    shown_first = 24
    # Every saved deck gets a tile; the ones past the first page start hidden behind "Show more".
    items = "".join(
        _project_item(p).replace('<li class="deck-tile', '<li class="deck-tile more-hidden', 1) if i >= shown_first else _project_item(p)
        for i, p in enumerate(projects)
    )
    n_more = max(0, len(projects) - shown_first)
    n_brews = sum(1 for p in projects if p.get("type") == "brew")
    n_compare = len(projects) - n_brews
    projects_html = (
        '<div class="section-head"><h2>Your decks</h2>'
        '<div class="deck-search"><input type="text" id="deck-search" placeholder="Search by commander or deck name" '
        'aria-label="Search your decks" autocomplete="off" spellcheck="false"></div>'
        '<div class="kind-filter" id="kind-filter" role="group" aria-label="Show">'
        f'<button type="button" class="kf-btn active" data-kind="all">All <span>{len(projects)}</span></button>'
        f'<button type="button" class="kf-btn" data-kind="brew">&#9874; Brews <span>{n_brews}</span></button>'
        f'<button type="button" class="kf-btn compare" data-kind="compare">&#8644; Comparisons <span>{n_compare}</span></button>'
        f'</div><span class="hint-inline">{len(projects)} saved</span></div>'
        f'<ul class="deck-grid">{new_tile}{items}</ul>'
        '<div class="hint no-deck-match" id="no-deck-match" role="status" hidden></div>'
        + (f'<div class="show-more"><button type="button" class="btn ghost" id="show-more-btn">Show {n_more} more deck{"s" if n_more != 1 else ""}</button></div>' if n_more else "")
    )

    selected_stores = set(load_store_prefs())

    def _store_checkbox(label: str) -> str:
        name = STORE_DISPLAY_NAMES[label]
        if label == "CM":
            name_html = f'{_esc(name)} <span class="hint-inline">(EUR, not in totals)</span>'
            title_attr = (
                ' title="Cardmarket prices are in EUR, not USD -- shown for reference only, '
                'never used to pick the cheapest store or in any dollar total"'
            )
        else:
            name_html = _esc(name)
            title_attr = ""
        return (
            f'<div class="checkbox-row"><input type="checkbox" id="store_{label.lower()}" name="stores" '
            f'value="{label}"{" checked" if label in selected_stores else ""}>'
            f'<label for="store_{label.lower()}" style="margin:0;font-weight:400;"{title_attr}>{name_html}</label></div>'
        )

    store_checkboxes_html = "".join(_store_checkbox(label) for label in PICKABLE_STORE_LABELS)
    store_names_json = json.dumps({l: STORE_DISPLAY_NAMES[l] for l in PICKABLE_STORE_LABELS})
    store_summary_text = _esc(", ".join(STORE_DISPLAY_NAMES[l] for l in PICKABLE_STORE_LABELS if l in selected_stores) or "no stores selected")

    header_html, footer_html = _page_chrome(
        "Build a deck from your collection, or compare a decklist with live pricing.", error, "decks"
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>Brewlist -- Decks</title>
<style>{PAGE_STYLE}{CLEARABLE_CSS}{PASTE_CSS}</style>
</head>
<body>
<main class="wide">
  {header_html}
  <form class="compare-panel" id="compare-form">
    <div class="compare-title">
      <h2>Compare a decklist</h2>
      <p>Paste a Moxfield or Archidekt link to see what you already own and what is missing, with live prices. For any other site, paste the deck's card list.
      Or drag <a class="cmp-bm" id="cmp-bm" href="#" title="Drag this to your bookmarks bar">Compare this deck</a> to your bookmarks bar once, then click it while you are looking at a deck on Moxfield, Archidekt or TappedOut: it brings the deck here, ready to compare. On another site, select the card list first.<span id="cmp-bm-msg" role="status" style="display:block;color:var(--accent);"></span></p>
    </div>
    {PASTE_HTML}
    <div class="compare-row">
      <input type="url" id="moxfield_url" name="moxfield_url" placeholder="https://moxfield.com/decks/...  or  https://archidekt.com/decks/..." value="{_esc(prefill_url)}" required>
      <button type="submit" class="btn" id="submit-btn">Compare</button>
    </div>
    <button type="button" class="cmp-switch" id="cmp-switch">Paste a card list instead</button>
    <div class="compare-options">
      <label class="opt-chip" title="Also compare the deck's sideboard cards"><input type="checkbox" id="include_sideboard" name="include_sideboard"> Sideboard</label>
      <label class="opt-chip" title="Also compare the deck's maybeboard cards"><input type="checkbox" id="include_maybeboard" name="include_maybeboard"> Maybeboard</label>
      <label class="opt-chip" title="List basic lands on their own lines instead of leaving them out"><input type="checkbox" id="break_out_basics" name="break_out_basics" checked> Basic lands listed</label>
      <details class="store-pick" id="store-pick">
        <summary id="store-summary" title="Which stores to show prices from">Prices from {store_summary_text}</summary>
        <div class="store-body">
          <div class="store-grid">{store_checkboxes_html}</div>
          <div class="hint">Which stores prices come from, saved as soon as you tick a box. Applies everywhere: Compare, the Deck Builder, Commander research, Matchups and Collection insights (Cardmarket is EUR, so it is shown in Compare only).</div>
        </div>
      </details>
    </div>
    <div id="progress-wrap">
      {loader_img(96)}
      <div class="progress-track"><div class="progress-fill" id="progress-fill"></div></div>
      <div id="progress-label">Fetching deck from Moxfield&hellip;</div>
    </div>
  </form>
  {projects_html}
  {footer_html}
</main>
<script>
function fmtIndexProgress(done, total) {{
  if (total > 100000) {{
    return (done / 1048576).toFixed(1) + ' / ' + (total / 1048576).toFixed(1) + ' MB';
  }}
  return done + '/' + total;
}}

const form = document.getElementById('compare-form');
// "Prices from ..." summary follows the store checkboxes.
const STORE_NAMES = {store_names_json};
function updateStoreSummary() {{
  const picked = [...form.querySelectorAll('input[name="stores"]:checked')].map(i => STORE_NAMES[i.value] || i.value);
  document.getElementById('store-summary').childNodes[0].textContent = 'Prices from ' + (picked.length ? picked.join(', ') : 'no stores selected');
}}
// ...and is saved the moment a box changes, so it works as a default without having to press Compare.
let storeSaveNote = null;
function saveStores() {{
  const body = new URLSearchParams();
  form.querySelectorAll('input[name="stores"]:checked').forEach(i => body.append('stores', i.value));
  if (!body.has('stores')) return;  // nothing ticked: keep the last saved choice (Compare asks for at least one)
  fetch('/store-prefs', {{ method: 'POST', body }}).catch(() => {{}});
}}
form.querySelectorAll('input[name="stores"]').forEach(i => i.addEventListener('change', () => {{ updateStoreSummary(); saveStores(); }}));
const submitBtn = document.getElementById('submit-btn');
const progressWrap = document.getElementById('progress-wrap');
const progressFill = document.getElementById('progress-fill');
const progressLabel = document.getElementById('progress-label');
const errorBox = document.getElementById('error-box');
const moxfieldUrlInput = document.getElementById('moxfield_url');

document.querySelectorAll('.recent-deck-link').forEach(link => {{
  link.addEventListener('click', (e) => {{
    if (link.dataset.type === 'brew') return; // real navigation to /builder?id=...
    e.preventDefault();
    // A comparison isn't a saved deck to open: it fills the Compare form below, which then needs Compare pressed.
    if (link.dataset.listId) {{
      cmpFill({{ card_list: link.dataset.list, list_name: link.dataset.name, list_commander: link.dataset.commander, list_url: link.dataset.url, list_id: link.dataset.listId }});
    }} else {{
      cmpMode(false);
      moxfieldUrlInput.value = link.dataset.url;
    }}
    form.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
    form.classList.remove('flash'); void form.offsetWidth; form.classList.add('flash');
    submitBtn.focus({{ preventScroll: true }});
    submitBtn.classList.add('needs-click');  // pulse until Compare is pressed
  }});
}});
// The bookmark opens this page with the deck you are looking at: its address (?deck=...) or, for a site Brewlist can't read,
// its card list (after the #). Either fills the form above.
{PASTE_JS}
document.getElementById('cmp-bm').href = bwBookmarkHref(location.origin);
document.getElementById('cmp-bm').addEventListener('click', (e) => {{ e.preventDefault(); document.getElementById('cmp-bm-msg').textContent = 'Drag it to your bookmarks bar; clicking it here does nothing.'; }});
const stopComparePulse = () => submitBtn.classList.remove('needs-click');
submitBtn.addEventListener('click', stopComparePulse);
const handed = cmpHandedOver();
if (handed || (moxfieldUrlInput.value && new URLSearchParams(location.search).has('deck'))) {{  // arrived with a deck (the bookmark): Compare is the next click
  form.classList.add('flash'); submitBtn.focus({{ preventScroll: true }}); submitBtn.classList.add('needs-click');
}}
moxfieldUrlInput.addEventListener('input', stopComparePulse);  // they changed the link: it's no longer "press Compare for this one"

// Comparisons made before the tiles had art don't know their commander yet: ask once, one at a time, and fill in the tile.
// Only visible tiles are asked about (the rest wait for "Show more").
let artFillRunning = false;
async function fillMissingArt() {{
  if (artFillRunning) return;
  artFillRunning = true;
  let tile;   // asked again each time, so tiles revealed while this is running are picked up too
  while ((tile = document.querySelector('.deck-tile.compare-deck[data-need-art="1"]:not(.more-hidden):not([data-art-checked])'))) {{
    tile.dataset.artChecked = '1';
    try {{
      const r = await fetch('/project/commander', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: JSON.stringify({{ deck_id: tile.dataset.deckId }}) }});
      const c = (await r.json()).commander;
      if (!c || !c.scryfall_id) continue;
      const id = c.scryfall_id, colors = ['W', 'U', 'B', 'R', 'G'].filter(x => (c.color_identity || []).includes(x));
      const used = colors.length ? colors : ['C'];
      const HEX = {{ W: '#e8dfb8', U: '#4a90c8', B: '#6b5a7a', R: '#d1553a', G: '#4f9a5a', C: '#9b9689' }};
      const art = tile.querySelector('.deck-art');
      art.style.backgroundImage = `url('https://cards.scryfall.io/art_crop/front/${{id[0]}}/${{id[1]}}/${{id}}.jpg')`;
      bwFocal.apply(art, id);
      art.querySelectorAll('.no-art').forEach(n => n.remove());
      tile.querySelector('.deck-stripe').innerHTML = used.map(x => `<span style="background:${{HEX[x]}}"></span>`).join('');
      tile.querySelector('.pips').innerHTML = used.map(x => `<img src="/static/mana/${{x}}.svg" alt="${{x}}">`).join('');
      tile.querySelector('.deck-name').innerHTML = (tile.dataset.source || 'Moxfield') + ' deck &middot; ' + (c.name || '').replace(/</g, '&lt;');
      tile.style.setProperty('--tile-glow', HEX[used[Math.floor(used.length / 2)]]);
      filterDecks();   // the tile now names its commander, which a search may be looking for
    }} catch (e) {{ /* offline: the tile stays plain */ }}
  }}
  artFillRunning = false;
}}
{FOCAL_JS}
bwFocal.auto('.deck-art');
fillMissingArt();

// Brackets not worked out yet (or since the deck changed) are asked for one at a time: without the downloaded combo list
// each is two Commander Spellbook lookups. Three failures in a row (offline, service down) and it stops until the page is opened again.
let bracketRunning = false, bracketMisses = 0;
async function fillBrackets() {{
  if (bracketRunning) return;
  bracketRunning = true;
  let tile;
  while (bracketMisses < 3 && (tile = document.querySelector('.deck-tile[data-need-bracket]:not(.more-hidden)'))) {{
    tile.removeAttribute('data-need-bracket');
    try {{
      const r = await fetch('/project/bracket', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: JSON.stringify({{ deck_id: tile.dataset.deckId }}) }});
      if (!r.ok) throw new Error(r.status);
      const data = await r.json();
      bracketMisses = data.offline ? bracketMisses + 1 : 0;
      if (!data.bracket) continue;
      const art = tile.querySelector('.deck-art');
      let badge = art.querySelector('.bracket-badge');
      if (!badge) badge = art.appendChild(Object.assign(document.createElement('span'), {{ className: 'bracket-badge' }}));
      badge.textContent = data.bracket.text;
      badge.title = data.bracket.title;
    }} catch (e) {{ bracketMisses++; }}
  }}
  bracketRunning = false;
}}
fillBrackets();

function revealAllDecks() {{
  document.querySelectorAll('.deck-tile.more-hidden').forEach(t => t.classList.remove('more-hidden'));
  const more = document.querySelector('.show-more');
  if (more) more.remove();
  fillMissingArt();
  fillBrackets();
}}
const showMoreBtn = document.getElementById('show-more-btn');
if (showMoreBtn) showMoreBtn.addEventListener('click', revealAllDecks);

// Which tiles show: All / Brews / Comparisons (remembered) and the search box, which matches every word typed against the
// commander and deck name. The "Brew something new" tile steps aside while searching.
const kindFilter = document.getElementById('kind-filter');
const deckSearch = document.getElementById('deck-search');
let deckKind = 'all';
const plainText = (t) => t.normalize('NFD').replace(/[\\u0300-\\u036f'\\u2019,]/g, '').toLowerCase();
function filterDecks() {{
  const words = plainText(deckSearch.value).split(/\\s+/).filter(Boolean);
  if (words.length && document.querySelector('.deck-tile.more-hidden')) revealAllDecks();
  const found = {{ all: 0, brew: 0, compare: 0 }};
  document.querySelectorAll('.deck-tile[data-kind]').forEach(t => {{
    const text = plainText(t.querySelector('.deck-commander').textContent + ' ' + t.querySelector('.deck-name').textContent);
    const hit = words.every(w => text.includes(w));
    if (hit) {{ found.all++; found[t.dataset.kind]++; }}
    t.classList.toggle('kind-hidden', !hit || (deckKind !== 'all' && t.dataset.kind !== deckKind));
  }});
  const newTile = document.querySelector('.deck-tile.new-deck');
  if (newTile) newTile.classList.toggle('kind-hidden', words.length > 0);
  kindFilter.querySelectorAll('.kf-btn').forEach(b => {{ b.querySelector('span').textContent = found[b.dataset.kind]; }});
  const note = document.getElementById('no-deck-match');
  if (!note) return;
  note.hidden = !words.length || found[deckKind] > 0;
  note.textContent = found.all
    ? 'No ' + (deckKind === 'brew' ? 'brews' : 'comparisons') + ' match, but ' + found.all + (found.all === 1 ? ' other deck does' : ' other decks do') + ': choose All.'
    : 'No decks match "' + deckSearch.value.trim() + '".';
}}
function setKindFilter(kind) {{
  deckKind = kind;
  kindFilter.querySelectorAll('.kf-btn').forEach(b => b.classList.toggle('active', b.dataset.kind === kind));
  if (kind !== 'all') revealAllDecks();   // asking for one kind means all of it, not just the first page
  filterDecks();
  try {{ localStorage.setItem('brewlist-deck-kind', kind); }} catch (e) {{}}
}}
kindFilter.addEventListener('click', (e) => {{ const b = e.target.closest('.kf-btn'); if (b) setKindFilter(b.dataset.kind); }});
try {{ const k = localStorage.getItem('brewlist-deck-kind'); if (k && ['all', 'brew', 'compare'].includes(k)) setKindFilter(k); }} catch (e) {{}}
{CLEARABLE_JS}
bwClearable(deckSearch);
deckSearch.addEventListener('input', filterDecks);
deckSearch.addEventListener('keydown', (e) => {{ if (e.key === 'Escape' && deckSearch.value) {{ e.preventDefault(); deckSearch.value = ''; filterDecks(); }} }});
window.addEventListener('pageshow', () => {{ if (deckSearch.value) filterDecks(); }});   // the browser restores the text on Back


document.querySelectorAll('.built-box').forEach(box => {{
  box.addEventListener('change', () => {{
    box.disabled = true;
    const undo = (why) => {{ box.checked = !box.checked; bwAlert({{ title: 'Could not change that', text: why }}); }};
    fetch('/project/built', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: JSON.stringify({{ deck_id: box.dataset.deckId, built: box.checked }}) }})
      .then(r => r.json())
      .then(data => {{ if (data.error) undo(data.error); }})
      .catch(() => undo('Could not reach the server.'))
      .finally(() => {{ box.disabled = false; }});
  }});
}});

document.querySelectorAll('.delete-deck-btn').forEach(btn => {{
  btn.addEventListener('click', async () => {{
    if (!await bwConfirm({{ title: 'Delete this deck?', text: `"${{btn.dataset.deckName}}" will be deleted. This cannot be undone.`, ok: 'Delete' }})) return;
    btn.disabled = true;
    fetch('/project/delete', {{
      method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ deck_id: btn.dataset.deckId }}),
    }})
      .then(r => r.json())
      .then(data => {{
        if (data.error) {{ showError(data.error); btn.disabled = false; return; }}
        const li = btn.closest('li');
        const list = li.parentElement;
        li.remove();
        filterDecks();   // keeps the All / Brews / Comparisons counts right
        if (!list.children.length) {{
          list.outerHTML = '<div class="hint" style="margin:0;">No decks yet.</div>';
        }}
      }})
      .catch(() => {{ showError('Could not reach the server.'); btn.disabled = false; }});
  }});
}});

function showError(message) {{
  errorBox.textContent = message;
  errorBox.style.display = 'block';
}}

function resetForm() {{
  submitBtn.disabled = false;
  submitBtn.textContent = 'Compare';
  progressWrap.style.display = 'none';
  progressFill.style.width = '0%';
}}
// Back from the comparison: the browser hands back this page as it was left, button still on "Working..."
window.addEventListener('pageshow', (e) => {{ if (e.persisted) resetForm(); }});

function pollProgress(jobId) {{
  fetch('/compare/progress/' + jobId)
    .then(r => r.json())
    .then(data => {{
      if (data.status === 'running') {{
        if (data.stage === 'combos') {{
          progressFill.style.width = '100%';
          progressLabel.textContent = 'Checking combos & bracket rating (Commander Spellbook)\\u2026';
        }} else if (data.stage === 'processing') {{
          if (data.total > 0) {{
            progressFill.style.width = Math.round((data.done / data.total) * 100) + '%';
            progressLabel.textContent = 'Processing downloaded card data\\u2026 (' + data.done.toLocaleString() + ' / ' + data.total.toLocaleString() + ' cards)';
          }} else {{
            progressFill.style.width = '100%';
            progressLabel.textContent = 'Processing downloaded card data\\u2026';
          }}
        }} else if (data.stage === 'tags') {{
          if (data.total > 0) {{
            progressFill.style.width = Math.round((data.done / data.total) * 100) + '%';
            progressLabel.textContent = 'Finding budget-alternative tags\\u2026 (' + fmtIndexProgress(data.done, data.total) + ')';
          }} else {{
            progressFill.style.width = '100%';
            progressLabel.textContent = 'Finding budget-alternative tags\\u2026';
          }}
        }} else if (data.total > 0) {{
          const pct = Math.round((data.done / data.total) * 100);
          progressFill.style.width = pct + '%';
          progressLabel.textContent = 'Preparing price data... (' + pct + '%)';
        }} else {{
          progressLabel.textContent = 'Fetching deck and preparing comparison\\u2026';
        }}
        setTimeout(() => pollProgress(jobId), 400);
      }} else if (data.status === 'done') {{
        progressFill.style.width = '100%';
        progressLabel.textContent = 'Done!';
        window.location.href = '/compare/result/' + jobId;
      }} else if (data.status === 'error') {{
        showError(data.error || 'Something went wrong.');
        resetForm();
      }} else {{
        showError('That comparison could not be found -- try again.');
        resetForm();
      }}
    }})
    .catch(() => {{
      showError('Lost contact with the server while checking progress.');
      resetForm();
    }});
}}

form.addEventListener('submit', (e) => {{
  e.preventDefault();
  errorBox.style.display = 'none';
  if (!form.querySelector('input[name="stores"]:checked')) {{
    showError('Pick at least one store for pricing.');
    return;
  }}
  submitBtn.disabled = true;
  submitBtn.textContent = 'Working...';
  progressWrap.style.display = 'block';
  progressFill.style.width = '0%';
  progressLabel.textContent = listMode ? 'Reading your list\\u2026' : 'Fetching your deck\\u2026';

  fetch('/compare/start', {{ method: 'POST', body: new FormData(form) }})
    .then(r => r.json())
    .then(data => {{
      if (data.error) {{
        if (data.paste) {{ cmpFill({{ list_url: moxfieldUrlInput.value }}); listFields.card_list.focus(); }}   // a site we can't read
        showError(data.error); resetForm(); return;
      }}
      pollProgress(data.job_id);
    }})
    .catch(() => {{
      showError('Could not reach the server.');
      resetForm();
    }});
}});

{SHUTDOWN_BTN_SCRIPT}
{SERVER_WATCH_SCRIPT}
</script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# Deck builder page -- build a brand-new Commander deck using only cards already in the ManaBox collection. See
# deck_builder.py for the non-UI logic (gameplay-data merge, fill-the-gaps
# suggestions, brew -> CardEntry conversion). A saved brew is just another
# project file (see save_project/load_project above), distinguished by
# "type": "brew" -- the home page's Recent decks list already picks it up
# for free.
# --------------------------------------------------------------------------

BUILDER_STYLE = """
main.builder { max-width: min(2200px, 98vw); }
main.builder > .page-header { padding-top:40px; }   /* the same space above the title as on the other pages */
body::before {
  content: ""; position: fixed; inset: 0;
  background-image: var(--commander-bg-url, none);
  background-size: cover; background-position: center top; background-repeat: no-repeat;
  z-index: -2; pointer-events: none;
  opacity: 0; transition: opacity .9s ease;    /* faded in once the picture has loaded, and out when the commander is cleared */
}
body.has-backdrop::before { opacity: 1; }
@media (prefers-reduced-motion: reduce) { body::before { transition: none; } }
body::after {
  content: ""; position: fixed; inset: 0;
  background: color-mix(in srgb, var(--bg) 80%, transparent);
  z-index: -1; pointer-events: none;
}
.more-menu { position:relative; }
.more-menu > summary { list-style:none; user-select:none; }
.more-menu > summary::-webkit-details-marker { display:none; }
.more-menu[open] > summary { color:var(--accent); border-color:var(--accent); }
.more-list { position:absolute; right:0; top:calc(100% + 6px); z-index:70; min-width:190px; display:flex; flex-direction:column; gap:2px; padding:6px;
  background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:10px; box-shadow:var(--shadow); }
.more-list .btn { border:none; text-align:left; justify-content:flex-start; width:100%; white-space:nowrap; }
.more-list .btn:hover { background:var(--card-bg); }
.builder-top { display:flex; flex-direction:column; gap:14px; }
.builder-top-row { display:flex; flex-wrap:wrap; gap:12px; align-items:flex-end; }
.builder-top-row.builder-settings { justify-content:space-between; }
.builder-top-row.builder-actions { align-items:flex-start; }
.builder-actions .action-group { align-items:flex-start; }
.builder-actions .exact-color-toggle:not([hidden]) { display:flex; align-items:center; min-height:38px; }
.builder-utility-actions { align-self:flex-start; position:relative; }
/* The random commander is the card lightbox with two buttons under the card (which is that much smaller, to keep them on screen). */
.rc-col { display:contents; }
.rc-actions { display:none; }
.br-lb.rc .rc-col { display:flex; flex-direction:column; align-items:center; flex:0 0 auto; }
.br-lb.rc .rc-actions { display:flex; flex-wrap:wrap; justify-content:center; gap:8px; margin-top:14px; width:0; min-width:100%; }   /* as wide as the card, never wider */
.br-lb.rc .br-lb-art { width:min(calc((94vh - 130px) * 5 / 7), 52vw); width:min(calc((94dvh - 130px) * 5 / 7), 52vw); }
@media (max-width: 760px) { .br-lb.rc .br-lb-art { width:min(380px, 70vw); } }
/* the roll: a stack flicking past over the card (nothing of the drawn card shows), then it lands with a gold flash */
.rc-shuffle { display:none; position:absolute; inset:0; align-items:center; justify-content:center; box-sizing:border-box; border-radius:4.8%; overflow:hidden;
  border:10px solid #0d0a07; background:radial-gradient(circle at 50% 45%, #7a5526, #2a1b0d 70%); box-shadow:0 10px 34px rgba(0,0,0,0.7); }
.rc-shuffle span { font-size:4.2rem; animation:rc-die .5s linear infinite; }
.br-lb .br-tilt .rc-shuffle img { position:absolute; left:-10px; top:-10px; width:calc(100% + 20px); height:calc(100% + 20px); aspect-ratio:auto; object-fit:cover; }   /* (more specific than the lightbox's own picture rule) */
.br-lb .br-tilt .rc-shuffle img:not([src]) { display:none; }
.br-lb.rc.rc-rolling .rc-shuffle { display:flex; }
.br-lb.rc.rc-rolling .br-tilt { box-shadow:none; }
.br-lb.rc.rc-rolling .br-tilt > :not(.rc-shuffle), .br-lb.rc.rc-rolling .br-lb-info, .br-lb.rc.rc-rolling .br-lb-art .flip { visibility:hidden; }
/* first open: the card on its own (the buttons keep their room, so the card doesn't jump when they appear) */
.br-lb.rc.rc-solo .br-lb-panel { width:auto; background:transparent; border-color:transparent; box-shadow:none; overflow:visible; }
.br-lb.rc.rc-solo .br-lb-info { display:none; }
.br-lb.rc.rc-solo .rc-actions, .br-lb.rc.rc-solo .br-lb-close { visibility:hidden; }
.br-lb.rc.rc-rolling .rc-die { display:inline-block; animation:rc-die .5s linear infinite; }
@keyframes rc-die { to { transform:rotate(360deg); } }
@keyframes rc-in {
  0% { transform:scale(1.14) rotate(-3deg); box-shadow:0 0 0 4px var(--gold), 0 0 70px 18px var(--gold); }
  55% { transform:scale(.96) rotate(1deg); box-shadow:0 0 0 2px var(--gold), 0 0 40px 8px var(--gold); }
  100% { transform:none; box-shadow:0 6px 26px rgba(0,0,0,0.6); }
}
.br-lb.rc .br-tilt.rc-in { animation:rc-in .6s ease-out; }
.br-lb.rc.rc-loading .br-lb-info .sum, .br-lb.rc.rc-loading .br-lb-info h4, .br-lb.rc.rc-loading .br-lb-info .br-pr, .br-lb.rc.rc-loading .br-lb-info .br-hist { display:none; }
.br-lb.rc.rc-loading .br-lb-info::after { content:"Loading your printings and prices…"; display:block; margin-top:14px; color:var(--text-dim); font-size:0.88rem; }
@media (prefers-reduced-motion: reduce) { .br-lb.rc .br-tilt.rc-in { animation:none; } }
/* The message after Copy (and the like) floats under the buttons: in the row it was wider than the space left, so it pushed Save and the
   buttons beside it onto a new line at the far left. */
#save-label { position:absolute; top:calc(100% + 8px); right:0; z-index:60; width:max-content; max-width:min(460px, 90vw); padding:8px 12px; pointer-events:none;
  background:var(--bg-elevated); border:1px solid var(--accent); border-radius:10px; box-shadow:var(--shadow); color:var(--text); }
@media (max-width: 900px) { #save-label { right:auto; left:0; max-width:calc(100vw - 64px); } }
.builder-top .field { display:flex; flex-direction:column; gap:4px; }
.builder-top label { margin:0; }
.builder-top input[type=text], .builder-top select {
  padding:8px 10px; border-radius:8px; border:1px solid var(--card-border);
  background:var(--bg); color:var(--text); font-size:0.9rem; margin:0; min-width:160px;
}
.action-group { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
/* One control height in the top panel, as in the filter rows below, so no button sits taller than its neighbour (a button, a
   link and a summary each work out their own height otherwise). The More menu's own items keep theirs. */
.builder-top .action-group > .btn:not([hidden]), .builder-top .more-menu > summary, .builder-top .set-selection-field > .btn { height:38px; box-sizing:border-box; padding-top:0; padding-bottom:0; display:inline-flex; align-items:center; justify-content:center; }
.builder-top input[type=text], .builder-top select, .builder-top input[type=number] { height:38px; box-sizing:border-box; }
.builder-layout { display:grid; grid-template-columns: minmax(0, 1fr) clamp(440px, 27vw, 560px); gap:20px; align-items:start; margin-top:20px; }
.builder-filters { display:flex; flex-direction:column; gap:10px; margin-bottom:24px; }
.filter-row { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
/* One control height across both rows (search, selects, Set, view toggle,
   refresh) so nothing sits higher or lower than its neighbours. */
.builder-filters input[type=text], .builder-filters select, .builder-filters .btn,
.builder-filters .segmented, .builder-filters .seg-btn { height:38px; box-sizing:border-box; }
.builder-filters .btn.small, .builder-filters .seg-btn { padding-top:0; padding-bottom:0; display:inline-flex; align-items:center; justify-content:center; text-align:center; }
.builder-filters .icon-btn { width:38px; padding:0; justify-content:center; }
.builder-filters .set-selection-field, .builder-filters .exact-color-toggle { display:flex; align-items:center; }
.builder-filters input[type=text] { flex:1 1 240px; min-width:200px; margin:0; }
#commander-popularity-controls { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
.builder-filters select {
  padding:8px 10px; border-radius:8px; border:1px solid var(--card-border);
  background:var(--bg); color:var(--text); font-size:0.85rem;
}
.collection-grid {
  display:grid; grid-template-columns: repeat(auto-fill, minmax(min(260px, 100%), 1fr));
  gap:10px; max-height:75vh; overflow-y:auto; padding-right:4px;
}
/* On a wide screen the card list uses the whole viewport once you scroll to it (it used to stop at 75vh, leaving a dead strip under it),
   and the page does not add its usual 80px of bottom padding under the builder. */
@media (min-width: 901px) { .collection-grid { max-height: calc(100vh - 48px); } main.builder { padding-bottom: 24px; } }
.builder-tile { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:10px; padding:10px; font-size:0.82rem; display:flex; gap:10px; position:relative; }
.builder-tile .tile-body { flex:1; min-width:0; }
.builder-tile .name { font-weight:600; margin-bottom:2px; }
.builder-tile .meta { color:var(--text-dim); font-size:0.75rem; }
.builder-tile .warn { color: var(--missing); font-size:0.72rem; margin-top:4px; }
.builder-tile .edhrec-badge { display:inline-flex; align-items:center; gap:4px; font-size:0.72rem; margin-top:4px; color:var(--text-dim); }
.builder-tile .edhrec-badge.ranked { color:var(--gold); font-weight:600; }
.builder-tile.hidden { display:none; }
/* Foil printings get the same hover shimmer as the compare report's tiles: a
   soft rainbow glow that follows the pointer (position set from JS). */
.builder-tile.foil { overflow:hidden; --mx:50%; --my:50%; }
.builder-tile.foil::before {
  content:""; position:absolute; inset:0; z-index:0; pointer-events:none;
  background: radial-gradient(circle at var(--mx) var(--my),
    rgba(255,255,255,0.22) 0%, rgba(120,200,255,0.14) 25%, rgba(255,80,220,0.12) 45%, transparent 70%);
  mix-blend-mode:soft-light; opacity:0; transition:opacity 0.7s ease;
}
.builder-tile.foil:hover::before { opacity:1; }
.builder-tile.foil > * { position:relative; z-index:1; }
.foil-tag {
  display:inline-block; margin-left:5px; font-size:0.9em; line-height:1; color:var(--accent);
  vertical-align:middle; font-weight:400;
}
.tile-corner-actions { display:flex; align-items:flex-end; gap:4px; flex-shrink:0; align-self:flex-start; }
/* Card view: thumb | text, with the mana-cost pips on their own line under the
   text (so a long type line never has to share a row with them) and the
   star/add buttons in a right-hand column. display:contents lets the pips
   and the button stack join the tile's grid directly. Compact view keeps
   the single-row flex layout. */
body:not(.compact) .builder-tile {
  display:grid; grid-template-columns:48px minmax(0,1fr) auto;
  grid-template-areas:"thumb body stack" "thumb pips stack";
  column-gap:10px; row-gap:4px; align-items:start;
}
body:not(.compact) .builder-tile .card-thumb { grid-area:thumb; }
body:not(.compact) .builder-tile .tile-body { grid-area:body; }
body:not(.compact) .tile-corner-actions { display:contents; }
body:not(.compact) .builder-tile .mana-cost-pips { grid-area:pips; flex-wrap:wrap; }
body:not(.compact) .builder-tile .tile-icon-stack { grid-area:stack; }
.tile-icon-stack { display:flex; flex-direction:column; gap:3px; }
.tile-icon-btn {
  width:22px; height:22px; padding:0; display:flex; align-items:center; justify-content:center;
  border-radius:50%; font-size:0.8rem; line-height:1; flex-shrink:0;
}
.card-thumb {
  width: 48px; height: 67px; border-radius: 5px; object-fit: cover;
  flex-shrink: 0; background: var(--card-border); cursor: zoom-in;
}
.card-thumb.small { width: 32px; height: 44px; border-radius: 3.5px; }
.thumb-wrap { position:relative; display:inline-flex; flex-shrink:0; line-height:0; }
.thumb-wrap .br-surge { opacity:1; }
.thumb-wrap .flip-btn {
  position:absolute; right:-5px; bottom:-5px; width:18px; height:18px; padding:0;
  border-radius:50%; border:1px solid var(--card-border); background:var(--bg-elevated); color:var(--text);
  font-size:0.8rem; line-height:1; display:flex; align-items:center; justify-content:center;
  cursor:pointer; box-shadow:0 2px 5px rgba(0,0,0,0.5); z-index:2;
}
.thumb-wrap .flip-btn:hover { color:var(--accent); border-color:var(--accent); }
body:not(.compact) .builder-tile .thumb-wrap { grid-area:thumb; }
body.compact .thumb-wrap { display:none; }
.color-icons { display: inline-flex; gap: 2px; align-items: center; flex-shrink: 0; }
.mana-icon { width: 14px; height: 14px; display: block; }
.mana-cost-pips { display: inline-flex; align-items: center; gap: 1px; flex-shrink: 0; }
.mana-cost-pips .mana-icon { width: 13px; height: 13px; }
#hover-preview {
  /* Above .modal-overlay's (200) and .replace-popup's (260) z-index --
     this needs to outrank whatever overlay/popup is currently open, not
     just the base page content, since it can be triggered from inside
     either one (sample-hand-cards in the modal, replace-popup's items). */
  position: fixed; pointer-events: none; z-index: 300; display: none;
  width: 240px; border-radius: 4.75% / 3.5%;
  box-shadow: 0 12px 32px rgba(0,0,0,0.5), 0 0 0 1px var(--card-border);
}
#hover-preview.show { display: block; }
.deck-panel { position:sticky; top:20px; padding:14px 16px; }
.builder-tile[draggable="true"] { cursor: grab; }
.builder-tile.dragging { opacity: 0.45; }
.deck-panel.drop-target { outline: 2px dashed var(--accent); outline-offset: -2px; }
.deck-panel.drop-target::after { content: "Drop to add to the deck"; position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  background: color-mix(in srgb, var(--card-bg) 82%, transparent); color: var(--accent); font-family: var(--serif); font-size: 1.3rem; pointer-events: none; z-index: 5; border-radius: inherit; }
.deck-panel.drop-target.drop-commander::after { content: none; }
/* While a card is being dragged the deck panel grows to the full column height, so the whole right side is the drop area. */
@media (min-width: 901px) { body.dragging-card .deck-panel { min-height: calc(100vh - 40px); } }
.commander-slot.commander-cta { display: block; }
.commander-cta .cta-title { font-family: var(--serif); font-size: 1.1rem; color: var(--accent); }
#commander-slot-wrap.drop-commander .commander-slot { outline: 2px dashed var(--accent); outline-offset: 2px; }
#commander-slot-wrap.drop-commander::after { content: "Drop to set as commander"; display: block; text-align: center; color: var(--accent); font-family: var(--serif); margin-top: 4px; }
.deck-stats { display:flex; gap:14px; flex-wrap:wrap; color:var(--text-dim); font-size:0.85rem; margin-bottom:10px; }
.deck-stats b { color: var(--text); }
.commander-slot {
  border:1px dashed var(--card-border); border-radius:10px; padding:8px 10px;
  margin-bottom:10px; font-size:0.85rem; display:flex; justify-content:space-between; align-items:center; gap:8px;
}
.commander-slot .commander-info { display:flex; align-items:center; gap:8px; }
/* The chosen commander: its art as a banner, name in the serif face, color-identity stripe along the bottom. */
.commander-slot.commander-banner {
  position:relative; overflow:hidden; border:1px solid var(--card-border); min-height:88px; padding:12px 14px;
  background:var(--bg-elevated) var(--cb-art) center 24% / cover;
}
.commander-banner::before { content:""; position:absolute; inset:0;
  background:linear-gradient(90deg, color-mix(in srgb, var(--bg) 94%, transparent) 30%, color-mix(in srgb, var(--bg) 30%, transparent)); }
.commander-banner > * { position:relative; }
.commander-banner .cb-actions { display:flex; flex-direction:column; align-items:stretch; gap:6px; flex:none; }
.commander-banner .cb-actions .btn { margin:0; white-space:nowrap; }
.commander-banner .card-thumb { display:none; }
.commander-banner .cb-label { display:block; font-size:0.66rem; text-transform:uppercase; letter-spacing:0.1em; color:var(--accent); }
.commander-banner .cb-name { display:block; font-family:var(--serif); font-size:1.2rem; font-weight:600; line-height:1.15; margin:2px 0 6px; }
.commander-banner .cb-stripe { position:absolute; left:0; right:0; bottom:0; height:3px; display:flex; }
.commander-banner .cb-stripe span { flex:1; }
.commander-banner .mana-icon { width:18px; height:18px; }
.commander-banner .btn { background:color-mix(in srgb, var(--bg) 85%, transparent); }
.deck-panel::before { content:""; position:absolute; top:-1px; left:14px; right:14px; height:3px; border-radius:0 0 3px 3px; background:var(--identity-stripe, transparent); }
.builder-tile { transition:border-color .15s ease, box-shadow .15s ease; }
.builder-tile:hover { border-color:color-mix(in srgb, var(--identity-glow, var(--gold)) 75%, var(--card-border)); box-shadow:0 0 14px -6px var(--identity-glow, var(--gold)); }
.deck-group { margin-bottom:12px; }
.deck-group h4 { margin: 0 0 4px; padding-bottom:3px; font-family:var(--serif); font-size:0.82rem; font-weight:600; color:var(--accent); letter-spacing:0.04em; border-bottom:1px solid var(--card-border); }
.deck-row { display:flex; justify-content:space-between; align-items:center; gap:8px; padding:3px 0; border-bottom:1px solid var(--card-border); font-size:0.85rem; }
.deck-row:last-child { border-bottom:none; }
.deck-row .row-name { display:flex; align-items:center; gap:8px; min-width:0; }
.deck-row .row-name span { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.deck-row .qty-controls { display:flex; align-items:center; gap:6px; flex-shrink:0; }
.deck-row .qty-controls .qty-btn { width:26px; padding:0; line-height:1; }
.deck-row .qty-controls .btn { height:26px; box-sizing:border-box; padding-top:0; padding-bottom:0; display:inline-flex; align-items:center; justify-content:center; }
.deck-row .qty-controls .tile-icon-btn { width:26px; }
.replace-popup {
  display:none; position:fixed; z-index:260; width:260px; max-height:320px; overflow-y:auto;
  background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:10px;
  box-shadow:var(--shadow); padding:8px;
}
.replace-popup.show { display:block; }
.replace-popup h5 { margin:0 0 6px; padding:0 4px; font-size:0.72rem; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.03em; }
.replace-popup .replace-item { display:flex; align-items:center; gap:8px; padding:6px 8px; border-radius:6px; cursor:pointer; font-size:0.82rem; }
.replace-popup .replace-item:hover { background:var(--bg); }
.replace-popup .replace-item .reason { color:var(--text-dim); font-size:0.72rem; margin-top:1px; }
.replace-popup .hint { margin:4px; }
#deck-list { max-height:38vh; overflow-y:auto; padding-right:4px; }
#suggestions-panel { margin-top:10px; max-height:38vh; overflow-y:auto; padding-right:4px; }
#suggestions-close { display:none; }
#suggestions-close:has(+ #suggestions-panel:not(:empty)) { display:block; }
.deck-panel > #suggestions-close { align-self:flex-end; margin-top:10px; }
/* On a wide screen the deck panel is as tall as the card list beside it, and its two lists share whatever room the things above
   them leave (they stopped at 38vh each, which left the panel short of the cards). A very short window keeps the caps. */
@media (min-width: 901px) and (min-height: 640px) {
  .deck-panel { display:flex; flex-direction:column; height:calc(100vh - 48px); margin-bottom:0; }   /* a card's own margin would lift it */
  .deck-panel > * { flex:0 0 auto; }
  .deck-panel > .btn { align-self:flex-start; }   /* Clear All Cards keeps its own width */
  #suggestions-panel, #deck-list { max-height:none; }
  .deck-panel > #suggestions-panel, .deck-panel > #deck-list { flex:0 1 auto; min-height:0; }
  .deck-panel > #deck-list:not(:empty) { min-height:160px; }
  /* results open to their full height and the deck list makes room, down to a few rows */
  .deck-panel > #suggestions-panel:not(:empty) ~ #deck-list { flex:1 1 0; min-height:110px; }
}
/* space-between, matching .deck-row's own replace/remove buttons -- a
   real, direct user correction of an earlier attempt here: flex-start
   left the icons trailing right after the reason text, so their
   position drifted left/right per row depending on how long that row's
   card name/reason happened to be, instead of forming a single
   consistent right-hand column the way .deck-row's controls do. */
#suggestions-panel .suggestion-row { display:flex; justify-content:space-between; align-items:center; gap:8px; padding:6px 0; border-bottom:1px solid var(--card-border); font-size:0.82rem; }
/* A long "reason" line (e.g. "high synergy with your commander (per
   EDHREC, 26%)") wraps to 2 lines by design, but that grows .row-name's
   flex item -- without this, a plain .btn button as a direct flex child
   (Optimize's "Apply", Maybeboard's own lone "+") had no flex-shrink:0/
   white-space:nowrap of its own, so the flex layout could squeeze it
   enough to wrap its own text onto two lines. */
#suggestions-panel .suggestion-row > button { flex-shrink:0; white-space:nowrap; }
/* Groups the Suggest panel's own +/no-symbol pair into one flex item
   (mirroring .deck-row .qty-controls) so space-between above treats them
   as a single right-hand block -- with 3 separate top-level flex
   children instead (.row-name, +, no-symbol) space-between only pins
   the LAST one flush right, leaving the "+" button's position drifting
   per row depending on how much space .row-name happened to take. */
#suggestions-panel .suggestion-actions { display:flex; align-items:center; gap:4px; flex-shrink:0; }
#suggestions-panel .row-name { display:flex; align-items:center; gap:8px; min-width:0; }
#suggestions-panel .reason { color:var(--text-dim); font-size:0.72rem; }
/* Purchase-suggestion fallback (see suggest_builder_cards's gameplay
   param) -- a role whose owned pool can't reach its own target gets
   filled from the full card pool instead of coming back short. Needs to
   read as clearly distinct from an owned suggestion, not blended in. */
.unowned-badge {
  display:inline-block; margin-left:6px; padding:1px 7px; border-radius:999px;
  background:color-mix(in srgb, var(--gold) 18%, transparent);
  border:1px solid color-mix(in srgb, var(--gold) 45%, var(--card-border));
  color:var(--gold); font-size:0.68rem; font-weight:600; vertical-align:1px;
  text-decoration:none; cursor:default;
}
/* "Slot filler": a pick with no combo, EDHREC synergy/listing or theme
   behind it -- chosen only to fill a role's slot. Deliberately muted and
   dashed so it reads as "weaker evidence", distinct from the gold
   "Not owned" badge. */
.filler-badge {
  display:inline-block; margin-left:6px; padding:1px 7px; border-radius:999px;
  border:1px dashed var(--text-dim); color:var(--text-dim);
  font-size:0.68rem; font-weight:600; vertical-align:1px; cursor:help; white-space:nowrap;
}
.filler-note { margin:0 0 8px; padding:6px 10px; border-radius:8px; font-size:0.78rem; color:var(--text-dim); border:1px dashed var(--text-dim); }
.wz-badge-row .filler-badge { margin-left:0; }
.wz-badge-row .unowned-badge + .filler-badge { margin-left:4px; }
.import-text { width:100%; min-height:240px; box-sizing:border-box; padding:10px 12px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-family:ui-monospace, Menlo, monospace; font-size:0.8rem; resize:vertical; }
.import-opt { display:flex; align-items:center; gap:8px; margin-top:8px; font-size:0.85rem; cursor:pointer; }
.filler-link { cursor:pointer; text-decoration:underline dotted; text-underline-offset:2px; }
.filler-link:hover { filter:brightness(1.2); }
.popup-more { text-align:center; }
.popup-more .btn { font-size:0.75rem; padding:5px 12px; margin:6px 0 2px; }
/* The swap box: your cards on the left, cards to buy on the right. */
.modal-box.swap-box { max-width:min(1040px, 96vw); }
.swap-cols { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:22px; align-items:start; }
.swap-cols.one { grid-template-columns:minmax(0, 1fr); }
.swap-col h4 { margin:0 0 4px; font-size:0.75rem; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.05em; }
.swap-col .replace-item { display:flex; align-items:center; gap:10px; padding:8px 0; border-top:1px solid var(--card-border); font-size:0.85rem; }
.swap-col .swap-text { flex:1; min-width:0; }
.swap-col .reason { color:var(--text-dim); font-size:0.72rem; margin-top:1px; }
.swap-col .swap-pick { flex-shrink:0; white-space:nowrap; }
@media (max-width:760px) { .swap-cols { grid-template-columns:minmax(0, 1fr); } }
.short-note button { margin:6px 6px 0 0; }
.qty-mini { width:18px; height:18px; padding:0; border-radius:50%; border:1px solid var(--card-border); background:var(--bg-elevated); color:var(--text); font-size:0.8rem; line-height:1; cursor:pointer; display:inline-flex; align-items:center; justify-content:center; }
.qty-mini:hover:not(:disabled) { color:var(--accent); border-color:var(--accent); }
.qty-mini:disabled { opacity:0.35; cursor:default; }
.wz-copies, .row-copies { display:inline-flex; align-items:center; gap:4px; margin-left:4px; vertical-align:middle; }
.wz-copies b, .row-copies b { min-width:16px; text-align:center; font-size:0.78rem; font-variant-numeric:tabular-nums; }
.wz-qty { margin-left:4px; font-size:0.72rem; padding:0 5px; border-radius:6px; background:color-mix(in srgb, var(--accent) 22%, transparent); color:var(--accent); font-weight:700; }
.wz-basics { margin:10px 0 4px; }
.wz-basic-rows { display:flex; flex-direction:column; gap:6px; }
.wz-basic { display:flex; align-items:center; gap:10px; padding:6px 10px; border:1px solid var(--card-border); border-radius:8px; background:var(--bg); }
.wz-basic-name { font-weight:600; min-width:90px; }
.wz-basic-meta { margin:0 !important; flex:1; }
.wz-basic-step { display:flex; align-items:center; gap:8px; }
.wz-basic-step b { min-width:28px; text-align:center; font-variant-numeric:tabular-nums; }
@media (max-width:480px) {   /* phones: the count and price get a line of their own, so the + button stays on screen */
  .wz-basic { flex-wrap:wrap; }
  .wz-basic-name { flex:1; }
  .wz-basic-meta { flex:0 0 100%; order:3; }
}
.wz-count .filler-count { color:var(--text-dim); border-bottom:1px dashed var(--text-dim); cursor:help; }

/* ---- Guided Suggest wizard (see openWizard in the builder script) ---- */
.modal-box.wizard-box { max-width:min(1560px, 97vw); height:min(92vh, 1000px); max-height:none; }
.wizard-box .modal-body { padding:10px 18px 18px; }
.wizard-box .modal-footer { justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap; }
.wizard-box .modal-footer > .btn { margin:0; }
#wizard-steps.wz-steps { display:flex; gap:8px; flex-wrap:wrap; padding:12px 18px 2px; flex-shrink:0; }
.wz-chip { cursor:pointer; position:relative; display:flex; align-items:center; gap:9px; border:1px solid var(--card-border); background:var(--bg-elevated); color:var(--text-dim); border-radius:12px; padding:7px 14px 10px 8px; font-family:inherit; text-align:left; overflow:hidden; transition:border-color .15s ease, color .15s ease, transform .15s ease; }
.wz-chip:hover { color:var(--text); border-color:color-mix(in srgb, var(--accent) 55%, var(--card-border)); transform:translateY(-1px); }
.wz-chip.active { color:var(--text); border-color:var(--accent); background:color-mix(in srgb, var(--accent) 9%, var(--bg-elevated)); box-shadow:0 0 0 1px var(--accent); }
.wz-chip-num { width:24px; height:24px; border-radius:50%; flex-shrink:0; display:flex; align-items:center; justify-content:center; font-size:0.75rem; font-weight:700; background:var(--card-border); color:var(--text); }
.wz-chip.active .wz-chip-num { background:var(--accent); color:var(--bg); }
.wz-chip.done .wz-chip-num { background:var(--owned); color:#06210f; }
.wz-chip-text { display:flex; flex-direction:column; line-height:1.15; }
.wz-chip-label { font-family:var(--serif); font-size:0.92rem; font-weight:600; }
.wz-chip-count { font-size:0.7rem; opacity:0.8; font-variant-numeric:tabular-nums; }
.wz-chip-bar { position:absolute; left:0; right:0; bottom:0; height:3px; background:var(--card-border); }
.wz-chip-bar span { display:block; height:100%; background:var(--accent); transition:width .2s ease; }
.wz-chip.done .wz-chip-bar span { background:var(--owned); }
.wz-intro { display:flex; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:6px; }
.wz-blurb { flex:1 1 280px; margin:0 !important; font-family:var(--serif); font-style:italic; font-size:1.02rem !important; color:var(--text) !important; opacity:0.85; }
.wz-count { font-size:0.8rem; display:flex; align-items:baseline; gap:10px; }
.wz-count-big { display:inline-flex; align-items:baseline; gap:5px; font-family:var(--serif); }
.wz-count-big b { font-size:1.9rem; line-height:1; font-weight:600; }
.wz-count-big span { font-size:0.95rem; color:var(--text-dim); }
.wz-count-note { max-width:220px; line-height:1.25; }
.wz-count.under { color:var(--text-dim); }
.wz-count.match { color:var(--owned); }
.wz-count.over { color:var(--gold); }
.wz-tools { display:flex; gap:6px; }
.wz-tip { margin:2px 0 8px; font-size:0.75rem; }
.wz-warn { margin:6px 0; padding:6px 10px; border-radius:8px; font-size:0.8rem; color:var(--gold); border:1px solid color-mix(in srgb, var(--gold) 45%, var(--card-border)); background:color-mix(in srgb, var(--gold) 8%, transparent); }
.wz-group-title { margin:20px 0 10px; padding-bottom:5px; border-bottom:1px solid var(--card-border); font-family:var(--serif); font-size:1.08rem; font-weight:600; color:var(--accent); letter-spacing:0.02em; }
.wz-sub { margin:18px 0 8px; font-family:var(--serif); font-style:italic; font-size:0.92rem; color:var(--text-dim); }
.wz-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(136px, 1fr)); gap:10px; }
.wz-tile { position:relative; border:2px solid transparent; border-radius:12px; padding:6px 6px 8px; cursor:pointer; background:transparent; transition:transform .15s ease, border-color .15s ease, box-shadow .15s ease, background .15s ease; }
.wz-tile .wz-img { filter:brightness(0.62); transition:filter .15s ease, box-shadow .15s ease; box-shadow:0 3px 10px rgba(0,0,0,0.4); }
.wz-tile .wz-name, .wz-tile .wz-reason { opacity:0.6; transition:opacity .15s ease; }
.wz-tile:hover { transform:translateY(-3px); background:var(--bg-elevated); }
.wz-tile:hover .wz-img, .wz-tile.selected .wz-img { filter:none; }
.wz-tile:hover .wz-name, .wz-tile:hover .wz-reason, .wz-tile.selected .wz-name, .wz-tile.selected .wz-reason { opacity:1; }
.wz-tile:hover .wz-img { box-shadow:0 12px 24px rgba(0,0,0,0.55); }
.wz-tile.selected { border-color:var(--owned); background:color-mix(in srgb, var(--owned) 8%, var(--bg-elevated)); box-shadow:0 0 0 1px var(--owned), 0 10px 26px -12px var(--owned); }
.wz-tile .wz-img { width:100%; height:auto; aspect-ratio:488 / 680; border-radius:4.75% / 3.4%; display:block; }
.wz-check { position:absolute; top:10px; left:10px; width:22px; height:22px; border-radius:50%; background:var(--owned); color:#06210f; font-weight:700; font-size:0.8rem; display:none; align-items:center; justify-content:center; z-index:2; }
.wz-tile.selected .wz-check { display:flex; }
.wz-avoid { position:absolute; top:8px; right:8px; width:22px; height:22px; border-radius:50%; border:1px solid var(--card-border); background:var(--bg-elevated); cursor:pointer; font-size:0.7rem; line-height:1; padding:0; display:none; z-index:2; }
.wz-tile:hover .wz-avoid { display:block; }
.wz-name { margin-top:7px; font-family:var(--serif); font-size:0.88rem; font-weight:600; line-height:1.2; }
.wz-gc { margin-left:5px; padding:0 4px; border-radius:4px; font-size:0.6rem; background:color-mix(in srgb, var(--accent) 22%, transparent); color:var(--accent); vertical-align:1px; }
.wz-reason { margin:2px 0 0; font-size:0.7rem; color:var(--text-dim); line-height:1.25; display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden; }
.wz-badge-row { margin-top:4px; }
.wz-loading { padding:30px 6px; margin:0; }
.wz-status { margin:0 !important; display:flex; align-items:center; gap:10px; }
.wz-deckbar { width:110px; height:6px; border-radius:3px; background:var(--card-border); overflow:hidden; flex-shrink:0; }
.wz-deckbar span { display:block; height:100%; border-radius:3px; background:var(--owned); transition:width .2s ease; }
.wz-deckbar.over span { background:var(--gold); }
.wz-over { color:var(--gold); }
/* Plain links inside the suggestions panel (the guided flow's "cards to
   pick up" list, Optimize's "(details)") had no color of their own, so they
   fell back to default browser blue -- close to unreadable on the dark
   theme. Same accent color .combo-item a already uses; the gold "Not owned"
   badge links keep their own styling. */
#suggestions-panel a:not(.unowned-badge) { color:var(--accent); }
.segmented { display:flex; border:1px solid var(--card-border); border-radius:8px; overflow:hidden; }
.segmented .seg-btn {
  border:none; background:var(--bg); color:var(--text-dim); padding:8px 14px;
  font-size:0.85rem; font-family:inherit; cursor:pointer;
}
.segmented .seg-btn:first-child { border-right:1px solid var(--card-border); }
.segmented .seg-btn.active { background:var(--gold); color:#241f00; font-weight:600; }
.analysis-heading { margin:16px 0 8px; font-size:0.85rem; }
.analysis-heading:first-child { margin-top:0; }
.analysis-stat-line { color:var(--text-dim); font-size:0.78rem; margin:0 0 8px; }
.curve-chart { display:flex; align-items:flex-end; gap:4px; height:90px; }
.curve-col { flex:1; display:flex; flex-direction:column; align-items:center; height:100%; }
.curve-bar-wrap { flex:1; width:100%; display:flex; flex-direction:column-reverse; align-items:stretch; min-height:0; }
.curve-bar { width:100%; }
.curve-bar.permanents { background:var(--series-a); }
.curve-bar.spells { background:var(--gold); }
.curve-label { font-size:0.68rem; color:var(--text-dim); margin-top:3px; }
.chart-legend { display:flex; gap:12px; font-size:0.72rem; color:var(--text-dim); margin:6px 0 8px; flex-wrap:wrap; }
.chart-legend .swatch { width:9px; height:9px; border-radius:2px; display:inline-block; margin-right:4px; }
.chart-legend .swatch.permanents { background:var(--series-a); }
.chart-legend .swatch.spells { background:var(--gold); }
.chart-legend .swatch.pips { background:var(--accent); }
.color-breakdown { display:flex; flex-direction:column; gap:6px; margin-bottom:8px; }
.color-row { display:flex; align-items:center; gap:8px; }
.color-row .mana-icon { width:16px; height:16px; flex-shrink:0; }
.color-bar-track { flex:1; height:7px; border-radius:4px; background:var(--card-border); overflow:hidden; }
.color-bar { height:100%; border-radius:4px; background:var(--accent); }
.shape-row { display:flex; align-items:center; gap:10px; margin-bottom:6px; font-size:0.82rem; }
.shape-row .shape-label { width:80px; flex-shrink:0; }
.shape-bar-track { flex:1; height:9px; border-radius:5px; background:var(--card-border); overflow:hidden; }
.shape-bar { height:100%; border-radius:5px; }
.shape-bar.under { background:var(--missing); }
.shape-bar.near { background:var(--owned); }
.shape-bar.over { background:var(--gold); }
.shape-row .shape-count { width:80px; text-align:right; flex-shrink:0; color:var(--text-dim); }
.sample-hand-cards { display:flex; flex-wrap:wrap; gap:6px; margin-top:10px; }
.sample-hand-thumb { width:64px; height:89px; border-radius:5px; object-fit:cover; background:var(--card-border); cursor:zoom-in; }
.hand-card { position:relative; display:inline-flex; line-height:0; }
.hand-star { position:absolute; top:3px; left:4px; z-index:3; color:var(--accent); font-size:0.85rem; line-height:1; text-shadow:0 0 3px #000, 0 0 6px #000; pointer-events:none; }
body.compact .builder-tile { padding:4px 10px; min-height:36px; align-items:center; }
body.compact .builder-tile .card-thumb { display:none; }
body.compact .builder-tile .meta { display:none; }
body.compact .builder-tile .name { margin-bottom:0; }
body.compact .builder-tile .name-text { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
body.compact .tile-corner-actions { align-self:center; align-items:center; gap:6px; }
body.compact .tile-icon-stack { flex-direction:row; align-items:center; gap:2px; }
body.compact .tile-icon-stack .tile-icon-btn { width:20px; height:20px; min-width:0; padding:0; font-size:0.72rem; line-height:1; }
body.compact .builder-tile { padding:2px 8px; min-height:0; gap:8px; }
body.compact .builder-tile .name { font-size:0.82rem; }
body.compact .builder-tile .warn, body.compact .builder-tile .edhrec-badge { display:none; }
body.compact .tile-corner-actions .mana-cost-pips img { width:13px; height:13px; }
body.compact .builder-tile .name { display:flex; align-items:center; flex-wrap:nowrap; gap:6px; min-width:0; }
body.compact .builder-tile .name .foil-tag { flex-shrink:0; margin-left:0; }
body.compact .collection-grid { grid-template-columns: repeat(auto-fill, minmax(min(340px, 100%), 1fr)); }
body.compact .deck-row .card-thumb { display:none; }
#deck-type-select { padding:8px 10px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.85rem; max-width:260px; }
.wz-types { display:grid; grid-template-columns:repeat(auto-fill, minmax(290px, 1fr)); gap:14px; margin-top:8px; }
.wz-type { position:relative; border:2px solid var(--card-border); border-radius:14px; padding:14px 14px 12px; cursor:pointer; background:var(--bg-elevated); opacity:0.82;
  transition:opacity .15s ease, border-color .15s ease, transform .15s ease, box-shadow .15s ease; }
.wz-type:hover { opacity:1; transform:translateY(-2px); border-color:color-mix(in srgb, var(--accent) 55%, var(--card-border)); }
.wz-type.selected { opacity:1; border-color:var(--accent); background:color-mix(in srgb, var(--accent) 7%, var(--bg-elevated)); box-shadow:0 0 0 1px var(--accent), 0 8px 24px -10px var(--accent); }
.wz-type-check { position:absolute; top:10px; right:10px; width:22px; height:22px; border-radius:50%; background:var(--accent); color:var(--bg); font-weight:700; font-size:0.8rem; display:none; align-items:center; justify-content:center; }
.wz-type.selected .wz-type-check { display:flex; }
.wz-type-head { display:flex; align-items:baseline; gap:8px; padding-right:26px; }
.wz-type-head b { font-family:var(--serif); font-size:1.15rem; font-weight:600; }
.wz-type-count { font-size:0.74rem; color:var(--text-dim); font-variant-numeric:tabular-nums; white-space:nowrap; }
.wz-type-tag { font-size:0.65rem; padding:0 7px; border-radius:999px; border:1px solid var(--accent); color:var(--accent); white-space:nowrap; }
.wz-type-share { display:flex; align-items:center; gap:10px; margin-top:6px; }
.wz-share-bar { flex:1; height:5px; border-radius:3px; background:var(--card-border); overflow:hidden; }
.wz-share-bar span { display:block; height:100%; border-radius:3px; background:var(--accent); }
.wz-fan { display:flex; justify-content:center; align-items:flex-end; height:104px; margin:14px 0 8px; padding-left:28px; overflow:visible; }
.wz-fan-card { width:60px; flex:0 0 60px; height:auto; aspect-ratio:488 / 680; margin-left:-28px; border-radius:4.75% / 3.4%; box-shadow:0 4px 12px rgba(0,0,0,0.55); background:var(--card-border);
  transform:rotate(var(--tilt, 0deg)) translateY(calc(var(--tilt, 0deg) * var(--tilt, 0deg) * 0.12)); transform-origin:bottom center; transition:transform .2s ease, margin .2s ease, filter .2s ease; }
.wz-fan-card.unowned { filter:brightness(0.62); }
.wz-fan-card:not(.unowned) { box-shadow:0 4px 12px rgba(0,0,0,0.55), 0 0 0 1.5px var(--owned); }
.wz-type:hover .wz-fan-card, .wz-type.selected .wz-fan-card { margin-left:-22px; }
.wz-type:hover .wz-fan-card:hover { transform:rotate(0deg) translateY(-12px) scale(1.18); z-index:30 !important; filter:none; }
.wz-type-own { font-size:0.74rem; color:var(--text-dim); text-align:center; }
.wz-type-own b { color:var(--owned); }
.wz-type-stats { margin-top:4px; font-size:0.72rem; color:var(--text-dim); text-align:center; }
@media (prefers-reduced-motion: reduce) { .wz-type, .wz-fan-card, .wz-tile, .wz-chip { transition:none; } .wz-tile:hover, .wz-chip:hover { transform:none; } }
.theme-picker { position:relative; }
.theme-picker input[type=text] { width:200px; margin:0; padding:8px 12px; font-size:0.85rem; }
.theme-dropdown {
  display:none; position:absolute; top:100%; left:0; margin-top:4px; width:240px; max-height:240px;
  overflow-y:auto; background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:8px;
  box-shadow:var(--shadow); z-index:30;
}
.theme-dropdown.show { display:block; }
.theme-dropdown-item { display:flex; justify-content:space-between; gap:8px; padding:7px 12px; font-size:0.82rem; cursor:pointer; }
.theme-dropdown-item:hover, .theme-dropdown-item.active { background:var(--bg); }
.theme-dropdown-item .count { color:var(--text-dim); font-size:0.72rem; flex-shrink:0; }
.theme-dropdown-clear { color:var(--text-dim); border-bottom:1px solid var(--card-border); }
.theme-dropdown-empty { padding:8px 12px; font-size:0.78rem; color:var(--text-dim); }
.mix-targets-field { border:1px solid var(--card-border); border-radius:8px; padding:2px 12px; }
.mix-targets-field summary { cursor:pointer; padding:6px 10px; font-size:0.85rem; color:var(--text-dim); white-space:nowrap; }
.mix-targets-field[open] { position:relative; z-index:5; }
.mix-targets-grid { display:flex; gap:16px; flex-wrap:wrap; align-items:flex-end; padding:2px 0 12px; }
/* The Auto explanation is a long sentence; width:0 + min-width:100% lets it wrap to the
   width the numbers already need instead of stretching the whole panel to fit it. */
#mix-auto-explain { flex:0 0 100%; width:0; min-width:100%; line-height:1.4; }
.edhrec-warning { color:var(--missing); font-size:0.78rem; line-height:1.35; max-width:420px; }
.edhrec-banner { margin:0 0 8px; padding:7px 10px; border-radius:8px; border:1px solid color-mix(in srgb, var(--missing) 55%, var(--card-border));
  background:color-mix(in srgb, var(--missing) 10%, transparent); color:var(--text); font-size:0.8rem; line-height:1.4; }
#fast-tip { position:fixed; z-index:500; display:none; max-width:340px; width:max-content; padding:7px 10px; border-radius:8px;
  background:var(--bg-elevated); border:1px solid var(--card-border); color:var(--text); font-size:0.78rem; line-height:1.4;
  box-shadow:var(--shadow); pointer-events:none; }
.kv { border-bottom:1px dotted var(--text-dim); cursor:help; }
.mix-targets-grid label { display:flex; flex-direction:column; gap:3px; font-size:0.78rem; color:var(--text-dim); }
.mix-targets-grid select { padding:6px 8px; border-radius:6px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.85rem; margin:0; }
/* "label": their own boxes only. The Price limit's boxes use this grid too, and keep the shared price box's width. */
.mix-targets-grid label input[type=number] {
  width:60px; padding:6px 8px; border-radius:6px; border:1px solid var(--card-border);
  background:var(--bg); color:var(--text); font-size:0.85rem; margin:0;
}
.mix-targets-grid label.exact-color-toggle { flex-direction:row; align-items:center; padding-bottom:8px; }
.pl-about { flex:0 0 100%; width:0; min-width:100%; margin:0; line-height:1.4; }
.own-price { margin-left:6px; color:var(--text-dim); font-size:0.75rem; white-space:nowrap; }
.wz-badge-row .own-price { margin-left:0; }
.price-note { margin:0 0 8px; }
.price-note.over, .wz-price.over { color:var(--missing); }
.set-selection-field { position:relative; }
.set-selection-popup {
  /* Select All/Clear All and Cancel/OK are pinned outside the scrolling
     list (flex column, only .set-selection-list scrolls) so they're
     always reachable without scrolling through however many sets are in
     the list first -- OK/Cancel especially shouldn't require hunting for. */
  display:none; position:absolute; top:100%; left:0; margin-top:4px; width:300px; max-height:340px;
  background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:8px;
  box-shadow:var(--shadow); z-index:30; padding:8px; flex-direction:column;
}
.set-selection-popup.show { display:flex; }
.set-selection-list { flex:1; min-height:0; overflow-y:auto; display:flex; flex-direction:column; gap:2px; margin:6px 0; }
.set-selection-list label { display:flex; align-items:center; gap:6px; font-size:0.82rem; padding:3px 4px; border-radius:4px; cursor:pointer; }
.set-selection-list label:hover { background:var(--bg); }
.set-selection-list input { margin:0; cursor:pointer; }
.set-selection-quick { display:flex; gap:8px; flex-shrink:0; }
.set-selection-quick .btn { flex:1; }
.set-selection-quick .btn, .set-selection-actions .btn { white-space:nowrap; padding-left:8px; padding-right:8px; }
.set-selection-actions { display:flex; gap:8px; padding-top:6px; border-top:1px solid var(--card-border); flex-shrink:0; }
.set-selection-actions .btn { flex:1; }
.bv-badge {
  display:inline-flex; align-items:center; gap:4px; padding:4px 10px; margin:0 6px 6px 0;
  border-radius:999px; background:var(--bg); border:1px solid var(--card-border);
  font-size:0.78rem; color:var(--text); position:relative; cursor:help;
}
.combo-pill {
  display:inline-block; padding:1px 8px; margin-left:6px; border-radius:999px;
  background:color-mix(in srgb, var(--accent) 15%, transparent);
  border:1px solid color-mix(in srgb, var(--accent) 45%, var(--card-border));
  color:var(--accent); font-size:0.78rem; font-weight:600; vertical-align:1px;
}
.bv-badge b { font-weight:600; }
.bv-badge.warn { border-color:color-mix(in srgb, var(--missing) 45%, var(--card-border)); color:var(--missing); }
.bv-badge.good { border-color:color-mix(in srgb, var(--owned) 45%, var(--card-border)); color:var(--owned); }
.bv-badge.highlight { border-color:color-mix(in srgb, var(--gold) 45%, var(--card-border)); color:var(--gold); }
.bv-badge .tooltip-popup {
  /* Opens downward, not upward -- these badges sit right at the top of
     the Analyze modal's scrollable body, and .modal-body's overflow-y:auto
     makes the X axis clip too (an element with only one non-visible
     overflow axis gets the other computed as auto as well), so an upward
     popup got clipped by the modal header above it. Horizontal position
     is NOT solved with a fixed CSS anchor (left:0 clips at the modal's
     right edge for a late badge, centering clips at the left edge for the
     first badge) -- JS clamps the actual left offset per badge on hover
     instead, see positionBadgeTooltip below; this left:0 is just the
     unshifted baseline it measures from.
  */
  display:none; position:absolute; top:100%; left:0; margin-top:6px;
  background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:8px;
  padding:8px 10px; font-size:0.78rem; font-weight:400; color:var(--text); white-space:normal;
  width:max-content; max-width:220px; box-shadow:var(--shadow); z-index:20;
}
.modal-overlay {
  display:none; position:fixed; inset:0; background:rgba(0,0,0,0.6);
  z-index:200; align-items:center; justify-content:center; padding:20px;
}
.modal-overlay.show { display:flex; }
.modal-box {
  background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px;
  width:100%; max-width:640px; max-height:85vh; display:flex; flex-direction:column; overflow:hidden;
}
.modal-header { display:flex; align-items:center; justify-content:space-between; padding:14px 18px; border-bottom:1px solid var(--card-border); flex-shrink:0; }
.modal-header h3 { margin:0; font-family:var(--serif); font-size:1.15rem; font-weight:600; letter-spacing:0.01em; }
.modal-close { background:none; border:none; color:var(--text-dim); font-size:1.4rem; line-height:1; cursor:pointer; padding:2px 6px; }
.modal-close:hover { color:var(--text); }
.modal-body { padding:16px 18px; overflow-y:auto; flex:1; }
/* Analyze loads in stages (combos, then the simulations); the page is dimmed under a sticky status pill until all are in. */
#analyze-busy { display:none; position:sticky; top:-16px; z-index:6; align-items:center; justify-content:center; gap:10px;
  margin:-16px -18px 14px; padding:10px 14px; background:var(--bg-elevated); border-bottom:1px solid var(--card-border);
  box-shadow:var(--shadow); font-size:0.82rem; color:var(--text); }
.modal-body.analyzing #analyze-busy { display:flex; }
.modal-body.analyzing > :not(#analyze-busy) { opacity:0.4; pointer-events:none; transition:opacity .2s; }
.analyze-spinner { width:15px; height:15px; border-radius:50%; border:2px solid var(--card-border); border-top-color:var(--accent);
  animation:analyze-spin .8s linear infinite; flex:0 0 auto; }
@keyframes analyze-spin { to { transform:rotate(360deg); } }
.modal-footer { padding:12px 18px; border-top:1px solid var(--card-border); display:flex; justify-content:flex-end; flex-shrink:0; }
.rule0-list { margin:0 0 4px; padding-left:20px; font-size:0.85rem; color:var(--text); }
.rule0-list li { margin-bottom:5px; }
.combo-group { margin-bottom:10px; }
.combo-group h5 { margin:0 0 6px; font-size:0.75rem; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.03em; }
.combo-item { border:1px solid var(--card-border); border-radius:8px; padding:8px 10px; margin-bottom:6px; font-size:0.82rem; }
.combo-item .combo-uses { font-weight:600; }
.combo-item .combo-arrow { color:var(--text-dim); margin:0 6px; }
.combo-item .combo-missing { color:var(--missing); font-size:0.78rem; margin-top:2px; }
.combo-item a { color:var(--accent); }
#battle-card { display:none; }
@media (max-width: 900px) { .builder-layout { grid-template-columns: minmax(0, 1fr); } .deck-panel { position:relative; } }   /* (minmax(0, ...), not 1fr: a plain 1fr grows to its widest child and pushed the page wider than a phone) */
/* One column, so the page itself scrolls: the card list, the deck list and the suggestions are not boxes of their own to get caught in
   (a swipe that starts on one scrolls that box, not the page, which felt broken on a phone). */
@media (max-width: 900px) { .collection-grid, #deck-list, #suggestions-panel { max-height:none; overflow-y:visible; padding-right:0; } }
@media print {
  body * { visibility:hidden; }
  body::before, body::after { display:none !important; }
  #battle-card, #battle-card * { visibility:visible; }
  #battle-card.printing {
    display:block; position:absolute; top:0; left:0; width:100%;
    font-family: system-ui, sans-serif; color:#111; background:#fff; padding:24px;
  }
  #battle-card h1 { margin:0 0 4px; font-size:1.4rem; }
  #battle-card .bc-sub { color:#555; font-size:0.9rem; margin-bottom:14px; }
  #battle-card h2 { font-size:0.95rem; margin:16px 0 6px; border-bottom:1px solid #ccc; padding-bottom:3px; }
  #battle-card ul { margin:0; padding-left:20px; font-size:0.85rem; }
  #battle-card li { margin-bottom:4px; }
  #battle-card .bc-combo { font-size:0.82rem; margin-bottom:5px; }
  #battle-card .bc-badges span { display:inline-block; border:1px solid #999; border-radius:999px; padding:2px 9px; margin:0 6px 6px 0; font-size:0.78rem; }
  #battle-card .combo-pill { border:1px solid #999; background:none; color:#111; }
}
/* ---- Card images that pop: bigger thumbs with depth, a gallery view, color pips, a brewing animation ---- */
body:not(.compact) .builder-tile { grid-template-columns:62px minmax(0,1fr) auto; }
body:not(.compact) .builder-tile .card-thumb { width:62px; height:86px; border-radius:4.75% / 3.4%; box-shadow:0 3px 10px rgba(0,0,0,0.45); transition:transform .18s ease, box-shadow .18s ease; }
body:not(.compact) .builder-tile:hover .card-thumb { transform:translateY(-2px) scale(1.06); box-shadow:0 10px 20px rgba(0,0,0,0.55), 0 0 0 1px color-mix(in srgb, var(--identity-glow, var(--gold)) 60%, transparent); }
#view-density-toggle { display:inline-flex; align-items:center; justify-content:center; }
#view-density-toggle svg { display:none; }
#view-density-toggle[data-mode="cards"] .icon-grid, #view-density-toggle[data-mode="gallery"] .icon-gallery, #view-density-toggle[data-mode="compact"] .icon-list { display:block; }
body.gallery .collection-grid { grid-template-columns:repeat(auto-fill, minmax(150px, 1fr)); gap:18px 14px; padding:10px 8px 10px 4px; }
body.gallery .builder-tile { display:block; padding:0; background:none; border:none; box-shadow:none; border-radius:0; }
body.gallery .builder-tile:hover { border:none; box-shadow:none; }
body.gallery .builder-tile .thumb-wrap { display:block; width:100%; }
body.gallery .builder-tile .card-thumb { display:block; width:100%; height:auto; aspect-ratio:488 / 680; border-radius:4.75% / 3.4%; box-shadow:0 4px 12px rgba(0,0,0,0.5); }
body.gallery .builder-tile:hover .card-thumb { transform:translateY(-4px) scale(1.04); box-shadow:0 14px 26px rgba(0,0,0,0.55), 0 0 0 2px var(--identity-glow, var(--gold)); }
body.gallery .builder-tile .tile-body { position:absolute; left:0; right:0; bottom:0; padding:34px 9px 9px; border-radius:0 0 5% 5% / 0 0 3.6% 3.6%; background:linear-gradient(transparent, rgba(0,0,0,0.9)); color:#fff; opacity:0; transition:opacity .15s ease; pointer-events:none; }
body.gallery .builder-tile:hover .tile-body { opacity:1; transform:translateY(-4px) scale(1.04); transform-origin:bottom center; transition:opacity .15s ease, transform .18s ease; }
body.gallery .builder-tile .tile-body .name { font-size:0.8rem; }
body.gallery .builder-tile .tile-body .meta { color:#d8d0c0; font-size:0.68rem; }
body.gallery .tile-corner-actions { display:flex; position:absolute; top:6px; right:6px; flex-direction:column; gap:4px; opacity:0; transition:opacity .15s ease; z-index:2; }
body.gallery .builder-tile:hover .tile-corner-actions, body.gallery .builder-tile:focus-within .tile-corner-actions { opacity:1; }
body.gallery .tile-corner-actions .mana-cost-pips { display:none; }
body.gallery .tile-icon-btn { background:rgba(20,17,15,0.88); color:#fff; }
body.gallery .builder-tile.in-deck::after { content:"\2713"; position:absolute; top:6px; left:6px; width:22px; height:22px; border-radius:50%; background:var(--owned); color:#06210f; font-weight:700; font-size:0.8rem; display:flex; align-items:center; justify-content:center; box-shadow:0 2px 6px rgba(0,0,0,0.5); pointer-events:none; }
.btn.busy { pointer-events:none; opacity:.85; }
#save-btn.dirty::before { content:''; display:inline-block; width:8px; height:8px; margin-right:8px; border-radius:50%; background:currentColor; vertical-align:1px; animation:save-pulse 1.6s ease-in-out infinite; }
@keyframes save-pulse { 0%, 100% { opacity:1; } 50% { opacity:.3; } }
@media (prefers-reduced-motion: reduce) { #save-btn.dirty::before { animation:none; } }
.btn.busy::before { content:''; display:inline-block; width:0.8em; height:0.8em; margin-right:7px; vertical-align:-1px; border:2px solid currentColor; border-right-color:transparent; border-radius:50%; animation:btn-spin .7s linear infinite; }
@keyframes btn-spin { to { transform:rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .btn.busy::before { animation-duration:2s; } }
.brewing { display:flex; flex-direction:column; align-items:center; gap:12px; padding:34px 6px; color:var(--text-dim); font-size:0.85rem; text-align:center; }
@media (prefers-reduced-motion: reduce) { .builder-tile .card-thumb { transition:none; } }
.btn:active:not(:disabled) { transform:translateY(1px); }
.btn.ghost:hover { background:color-mix(in srgb, var(--accent) 9%, transparent); }
/* ---- Analyze modal: wide, two-column panels under a commander banner ---- */
#analyze-modal .modal-box { max-width:min(1240px, 96vw); max-height:92vh; }
#analyze-modal .modal-body { padding:16px 20px 20px; }
/* The art is drawn at a fixed zoom (about a third of the picture tall, like the builder's own banner) on the right, not stretched across the whole width, so a wide modal does not magnify a thin strip of it. */
.an-hero { position:relative; overflow:hidden; border-radius:12px; border:1px solid var(--card-border); min-height:96px; margin-bottom:12px; background:var(--bg) var(--hero-art, none) no-repeat right 22% / auto 310%; }
.an-hero:empty { display:none; }
.an-hero::before { content:""; position:absolute; inset:0; background:linear-gradient(90deg, color-mix(in srgb, var(--bg) 94%, transparent) calc(100% - 560px), color-mix(in srgb, var(--bg) 25%, transparent)); }
.an-hero > * { position:relative; }
.an-hero-text { padding:16px 18px; }
.an-hero-label { font-size:0.66rem; text-transform:uppercase; letter-spacing:0.12em; color:var(--accent); }
.an-hero-name { font-family:var(--serif); font-size:1.7rem; font-weight:600; line-height:1.1; margin:3px 0 8px; }
.an-hero .mana-icon { width:20px; height:20px; }
.an-hero-stripe { position:absolute; left:0; right:0; bottom:0; height:4px; display:flex; }
.an-hero-stripe span { flex:1; }
#analyze-badges { margin-bottom:14px; }
.an-panel { background:var(--card-bg); border:1px solid var(--card-border); border-radius:12px; padding:14px 16px 16px; margin-bottom:16px; }
.an-panel:has(> h4[style*="none"]) { display:none; }
.duel-controls { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
.duel-controls select, .duel-controls input, .duel-controls .btn { height:36px; box-sizing:border-box; }
.duel-controls .btn { padding-top:0; padding-bottom:0; }
.deck-actions .btn { height:38px; box-sizing:border-box; padding-top:0; padding-bottom:0; display:inline-flex; align-items:center; justify-content:center; }
#duel-result { margin-top:10px; }
#duel-result > .hint:first-child { margin-top:0; }
#duel-progress-label { margin:8px 0 0; }
.duel-controls select, .duel-controls input { flex:1 1 180px; min-width:0; margin:0; padding:8px 10px; border-radius:8px; border:1px solid var(--card-border); background:var(--bg); color:var(--text); font-size:0.85rem; }
.an-panel > h4.analysis-heading, .an-panel > h4.analysis-heading:first-child { margin:0 0 12px; padding-bottom:7px; border-bottom:1px solid var(--card-border); font-family:var(--serif); font-size:1.1rem; font-weight:600; color:var(--accent); letter-spacing:0.01em; }
.an-grid { columns:2 440px; column-gap:16px; }
.an-grid > .an-panel { break-inside:avoid; }
#analyze-modal #pitch-block { display:grid !important; grid-template-columns:1fr 1fr; gap:4px 20px; align-items:start; }
#analyze-modal #pitch-block > :nth-child(-n+3) { grid-column:1; }
#analyze-modal #pitch-block > :nth-child(n+4) { grid-column:2; }
#analyze-modal #pitch-block > :nth-child(1), #analyze-modal #pitch-block > :nth-child(4) { grid-row:1; margin-top:0 !important; }
#analyze-modal #pitch-block > :nth-child(2), #analyze-modal #pitch-block > :nth-child(5) { grid-row:2; }
#analyze-modal #pitch-block > :nth-child(3) { grid-row:3; }
#analyze-modal #rule0-list { columns:2 340px; column-gap:24px; margin-top:6px; }
#analyze-modal #rule0-list li { break-inside:avoid; }
@media (max-width: 900px) { .an-grid { columns:1; } #analyze-modal #pitch-block { display:block !important; } }
.stat-tiles { display:grid; grid-template-columns:repeat(auto-fit, minmax(132px, 1fr)); gap:10px; margin:0 0 14px; }
.stat-tile { background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:10px; padding:10px 12px 11px; min-width:0; container-type:inline-size; }
/* sized from its tile, as on Collection, so a figure never runs out of the box */
.stat-value { font-family:var(--serif); font-size:clamp(1.2rem, 17cqi, 1.9rem); white-space:nowrap; font-weight:600; line-height:1.05; color:var(--accent); font-variant-numeric:tabular-nums; }
.stat-tile.good .stat-value, .stat-colors b.good { color:var(--owned); }
.stat-tile.ok .stat-value, .stat-colors b.ok { color:var(--gold); }
.stat-tile.bad .stat-value, .stat-colors b.bad { color:var(--missing); }
.stat-label { margin-top:5px; font-size:0.7rem; text-transform:uppercase; letter-spacing:0.07em; color:var(--text-dim); }
.stat-sub { margin-top:2px; font-size:0.72rem; color:var(--text-dim); line-height:1.3; }
.stat-colors { display:flex; flex-wrap:wrap; gap:6px 12px; margin-top:4px; }
.stat-color { display:inline-flex; align-items:center; gap:5px; }
.stat-color .mana-icon { width:18px; height:18px; }
.stat-color b { font-family:var(--serif); font-size:1.05rem; font-weight:600; }
.stat-tile.span2 { grid-column:span 2; }
/* ---- Tag search and the "works with" window ---- */
.tag-search input[type=text] { width:230px; }
.tag-chips { display:inline-flex; flex-wrap:wrap; gap:5px; align-items:center; }
.tag-chip { display:inline-block; max-width:100%; padding:1px 8px; border-radius:999px; border:1px solid var(--card-border); background:transparent; color:var(--text-dim); font-family:inherit; font-size:0.68rem; line-height:1.5; cursor:pointer; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.tag-chip:hover { color:var(--accent); border-color:var(--accent); }
.tag-chip.on { color:var(--accent); border-color:var(--accent); background:color-mix(in srgb, var(--accent) 12%, transparent); }
.tag-chip.static { cursor:default; }
.tag-chip.static:hover { color:var(--text-dim); border-color:var(--card-border); }
.tile-tags { display:flex; flex-wrap:wrap; gap:4px; margin-top:5px; }
body.compact .tile-tags, body.gallery .tile-tags { display:none; }
.syn-btn { font-size:0.7rem; }
.syn-box { max-width:min(1180px, 96vw); height:min(90vh, 900px); max-height:none; }
.syn-source { margin:0 0 6px; }
.syn-source-name { font-family:var(--serif); font-size:1.5rem; font-weight:600; }
.syn-source-tags { display:flex; flex-wrap:wrap; gap:5px; margin-top:6px; }
.syn-count { font-family:inherit; font-size:0.74rem; font-weight:400; color:var(--text-dim); margin-left:8px; }
.syn-why { margin:0 0 10px; }
.syn-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(140px, 1fr)); gap:14px; margin-bottom:8px; }
.syn-tile { display:flex; flex-direction:column; gap:4px; padding:6px 6px 9px; border:2px solid transparent; border-radius:12px; transition:transform .15s ease, background .15s ease, border-color .15s ease; }
.syn-tile:hover { transform:translateY(-3px); background:var(--bg-elevated); }
.syn-tile.in-deck { border-color:var(--owned); background:color-mix(in srgb, var(--owned) 7%, var(--bg-elevated)); }
.syn-tile .syn-img { width:100%; height:auto; aspect-ratio:488 / 680; border-radius:4.75% / 3.4%; box-shadow:0 3px 10px rgba(0,0,0,0.45); display:block; }
.syn-name { font-family:var(--serif); font-size:0.88rem; font-weight:600; line-height:1.2; margin-top:4px; }
.syn-reason { font-size:0.68rem; color:var(--text-dim); line-height:1.3; flex:1; }
.syn-add { margin-top:3px; }
.tag-btn { font-size:0.72rem; }
.tag-btn.on { color:var(--accent); border-color:var(--accent); background:color-mix(in srgb, var(--accent) 14%, transparent); }
.tag-pill { padding:0 8px; border-radius:999px; border:1px solid var(--card-border); background:transparent; color:var(--text-dim); font-family:inherit; font-size:0.68rem; line-height:1.6; cursor:pointer; white-space:nowrap; }
.tag-pill:hover, .tag-pill.on { color:var(--accent); border-color:var(--accent); }
.tag-pill.on { background:color-mix(in srgb, var(--accent) 12%, transparent); }
.tag-popover { display:none; overflow-y:auto; position:fixed; z-index:280; width:340px; max-width:calc(100vw - 16px); padding:10px 12px 12px; background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:12px; box-shadow:var(--shadow); }
.tag-popover.show { display:block; }
.tag-popover h5 { margin:0 0 8px; font-family:var(--serif); font-size:0.95rem; font-weight:600; }
.tag-popover-chips { display:flex; flex-wrap:wrap; gap:5px; }
.tag-count { opacity:0.65; font-variant-numeric:tabular-nums; margin-left:2px; }
.complete-badge { display:flex; flex-direction:column; align-items:flex-start; gap:1px; margin-top:5px; font-size:0.72rem; color:var(--text-dim); }
.complete-badge .cb-main { display:inline-flex; align-items:center; gap:7px; }
.complete-badge .cb-detail { opacity:0.85; }
.complete-badge b { font-family:var(--serif); font-size:0.95rem; }
.complete-badge .cb-track { width:54px; height:5px; border-radius:3px; background:var(--card-border); overflow:hidden; flex-shrink:0; }
.complete-badge .cb-track span { display:block; height:100%; border-radius:3px; background:var(--text-dim); }
.complete-badge.good b { color:var(--owned); } .complete-badge.good .cb-track span { background:var(--owned); }
.complete-badge.ok b { color:var(--gold); } .complete-badge.ok .cb-track span { background:var(--gold); }
.complete-badge.bad b { color:var(--missing); } .complete-badge.bad .cb-track span { background:var(--missing); }
.complete-badge.none { font-style:italic; }
body.compact .complete-badge { display:none; }
.thumb-col { grid-area:thumb; display:flex; flex-direction:column; align-items:center; gap:3px; }
.pct-chip { font-family:var(--serif); font-size:0.9rem; font-weight:600; line-height:1; cursor:help; }
.pct-chip.good { color:var(--owned); } .pct-chip.ok { color:var(--gold); } .pct-chip.bad { color:var(--missing); }
.pct-chip.none { font-size:0.7rem; font-weight:400; color:var(--text-dim); }
body.compact .pct-chip { display:none; }
body.gallery .thumb-col { position:relative; display:block; }
body.gallery .pct-chip { position:absolute; bottom:6px; left:6px; z-index:3; padding:3px 7px; border-radius:999px; background:rgba(20,17,15,0.86); font-size:0.78rem; }
body.gallery .builder-tile:has(.pct-chip) .tile-body { padding-bottom:38px; }
body.gallery .builder-tile:hover .thumb-col { transform:translateY(-4px) scale(1.04); transition:transform .18s ease; }
body.gallery .builder-tile:hover .thumb-col .card-thumb { transform:none; }
.builder-tile > .ci-stripe, .builder-tile.foil > .ci-stripe { position:absolute; left:0; top:0; bottom:0; width:4px; border-radius:10px 0 0 10px; pointer-events:none; opacity:0.9; z-index:1; }
body.gallery .builder-tile > .ci-stripe { display:none; }
.view-menu { position:relative; display:inline-flex; }
.view-list { display:none; position:absolute; right:0; top:calc(100% + 6px); z-index:70; min-width:230px; flex-direction:column; gap:2px; padding:6px;
  background:var(--bg-elevated); border:1px solid var(--card-border); border-radius:10px; box-shadow:var(--shadow); }
.view-menu.open .view-list { display:flex; }
.view-menu.open #view-density-toggle { color:var(--accent); border-color:var(--accent); }
.view-opt { display:flex; align-items:center; gap:10px; width:100%; padding:8px 10px; border:none; border-radius:8px; background:transparent; color:var(--text); font:inherit; font-size:0.88rem; text-align:left; cursor:pointer; }
.view-opt svg { flex-shrink:0; }
.view-opt .vo-hint { margin-left:auto; font-size:0.72rem; color:var(--text-dim); }
.view-opt:hover { background:var(--card-bg); }
.view-opt.active { color:var(--accent); background:color-mix(in srgb, var(--accent) 12%, transparent); font-weight:600; }
.sort-field { display:inline-flex; align-items:center; gap:6px; }
.sort-dir { width:38px; padding:0; justify-content:center; font-size:1.05rem; }
.art-by { margin:0 0 2px; font-size:0.74rem; color:var(--text-dim); }
body.compact .art-by, body.gallery .art-by { display:none; }
.flavor-name { margin:0 0 2px; font-size:0.74rem; font-style:italic; color:var(--accent); }
body.compact .flavor-name, body.gallery .flavor-name { display:none; }
"""

COLOR_LABELS = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green"}

# Wizards' own guild/shard/wedge flavor names for 2- and 3-color
# combinations, plus the community-standard "Nephilim" names for the
# 4-color combos (from the Time Spiral Nephilim cycle, reused ever since
# as the accepted shorthand -- e.g. by Scryfall's own color-combination
# search terms). Letter order in each tuple matches each name's
# conventional spoken order (not always WUBRG order), same as
# https://boardgames.stackexchange.com/questions/11550. Filtering by one
# of these is a subset match against a card's color identity (same
# "legal to include" rule the Suggest engine already uses for a
# commander's color identity) -- so e.g. "Sultai" also surfaces mono-
# black/blue/green and colorless cards, not just true 3-color ones.
COLOR_FAMILIES = {
    "Two-Color (Guilds)": [
        ("WU", "Azorius"), ("UB", "Dimir"), ("BR", "Rakdos"), ("RG", "Gruul"), ("GW", "Selesnya"),
        ("WB", "Orzhov"), ("UR", "Izzet"), ("BG", "Golgari"), ("RW", "Boros"), ("GU", "Simic"),
    ],
    "Three-Color (Shards)": [
        ("GWU", "Bant"), ("WUB", "Esper"), ("UBR", "Grixis"), ("BRG", "Jund"), ("RGW", "Naya"),
    ],
    "Three-Color (Wedges)": [
        ("WBG", "Abzan"), ("URW", "Jeskai"), ("BGU", "Sultai"), ("RWB", "Mardu"), ("GUR", "Temur"),
    ],
    "Four-Color": [
        ("WUBR", "Yore-Tiller"), ("UBRG", "Glint-Eye"), ("WBRG", "Dune-Brood"),
        ("WURG", "Ink-Treader"), ("WUBG", "Witch-Maw"),
    ],
    "Five-Color": [
        ("WUBRG", "Five-Color"),
    ],
}


def _recategorized(cards: list | None) -> list:
    """Saved cards with their type group worked out again: a brew keeps the group it was saved with, and the builder's
    land count and curve read it (Urza's Saga was saved as an enchantment before lands came first)."""
    return [{**c, "category": categorize(c["type_line"])} if c.get("type_line") else c for c in cards or []]


# What the Deck Builder's card pictures tell the lightbox (see thumb_lightbox.py): each picture carries its card's name and type line.
BUILDER_LIGHTBOX_JS = r"""// ---- what the builder's card pictures tell the lightbox ----
function lbThumbInfo(img) {
  return { name: img.dataset.name || '', id: thumbId(img), layout: img.dataset.backFull ? 'transform' : '', type_line: img.dataset.type || '',
           ownedQty: 0, offer: null, face: img.dataset.showingBack === '1' ? 'back' : 'front' };
}
function lbScope(img) {     // the cards of the list this picture is in, in the order shown
  const list = img.closest('#collection-grid, #deck-list, #suggestions-panel, .swap-col, #sample-hand-cards');
  return list ? [...list.querySelectorAll('img.card-thumb')] : [img];
}
// not the guided wizard, where a click on a picture selects the card
function lbClickable(img) { return !!img.closest('.builder-tile, .deck-row, .commander-slot, #suggestions-panel, #swap-modal, #sample-hand-cards'); }
"""


RANDOM_COMMANDER_JS = r"""// ---- roll the dice for a commander: the card lightbox on a random one you own, with "make it mine" and "roll again" ----
let rcCard = null, rcBag = [];     // the bag holds the names not rolled yet, so none repeats until every one has come up
const rcActions = Object.assign(document.createElement('div'), { className: 'rc-actions' });
rcActions.innerHTML = '<button type="button" class="btn" id="rc-take">Make this my commander</button>'
  + '<button type="button" class="btn ghost" id="rc-roll" title="Another random commander"><span class="rc-die">&#127922;</span> Roll again</button>';
// The buttons go UNDER the card's box, not in it: the tilt is worked out from that box, and pointing at a button must not move the card.
// (The wrapper takes no part in the layout for an ordinary card.)
const rcCol = Object.assign(document.createElement('div'), { className: 'rc-col' });
const rcArt = brEl('br-lb').querySelector('.br-lb-art');
rcArt.before(rcCol);
rcCol.append(rcArt, rcActions);
const rcPool = () => collection.filter((c) => isCommanderEligible(c) && c.scryfall_id && legalityFor(c) !== 'Banned'
  && !(brew.commander && brew.commander.name === c.name));
// The roll: other commanders flick past on top of the card, fast and then slowing, before the one that was drawn lands.
const rcShuffle = Object.assign(document.createElement('div'), { className: 'rc-shuffle' });
rcShuffle.innerHTML = '<span aria-hidden="true">&#127922;</span><img alt="">';
brEl('br-tilt').appendChild(rcShuffle);
const RC_STEPS = [70, 70, 70, 75, 80, 90, 100, 115, 135, 160, 200, 260];     // ms each card shows: slowing to a stop
let rcTimer = 0, rcSpin = 0, rcNextFaces = [], rcAhead = 0;
const rcReady = (i) => i.complete && i.naturalWidth > 0;
function rcFaces(pool, not) {     // a handful of other commanders to flick past, fetched ahead
  const others = pool.filter((c) => c.name !== not), out = [];
  while (out.length < 12 && others.length) out.push(others.splice(Math.floor(Math.random() * others.length), 1)[0]);
  return out.map((c) => { const i = new Image(); i.src = scryfallImg(c.scryfall_id, 'normal'); return i; });
}
function rcStop() {
  clearTimeout(rcTimer);
  rcSpin++;
  brEl('br-lb').classList.remove('rc-rolling');
  rcActions.querySelectorAll('button').forEach((b) => { b.disabled = false; });
}
function rcTumble(faces, land) {
  const spin = ++rcSpin, img = rcShuffle.querySelector('img'), began = performance.now();
  img.removeAttribute('src');
  let step = 0, at = 0;
  const tick = () => {
    if (spin !== rcSpin) return;                 // closed, or rolled again
    const ready = faces.filter(rcReady);
    // a moment for the first pictures to arrive (the card back shows meanwhile), but never a long wait
    if (!step && ready.length < 4 && performance.now() - began < 600) { rcTimer = setTimeout(tick, 60); return; }
    if (step >= RC_STEPS.length) { land(); return; }
    if (ready.length) img.src = ready[at++ % ready.length].src;
    const wild = 1 - step / RC_STEPS.length;     // the wobble dies down as it slows
    const jig = (n) => (Math.random() - 0.5) * n * wild;
    rcShuffle.style.transform = 'translate(' + jig(30) + 'px,' + jig(22) + 'px) rotate(' + jig(16) + 'deg)';
    rcTimer = setTimeout(tick, RC_STEPS[step++]);
  };
  tick();
}
// The first open is just the card; once it has landed, the panel opens out around it.
function rcExpand() {
  const box = brEl('br-lb'), panel = box.querySelector('.br-lb-panel');
  const was = rcCol.getBoundingClientRect();
  box.classList.remove('rc-solo');
  const p = panel.getBoundingClientRect(), now = rcCol.getBoundingClientRect(), pad = getComputedStyle(panel);
  const cut = (n, side) => Math.max(0, n - parseFloat(pad['padding' + side])) + 'px';
  panel.animate([     // from a frame just round the card, where the card already is, out to the full panel
    { transform: 'translate(' + (was.left - now.left) + 'px,' + (was.top - now.top) + 'px)',
      clipPath: 'inset(' + cut(now.top - p.top, 'Top') + ' ' + cut(p.right - now.right, 'Right') + ' ' + cut(p.bottom - now.bottom, 'Bottom') + ' ' + cut(now.left - p.left, 'Left') + ' round 16px)' },
    { transform: 'none', clipPath: 'inset(0px 0px 0px 0px round 16px)' }
  ], { duration: 450, easing: 'cubic-bezier(.22,.8,.3,1)' });
  [brEl('br-lb-info'), rcActions, brEl('br-lb-close')].forEach((el) => el.animate([{ opacity: 0 }, { opacity: 0, offset: .35 }, { opacity: 1 }], { duration: 550 }));
}
// ...and not before there is something to put in it: your printings, their prices and the price chart.
function rcExpandWhenReady(collectionRead) {
  const spin = rcSpin, landed = performance.now();
  let read = false;
  collectionRead.then(() => { read = true; });
  const tick = () => {
    if (spin !== rcSpin) return;                 // closed
    const info = brEl('br-lb-info'), waited = performance.now() - landed;
    info.querySelectorAll('img[loading="lazy"]').forEach((i) => { i.loading = 'eager'; });     // the little printing pictures too
    const ready = read && !info.querySelector('#br-lb-hist .load-bar');
    if (waited >= 450 && (ready || waited > 10000)) rcExpand();      // 450: the landing flash; 10s: never leave the card stuck
    else rcTimer = setTimeout(tick, 60);
  };
  tick();
}
// fetched ahead, quietly, as a hand goes towards a dice button, so the first roll rarely has to wait for it (and not on every visit to the Builder)
['pointerover', 'focusin', 'touchstart'].forEach((type) => document.addEventListener(type, (e) => {
  if (e.target.closest && e.target.closest('[data-random-commander]')) loadBrowse();
}, { passive: true }));
function rcDraw(pool) {
  const byName = new Map(pool.map((c) => [c.name, c]));
  rcBag = rcBag.filter((n) => byName.has(n));
  if (!rcBag.length) {
    rcBag = [...byName.keys()];
    for (let i = rcBag.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [rcBag[i], rcBag[j]] = [rcBag[j], rcBag[i]]; }
  }
  return byName.get(rcBag.pop());
}
function rcRoll() {
  if (brEl('br-lb').classList.contains('rc-rolling')) return;
  const pool = rcPool();
  if (!pool.length) { showError(collection.length ? 'You have no other commander to roll.' : 'Your collection is still loading.'); return; }
  const card = rcDraw(pool);
  rcCard = card;
  const info = { name: card.name, id: card.scryfall_id, layout: layoutFor(card), type_line: card.type_line, ownedQty: card.quantity, offer: null, face: 'front' };
  const rows = () => {
    lbInfos = [info];
    BR.rows = [rowFor(info)];
    if (!BR.rows[0].pr.length) BR.rows[0].foil = !!card.foil;                 // foil from the start, before the collection is read
    if (surgeIds.has(card.scryfall_id)) BR.surge.add(card.scryfall_id);
    return BR.rows;
  };
  const showFoil = () => {     // the printing the Builder would use: its foil copy, where you own that printing both ways
    const k = card.foil ? (BR.rows[0].pr || []).findIndex((x) => x.id === card.scryfall_id && x.f > 0) : -1;
    if (k >= 0 && k !== LB.p) { LB.p = k; lbRender(); }
  };
  const tilt = brEl('br-tilt');
  tilt.classList.remove('rc-in');
  const faces = rcNextFaces.length ? rcNextFaces : rcFaces(pool, card.name);
  const first = !brEl('br-lb').classList.contains('show');
  brEl('br-lb').classList.add('rc');
  if (!noMotion) {      // nothing about the card shows until it lands
    brEl('br-lb').classList.add('rc-rolling');
    brEl('br-lb').classList.toggle('rc-solo', first);
    rcActions.querySelectorAll('button').forEach((b) => { b.disabled = true; });
  }
  brEl('br-lb').classList.toggle('rc-loading', !BR.loaded);   // the first roll waits for your collection; say so, not "no price"
  lbOpen(0, rows());
  showFoil();
  const collectionRead = loadBrowse().then(() => {     // your printings and their prices, once the collection has been read
    brEl('br-lb').classList.remove('rc-loading');
    if (rcCard === card && brEl('br-lb').classList.contains('rc')) { LB.list = rows(); LB.p = lbStart(); lbRender(); showFoil(); }
  });
  const land = () => {
    rcStop();
    void tilt.offsetWidth;                  // start the landing animation afresh
    tilt.classList.add('rc-in');
    rcNextFaces = [];
    clearTimeout(rcAhead);      // the next roll's pictures are fetched once you have looked at this card for a moment, not for everyone who takes it at once
    rcAhead = setTimeout(() => { if (rcCard === card && brEl('br-lb').classList.contains('rc')) rcNextFaces = rcFaces(rcPool(), card.name); }, 2500);
    if (brEl('br-lb').classList.contains('rc-solo')) rcExpandWhenReady(collectionRead);
  };
  if (noMotion) land(); else rcTumble(faces, land);
}
document.addEventListener('click', (e) => { if (e.target.closest('[data-random-commander]')) rcRoll(); });
brEl('rc-roll').addEventListener('click', rcRoll);
brEl('rc-take').addEventListener('click', () => { const card = rcCard; lbClose(); if (card) setCommander(card); });
// however the lightbox is closed, the next card opened in it is an ordinary one
new MutationObserver(() => {
  const box = brEl('br-lb');
  if (box.classList.contains('rc') && !box.classList.contains('show')) { box.classList.remove('rc', 'rc-solo'); rcStop(); rcCard = null; }
}).observe(brEl('br-lb'), { attributes: true, attributeFilter: ['class'] });
"""


def _unmark_staples(cards: list) -> list:
    """A deck saved before staples stopped counting as slot filler may still mark one (The One Ring)."""
    gameplay = gameplay_data_in_index()
    out = []
    for c in cards:
        if c.get("filler") and is_common_staple(gameplay.get(normalize_name(c.get("name") or ""))):
            c = {k: v for k, v in c.items() if k not in ("filler", "fill_role", "fill_note")}
            c["not_filler"] = True
        out.append(c)
    return out


def render_builder_page(deck_id: str | None = None) -> str:
    brew = load_project(deck_id) if deck_id else {}
    if deck_id and brew.get("type") != "brew":
        brew = {}
        deck_id = None
    # Sourced from commander_deck_shape_targets rather than a separate
    # hardcoded copy -- this UI panel's own defaults drifted from what
    # Suggest actually built toward and what Analyze judged against
    # (11 vs. 15 Interaction) until all three were unified on one function.
    default_mix = {k: v for k, v in commander_deck_shape_targets("commander", 100).items() if k != "Synergy"}
    saved_mix = brew.get("mix_targets") or {}
    start_auto = not saved_mix  # a new deck starts on the Auto (Karsten) mix; a saved one keeps its own numbers
    brew_state = {
        "deck_name": brew.get("deck_name") or "",
        "format": "commander",
        "target_format": brew.get("target_format") or "standard",
        "commander": brew.get("commander"),
        "cards": _unmark_staples(_recategorized(brew.get("cards"))),
        "mix_targets": {role: saved_mix.get(role, default_mix[role]) for role in default_mix},
        "intended_bracket": brew.get("intended_bracket") or "",
        "preferred_theme_tag_ids": brew.get("preferred_theme_tag_ids") or [],
        "preferred_theme_label": brew.get("preferred_theme_label") or "",
        "edhrec_theme": brew.get("edhrec_theme") or "",
        "excluded_set_codes": brew.get("excluded_set_codes") or [],
        "excluded_card_names": brew.get("excluded_card_names") or [],
        "price_limit": {"card": None, "total": None, "commander": True, **(brew.get("price_limit") or {})},
        "ai_summary": brew.get("ai_summary") or "",
        "further_optimizations": brew.get("further_optimizations") or [],
        "maybeboard": _recategorized(brew.get("maybeboard")),
        "pitch": brew.get("pitch") or "",
        "house_rules": brew.get("house_rules") or "",
    }

    saved_on = (brew.get("updated") or "")[:10] if deck_id else ""   # day the brew was last saved: where "New cards" starts looking
    category_options = "".join(f'<option value="{_esc(b)}">{_esc(b)}</option>' for b in BUCKET_ORDER)
    color_options = "".join(f'<option value="{code}">{_esc(label)}</option>' for code, label in COLOR_LABELS.items())
    color_family_optgroups = "".join(
        f'<optgroup label="{_esc(group)}">' + "".join(
            f'<option value="{colors}">{_esc(name)} ({colors})</option>' for colors, name in combos
        ) + "</optgroup>"
        for group, combos in COLOR_FAMILIES.items()
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<title>Brewlist -- Deck Builder</title>
<style>{PAGE_STYLE}{BUILDER_STYLE}{MATCHUPS_CSS}{TOKENS_CSS}{LANDSCAPE_CSS}{CARDBOX_CSS}{CLEARABLE_CSS}{SEARCH_SYNTAX_CSS}</style>
</head>
<body>
<img id="hover-preview" alt="">
<div id="fast-tip" role="tooltip"></div>
{CARDBOX_HTML}
<main class="builder">
  <div class="page-header">
    <div>
      <a class="wordmark" href="/" title="Back to the Brewlist home page" style="text-decoration:none;"><img class="logo" src="/static/logo.svg" alt=""><h1>Brewlist</h1></a>
      <p class="subtitle">Deck Builder: build a new deck using only cards you already own.</p>
    </div>
    <div class="header-actions">
      <button type="button" class="btn small danger" id="shutdown-btn" title="Stops the local server">&#9209; Shut Down</button>
    </div>
  </div>
  {site_nav("decks", inside="Builder")}
  <div id="error-box" class="error" style="display:none;"></div>

  <div class="card builder-top">
    <div class="builder-top-row builder-settings">
      <div class="action-group">
        <div class="field"><label for="deck-name">Deck name</label>
          <input type="text" id="deck-name" placeholder="Untitled brew">
        </div>
        <div class="field" id="intended-bracket-field">
          <label for="intended-bracket" title="Optional -- if set, Suggest stays within what WotC's bracket rules allow for Game Changers (and, in Brackets 3 and 4, Permanent Fast Mana ones) and leaves out two-card combos in Brackets 1-3. Leave as No preference to build freely; the estimated bracket is always shown either way.">Intended bracket</label>
          <select id="intended-bracket">
            <option value="">No preference (build freely)</option>
            <option value="1-2">1-2 (Exhibition / Battlecruiser)</option>
            <option value="3">3 (Clash)</option>
            <option value="4">4 (High-Power)</option>
            <option value="5">5 (Unlimited)</option>
          </select>
        </div>
      </div>
      <div class="action-group builder-utility-actions">
        <button type="button" class="btn small" id="save-btn">Save</button>
        <span id="save-label" class="hint" style="margin:0;display:none;"></span>
        <a class="btn ghost small" href="/builder" id="new-deck-btn" style="text-decoration:none;" title="Start a new, empty deck">+ New deck</a>
        <button type="button" class="btn ghost small" id="report-btn">View full report</button>
        <details class="more-menu" id="more-menu">
          <summary class="btn ghost small" title="Copy, import or export this deck">More &#9662;</summary>
          <div class="more-list">
            <button type="button" class="btn ghost small" id="copy-decklist-btn" title="Copies a plain-text decklist (with your exact printings) you can paste into Moxfield or Archidekt to import">&#128203; Copy Decklist</button>
            <button type="button" class="btn ghost small" id="import-decklist-btn" title="Paste a decklist (for example one you copied earlier) to rebuild the deck from your collection">&#128229; Import Decklist</button>
            <button type="button" class="btn ghost small" id="export-csv-btn" title="Downloads a CSV grouped like a physical store's binders, so you can find these cards in your own collection">&#128190; Export CSV</button>
          </div>
        </details>
      </div>
    </div>
    <div class="builder-top-row builder-actions">
      <div class="action-group">
        <button type="button" class="btn ghost small" data-random-commander title="Roll the dice: a random commander from your cards">&#127922; Random commander</button>
        <button type="button" class="btn ghost small" id="guided-suggest-btn" title="Review the autopicker's choices one deck role at a time, and swap any you disagree with">Suggest cards</button>
        <button type="button" class="btn ghost small" id="suggest-btn" title="One click: drop the autopicker's suggestions into a list below, no review step">Quick suggest</button>
        <label class="exact-color-toggle" hidden title="Off: Suggest, Optimize and Replace leave out cards your built decks are holding"><input type="checkbox" id="bw-use-built"> Use cards from built decks</label>
        <select id="deck-type-select" style="display:none;" title="Which way of building this commander EDHREC's synergy data comes from (its tags on EDHREC). Each has its own card synergies, so this changes which cards are suggested. Separate from Preferred theme, which boosts cards you own that carry a theme's tags."></select>
      <span class="edhrec-warning" id="deck-type-warning" style="display:none;"></span>
        <div class="theme-picker">
          <input type="text" id="theme-input" placeholder="Preferred theme (optional)" autocomplete="off">
          <div class="theme-dropdown" id="theme-dropdown"></div>
        </div>
        <details class="mix-targets-field" id="mix-targets-field">
          <summary>Deck mix targets</summary>
          <div class="mix-targets-grid">
            <label title="Command Zone (38 lands, 10 ramp, 12 card draw, 18 interaction) follows the Command Zone podcast template; Classic (37/10/10/15) is the previous default; Commander Challenge (38/12/13/12) follows that YouTube channel&#39;s seven-step process and suits value-heavy decks; Low-Curve Aggro (36/6/8/10) is a lean creature-heavy shape modelled on a real Edgar Markov Vampires list; Auto, the default for a new deck, keeps the Command Zone shape but sets Lands from Karsten&#39;s formula for your commander and deck type. Presets just fill the numbers below.">Template
              <select id="mix-template">
                <option value="commandzone">Command Zone</option>
                <option value="standard">Classic</option>
                <option value="commanderchallenge">Commander Challenge</option>
                <option value="lowcurveaggro">Low-Curve Aggro</option>
                <option value="auto">Auto (Karsten, default)</option>
                <option value="custom" hidden>Custom</option>
              </select>
            </label>
            <label>Lands <input type="number" id="mix-lands" min="0" max="100"></label>
            <label>Ramp <input type="number" id="mix-ramp" min="0" max="100"></label>
            <label>Draw <input type="number" id="mix-draw" min="0" max="100"></label>
            <label>Interaction <input type="number" id="mix-interaction" min="0" max="100"></label>
            <span class="hint" id="mix-synergy-readout" style="margin:0;"></span>
            <span class="hint" id="mix-auto-explain" style="margin:0; display:none;"></span>
          </div>
        </details>
        <details class="mix-targets-field" id="price-limit-field">
          <summary title="Keep Suggest cards, Quick suggest, Optimize and swaps within a budget">Price limit: <span id="pl-summary">off</span></summary>
          <div class="mix-targets-grid">
            {price_max_html("pl-card", "Max per card", "The most one card may cost. It never rejects the commander you picked, or basic lands.")}
            {price_max_html("pl-total", "Max deck total", "The most the whole deck may cost. Cards already in it count, and are never removed.")}
            <label class="exact-color-toggle" title="Whether the commander's price is part of the deck total"><input type="checkbox" id="pl-commander"> Count the commander</label>
            <span class="hint pl-about">Today's prices (your last card database update), never what you paid. A card you own counts as your copy. Cards with no price are left out.</span>
          </div>
        </details>
        <div class="set-selection-field">
          <button type="button" class="btn ghost small" id="set-selection-btn">Set Selection</button>
          <div class="set-selection-popup" id="set-selection-popup"></div>
        </div>
        <button type="button" class="btn ghost small" id="avoided-btn" style="display:none;" title="Cards you've told Suggest/Optimize/Replace never to offer again for this deck"></button>
      </div>
    </div>
  </div>

  <div class="builder-layout">
    <div>
      <div class="builder-filters">
        <div class="filter-row">
          <input type="text" id="search" placeholder="Search name or artist, t:elf, o:&quot;draw a card&quot;...">
          <select id="filter-category"><option value="">All types</option><option value="Commander">Commander</option>{category_options}</select>
          <select id="filter-color"><option value="">Any color</option><option value="C">Colorless</option><optgroup label="One-Color">{color_options}</optgroup>{color_family_optgroups}</select>
          <div class="theme-picker tag-search"><input type="text" id="tag-input" placeholder="Search by tag (sacrifice outlet, landfall...)" autocomplete="off" title="Scryfall's Oracle Tags: what a card does. Pick one or more to show only the cards you own that have them."><div class="theme-dropdown" id="tag-dropdown"></div></div>
          <span class="tag-chips" id="tag-chips"></span>
          <span class="color-pips" id="color-pips" title="Click a color to allow it, click again to require it (every card shown has it), a third time to clear"><button type="button" class="color-pip" data-c="W" aria-label="White"><img src="/static/mana/W.svg" alt=""></button><button type="button" class="color-pip" data-c="U" aria-label="Blue"><img src="/static/mana/U.svg" alt=""></button><button type="button" class="color-pip" data-c="B" aria-label="Black"><img src="/static/mana/B.svg" alt=""></button><button type="button" class="color-pip" data-c="R" aria-label="Red"><img src="/static/mana/R.svg" alt=""></button><button type="button" class="color-pip" data-c="G" aria-label="Green"><img src="/static/mana/G.svg" alt=""></button><button type="button" class="color-pip" data-c="C" aria-label="Colorless"><img src="/static/mana/C.svg" alt=""></button><button type="button" class="pip-clear" id="pip-clear" title="Clear all colors" aria-label="Clear all colors" style="display:none;">&times;</button></span>
          <label class="exact-color-toggle" title="Only show cards whose color identity is exactly the selected color(s) -- e.g. true Grixis cards, not also mono-colored or two-color ones that merely fit within Grixis">
            <input type="checkbox" id="filter-color-exact" checked> Exact colors
          </label>
          <div class="set-selection-field">
            <button type="button" class="btn ghost small" id="grid-set-filter-btn">Set</button>
            <div class="set-selection-popup" id="grid-set-filter-popup"></div>
          </div>
          <div class="sort-field">
            <select id="grid-sort" title="How to order the cards. Set order follows the sets by release date, then card number -- like a binder.">
              <option value="name">Sort: name</option>
              <option value="set">Sort: set, then card number</option>
              <option value="rank" data-cmd="1">Sort: popularity (commanders)</option>
              <option value="complete" data-cmd="1">Sort: completeness (commanders)</option>
            </select>
            <button type="button" class="btn ghost icon-btn sort-dir" id="sort-dir" aria-label="Reverse the sort order">&#8593;</button>
          </div>
          <div class="view-menu" id="view-menu">
            <button type="button" class="btn ghost icon-btn" id="view-density-toggle" data-mode="cards" title="Change the view" aria-label="Change the view" aria-haspopup="true">
              <svg class="icon-list" viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M7 5h10M7 10h10M7 15h10"/><circle cx="3.2" cy="5" r="0.9" fill="currentColor" stroke="none"/><circle cx="3.2" cy="10" r="0.9" fill="currentColor" stroke="none"/><circle cx="3.2" cy="15" r="0.9" fill="currentColor" stroke="none"/></svg>
              <svg class="icon-grid" viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><rect x="2.5" y="2.5" width="6" height="6" rx="1.2"/><rect x="11.5" y="2.5" width="6" height="6" rx="1.2"/><rect x="2.5" y="11.5" width="6" height="6" rx="1.2"/><rect x="11.5" y="11.5" width="6" height="6" rx="1.2"/></svg>
              <svg class="icon-gallery" viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><rect x="2.5" y="3" width="6" height="14" rx="1.2"/><rect x="11.5" y="3" width="6" height="14" rx="1.2"/></svg>
            </button>
            <div class="view-list" id="view-list" role="menu">
              <button type="button" class="view-opt" data-mode="cards" role="menuitem"><svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><rect x="2.5" y="2.5" width="6" height="6" rx="1.2"/><rect x="11.5" y="2.5" width="6" height="6" rx="1.2"/><rect x="2.5" y="11.5" width="6" height="6" rx="1.2"/><rect x="11.5" y="11.5" width="6" height="6" rx="1.2"/></svg> Cards <span class="vo-hint">images with details</span></button>
              <button type="button" class="view-opt" data-mode="gallery" role="menuitem"><svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><rect x="2.5" y="3" width="6" height="14" rx="1.2"/><rect x="11.5" y="3" width="6" height="14" rx="1.2"/></svg> Gallery <span class="vo-hint">just the card images</span></button>
              <button type="button" class="view-opt" data-mode="compact" role="menuitem"><svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M7 5h10M7 10h10M7 15h10"/><circle cx="3.2" cy="5" r="0.9" fill="currentColor" stroke="none"/><circle cx="3.2" cy="10" r="0.9" fill="currentColor" stroke="none"/><circle cx="3.2" cy="15" r="0.9" fill="currentColor" stroke="none"/></svg> Compact <span class="vo-hint">a plain list</span></button>
            </div>
          </div>
        </div>
        <div id="commander-popularity-controls" style="display:none;">
          <select id="edhrec-window" title="Which EDHREC time window a commander's popularity rank is based on">
            <option value="2years">Popularity: past 2 years</option>
            <option value="month">Popularity: past month</option>
            <option value="week">Popularity: past week</option>
          </select>
          <button type="button" class="btn ghost small" id="rate-commanders-btn" title="Scores each commander you own by how much of its EDHREC deck your collection can fill, instead of slot filler. Takes a minute or two the first time (a bit longer if EDHREC data has to be fetched); saved until your collection changes.">&#9878; Score completeness</button>
          <span class="hint" id="rate-status" style="margin:0;"></span>
          <button type="button" class="btn ghost small" id="edhrec-refresh-btn" title="EDHREC data only updates when you click this -- it never refetches on its own">&#8635; Refresh rankings</button>
          <span class="hint" id="edhrec-status" style="margin:0;"></span>
          <div id="rate-progress" style="flex-basis:100%;"></div>
        </div>
      </div>
      <div class="collection-grid" id="collection-grid"><div class="hint" style="margin-top:50px;text-align:center;grid-column:1/-1;">{loader_img(120)}Loading your collection&hellip;</div></div>
    </div>
    <div class="card deck-panel">
      <div class="deck-stats" id="deck-stats"></div>
      <div class="deck-actions">
        <button type="button" class="btn ghost small" id="analyze-btn" style="margin-bottom:10px;">&#128269; Analyze Deck</button>
        <button type="button" class="btn ghost small" id="optimize-btn" style="margin-bottom:10px;" title="Proposes swaps for a deck that is already built: real, owned combos you are exactly one card away from completing, and (for a saved brew) cards added to your collection since it was last saved that clearly beat a card in the deck">&#9889; Optimize Deck</button>
      </div>
      <div id="commander-slot-wrap"></div>
      <button type="button" class="btn ghost small" id="suggestions-close">&times; Close</button>
      <div id="suggestions-panel"></div>
      <button type="button" class="btn danger small" id="clear-cards-btn" style="display:none;margin-top:14px;margin-bottom:6px;">Clear All Cards</button>
      <div id="deck-list"></div>
    </div>
  </div>
  {LEGAL_NOTE_HTML}
</main>

<div class="modal-overlay" id="analyze-modal">
  <div class="modal-box">
    <div class="modal-header">
      <h3 id="analyze-modal-title">Analyze Deck</h3>
      <button type="button" class="modal-close" id="analyze-modal-close" aria-label="Close">&times;</button>
    </div>
    <div class="modal-body">
      <div id="analyze-busy" role="status" aria-live="polite"><span class="analyze-spinner"></span><span id="analyze-busy-text"></span></div>
      <div class="an-hero" id="analyze-hero"></div>
      <div id="analyze-badges"></div>
      <div id="ai-summary-block" class="an-panel" style="display:none;">
        <h4 class="analysis-heading">&#10024; AI Summary</h4>
        <p class="hint" id="ai-summary-text" style="margin:0 0 12px;"></p>
      </div>
      <div id="further-optimizations-block" class="an-panel" style="display:none;">
        <h4 class="analysis-heading">&#10003; Optimizations applied
          <button type="button" class="btn ghost small" id="further-optimizations-clear" style="margin-left:8px;" title="Clear this list (the cards stay in the deck)">Clear</button>
        </h4>
        <p class="hint" style="margin:0 0 4px;">Swaps you applied from Optimize Deck &mdash; already done, nothing left to do.</p>
        <ul class="rule0-list" id="further-optimizations-list"></ul>
      </div>
      <div id="maybeboard-block" class="an-panel" style="display:none;">
        <h4 class="analysis-heading">&#128064; Maybeboard</h4>
        <p class="hint" style="margin:0 0 8px;">Candidates the AI found but wasn't confident enough to commit as a direct swap -- not part of the deck.</p>
        <div id="maybeboard-list"></div>
      </div>

      <section class="an-panel an-rule0">
      <h4 class="analysis-heading">Rule 0 summary</h4>
      <div id="pitch-block" style="margin:0 0 12px;">
        <label for="rule0-pitch" class="hint" style="margin:0 0 4px;display:block;">Your pitch &mdash; what you'd say at the table. Saved with the deck; shown on the battle card and in the report.</label>
        <textarea id="rule0-pitch" rows="6" placeholder="e.g. &ldquo;Today I'm bringing a midrange abilities-matter deck with an artifacts sub-theme...&rdquo;" style="width:100%;box-sizing:border-box;padding:8px 10px;border-radius:8px;border:1px solid var(--card-border);background:var(--bg);color:var(--text);font:inherit;font-size:0.85rem;line-height:1.45;resize:vertical;"></textarea>
        <div style="display:flex;gap:8px;align-items:center;margin-top:6px;flex-wrap:wrap;">
          <button type="button" class="btn ghost small" id="rule0-pitch-draft-btn" style="display:none;" title="Puts back the draft written from this deck's simulations in place of what you wrote. It then keeps up with the deck again.">&#9998; Use the generated draft</button>
          <span class="hint" id="rule0-pitch-note" style="margin:0;"></span>
        </div>
      
        <label for="rule0-house-rules" class="hint" style="margin:10px 0 4px;display:block;">House rules and asks &mdash; what you'd like the table to know or agree to (no mass land denial, ban a card, no combo before turn 8...). Saved with the deck.</label>
        <textarea id="rule0-house-rules" rows="2" placeholder="e.g. &ldquo;Happy to skip extra turns. Please don't Rhystic me on turn 1.&rdquo;" style="width:100%;box-sizing:border-box;padding:8px 10px;border-radius:8px;border:1px solid var(--card-border);background:var(--bg);color:var(--text);font:inherit;font-size:0.85rem;line-height:1.45;resize:vertical;"></textarea>
      </div>
      <ul class="rule0-list" id="rule0-list"></ul>
      </section>
      <div class="an-grid">

      <section class="an-panel">
      <h4 class="analysis-heading">&#9878;&#65039; Deck Shape</h4>
      <p class="hint" style="margin:0 0 8px;">Actual card counts against your Deck mix targets (the template you picked; Command Zone by default) &mdash; guidelines, not hard walls.</p>
      <div id="deck-shape-breakdown"></div>

      </section>
      <section class="an-panel">
      <h4 class="analysis-heading" id="synergy-heading" style="display:none;">&#129513; Synergy Packages</h4>
      <div id="synergy-packages"></div>

      </section>
      <section class="an-panel">
      <h4 class="analysis-heading" id="mana-sim-heading" style="display:none;">&#127922; Mana Simulation</h4>
      <div id="mana-sim"></div>

      </section>
      <section class="an-panel">
      <h4 class="analysis-heading" id="turn-clock-heading" style="display:none;">&#9201;&#65039; Turn Clock</h4>
      <div id="turn-clock"></div>

      </section>
      <section class="an-panel">
      <h4 class="analysis-heading" id="resilience-heading" style="display:none;">&#128737;&#65039; Resilience</h4>
      <div id="resilience"></div>

      </section>
      <section class="an-panel">
      <h4 class="analysis-heading" id="duel-heading" style="display:none;">&#129354; Duel</h4>
      <div id="duel" style="display:none;">
        <p class="hint" style="margin:0 0 10px;">Play this deck against a real list: both sides cast, attack, block and use their removal and board wipes.</p>
        <div class="duel-controls">
          <select id="duel-opponent" aria-label="Opponent"></select>
          <input type="text" id="duel-commander" list="duel-commander-list" placeholder="Commander name" aria-label="Opponent's commander" style="display:none;" autocomplete="off">
          <datalist id="duel-commander-list"></datalist>
          <button type="button" class="btn small" id="duel-run">Play it out</button>
        </div>
        <div id="duel-result"></div>
      </div>

      </section>
      <section class="an-panel">
      <h4 class="analysis-heading" id="matchups-heading" style="display:none;">&#9876;&#65039; Matchups</h4>
      <div id="matchups"></div>
      </section>
      <section class="an-panel">
      <h4 class="analysis-heading" id="tokens-heading" style="display:none;">&#129689; Tokens You May Need</h4>
      <div id="tokens"></div>
      </section>
      <section class="an-panel">
      <h4 class="analysis-heading">&#128202; Mana Curve &amp; Colors</h4>
      <div class="analysis-stat-line" id="analysis-stat-line"></div>
      <div class="curve-chart" id="curve-chart"></div>
      <div class="chart-legend">
        <span><span class="swatch permanents"></span>Permanents</span>
        <span><span class="swatch spells"></span>Instants/Sorceries</span>
      </div>
      <div class="color-breakdown" id="color-breakdown"></div>

      </section>
      <section class="an-panel">
      <h4 class="analysis-heading">&#127183; Sample Opening Hand</h4>
      <div class="analysis-stat-line" id="sample-hand-stat"></div>
      <button type="button" class="btn ghost small" id="draw-hand-btn">Draw / Deal Another Hand</button>
      <div class="sample-hand-cards" id="sample-hand-cards"></div>

      </section>
      <section class="an-panel">
      <h4 class="analysis-heading">&#128279; Combo Reference</h4>
      <div id="combo-reference"></div>
      </section>
      </div>
    </div>
    <div class="modal-footer">
      <button type="button" class="btn ghost small" id="print-battle-card-btn">&#128424; Print Battle Card</button>
    </div>
  </div>
</div>

<div class="modal-overlay" id="swap-modal">
  <div class="modal-box swap-box">
    <div class="modal-header">
      <h3 id="swap-title"></h3>
      <button type="button" class="modal-close" id="swap-close" aria-label="Close">&times;</button>
    </div>
    <div class="modal-body" id="swap-body"></div>
  </div>
</div>
<div class="modal-overlay" id="synergy-modal">
  <div class="modal-box syn-box">
    <div class="modal-header">
      <h3 id="synergy-title">Works with</h3>
      <button type="button" class="modal-close" id="synergy-close" aria-label="Close">&times;</button>
    </div>
    <div class="modal-body" id="synergy-body"></div>
  </div>
</div>

<div class="modal-overlay" id="leave-modal">
  <div class="modal-box" style="max-width:460px;">
    <div class="modal-header">
      <h3 style="flex:1;text-align:center;padding-left:24px;">Unsaved changes</h3>
      <button type="button" class="modal-close" id="leave-close" aria-label="Stay on this page">&times;</button>
    </div>
    <div class="modal-body" style="text-align:center;">
      <p style="margin:0;">This deck has changes that have not been saved. Leaving now loses them.</p>
      <p class="hint" id="leave-error" style="margin:8px 0 0;color:var(--missing);display:none;"></p>
    </div>
    <div class="modal-footer" style="gap:8px;flex-wrap:wrap;justify-content:center;">
      <button type="button" class="btn ghost small" id="leave-stay">Stay</button>
      <button type="button" class="btn danger small" id="leave-discard">Leave without saving</button>
      <button type="button" class="btn small" id="leave-save">Save and leave</button>
    </div>
  </div>
</div>

<div class="modal-overlay" id="import-modal">
  <div class="modal-box" style="max-width:640px;">
    <div class="modal-header">
      <h3>Import decklist</h3>
      <button type="button" class="modal-close" id="import-close" aria-label="Close">&times;</button>
    </div>
    <div class="modal-body">
      <p class="hint" style="margin:0 0 8px;">Paste a decklist &mdash; for example one from <b>Copy Decklist</b> &mdash; to rebuild the deck from the cards you own. One card per line (<code>1 Sol Ring (EOC) 57</code>, <code>1x Sol Ring</code> or just <code>Sol Ring</code>); Commander / Deck headers work; sideboard and maybeboard lines are ignored.</p>
      <textarea id="import-text" class="import-text" spellcheck="false" placeholder="1 Nekusar, the Mindrazer (CMM) 349&#10;1 Sol Ring (EOC) 57&#10;11 Island (SPM) 190&#10;..."></textarea>
      <label class="import-opt"><input type="checkbox" id="import-replace" checked> Replace the current deck</label>
      <label class="import-opt"><input type="checkbox" id="import-first-commander"> The first card is the commander</label>
      <p class="hint" id="import-status" style="margin:8px 0 0;"></p>
    </div>
    <div class="modal-footer" style="gap:8px;">
      <button type="button" class="btn ghost small" id="import-cancel">Cancel</button>
      <button type="button" class="btn small" id="import-go" disabled>Import</button>
    </div>
  </div>
</div>

<div class="modal-overlay" id="wizard-modal">
  <div class="modal-box wizard-box">
    <div class="modal-header">
      <h3 id="wizard-title">Suggest cards</h3>
      <button type="button" class="modal-close" id="wizard-close" aria-label="Close">&times;</button>
    </div>
    <div class="wz-steps" id="wizard-steps"></div>
    <div class="modal-body" id="wizard-body"></div>
    <div class="modal-footer">
      <button type="button" class="btn ghost small" id="wizard-back">&larr; Back</button>
      <span class="hint wz-status" id="wizard-status"></span>
      <button type="button" class="btn ghost small" id="wizard-accept-all" title="Keep the autopicker's choices for every remaining step and add everything now">Accept all picks &amp; finish</button>
      <button type="button" class="btn small" id="wizard-next">Next &rarr;</button>
    </div>
  </div>
</div>

<div id="battle-card"></div>
<div id="avoided-popup" class="replace-popup"></div>
<script>
let deckId = {json.dumps(deck_id)};
let brew = {json.dumps(brew_state)};
const savedOn = {json.dumps(saved_on)};
const DECK_TEMPLATES = {json.dumps(deck_templates(100))};
// What's on disk right now (the deck as loaded, or as last saved), so Shut Down
// can warn before throwing away unsaved work.
let lastSavedJson = JSON.stringify(brew);
window.serverWatchDirty = () => brew.cards.length > 0 && JSON.stringify(brew) !== lastSavedJson;
{SERVER_WATCH_SCRIPT}
{CONFIRM_JS}
document.getElementById('shutdown-btn').addEventListener('click', async () => {{
  const busy = await fetch('/shutdown/check', {{ cache: 'no-store', signal: AbortSignal.timeout(3000) }}).then(r => r.json()).then(j => j.warning || '').catch(() => '');
  const unsaved = brew.cards.length > 0 && JSON.stringify(brew) !== lastSavedJson;
  const msg = unsaved
    ? 'This deck has unsaved changes. Cancel, then Save or Copy Decklist first.'
    : 'You will need to relaunch it to use this again.';
  const title = unsaved ? 'Shut down with unsaved changes?' : 'Shut down the server?';
  if (!await bwConfirm({{ title, text: (busy ? busy + '\\n\\n' : '') + msg, ok: unsaved ? 'Shut down anyway' : 'Shut down' }})) return;
  window.__serverWatchStop = true;
  fetch('/shutdown', {{ method: 'POST' }}).catch(() => {{}});
  // Unlike the other pages, leave the builder on screen: the deck is still
  // here and Copy Decklist works without the server.
  const banner = document.createElement('div');
  banner.className = 'update-banner';
  banner.style.cssText = 'position:sticky;top:0;z-index:500;text-align:center;';
  banner.textContent = 'Server stopped. ' + (unsaved ? 'Unsaved changes are still on this page -- use Copy Decklist now (Import Decklist restores it after a restart); closing this tab loses them.' : 'You can close this tab.');
  document.body.prepend(banner);
  document.querySelectorAll('button, input, select').forEach(el => {{ if (el.id !== 'copy-decklist-btn') el.disabled = true; }});
  document.querySelectorAll('a.btn').forEach(el => {{ el.style.pointerEvents = 'none'; el.style.opacity = '0.5'; }});  // links to a server that's gone
}});
let collection = [];
let themeLabelToIds = {{}};
let themeRequestId = 0;
// EDHREC popularity -- keyed by normalized name. Only ever refetched on a
// one-time bootstrap or an explicit refresh-icon click (see
// updateCommanderPopularityControlsVisibility/pollCommanderPopularity) --
// never on a timer.
let commanderPopularity = {{}};

const errorBox = document.getElementById('error-box');
function showError(message) {{ errorBox.textContent = message; errorBox.style.display = 'block'; }}

document.getElementById('deck-name').value = brew.deck_name;
if (brew.intended_bracket === '4+') brew.intended_bracket = '5';    // the old "4+" meant no limits, which is Bracket 5 now
document.getElementById('intended-bracket').value = brew.intended_bracket || '';
document.getElementById('mix-lands').value = brew.mix_targets.Lands;
document.getElementById('mix-ramp').value = brew.mix_targets.Ramp;
document.getElementById('mix-draw').value = brew.mix_targets.Draw;
document.getElementById('mix-interaction').value = brew.mix_targets.Interaction;
document.getElementById('theme-input').value = brew.preferred_theme_label || '';

function targetSize() {{ return brew.format === 'commander' ? 100 : 60; }}

// Which named template (if any) the four numbers currently match; anything
// else reads as "Custom". Presets just fill the same four numbers Suggest and
// Analyze already use, so they never override or replace the default.
function currentTemplateKey() {{
  const t = brew.mix_targets;
  for (const key of Object.keys(DECK_TEMPLATES)) {{
    const p = DECK_TEMPLATES[key];
    if (p.Lands === t.Lands && p.Ramp === t.Ramp && p.Draw === t.Draw && p.Interaction === t.Interaction) return key;
  }}
  return 'custom';
}}
// "Auto (Karsten)": the Command Zone shape with Lands from Karsten's formula for
// the current commander and deck type (server: /builder/auto-mix). While it is
// selected the numbers follow the commander / deck type; touching any number or
// choosing another preset switches it off. Not saved -- the numbers are.
let mixAuto = {json.dumps(start_auto)};

// What each of the five deck-shape numbers counts. Every card falls into exactly one
// role: lands by type first, then Ramp, then Draw, then Interaction (a card tagged for
// two of those counts in the first), and everything else is Synergy.
const ROLE_HELP = {{
  Lands: 'Land cards in the 99-card library: nonbasic lands plus basics. Karsten\u2019s formula suggests a number from your deck\u2019s average mana value and how many cheap ramp and draw cards it has (see Auto).',
  Ramp: 'Cards that make or fetch mana: mana rocks (Sol Ring, signets), mana creatures, and spells that put lands onto the battlefield. Ones costing 2 or less also lower how many lands the deck needs.',
  Draw: 'Card advantage: spells and permanents that draw cards or let you play cards from the top of the library. Loots and cantrips that only replace themselves rank behind real card advantage. A commander that draws for itself (Sauron, Cloud) gets 4 fewer.',
  Interaction: 'Answers to what opponents do: targeted removal, board wipes, counterspells, bounce and tuck effects, and edicts. Burn on a creature or a mass-removal card both count.',
  Synergy: 'Everything else: creatures, win conditions, and cards that support your commander\u2019s plan. It is not set directly -- it is whatever is left of the 99 after the four numbers above.',
}};
['Lands', 'Ramp', 'Draw', 'Interaction'].forEach(role => {{
  const label = document.getElementById('mix-' + role.toLowerCase()).closest('label');
  if (label) label.title = ROLE_HELP[role];
}});
document.getElementById('mix-synergy-readout').title = ROLE_HELP.Synergy;

function updateSynergyReadout() {{
  const t = brew.mix_targets;
  const synergy = Math.max(0, 100 - (t.Lands + t.Ramp + t.Draw + t.Interaction));
  document.getElementById('mix-synergy-readout').textContent = `Synergy (remainder): ${{synergy}}`;
  document.getElementById('mix-template').value = mixAuto ? 'auto' : currentTemplateKey();
  document.getElementById('mix-auto-explain').style.display = mixAuto ? 'block' : 'none';
}}
updateSynergyReadout();
function setMixTargets(values) {{
  ['Lands', 'Ramp', 'Draw', 'Interaction'].forEach(role => {{
    brew.mix_targets[role] = values[role];
    document.getElementById('mix-' + role.toLowerCase()).value = values[role];
  }});
}}
// Karsten's formula as text where every number explains itself on hover. `f` is the
// piece-by-piece version of the sentence the server sends (auto-mix / mix_correction) or
// built from Analyze's numbers.
function kv(text, title) {{ return `<span class="kv" title="${{escapeHtml(title)}}">${{text}}</span>`; }}
function karstenFormulaHtml(f) {{
  const mvTip = 'Average mana value of the nonland cards. ' + (f.estimated
    ? (f.mv_source ? f.mv_source + '.' : 'Estimated from EDHREC for this deck type.')
    : 'Measured on the deck that was just built.');
  const cheapTip = 'Cheap ramp and card-draw cards (mana value 2 or less) -- each one helps you make land drops, so it lets the deck run fewer lands. '
    + (f.estimated ? 'Before any cards are picked this is estimated as about ' + (f.cheap_share || 43) + '% of the Ramp and Draw slots.' : 'Counted from the deck itself.');
  const landsTip = 'The land count it recommends: rounded' + (f.adjust ? ', plus ' + f.adjust + ' for a lands-matter deck,' : '') + ' and kept between 34 and 41.';
  return kv('31.42', 'Karsten\u2019s starting point: a fixed constant in his Commander formula.')
    + ' + ' + kv('3.13', 'Lands added for every point of average mana value -- a heavier curve needs more lands.')
    + ' &times; ' + kv(Number(f.mv).toFixed(2), mvTip)
    + ' &minus; ' + kv('0.28', 'Lands the deck can cut for each cheap ramp or card-draw spell.')
    + ' &times; ' + kv(f.cheap, cheapTip)
    + ' = ' + kv(f.raw, 'Karsten\u2019s answer before rounding.')
    + (f.lands !== undefined ? ' &rarr; ' + kv(f.lands + ' lands', landsTip) : '');
}}

// The server rebuilds once with a corrected Lands number when Karsten's formula on
// the deck it just built disagrees with the estimate by 2+ lands; show that here.
function applyMixCorrection(fix) {{
  if (!fix || !mixAuto) return;
  setMixTargets({{ ...brew.mix_targets, Lands: fix.Lands, Interaction: fix.Interaction !== undefined ? fix.Interaction : brew.mix_targets.Interaction, Draw: fix.Draw !== undefined ? fix.Draw : brew.mix_targets.Draw }});
  const box = document.getElementById('mix-auto-explain');
  if (fix.formula) {{
    box.innerHTML = 'Rebuilt with ' + fix.Lands + ' lands instead of ' + fix.was + ': the first pass came out at an average mana value of '
      + Number(fix.formula.mv).toFixed(2) + ' with ' + fix.formula.cheap + ' cheap ramp/draw cards, so Karsten\u2019s formula gives ' + karstenFormulaHtml(fix.formula) + '.';
  }} else {{
    box.textContent = fix.explain || '';
  }}
  updateSynergyReadout();
}}
let autoMixRequest = 0;
function refreshAutoMix() {{
  if (!mixAuto) return;
  const mine = ++autoMixRequest;
  document.getElementById('mix-auto-explain').textContent = 'Working out lands from Karsten\u2019s formula\u2026';
  fetch('/builder/auto-mix', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ commander: brew.commander, edhrec_theme: brew.edhrec_theme }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (mine !== autoMixRequest || !mixAuto || !data.mix) return;
      setMixTargets(data.mix);
      const box = document.getElementById('mix-auto-explain');
      if (data.formula) {{
        box.innerHTML = 'Karsten: ' + karstenFormulaHtml(data.formula) + '. '
          + escapeHtml((data.formula.mv_source || '') + '; about ' + (data.formula.cheap_share || 43) + '% of Ramp and Draw assumed cheap. Analyze checks the finished deck against the same formula.')
          + (data.plan_note ? '<br><b>Plan:</b> ' + escapeHtml(data.plan_note) : '');
      }} else {{
        box.textContent = data.explain || '';
      }}
      updateSynergyReadout();
    }})
    .catch(() => {{ if (mine === autoMixRequest) document.getElementById('mix-auto-explain').textContent = 'Could not reach the server.'; }});
}}
document.getElementById('mix-template').addEventListener('change', (e) => {{
  if (e.target.value === 'auto') {{ mixAuto = true; updateSynergyReadout(); refreshAutoMix(); return; }}
  mixAuto = false;
  const preset = DECK_TEMPLATES[e.target.value];
  if (!preset) return;
  setMixTargets(preset);
  updateSynergyReadout();
}});

loadThemeOptions();
if (mixAuto) refreshAutoMix();

document.getElementById('intended-bracket').addEventListener('change', (e) => {{ brew.intended_bracket = e.target.value; }});
document.getElementById('deck-name').addEventListener('input', (e) => {{ brew.deck_name = e.target.value; }});
['lands', 'ramp', 'draw', 'interaction'].forEach(role => {{
  document.getElementById('mix-' + role).addEventListener('input', (e) => {{
    const key = role.charAt(0).toUpperCase() + role.slice(1);
    brew.mix_targets[key] = Math.max(0, parseInt(e.target.value, 10) || 0);
    mixAuto = false;
    updateSynergyReadout();
  }});
}});

// Same rule as normalize_name in brewlist_core.py (accents dropped, curly apostrophes straightened, spaces collapsed), so names match the
// server's keys: ratings, tags and popularity are keyed that way, and a card like "Éowyn" otherwise never found its own.
const NAME_MARKS = new RegExp('[' + String.fromCharCode(0x300) + '-' + String.fromCharCode(0x36f) + ']', 'g');
const NAME_QUOTES = new RegExp('[' + String.fromCharCode(0x2018, 0x2019) + ']', 'g');
function normalizeName(name) {{ return name.normalize('NFKD').replace(NAME_MARKS, '').replace(NAME_QUOTES, "'").split(' ').filter(Boolean).join(' ').trim().toLowerCase(); }}

// Same direct Scryfall CDN hotlink pattern as scryfall_image_url() in
// brewlist_core.py -- no API call needed, just the card's own Scryfall ID.
// Scryfall can keep serving a stale/wrong-language file at a card's plain
// image URL for a while after a set releases; for those printings the server
// supplies the version number Scryfall's API reports (see
// scryfall_image_versions), which selects the current file.
let imageVersions = {{}};
// Printings that are surge foils (their picture gets the same moving bands as in Browse and the lightbox).
let surgeIds = new Set();
// Printings you own as a foil. The deck, the suggestions and the pickers carry only a picture id, not the finish, so a card
// is a foil when the printing it shows is one of these (a card from the collection carries its own flag as well).
let foilIds = new Set();
function isFoilCard(scryfallId, card) {{ return !!((card && card.foil) || (scryfallId && foilIds.has(scryfallId))); }}
function foilMarkHtml(scryfallId, card) {{ return isFoilCard(scryfallId, card) ? '<span class="foil-tag" title="Foil">\u2726</span>' : ''; }}
function scryfallImg(scryfallId, size, face) {{
  if (!scryfallId) return null;
  const v = imageVersions[scryfallId];
  return `https://cards.scryfall.io/${{size}}/${{face || 'front'}}/${{scryfallId[0]}}/${{scryfallId[1]}}/${{scryfallId}}.jpg` + (v ? '?' + v : '');
}}

// Only these layouts have a second image on Scryfall's CDN (confirmed: a
// transform and a modal DFC return 200 on /back/; adventure, split and
// "prepare" cards return 404), so only they get a flip button. The ids are
// collected from the collection's own layout field, since deck entries and
// most suggestion rows carry just a scryfall_id.
const FLIP_LAYOUTS = ['transform', 'modal_dfc'];
const flippableIds = new Set();
const flipNames = new Set();   // front-face names of every double-faced card (from the server), owned or not
// The layout to pass to thumbHtml for a card object: its own, else 'transform' when its name is a known double-faced card.
function layoutFor(c) {{ return c.layout || (flipNames.has(c.name.trim().toLowerCase().split(' // ')[0]) ? 'transform' : ''); }}

// Same category order as brewlist_core.BUCKET_ORDER (the compare report's
// own bucket ordering) -- reused so Suggest's grouped results read in the
// same order a saved deck's own report groups its cards.
const BUCKET_ORDER = ['Planeswalkers', 'Battles', 'Creatures', 'Sorceries', 'Instants', 'Artifacts', 'Enchantments', 'Lands', 'Basic Lands', 'Other'];

// Same convention as the compare report's card tiles: one icon per color-
// identity letter (not a full parse of the mana cost string's pip counts).
const WUBRG = ['W', 'U', 'B', 'R', 'G'];
function colorIconsHtml(colorIdentity) {{
  const colors = WUBRG.filter(c => (colorIdentity || []).includes(c));
  if (!colors.length) return '';
  return '<span class="color-icons">' + colors.map(c =>
    `<img class="mana-icon" src="/static/mana/${{c}}.svg" alt="${{c}}" loading="lazy">`
  ).join('') + '</span>';
}}

// Full ordered mana-cost pip sequence (not just color identity) -- hidden
// in Cards view (colorIconsHtml above already shows color there), shown
// instead of it in Compact view, same convention as the compare report's
// card tiles (see mana_cost_pips_html in brewlist_core.py's render_html).
function manaCostPipsHtml(manaCost) {{
  const pips = parseManaPips(manaCost);
  if (!pips.length) return '';
  return '<span class="mana-cost-pips">' + pips.map(p =>
    `<img class="mana-icon" src="${{manaPipSymbolUrl(p)}}" alt="${{p}}" loading="lazy">`
  ).join('') + '</span>';
}}

// card (optional): the card object, so the lightbox knows whose picture it is (name and type line).
function thumbHtml(scryfallId, cssClass, layout, card) {{
  const small = scryfallImg(scryfallId, 'small');
  const full = scryfallImg(scryfallId, 'normal');
  if (!small) return `<div class="${{cssClass}}"></div>`;
  const surge = isFoilCard(scryfallId, card) && surgeIds.has(scryfallId);
  const surgeLayer = surge ? '<span class="br-surge"><i></i><i></i><i></i></span>' : '';
  const who = card ? ` data-name="${{escapeHtml(card.name || '')}}" data-type="${{escapeHtml(card.type_line || '')}}"` : '';
  if (FLIP_LAYOUTS.includes(layout) || flippableIds.has(scryfallId)) {{
    return `<span class="thumb-wrap">`
      + `<img class="${{cssClass}}" src="${{small}}" data-full="${{full}}" data-front-small="${{small}}" data-front-full="${{full}}" `
      + `data-back-small="${{scryfallImg(scryfallId, 'small', 'back')}}" data-back-full="${{scryfallImg(scryfallId, 'normal', 'back')}}"${{who}} alt="" loading="lazy" decoding="async">`
      + `<button type="button" class="flip-btn" title="Show the other face">&#8635;</button>${{surgeLayer}}</span>`;
  }}
  if (surge) return `<span class="thumb-wrap surge-on"><img class="${{cssClass}}" src="${{small}}" data-full="${{full}}"${{who}} alt="" loading="lazy" decoding="async">${{surgeLayer}}</span>`;
  return `<img class="${{cssClass}}" src="${{small}}" data-full="${{full}}"${{who}} alt="" loading="lazy" decoding="async">`;
}}

// Capture phase on purpose: tiles, rows and wizard cards all have their own
// click handlers (add / select), and the flip button must not trigger them.
// Updating data-full in place lets the hover preview show the visible face.
document.addEventListener('click', (e) => {{
  const btn = e.target.closest('.flip-btn');
  if (!btn) return;
  e.preventDefault();
  e.stopPropagation();
  const thumb = btn.previousElementSibling;
  if (!thumb || !thumb.dataset.backFull) return;
  const showingBack = thumb.dataset.showingBack === '1';
  thumb.src = showingBack ? thumb.dataset.frontSmall : thumb.dataset.backSmall;
  thumb.dataset.full = showingBack ? thumb.dataset.frontFull : thumb.dataset.backFull;
  thumb.dataset.showingBack = showingBack ? '0' : '1';
  if (hoverPreview && hoverPreview.classList.contains('show')) hoverPreview.src = thumb.dataset.full;
}}, true);

// Lightbox: clicking a card picture opens the Browse cards lightbox (thumb_lightbox.py): the card held in the hand, the
// printings you own with their value, the price history, and the arrow keys to step through the section it is in.
{BUILDER_LIGHTBOX_JS}{THUMB_LIGHTBOX_JS}{RANDOM_COMMANDER_JS}

// Instant tooltips. The browser's own title tooltip waits about a second before showing
// and that delay cannot be changed, so on this page every [title] is shown by this small
// tooltip after ~80 ms instead: on hover the title moves to data-tip (which also stops
// the native one), and is read back from `title` again if the page sets a new one.
const fastTip = document.getElementById('fast-tip');
let fastTipOwner = null, fastTipTimer = null;
function hideFastTip() {{ clearTimeout(fastTipTimer); fastTipTimer = null; fastTipOwner = null; fastTip.style.display = 'none'; }}
function showFastTip(el) {{
  const text = el.dataset.tip;
  if (!text || !document.body.contains(el)) return;
  fastTip.textContent = text;
  fastTip.style.display = 'block';
  const r = el.getBoundingClientRect(), m = 8;
  const w = fastTip.offsetWidth, h = fastTip.offsetHeight;
  let top = r.bottom + 6;
  if (top + h > window.innerHeight - m) top = Math.max(m, r.top - 6 - h);
  fastTip.style.top = top + 'px';
  fastTip.style.left = Math.max(m, Math.min(r.left, window.innerWidth - w - m)) + 'px';
}}
document.addEventListener('mouseover', (e) => {{
  const el = e.target.closest ? e.target.closest('[title], [data-tip]') : null;
  if (el && el.hasAttribute('title')) {{ el.dataset.tip = el.getAttribute('title'); el.removeAttribute('title'); }}
  if (el === fastTipOwner) return;
  hideFastTip();
  if (!el || !el.dataset.tip) return;
  fastTipOwner = el;
  fastTipTimer = setTimeout(() => showFastTip(el), 80);
}});
document.addEventListener('mouseout', (e) => {{ if (fastTipOwner && !fastTipOwner.contains(e.relatedTarget)) hideFastTip(); }});
['mousedown', 'scroll', 'keydown', 'resize'].forEach(ev => window.addEventListener(ev, hideFastTip, true));

// Foil shimmer: move the glow's centre with the pointer (delegated, since the
// grid's tiles are rebuilt on every filter change).
document.getElementById('collection-grid').addEventListener('mousemove', (e) => {{
  const tile = e.target.closest('.builder-tile.foil');
  if (!tile) return;
  const rect = tile.getBoundingClientRect();
  tile.style.setProperty('--mx', ((e.clientX - rect.left) / rect.width * 100) + '%');
  tile.style.setProperty('--my', ((e.clientY - rect.top) / rect.height * 100) + '%');
}});

{LANDSCAPE_JS}
const hoverPreview = document.getElementById('hover-preview');
bwUpright(hoverPreview); bwUpright(document.getElementById('br-lb-img'));
{CLEARABLE_JS}
{FOCAL_JS}
{SEARCH_SYNTAX_JS}
['search', 'tag-input'].forEach(id => bwClearable(document.getElementById(id)));
bwSearch.help(document.getElementById('search'));
// On a slow connection the full-size image takes a while, and sweeping the mouse over
// tiles used to start a download for every tile passed -- the one you stopped on waited
// in line behind them. Now: the thumbnail already on screen (blurry, but instant) shows
// right away, the full image is only requested once the mouse settles for a moment, one
// request at a time (a new one cancels the old), and a card seen before shows instantly.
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
function setupHoverPreview(container) {{
  container.addEventListener('mousemove', (e) => {{
    // Only the card image itself triggers the preview -- hovering the
    // name/meta text next to it shouldn't. The one exception is Compact
    // view, where .card-thumb is display:none (so the mouse can never
    // actually be "over" it -- hidden elements don't receive pointer
    // events at all) and there's nothing else to hover, so the row/tile
    // container's own data-full (a duplicate of the hidden image's) is
    // used there instead.
    const thumb = e.target.closest('.card-thumb[data-full]');
    let full = thumb ? thumb.dataset.full : null;
    let placeholder = (thumb && thumb.complete && thumb.naturalWidth) ? thumb.currentSrc || thumb.src : null;
    if (!full) {{
      const row = e.target.closest('[data-full]');
      const rowThumb = row && row.querySelector('.card-thumb');
      if (row && rowThumb && getComputedStyle(rowThumb).display === 'none') {{
        full = row.dataset.full;
      }}
    }}
    if (!full) {{ cancelHoverLoad(); hoverPreview.classList.remove('show'); return; }}
    wantHoverImage(full, placeholder);
    const pad = 18, w = 240, h = Math.round(w * 1.4);
    let x = e.clientX + pad;
    let y = e.clientY + pad;
    if (x + w > window.innerWidth) x = e.clientX - w - pad;
    if (y + h > window.innerHeight) y = window.innerHeight - h - pad;
    hoverPreview.style.left = x + 'px';
    hoverPreview.style.top = Math.max(0, y) + 'px';
  }});
  container.addEventListener('mouseleave', () => {{ cancelHoverLoad(); hoverPreview.classList.remove('show'); }});
}}
setupHoverPreview(document.getElementById('collection-grid'));
setupHoverPreview(document.getElementById('commander-slot-wrap'));
setupHoverPreview(document.getElementById('deck-list'));
setupHoverPreview(document.getElementById('suggestions-panel'));

// Results slide open in the deck panel as they arrive, and the page moves up just enough to show them.
let suggestionsHeight = 0;
function openResults() {{
  const panel = document.getElementById('suggestions-panel');
  panel.getAnimations().forEach(a => a.cancel());
  const before = suggestionsHeight, box = panel.getBoundingClientRect();
  suggestionsHeight = box.height;
  if (box.height <= before + 8) return;
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!still) panel.animate([{{ maxHeight: before + 'px' }}, {{ maxHeight: box.height + 'px' }}], {{ duration: 350, easing: 'ease-out' }});
  if (!matchMedia('(min-width: 901px)').matches && box.top >= window.innerHeight) return;   // a panel far below stays put
  const hidden = Math.min(box.top - 24, box.top + box.height + 16 - window.innerHeight);
  if (hidden > 0) window.scrollBy({{ top: hidden, behavior: still ? 'auto' : 'smooth' }});
}}
new MutationObserver(openResults).observe(document.getElementById('suggestions-panel'), {{ childList: true, subtree: true }});
document.getElementById('suggestions-close').addEventListener('click', () => {{ document.getElementById('suggestions-panel').innerHTML = ''; }});

// Drag a card tile into the deck panel to add it; drop an eligible commander on the commander banner to set it.
let dragCard = null;
(() => {{
  const panel = document.querySelector('.deck-panel');
  const cmdWrap = document.getElementById('commander-slot-wrap');
  const clear = () => {{ panel.classList.remove('drop-target', 'drop-commander'); cmdWrap.classList.remove('drop-commander'); document.body.classList.remove('dragging-card'); }};
  window.beginCardDrag = () => setTimeout(() => {{ if (dragCard) document.body.classList.add('dragging-card'); }}, 0);
  // A drag whose source tile was re-rendered never sends dragend; the first pointer move afterwards means it is over.
  document.addEventListener('pointermove', (e) => {{ if (dragCard && e.buttons === 0) {{ dragCard = null; clear(); }} }});
  const overCommander = (e) => brew.format === 'commander' && isCommanderEligible(dragCard) && !!e.target.closest('#commander-slot-wrap');
  panel.addEventListener('dragover', (e) => {{
    if (!dragCard) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'copy';
    const cmd = overCommander(e);
    panel.classList.add('drop-target');
    panel.classList.toggle('drop-commander', cmd);
    cmdWrap.classList.toggle('drop-commander', cmd);
  }});
  panel.addEventListener('dragleave', (e) => {{ if (!panel.contains(e.relatedTarget)) clear(); }});
  panel.addEventListener('drop', (e) => {{
    if (!dragCard) return;
    e.preventDefault();
    const card = dragCard, cmd = overCommander(e);
    dragCard = null; clear();
    if (cmd) setCommander(card); else addCard(card);
  }});
  document.addEventListener('dragend', () => {{ dragCard = null; clear(); document.querySelectorAll('.builder-tile.dragging').forEach(t => t.classList.remove('dragging')); }});
}})();
setupHoverPreview(document.getElementById('sample-hand-cards'));
setupHoverPreview(document.getElementById('swap-modal'));

document.getElementById('draw-hand-btn').addEventListener('click', drawSampleHand);

// One icon button: it shows the view a click switches TO (list icon while in
// card tiles, tile icon while in the compact list).
const densityBtn = document.getElementById('view-density-toggle');
const viewMenu = document.getElementById('view-menu');
// Three views of the collection -- card tiles, a gallery of card images, the compact list (which also condenses the deck list
// and suggestions) -- chosen from a small menu. The choice is remembered.
const VIEW_MODES = ['cards', 'gallery', 'compact'];
const VIEW_NAMES = {{ cards: 'Cards', gallery: 'Gallery', compact: 'Compact' }};
function setViewMode(mode) {{
  document.body.classList.toggle('compact', mode === 'compact');
  document.body.classList.toggle('gallery', mode === 'gallery');
  densityBtn.dataset.mode = mode;
  densityBtn.title = 'View: ' + VIEW_NAMES[mode] + ' (click to change)';
  densityBtn.setAttribute('aria-label', 'View: ' + VIEW_NAMES[mode] + '. Change the view');
  viewMenu.querySelectorAll('.view-opt').forEach(o => o.classList.toggle('active', o.dataset.mode === mode));
  try {{ localStorage.setItem('brewlist-view-mode', mode); }} catch (e) {{}}
}}
densityBtn.addEventListener('click', (e) => {{ e.stopPropagation(); viewMenu.classList.toggle('open'); }});
viewMenu.querySelectorAll('.view-opt').forEach(o => o.addEventListener('click', () => {{ setViewMode(o.dataset.mode); viewMenu.classList.remove('open'); }}));
document.addEventListener('click', (e) => {{ if (!viewMenu.contains(e.target)) viewMenu.classList.remove('open'); }});
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape') viewMenu.classList.remove('open'); }});
setViewMode('cards');
try {{ const saved = localStorage.getItem('brewlist-view-mode'); if (VIEW_MODES.includes(saved)) setViewMode(saved); }} catch (e) {{}}
// The mana symbols drive the color filter. A color pip cycles: off -> allowed (cards may have it) -> required ("must have":
// every card shown has it) -> off. With no required color the pips pick the matching preset in the dropdown above, as before;
// with one, the rule is "has all the required colors and nothing outside the allowed ones" and the dropdown stands aside.
// Colorless is a pip too: it adds colorless cards, and is off while a color is required (a colorless card has none).
const colorSelect = document.getElementById('filter-color');
const colorPips = [...document.querySelectorAll('#color-pips .color-pip')];
const exactColorBox = document.getElementById('filter-color-exact');
const pipState = {{ W: 0, U: 0, B: 0, R: 0, G: 0 }};   // 0 off, 1 allowed, 2 required
let wantColorless = false;
let includeColorless = false;   // colorless cards are added to whatever color filter the other pips make
let colorRule = null;           // {{ must, allowed }} while any color is required
let changingFromPip = false;
function syncColorPips() {{
  colorPips.forEach(b => {{
    const c = b.dataset.c;
    if (c === 'C') {{
      b.classList.toggle('on', wantColorless);
      b.classList.toggle('muted', !!colorRule);
      b.title = colorRule ? 'Colorless cards have none of the required colors' : (wantColorless ? 'Colorless cards shown (click to remove)' : 'Add colorless cards');
    }} else {{
      b.classList.toggle('on', pipState[c] >= 1);
      b.classList.toggle('must', pipState[c] === 2);
      b.title = ['Click to allow this color', 'Allowed (click again to require it)', 'Required: every card has this color (click to clear)'][pipState[c]];
    }}
  }});
  document.getElementById('pip-clear').style.display = (WUBRG.some(c => pipState[c]) || wantColorless || colorSelect.value) ? '' : 'none';
  exactColorBox.disabled = !!colorRule;
  exactColorBox.closest('label').style.opacity = colorRule ? '0.45' : '';
  exactColorBox.closest('label').title = colorRule ? 'Not used while a color is required' : 'Only show cards whose color identity is exactly the selected color(s)';
}}
function applyPips() {{
  const must = WUBRG.filter(c => pipState[c] === 2), allowed = WUBRG.filter(c => pipState[c] >= 1);
  colorRule = must.length ? {{ must, allowed }} : null;
  if (colorRule) {{
    wantColorless = false; includeColorless = false; colorSelect.value = '';
  }} else {{
    const match = allowed.length ? [...colorSelect.options].find(o => o.value && o.value !== 'C' && o.value.length === allowed.length && allowed.every(x => o.value.includes(x))) : null;
    colorSelect.value = match ? match.value : (wantColorless && !allowed.length ? 'C' : '');
    includeColorless = wantColorless && allowed.length > 0;
  }}
  changingFromPip = true;
  colorSelect.dispatchEvent(new Event('change'));
  changingFromPip = false;
  syncColorPips();
}}
colorPips.forEach(b => b.addEventListener('click', () => {{
  const c = b.dataset.c;
  if (c === 'C') {{ if (colorRule) return; wantColorless = !wantColorless; }}
  else pipState[c] = (pipState[c] + 1) % 3;
  applyPips();
}}));
document.getElementById('pip-clear').addEventListener('click', () => {{
  WUBRG.forEach(c => {{ pipState[c] = 0; }});
  wantColorless = false;
  applyPips();
}});
// Choosing from the dropdown directly starts fresh: the pips follow it and nothing is required.
colorSelect.addEventListener('change', () => {{
  if (!changingFromPip) {{
    const v = colorSelect.value;
    WUBRG.forEach(c => {{ pipState[c] = (v !== 'C' && v.includes(c)) ? 1 : 0; }});
    wantColorless = v === 'C'; includeColorless = false; colorRule = null;
  }}
  syncColorPips();
}});
syncColorPips();

function findCard(name) {{
  const nm = normalizeName(name);
  return brew.cards.find(c => normalizeName(c.name) === nm);
}}
// How many copies of a card the deck may hold: 1 in Commander unless the card
// allows more (basic lands, "a deck can have any number/up to N cards named",
// e.g. Nazgul), and never more than you own. Constructed uses its own 4-of rule.
let collectionIndex = {{}};
function maxCopies(name) {{
  const info = collectionIndex[normalizeName(name)];
  if (!info) return 1;
  const limit = info.copy_limit === null || info.copy_limit === undefined ? Infinity : info.copy_limit;
  return Math.max(1, Math.min(info.quantity || 1, limit));
}}

function isCommanderEligible(card) {{
  // The full rule (CR 903.3): a legendary creature, OR any card that says
  // it "can be your commander" -- real, user-reported gap this closes:
  // Jace, Multiverse Architect (Legendary Planeswalker, not a creature)
  // has that exact override text and genuinely can be a commander, but
  // wasn't selectable here since only the type-line half of the rule was
  // checked. oracle_text is already carried on every card object at no
  // extra cost (see owned_collection_gameplay_view), so this is free.
  // Same rule as commander_eligible() in brewlist_core.py: a legendary Vehicle, or a legendary Spacecraft that becomes a
  // creature, can lead a deck too (Inspirit, Flagship Vessel).
  const tl = card.type_line || '', text = card.oracle_text || '';
  if (tl.includes('Legendary') && (tl.includes('Creature') || tl.includes('Vehicle')
      || (tl.includes('Spacecraft') && (text.includes('creature at') || /(^|\\n)\\d+\\+ \\| (Flying|Vigilance|Haste|Trample|Menace|Deathtouch|First strike|Double strike|Lifelink|Hexproof|Reach|Indestructible)/.test(text)))
      || /isn't on the battlefield, it's an? [^.\\n]*creature/i.test(text))) return true;
  return text.includes('can be your commander');
}}

// Switches the type filter the same way the dropdown does (sort defaults, popularity controls, re-render).
function setCategoryFilter(value) {{
  const sel = document.getElementById('filter-category');
  if (sel.value === value) return;
  sel.value = value;
  sel.dispatchEvent(new Event('change'));
}}
const hasCommanderCards = () => collection.some(isCommanderEligible);

function setCommander(card) {{
  // Picked from the commander list: go back to every card so the rest of the deck can be browsed.
  if (document.getElementById('filter-category').value === 'Commander') setCategoryFilter('');
  if (!brew.commander || brew.commander.name !== card.name) brew.edhrec_theme = '';
  brew.commander = {{
    name: card.name, scryfall_id: card.scryfall_id, type_line: card.type_line, color_identity: card.color_identity,
    cmc: card.cmc, mana_cost: card.mana_cost, category: card.category, quantity: 1,
    set_code: card.set_code, collector_number: card.collector_number,
  }};
  renderAll();
  loadThemeOptions();
  loadDeckTypes();
  refreshAutoMix();
}}

function clearCommander() {{ brew.commander = null; brew.edhrec_theme = ''; if (hasCommanderCards()) setCategoryFilter('Commander'); renderAll(); loadThemeOptions(); loadDeckTypes(); refreshAutoMix(); }}

// A card added from a suggestion keeps the fact that it was only slot filler (not on
// EDHREC's list for this commander), so the deck list can still mark it after it has
// left the suggestion list. Saved with the deck; extra fields are ignored elsewhere.
function fillerFields(card) {{
  if (card.basis === 'filler') return {{ filler: true, fill_role: card.role || '', fill_note: card.reason || '' }};
  // Picked for a reason Suggest knows (combo, synergy, theme, a fixing land...): remembered so the Mark slot
  // fillers check never second-guesses it with its own, cruder test.
  return card.basis && card.basis !== 'other' ? {{ not_filler: true }} : {{}};
}}

function addCard(card, qty) {{
  const existing = findCard(card.name);
  qty = Math.max(1, qty || 1);
  if (brew.format === 'commander') {{
    const cap = maxCopies(card.name);
    if (existing) {{
      if (existing.quantity < cap) existing.quantity = Math.min(cap, existing.quantity + qty);
      else return;
      renderAll();
      return;
    }}
    brew.cards.push({{
      name: card.name, quantity: Math.min(qty, cap), scryfall_id: card.scryfall_id, cmc: card.cmc, mana_cost: card.mana_cost,
      type_line: card.type_line, color_identity: card.color_identity, category: card.category,
      set_code: card.set_code, collector_number: card.collector_number,
      ...fillerFields(card),
    }});
  }} else {{
    const ownedQty = card.quantity || 4;
    if (existing) {{
      if (existing.quantity < Math.min(4, ownedQty)) existing.quantity += 1;
    }} else {{
      brew.cards.push({{
        name: card.name, quantity: 1, scryfall_id: card.scryfall_id, cmc: card.cmc, mana_cost: card.mana_cost,
        type_line: card.type_line, color_identity: card.color_identity, category: card.category,
        set_code: card.set_code, collector_number: card.collector_number,
        ...fillerFields(card),
      }});
    }}
  }}
  renderAll();
}}

function removeCard(name) {{
  brew.cards = brew.cards.filter(c => normalizeName(c.name) !== normalizeName(name));
  renderAll();
}}

// Real, user-reported gap this closes: a card with no EDHREC synergy
// data for the commander is scored as neutral, not negative, so it can
// still win a role purely on generic theme-overlap with cards already in
// the deck (confirmed live: cutting Aether Snap from an Atraxa build and
// re-running Suggest for that one open slot brought it right back,
// because it still shared a tag with 2 other cards already kept). Plain
// removeCard() doesn't remember the cut, so Suggest has no way to know
// not to offer it again -- this does, via brew.excluded_card_names
// (threaded through every suggest/optimize/theme/replace call server-
// side, see _excluded_card_names in app.py).
function avoidCard(name) {{
  brew.excluded_card_names = brew.excluded_card_names || [];
  const nn = normalizeName(name);
  if (!brew.excluded_card_names.includes(nn)) brew.excluded_card_names.push(nn);
  renderAvoidedBtn();
}}
function removeCardAndAvoid(name) {{
  avoidCard(name);
  removeCard(name);
}}
function unavoidCard(nn) {{
  brew.excluded_card_names = (brew.excluded_card_names || []).filter(n => n !== nn);
  renderAvoidedBtn();
}}

// Review/undo surface for the avoid list -- a silent blacklist nobody can
// see or fix would be its own bug (a card avoided by mistake, or one that
// stops being a real fit once other cards change, would have no way
// back). Only shown once non-empty, same "don't clutter the UI with a
// feature nobody's used yet" convention as clear-cards-btn.
const avoidedBtn = document.getElementById('avoided-btn');
const avoidedPopup = document.getElementById('avoided-popup');
function renderAvoidedBtn() {{
  const names = brew.excluded_card_names || [];
  avoidedBtn.style.display = names.length ? '' : 'none';
  avoidedBtn.textContent = `Avoided cards (${{names.length}})`;
  if (avoidedPopup.classList.contains('show')) renderAvoidedPopup();
}}
function renderAvoidedPopup() {{
  const names = brew.excluded_card_names || [];
  if (!names.length) {{ closeAvoidedPopup(); return; }}
  avoidedPopup.innerHTML = '<h5>Never suggested again</h5>' +
    names.map(nn => `
      <div class="replace-item" data-nn="${{escapeHtml(nn)}}" style="cursor:default;">
        <div style="flex:1;">${{escapeHtml(nn)}}</div>
        <button type="button" class="btn ghost small" data-unavoid="${{escapeHtml(nn)}}">Un-avoid</button>
      </div>`).join('');
  avoidedPopup.querySelectorAll('[data-unavoid]').forEach(btn => {{
    btn.addEventListener('click', () => unavoidCard(btn.dataset.unavoid));
  }});
}}
function closeAvoidedPopup() {{ avoidedPopup.classList.remove('show'); }}
avoidedBtn.addEventListener('click', () => {{
  if (avoidedPopup.classList.contains('show')) {{ closeAvoidedPopup(); return; }}
  const rect = avoidedBtn.getBoundingClientRect();
  avoidedPopup.style.top = (rect.bottom + 6) + 'px';
  avoidedPopup.style.left = Math.max(8, Math.min(rect.left, window.innerWidth - 268)) + 'px';
  avoidedPopup.classList.add('show');
  renderAvoidedPopup();
}});
document.addEventListener('click', (e) => {{
  if (avoidedPopup.classList.contains('show') && !avoidedPopup.contains(e.target) && e.target !== avoidedBtn) closeAvoidedPopup();
}});
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape') closeAvoidedPopup(); }});
renderAvoidedBtn();

document.getElementById('clear-cards-btn').addEventListener('click', async () => {{
  if (!brew.cards.length) return;
  if (!await bwConfirm({{ title: 'Remove all cards?', text: `All ${{brew.cards.length}} card(s) come out of this deck. Your commander is kept -- use its own Clear button to remove that separately.`, ok: 'Remove all' }})) return;
  brew.cards = [];
  document.getElementById('suggestions-panel').innerHTML = '';   // Optimize / New cards results were about the deck that is now gone
  renderAll();
  loadThemeOptions();
}});

function adjustQty(name, delta) {{
  const c = findCard(name);
  if (!c) return;
  const cap = brew.format === 'commander' ? maxCopies(name) : Infinity;
  c.quantity = Math.min(cap, Math.max(1, c.quantity + delta));
  if (c.quantity <= 0) removeCard(name);
  renderAll();
}}

function legalityFor(card) {{
  // Commander is explicitly "Legal" for essentially every real paper card, so a missing entry just means
  // untracked, not banned.
  return (card.legalities || {{}})['commander'] || null;
}}

// Appends a "(count)" to each type-filter option based on the loaded
// collection, so e.g. "Planeswalkers (0)" is visible before clicking into
// an empty grid, instead of only "Planeswalkers" with no hint it's empty.
function annotateFilterCounts() {{
  const counts = {{}};
  let commanderCount = 0;
  collection.forEach(card => {{
    counts[card.category] = (counts[card.category] || 0) + 1;
    if (isCommanderEligible(card)) commanderCount++;
  }});
  document.querySelectorAll('#filter-category option[value]').forEach(opt => {{
    if (!opt.value) return;
    const n = opt.value === 'Commander' ? commanderCount : (counts[opt.value] || 0);
    opt.textContent = `${{opt.value}} (${{n}})`;
  }});
}}

// Populates the "Preferred theme" picker with every curated named EDH
// archetype (Voltron, Reanimator, ... -- see CURATED_THEMES in
// deck_builder.py) that has enough owned, legal, color-correct candidates
// to be worth picking (see list_theme_options) -- recomputed whenever the
// commander or format changes, since that's what the color/legality
// filter behind it depends on. A hand-rolled dropdown (not a native
// <datalist>) -- datalist's suggestion popup is positioned by the browser
// itself and, in this embedded layout, was rendering nowhere near the
// input; a plain absolutely-positioned div anchored to .theme-picker
// (position:relative) is fully within our own control instead.
// ---- Deck type (EDHREC tags): which way of building this commander the
// EDHREC synergy data should come from. Empty = the most common one. Separate
// from "Preferred theme" below, which boosts owned cards carrying a theme's
// Oracle Tags; the two stack.
let deckTypeList = [];
let deckTypeRequestId = 0;
const deckTypeSelect = document.getElementById('deck-type-select');
function renderDeckTypeSelect() {{
  if (brew.format !== 'commander' || !brew.commander || !deckTypeList.length) {{ deckTypeSelect.style.display = 'none'; return; }}
  deckTypeSelect.innerHTML = deckTypeList.map((t, i) =>
    '<option value="' + (i === 0 ? '' : escapeHtml(t.slug)) + '" title="' + escapeHtml(t.share_title) + '">Deck type: ' + escapeHtml(t.value) + ' (' + escapeHtml(t.share_label) + ' of tags' + (i === 0 ? ', most common' : '') + ')</option>'
  ).join('');
  deckTypeSelect.value = (brew.edhrec_theme && deckTypeList.some(t => t.slug === brew.edhrec_theme)) ? brew.edhrec_theme : '';
  deckTypeSelect.style.display = '';
}}
// When EDHREC data can't be had for the chosen commander (offline, no page for it, or the
// site changed), say so and why, instead of quietly showing an empty deck-type list.
function edhrecProblemText(msg) {{ return msg ? msg + ' \u2014 builds will use your collection only, with no EDHREC synergy data.' : ''; }}
function showEdhrecProblem(msg) {{
  const el = document.getElementById('deck-type-warning');
  if (!el) return;
  el.textContent = msg ? '\u26A0 ' + edhrecProblemText(msg) : '';
  el.style.display = msg ? 'inline' : 'none';
}}
function edhrecBannerHtml(msg) {{ return msg ? '<div class="edhrec-banner">\u26A0 ' + escapeHtml(edhrecProblemText(msg)) + '</div>' : ''; }}

function loadDeckTypes() {{
  const requestId = ++deckTypeRequestId;
  if (brew.format !== 'commander' || !brew.commander) {{ deckTypeList = []; renderDeckTypeSelect(); showEdhrecProblem(null); return; }}
  fetch('/builder/deck-types', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ commander: brew.commander }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (requestId !== deckTypeRequestId) return;
      deckTypeList = data.deck_types || [];
      if (brew.edhrec_theme && !deckTypeList.some(t => t.slug === brew.edhrec_theme)) brew.edhrec_theme = '';
      renderDeckTypeSelect();
      showEdhrecProblem(data.edhrec_problem);
    }})
    .catch(() => {{}});
}}
deckTypeSelect.addEventListener('change', () => {{ brew.edhrec_theme = deckTypeSelect.value; refreshAutoMix(); }});
loadDeckTypes();

let themeOptionsList = [];
function loadThemeOptions() {{
  const requestId = ++themeRequestId;
  fetch('/builder/themes', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ deck_id: deckId, format: brew.format, target_format: brew.target_format, commander: brew.commander, cards: brew.cards, excluded_set_codes: brew.excluded_set_codes, excluded_card_names: brew.excluded_card_names }}),
  }})
    .then(r => r.json())
    .then(data => {{
      // Guards against a race where this call's response arrives after a
      // newer one (e.g. clicking a different commander quickly) -- without
      // this, a slow/broader-scoped response landing last could silently
      // overwrite the correct, more-recent theme list.
      if (requestId !== themeRequestId) return;
      if (data.error) return;
      themeOptionsList = data.themes || [];
      themeLabelToIds = {{}};
      themeOptionsList.forEach(t => {{ themeLabelToIds[t.label] = t.tag_ids; }});
      // A previously-chosen theme that no longer has any owned candidates
      // in the current colors (e.g. after switching commanders) can't be
      // resolved back to its tag_ids -- drop it rather than silently
      // sending a stale/meaningless selection with the next Suggest
      // request.
      if (brew.preferred_theme_label && !(brew.preferred_theme_label in themeLabelToIds)) {{
        brew.preferred_theme_tag_ids = [];
        brew.preferred_theme_label = '';
        document.getElementById('theme-input').value = '';
      }}
    }})
    .catch(() => {{}});
}}

const themeInput = document.getElementById('theme-input');
const themeDropdown = document.getElementById('theme-dropdown');
function renderThemeDropdown() {{
  const filter = themeInput.value.trim().toLowerCase();
  const matches = filter ? themeOptionsList.filter(t => t.label.toLowerCase().includes(filter)) : themeOptionsList;
  const noTheme = brew.preferred_theme_label ? '<div class="theme-dropdown-item theme-dropdown-clear" data-clear="1"><span>&#10005; No theme</span></div>' : '';
  if (!matches.length) {{
    themeDropdown.innerHTML = noTheme + '<div class="theme-dropdown-empty">No matching themes among your owned cards</div>';
  }} else {{
    themeDropdown.innerHTML = noTheme + matches.map(t =>
      `<div class="theme-dropdown-item" data-label="${{t.label.replace(/"/g, '&quot;')}}"><span>${{t.label}}</span><span class="count">${{t.count}} owned</span></div>`
    ).join('');
  }}
  themeDropdown.classList.add('show');
}}
themeInput.addEventListener('focus', renderThemeDropdown);
bwClearable(themeInput);   // the x: clears the theme (the input event below resets what Suggest uses)
themeInput.addEventListener('input', (e) => {{
  const label = e.target.value.trim();
  if (label in themeLabelToIds) {{
    brew.preferred_theme_tag_ids = themeLabelToIds[label];
    brew.preferred_theme_label = label;
  }} else {{
    brew.preferred_theme_tag_ids = [];
    brew.preferred_theme_label = '';
  }}
  renderThemeDropdown();
}});
themeDropdown.addEventListener('mousedown', (e) => {{
  // mousedown (not click) fires before the input's blur, so the
  // dropdown is still in the DOM to read from when this runs.
  const clearItem = e.target.closest('.theme-dropdown-item[data-clear]');
  if (clearItem) {{
    themeInput.value = '';
    brew.preferred_theme_tag_ids = [];
    brew.preferred_theme_label = '';
    themeDropdown.classList.remove('show');
    return;
  }}
  const item = e.target.closest('.theme-dropdown-item[data-label]');
  if (!item) return;
  const label = item.dataset.label;
  themeInput.value = label;
  brew.preferred_theme_tag_ids = themeLabelToIds[label] || [];
  brew.preferred_theme_label = label;
  themeDropdown.classList.remove('show');
}});
themeInput.addEventListener('blur', () => {{ setTimeout(() => themeDropdown.classList.remove('show'), 150); }});

// Set filtering: two independent multiselect popups sharing the same
// owned-set list and the same UI pattern (Select All/Clear All/Cancel/OK,
// staged -- nothing applies until OK). "Set Selection" restricts which
// sets Suggest/Preferred-theme/Replace pull owned candidates from (see
// excluded_set_codes threaded through deck_builder.py's
// _filter_candidates); the grid's "Set" button separately restricts what
// the manual collection browser shows -- deliberately independent state,
// since browsing everything while restricting the autobuilder (or vice
// versa) is a reasonable thing to want. allSetOptions itself is loaded
// once at page init, independent of the brew.
let allSetOptions = [];
function loadSetOptions() {{
  fetch('/builder/sets')
    .then(r => r.json())
    .then(data => {{
      if (data.error) return;
      allSetOptions = data.sets || [];
      setSelectionPopupCtl.refreshLabel();
      gridSetFilterPopupCtl.refreshLabel();
    }})
    .catch(() => {{}});
}}

// Returns {{refreshLabel}}. `opts`: label (button text prefix), getExcluded/
// setExcluded (read/write the excluded-codes list this instance owns),
// onApply (called after OK commits a new selection).
// A popup opens under its button, lined up with its left edge: near the right of a narrow screen that runs it off the side,
// so it is pulled back by as much as it overhangs.
function keepOnScreen(popup) {{
  popup.style.left = '0px';
  const over = popup.getBoundingClientRect().right - (document.documentElement.clientWidth - 8);
  if (over > 0) popup.style.left = (-over) + 'px';
}}

function setupSetFilterPopup(btn, popup, opts) {{
  function refreshLabel() {{
    const excluded = new Set(opts.getExcluded());
    const total = allSetOptions.length;
    const includedCount = allSetOptions.filter(s => !excluded.has(s.set_code)).length;
    btn.textContent = (total === 0 || includedCount === total) ? opts.label : `${{opts.label}} (${{includedCount}}/${{total}})`;
  }}
  function render() {{
    const excluded = new Set(opts.getExcluded());
    const rows = allSetOptions.map(s => {{
      const year = s.release_date ? s.release_date.slice(0, 4) : '?';
      const ownedFrac = s.total_in_set ? `${{s.count}} / ${{s.total_in_set}}` : `${{s.count}}`;
      return `<label><input type="checkbox" value="${{s.set_code}}"${{excluded.has(s.set_code) ? '' : ' checked'}}> ${{s.set_name}} (${{year}}) &middot; ${{ownedFrac}}</label>`;
    }}).join('');
    popup.innerHTML = `
      <div class="set-selection-quick">
        <button type="button" class="btn ghost small" data-action="all">Select All</button>
        <button type="button" class="btn ghost small" data-action="none">Clear All</button>
      </div>
      <div class="set-selection-list">${{rows || '<div class="hint" style="margin:0;">No sets found in your collection.</div>'}}</div>
      <div class="set-selection-actions">
        <button type="button" class="btn ghost small" data-action="cancel">Cancel</button>
        <button type="button" class="btn small" data-action="ok">OK</button>
      </div>
    `;
    popup.querySelector('[data-action="all"]').addEventListener('click', () => {{
      popup.querySelectorAll('input[type=checkbox]').forEach(cb => {{ cb.checked = true; }});
    }});
    popup.querySelector('[data-action="none"]').addEventListener('click', () => {{
      popup.querySelectorAll('input[type=checkbox]').forEach(cb => {{ cb.checked = false; }});
    }});
    popup.querySelector('[data-action="cancel"]').addEventListener('click', () => {{
      popup.classList.remove('show');
    }});
    popup.querySelector('[data-action="ok"]').addEventListener('click', () => {{
      const excludedCodes = Array.from(popup.querySelectorAll('input[type=checkbox]'))
        .filter(cb => !cb.checked).map(cb => cb.value);
      opts.setExcluded(excludedCodes);
      refreshLabel();
      popup.classList.remove('show');
      opts.onApply();
    }});
  }}
  btn.addEventListener('click', () => {{
    if (popup.classList.contains('show')) {{ popup.classList.remove('show'); return; }}
    render();
    popup.classList.add('show');
    keepOnScreen(popup);
  }});
  document.addEventListener('click', (e) => {{
    if (popup.classList.contains('show') && !popup.contains(e.target) && e.target !== btn) {{
      popup.classList.remove('show');
    }}
  }});
  document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape') popup.classList.remove('show'); }});
  return {{ refreshLabel }};
}}

const setSelectionPopupCtl = setupSetFilterPopup(
  document.getElementById('set-selection-btn'), document.getElementById('set-selection-popup'), {{
    label: 'Set Selection',
    getExcluded: () => brew.excluded_set_codes || [],
    setExcluded: (codes) => {{ brew.excluded_set_codes = codes; }},
    onApply: () => loadThemeOptions(),
  }}
);

let gridExcludedSetCodes = [];
const gridSetFilterPopupCtl = setupSetFilterPopup(
  document.getElementById('grid-set-filter-btn'), document.getElementById('grid-set-filter-popup'), {{
    label: 'Set',
    getExcluded: () => gridExcludedSetCodes,
    setExcluded: (codes) => {{ gridExcludedSetCodes = codes; }},
    onApply: () => renderGrid(),
  }}
);

loadSetOptions();

// '' -> no filter. 'C' -> exactly colorless. With `exact` off (the
// default): a single WUBRG letter matches any card whose identity
// contains it ("uses this color"); two or more letters (a guild/shard/
// wedge/etc name) match by *subset* ("legal to include in a deck of
// these colors"), same rule the Suggest engine uses for a commander's
// color identity -- so e.g. "Sultai (BGU)" also surfaces mono-color and
// colorless cards, not just true 3-color ones. With `exact` on (the
// "Exact colors" checkbox), a card's identity must equal the filter's
// colors precisely -- e.g. "Grixis (UBR)" + exact finds only true
// 3-color UBR cards, which is what actually narrows down a Grixis-
// *only* commander instead of drowning it in every mono/2-color UBR
// card that also happens to fit inside Grixis.
function matchesColorFilter(colorIdentity, filterValue, exact) {{
  if (!filterValue) return true;
  if (filterValue === 'C') return colorIdentity.length === 0;
  if (exact) {{
    const filterColors = filterValue.split('');
    return colorIdentity.length === filterColors.length && filterColors.every(c => colorIdentity.includes(c));
  }}
  if (filterValue.length === 1) return colorIdentity.includes(filterValue);
  // Cards that fit inside these colors -- but a colorless card is its own choice (the colorless pip), not something every color set includes.
  return colorIdentity.length > 0 && colorIdentity.every(c => filterValue.includes(c));
}}

function commanderPopularityFor(card) {{
  return commanderPopularity[normalizeName(card.name)] || null;
}}

const BUILDER_SEARCH = {{ name: c => c.name, type: c => c.type_line, oracle: c => c.oracle_text, cost: c => c.mana_cost, cmc: c => c.cmc,
  identity: c => c.color_identity || [], sets: c => [c.set_code], commander: c => isCommanderEligible(c),
  artist: c => c.artist, bare: c => (c.name + ' ' + (c.flavor_name || '') + ' ' + (c.artist || '')).toLowerCase() }};
// The grid draws a screenful of tiles and adds more as you scroll toward the end. Drawing a tile for every card you own (several
// thousand, each with its pictures and buttons) made the page far too heavy for a phone.
const GRID_CHUNK = 40;
let gridToken = 0, gridObserver = null;
function renderGrid() {{
  const searchEl = document.getElementById('search');
  const sq = bwSearch.compile(searchEl.value, BUILDER_SEARCH);
  bwSearch.hint(searchEl, sq);
  const category = document.getElementById('filter-category').value;
  const color = document.getElementById('filter-color').value;
  const exactColor = document.getElementById('filter-color-exact').checked;
  const edhrecWindow = document.getElementById('edhrec-window').value;
  let sortMode = document.getElementById('grid-sort').value;
  if (category !== 'Commander' && (sortMode === 'rank' || sortMode === 'complete')) sortMode = 'name';
  const grid = document.getElementById('collection-grid');
  const prevGridTop = grid.scrollTop, prevWinY = window.scrollY;     // a redraw (a card added to the deck, say) keeps your place
  grid.innerHTML = '';

  const cards = collection.filter(card => {{
    if (!sq.empty && !sq.match(card)) return false;
    if (category === 'Commander' && !isCommanderEligible(card)) return false;
    if (category && category !== 'Commander' && card.category !== category) return false;
    if (colorRule) {{
      const id = card.color_identity || [];
      if (!(colorRule.must.every(c => id.includes(c)) && id.every(c => colorRule.allowed.includes(c)))) return false;
    }} else if (!matchesColorFilter(card.color_identity, color, exactColor) && !(includeColorless && (card.color_identity || []).length === 0)) return false;
    if (activeTags.size) {{ const have = cardTagMap[normalizeName(card.name)] || []; if (![...activeTags].every(t => have.includes(t))) return false; }}
    if (gridExcludedSetCodes.length && gridExcludedSetCodes.includes(card.set_code)) return false;
    return true;
  }});

  // Ascending is the natural order of what is sorted: name A-Z, set oldest first, popularity rank 1 first, completeness low to high.
  // Cards with nothing to sort on (unranked, unrated) always go last, whichever way it runs.
  const dir = sortDescending ? -1 : 1;
  const cmp = (x, y) => (x < y ? -1 : (x > y ? 1 : 0));
  const collectorKey = (c) => {{ const m = String(c.collector_number || '').match(/\\d+/); return m ? parseInt(m[0], 10) : 1e9; }};
  const withLast = (valueOf, tiebreak) => (a, b) => {{
    const x = valueOf(a), y = valueOf(b);
    if (x === undefined && y === undefined) return 0;
    if (x === undefined) return 1;
    if (y === undefined) return -1;
    return dir * (x - y) || tiebreak(a, b);
  }};
  if (sortMode === 'name') {{
    cards.sort((a, b) => dir * cmp(a.name, b.name));
  }} else if (sortMode === 'set') {{
    cards.sort((a, b) => dir * (cmp(a.set_release || '', b.set_release || '') || cmp(a.set_code || '', b.set_code || '')
      || (collectorKey(a) - collectorKey(b)) || cmp(String(a.collector_number || ''), String(b.collector_number || '')) || cmp(a.name, b.name)));
  }} else if (sortMode === 'complete') {{
    const sc = (card) => {{ const x = commanderScores[normalizeName(card.name)]; return x && x.pct !== undefined ? x.pct : undefined; }};
    cards.sort(withLast(sc, (a, b) => cmp(a.name, b.name)));
  }} else if (sortMode === 'rank') {{
    // Rank 1 is the most popular. Anything with no rank in this window sorts after, by raw deck count when known, so a real but
    // unranked commander still sorts above one with no EDHREC data at all (see edhrec_data.py on why most owned commanders
    // won't place in a Top 100).
    const rankOf = (card) => {{ const p = commanderPopularityFor(card); return p && p.rank ? p.rank[edhrecWindow] : undefined; }};
    const decksOf = (card) => {{ const p = commanderPopularityFor(card); return (p && p.num_decks) || 0; }};
    cards.sort(withLast(rankOf, (a, b) => decksOf(b) - decksOf(a)));
  }}

  const buildTile = (card) => {{
    // Found by its artist: picture the printing they painted and say who, or there is no telling why the card is listed.
    const who = sq.empty ? null : sq.painter(card, card.art_prints ? Object.keys(card.art_prints) : (card.artist ? [card.artist] : []));
    const sid = (who && card.art_prints && card.art_prints[who]) || card.scryfall_id;
    const seen = sid === card.scryfall_id ? card : {{ ...card, scryfall_id: sid, foil: (card.art_foil || []).includes(sid) }};
    const tile = document.createElement('div');
    tile.className = 'builder-tile' + (seen.foil ? ' foil' : '');
    tile.draggable = true;
    tile.addEventListener('dragstart', (e) => {{
      dragCard = card;
      e.dataTransfer.effectAllowed = 'copy';
      e.dataTransfer.setData('text/plain', card.name);
      tile.classList.add('dragging');
      window.beginCardDrag();
    }});
    tile.dataset.full = scryfallImg(sid, 'normal') || '';
    const legality = legalityFor(card);
    const warnHtml = (legality && legality !== 'Legal') ? `<div class="warn">&#9888; ${{legality}} in ${{brew.format === 'commander' ? 'Commander' : brew.target_format}}</div>` : '';
    const inDeck = findCard(card.name);
    if (inDeck) tile.classList.add('in-deck');
    // Rank only -- not the raw deck count. Most owned commanders won't
    // place in a given window's Top 100 at all (see edhrec_data.py's
    // module docstring), so showing nothing for those is the honest
    // result, not a gap to paper over with a number that isn't the point.
    let popularityHtml = '';
    if (category === 'Commander' && isCommanderEligible(card)) {{
      const pop = commanderPopularityFor(card);
      const rank = pop && pop.rank ? pop.rank[edhrecWindow] : undefined;
      if (rank !== undefined) {{
        popularityHtml = `<div class="edhrec-badge ranked">&#127942; #${{rank}} popular commander</div>`;
      }}
    }}
    tile.innerHTML = `
      ${{ciStripeHtml(card)}}
      ${{thumbColHtml(seen, category)}}
      <div class="tile-body">
        <div class="name"><span class="name-text">${{card.name}}</span>${{seen.foil ? '<span class="foil-tag" title="Foil">✦</span>' : ''}}</div>
        ${{who ? '<div class="art-by">Art by ' + escapeHtml(who) + '</div>' : ''}}
        ${{card.flavor_name ? '<div class="flavor-name" title="The name printed on this card (a crossover or flavor name) -- search finds both names">' + escapeHtml(card.flavor_name) + '</div>' : ''}}
        <div class="meta">${{card.type_line || 'Unknown type'}} &middot; CMC ${{card.cmc}} &middot; own ${{card.quantity}}</div>
        ${{warnHtml}}
        ${{popularityHtml}}
      </div>
      <div class="tile-corner-actions">
        ${{manaCostPipsHtml(card.mana_cost)}}
        <div class="tile-icon-stack"></div>
      </div>
    `;
    const actions = tile.querySelector('.tile-icon-stack');
    if (brew.format === 'commander' && isCommanderEligible(card)) {{
      const cmdBtn = document.createElement('button');
      cmdBtn.type = 'button'; cmdBtn.className = 'btn ghost tile-icon-btn';
      cmdBtn.textContent = '\\u2605';
      cmdBtn.title = 'Set as Commander';
      cmdBtn.addEventListener('click', () => setCommander(card));
      actions.appendChild(cmdBtn);
    }}
    actions.appendChild(synergyButton(card.name));
    const tagBtn = tagButton(card);
    if (tagBtn) actions.appendChild(tagBtn);
    const addBtn = document.createElement('button');
    addBtn.type = 'button'; addBtn.className = 'btn ghost tile-icon-btn';
    const atMax = brew.format === 'commander' && !!inDeck && inDeck.quantity >= maxCopies(card.name);
    addBtn.textContent = atMax ? '\\u2713' : '+';
    addBtn.title = atMax ? (maxCopies(card.name) > 1 ? 'All copies you can use are in the deck' : 'Already in deck')
      : (brew.format === 'commander' && inDeck ? 'Add another copy (' + inDeck.quantity + ' of ' + maxCopies(card.name) + ' in deck)' : 'Add to deck');
    addBtn.disabled = atMax;
    addBtn.addEventListener('click', () => addCard(card));
    actions.appendChild(addBtn);
    return tile;
  }};
  const token = ++gridToken;
  if (gridObserver) {{ gridObserver.disconnect(); gridObserver = null; }}
  const more = document.createElement('div');
  more.className = 'grid-more';
  more.style.cssText = 'grid-column:1/-1;text-align:center;color:var(--text-dim);font-size:0.85rem;padding:14px 0;';
  let at = 0;
  const addMore = (n) => {{
    const frag = document.createDocumentFragment();
    for (const end = Math.min(at + n, cards.length); at < end; at++) frag.appendChild(buildTile(cards[at]));
    grid.insertBefore(frag, more);
    more.textContent = at < cards.length ? 'Showing ' + at.toLocaleString() + ' of ' + cards.length.toLocaleString() + ' \u2013 more as you scroll' : '';
    more.style.display = at < cards.length ? '' : 'none';
  }};
  grid.appendChild(more);
  addMore(GRID_CHUNK);
  if (prevGridTop || prevWinY) {{       // back to where you were: draw as far down as that needs, then scroll there
    while (at < cards.length && (grid.scrollHeight < prevGridTop + grid.clientHeight || document.documentElement.scrollHeight < prevWinY + window.innerHeight)) addMore(GRID_CHUNK);
    grid.scrollTop = prevGridTop; window.scrollTo(0, prevWinY);
  }}
  if (at < cards.length) {{
    if ('IntersectionObserver' in window) {{
      gridObserver = new IntersectionObserver((entries) => {{
        if (token !== gridToken || !entries.some(e => e.isIntersecting)) return;
        addMore(GRID_CHUNK * 2);
        if (at < cards.length) {{ gridObserver.unobserve(more); gridObserver.observe(more); }}     // still near the end: look again
        else gridObserver.disconnect();
      }}, {{ rootMargin: '900px 0px' }});
      gridObserver.observe(more);
    }} else addMore(cards.length);      // no way to tell when the end is near: draw it all, as before
  }}
}}

const MANA_HEX = {{ W: '#e8dfb8', U: '#4a90c8', B: '#6b5a7a', R: '#d1553a', G: '#4f9a5a', C: '#9b9689' }};
function identityColors(colorIdentity) {{
  const colors = WUBRG.filter(c => (colorIdentity || []).includes(c));
  return colors.length ? colors : ['C'];
}}
// The commander picture behind the page. It waits until the picture has loaded, then fades in; clearing the commander fades it out (the
// picture stays set meanwhile, so it fades where it is); another commander fades the old one out and the new one in.
let backdropUrl = null, backdropToken = 0;
function setBackdrop(url) {{
  if (url === backdropUrl) return;
  backdropUrl = url;
  const token = ++backdropToken, el = document.body;
  if (!url) {{ el.classList.remove('has-backdrop'); return; }}
  const img = new Image();
  img.onload = () => {{
    if (token !== backdropToken) return;      // another choice was made while this one loaded
    const show = () => {{ if (token !== backdropToken) return; el.style.setProperty('--commander-bg-url', `url('${{url}}')`); el.classList.add('has-backdrop'); }};
    if (el.classList.contains('has-backdrop')) {{ el.classList.remove('has-backdrop'); setTimeout(show, 500); }} else show();
  }};
  img.src = url;
}}
function updateCommanderBackdrop() {{
  const bg = (brew.format === 'commander' && brew.commander) ? scryfallImg(brew.commander.scryfall_id, 'art_crop') : null;
  const body = document.body.style;
  setBackdrop(bg);
  if (bg) {{
    // The deck's color identity tints the panel's top edge and the tile hover glow.
    const colors = identityColors(brew.commander.color_identity);
    const step = 100 / colors.length;
    body.setProperty('--identity-stripe', 'linear-gradient(90deg, ' + colors.map((c, i) => MANA_HEX[c] + ' ' + (i * step) + '% ' + ((i + 1) * step) + '%').join(', ') + ')');
    body.setProperty('--identity-glow', MANA_HEX[colors[Math.floor(colors.length / 2)]]);
  }} else {{
    ['--identity-stripe', '--identity-glow'].forEach(v => body.removeProperty(v));   // (the picture itself is left to fade out)
  }}
}}

function renderCommanderSlot() {{
  updateCommanderBackdrop();
  const wrap = document.getElementById('commander-slot-wrap');
  if (brew.format !== 'commander') {{ wrap.innerHTML = ''; return; }}
  if (!brew.commander) {{
    const showing = document.getElementById('filter-category').value === 'Commander';
    wrap.innerHTML = '<div class="commander-slot commander-cta"><div class="cta-title">Pick your commander</div>'
      + '<div class="hint" style="margin:2px 0 0;">' + (showing ? 'Showing the commanders you own. Click &#9733; on one to start the deck.' : 'List the commanders you own, then click &#9733; on one.') + '</div>'
      + (showing ? '' : '<button type="button" class="btn small" id="show-commanders-btn" style="margin-top:8px;">Show my commanders</button> ')
      + '<button type="button" class="btn ghost small" data-random-commander style="margin-top:8px;">&#127922; Random commander</button></div>';
    const showBtn = wrap.querySelector('#show-commanders-btn');
    if (showBtn) showBtn.addEventListener('click', () => setCategoryFilter('Commander'));
    return;
  }}
  const art = scryfallImg(brew.commander.scryfall_id, 'art_crop');
  const stripe = identityColors(brew.commander.color_identity).map(c => `<span style="background:${{MANA_HEX[c]}}"></span>`).join('');
  wrap.innerHTML = `<div class="commander-slot commander-banner" data-full="${{scryfallImg(brew.commander.scryfall_id, 'normal') || ''}}"${{art ? ` style="--cb-art:url('${{art}}')"` : ''}}>`
    + `<span class="commander-info">${{thumbHtml(brew.commander.scryfall_id, 'card-thumb small', layoutFor(brew.commander), brew.commander)}}<span><span class="cb-label">Commander</span><span class="cb-name">${{escapeHtml(brew.commander.name)}}${{foilMarkHtml(brew.commander.scryfall_id, brew.commander)}}</span>${{colorIconsHtml(brew.commander.color_identity)}}</span></span>`
    + `<span class="cb-stripe">${{stripe}}</span></div>`;
  const actions = Object.assign(document.createElement('span'), {{ className: 'cb-actions' }});
  actions.appendChild(Object.assign(document.createElement('button'), {{
    type: 'button', className: 'btn ghost small', textContent: 'Clear',
    onclick: clearCommander,
  }}));
  if (art && window.bwFocal) actions.appendChild(Object.assign(document.createElement('button'), {{
    type: 'button', className: 'btn ghost small', textContent: 'Adjust art',
    title: 'Face cut off in the banner? Click where it should center.',
    onclick: () => {{ cancelHoverLoad(); hoverPreview.classList.remove('show'); bwFocal.adjust(brew.commander.scryfall_id, brew.commander.name); }},
  }}));
  wrap.querySelector('.commander-slot').appendChild(actions);
  if (art && window.bwFocal) bwFocal.apply(wrap.querySelector('.commander-slot'), brew.commander.scryfall_id);
}}

function renderDeckList() {{
  const list = document.getElementById('deck-list');
  list.innerHTML = '';
  document.getElementById('clear-cards-btn').style.display = brew.cards.length ? '' : 'none';
  document.getElementById('optimize-btn').style.display = brew.cards.length ? '' : 'none';   // nothing to optimize or compare new cards against in an empty deck
  const groups = {{}};
  brew.cards.forEach(c => {{
    const g = c.category || 'Other';
    (groups[g] = groups[g] || []).push(c);
  }});
  // Same type order as the suggestion lists and the compare report (BUCKET_ORDER), so the
  // sections don't reshuffle when a batch is added; anything unlisted goes last, A-Z.
  const bucketRank = (g) => {{ const i = BUCKET_ORDER.indexOf(g); return i === -1 ? BUCKET_ORDER.length : i; }};
  Object.keys(groups).sort((x, y) => bucketRank(x) - bucketRank(y) || x.localeCompare(y)).forEach(g => {{
    const div = document.createElement('div');
    div.className = 'deck-group';
    div.innerHTML = `<h4>${{g}} (${{groups[g].reduce((s, c) => s + c.quantity, 0)}})</h4>`;
    groups[g].sort((a, b) => a.name.localeCompare(b.name)).forEach(c => {{
      const row = document.createElement('div');
      row.className = 'deck-row';
      row.dataset.full = scryfallImg(c.scryfall_id, 'normal') || '';
      const deckFillerBadge = c.filler
        ? `<span class="filler-badge" title="${{FILLER_TIP}}${{escapeHtml(c.fill_note ? ' ' + c.fill_note : (c.fill_role ? ' Picked to fill ' + c.fill_role + '.' : ''))}}">Slot filler</span>`
        : '';
      row.innerHTML = `<span class="row-name">${{thumbHtml(c.scryfall_id, 'card-thumb small', layoutFor(c), c)}}<span>${{c.name}}${{foilMarkHtml(c.scryfall_id, c)}}</span>${{colorIconsHtml(c.color_identity)}}${{notOwnedTagHtml(c)}}${{deckFillerBadge}}</span>`;
      const deckPill = row.querySelector('.filler-badge');
      if (deckPill) {{
        deckPill.classList.add('filler-link');
        deckPill.setAttribute('role', 'button');
        deckPill.tabIndex = 0;
        deckPill.title = 'Slot filler -- click to swap it: your cards on one side, cards to buy on the other';
        deckPill.textContent = 'Slot filler \u25BE';
        const openDeckBuy = (ev) => {{ ev.stopPropagation(); openSwapBox(c); }};
        deckPill.addEventListener('click', openDeckBuy);
        deckPill.addEventListener('keydown', (ev) => {{ if (ev.key === 'Enter' || ev.key === ' ') {{ ev.preventDefault(); openDeckBuy(ev); }} }});
      }}
      const controls = document.createElement('div');
      controls.className = 'qty-controls';
      if (brew.format !== 'commander' || maxCopies(c.name) > 1) {{
        const minus = Object.assign(document.createElement('button'), {{ className: 'btn ghost small qty-btn', textContent: '\\u2212', onclick: () => adjustQty(c.name, -1) }});
        const qty = Object.assign(document.createElement('span'), {{ textContent: c.quantity }});
        const plus = Object.assign(document.createElement('button'), {{ className: 'btn ghost small qty-btn', textContent: '+', onclick: () => adjustQty(c.name, 1) }});
        controls.append(minus, qty, plus);
      }}
      const replaceBtn = Object.assign(document.createElement('button'), {{
        className: 'btn ghost tile-icon-btn replace-btn', textContent: '\\u21c4', title: 'Swap this card',
        onclick: () => openSwapBox(c),
      }});
      const avoidBtn = Object.assign(document.createElement('button'), {{
        className: 'btn ghost tile-icon-btn', textContent: '🚫', title: 'Remove and never suggest this card again for this deck',
        onclick: () => removeCardAndAvoid(c.name),
      }});
      const removeBtn = Object.assign(document.createElement('button'), {{ className: 'btn danger small', textContent: 'Remove', onclick: () => removeCard(c.name) }});
      controls.append(synergyButton(c.name), replaceBtn, avoidBtn, removeBtn);
      row.appendChild(controls);
      div.appendChild(row);
    }});
    list.appendChild(div);
  }});
}}

// A single shared popup (like #hover-preview/#battle-card), not one per
// deck-row -- position:fixed so it escapes #deck-list's own
// overflow-y:auto (which would otherwise clip it, same issue the
// Analyze modal's badge tooltips had), repositioned/repopulated on each
// swap-button click instead.
// The swap box: cards of yours that could take a card's place on the left, popular cards to buy on the right. The only place
// (with the empty-slot list) where the builder offers a card you don't own.
const swapModal = document.getElementById('swap-modal');
const swapBody = document.getElementById('swap-body');
let swapAsk = 0;    // bumped on every open and close, so a slow answer for an earlier card is dropped
function closeSwapBox() {{ swapAsk++; swapModal.classList.remove('show'); }}
function showSwapBox(title) {{
  document.getElementById('swap-title').textContent = title;
  swapBody.innerHTML = '<div class="hint">Looking&hellip;<div class="load-bar ind"><i></i></div></div>';
  swapModal.classList.add('show');
  swapBody.scrollTop = 0;
  return ++swapAsk;
}}
document.getElementById('swap-close').addEventListener('click', closeSwapBox);
swapModal.addEventListener('click', (e) => {{ if (e.target === swapModal) closeSwapBox(); }});
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape') closeSwapBox(); }});

function swapColumn(heading, cards, emptyText, label, onPick) {{
  const col = document.createElement('div');
  col.className = 'swap-col';
  col.innerHTML = '<h4>' + heading + '</h4>';
  if (!cards.length) col.insertAdjacentHTML('beforeend', '<div class="hint">' + emptyText + '</div>');
  else pagedList(col, cards, 6, 12, (r, i) => '<div class="replace-item" data-i="' + i + '" data-full="' + (scryfallImg(r.scryfall_id, 'normal') || '') + '">'
    + thumbHtml(r.scryfall_id, 'card-thumb small', r.layout || layoutFor(r), r)
    + '<div class="swap-text"><div>' + escapeHtml(r.name) + foilMarkHtml(r.scryfall_id, r) + ownPriceHtml(r) + '</div>'
    + '<div class="reason">' + escapeHtml(r.reason || '') + '</div>' + (r.links ? tokenPills(r.links) : '') + '</div>'
    + '<button type="button" class="btn ghost small swap-pick">' + label + '</button></div>');
  col.addEventListener('click', (e) => {{
    const btn = e.target.closest('.swap-pick');
    if (!btn) return;
    const row = btn.closest('.replace-item');
    onPick(cards[Number(row.dataset.i)], row);
  }});
  return col;
}}

// `card` is in the deck, or on the Suggest list (then `onPick` says what to do, and `skip` names what is already on offer).
function openSwapBox(card, opts = {{}}) {{
  const role = card.basis === 'filler' ? card.role : (card.filler ? card.fill_role : '');   // the job this slot is for
  const ask = showSwapBox('Swap out ' + card.name);
  fetch('/builder/replace', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ deck_id: deckId,
      card_name: card.name, category: card.category, role, cards: brew.cards, skip: opts.skip || [],
      commander: brew.commander, format: brew.format, target_format: brew.target_format, edhrec_theme: brew.edhrec_theme,
      intended_bracket: brew.intended_bracket,
      excluded_set_codes: brew.excluded_set_codes, excluded_card_names: brew.excluded_card_names, price_limit: brew.price_limit,
    }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (ask !== swapAsk) return;
      if (data.error) {{ swapBody.innerHTML = '<div class="hint">' + escapeHtml(data.error) + '</div>'; return; }}
      const pick = chosen => {{
        closeSwapBox();
        if (opts.onPick) {{ opts.onPick(chosen); return; }}
        removeCard(card.name);
        addCard(chosen);
      }};
      const within = data.limited ? ' within your price limit' : '';
      const cols = document.createElement('div');
      cols.className = 'swap-cols';
      cols.append(
        swapColumn('From your collection', data.replacements, 'Nothing else you own fills this role' + within + '.', 'Swap in', pick),
        swapColumn('Popular, to buy', data.buy, 'No popular card to buy fills this role' + within + '.', 'Swap in', pick));
      swapBody.replaceChildren(cols);
    }})
    .catch(() => {{ if (ask === swapAsk) swapBody.innerHTML = '<div class="hint">Could not reach the server.</div>'; }});
}}

// Slots nothing of yours fits: Suggest leaves them empty and says so, with this list of cards to buy for each job.
function shortNoteHtml(short) {{
  if (!short || !short.total) return '';
  return '<div class="filler-note short-note"><b>' + short.total + ' slot' + (short.total === 1 ? ' stays' : 's stay') + ' empty</b>: you have no more cards of your own for '
    + (Object.keys(short.roles || {{}}).length === 1 ? 'that job.' : 'those jobs.')
    + '<div>' + Object.entries(short.roles || {{}}).map(([role, n]) => '<button type="button" class="btn ghost small" data-short-role="' + escapeHtml(role) + '">'
      + escapeHtml(role) + ': ' + n + ' short &middot; cards to buy</button>').join('') + '</div></div>';
}}
function openShortList(role) {{
  const ask = showSwapBox(role + ': cards to buy');
  fetch('/builder/suggest-pools', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ deck_id: deckId,
      cards: brew.cards, commander: brew.commander, format: brew.format,
      target_format: brew.target_format, mix_targets: brew.mix_targets, intended_bracket: brew.intended_bracket,
      preferred_theme_tag_ids: brew.preferred_theme_tag_ids, preferred_theme_label: brew.preferred_theme_label,
      edhrec_theme: brew.edhrec_theme,
      excluded_set_codes: brew.excluded_set_codes, excluded_card_names: brew.excluded_card_names, price_limit: brew.price_limit,
    }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (ask !== swapAsk) return;
      if (data.error) {{ swapBody.innerHTML = '<div class="hint">' + escapeHtml(data.error) + '</div>'; return; }}
      const step = (data.steps || []).find(s => s.role === role);
      const cards = ((step && step.unowned_alternates) || []).filter(c => !findCard(c.name));
      const cols = document.createElement('div');
      cols.className = 'swap-cols one';
      cols.append(swapColumn('Popular, to buy', cards, 'No popular card to buy for this job.', 'Add', (chosen, row) => {{ addCard(chosen); row.remove(); }}));
      swapBody.replaceChildren(cols);
    }})
    .catch(() => {{ if (ask === swapAsk) swapBody.innerHTML = '<div class="hint">Could not reach the server.</div>'; }});
}}
document.addEventListener('click', (e) => {{
  const btn = e.target.closest('[data-short-role]');
  if (btn) openShortList(btn.dataset.shortRole);
}});

function renderStats() {{
  // Matches WotC's own 99-library + 1-commander = 100-card rule -- the
  // commander counts toward the displayed total (so a full deck reads
  // "100/100"), even though it's tracked separately from brew.cards.
  const total = brew.cards.reduce((s, c) => s + c.quantity, 0) + (brew.format === 'commander' && brew.commander ? 1 : 0);
  const lands = brew.cards.filter(c => (c.category || '').includes('Land')).reduce((s, c) => s + c.quantity, 0);
  const avgCmc = brew.cards.length
    ? (brew.cards.reduce((s, c) => s + (c.cmc || 0) * c.quantity, 0) / Math.max(1, total)).toFixed(2)
    : '0.00';
  const fillers = brew.cards.filter(c => c.filler).reduce((s, c) => s + c.quantity, 0);
  document.getElementById('deck-stats').innerHTML =
    `<span><b>${{total}}</b> / ${{targetSize()}} cards</span><span><b>${{lands}}</b> lands</span><span>avg CMC <b>${{avgCmc}}</b></span>`
    + (fillers ? `<span title="Cards added only to fill a slot -- marked in the list below">slot filler <b>${{fillers}}</b></span>` : '');
}}

// A little mana-pip animation for the waits (Suggest, Quick suggest, combo checks) instead of plain text.
function brewingHtml(text) {{
  return '<div class="brewing">' + loaderImg(96, '0 auto') + '<div>' + text + '</div></div>';
}}

function parseManaPips(manaCost) {{
  const matches = (manaCost || '').match(/\\{{[^}}]+\\}}/g) || [];
  return matches.map(m => m.slice(1, -1));
}}

function manaPipSymbolUrl(token) {{
  return `/static/mana/${{token.replace('/', '').toUpperCase()}}.svg`;
}}
// A symbol there is no file for (an Un-card oddity) shows a question-mark bubble.
document.addEventListener('error', (e) => {{
  const img = e.target;
  if (img && img.tagName === 'IMG' && img.src.includes('/static/mana/') && !img.dataset.fellBack) {{
    img.dataset.fellBack = '1';
    img.src = '/static/mana/unknown.svg';
  }}
}}, true);

function libraryCards() {{
  // The commander never gets drawn/shuffled (starts in the command zone) --
  // curve/pips/sample-hand should reflect what's actually in the 99/60-card
  // library, same reasoning as brewlist_core.py's render_html.
  return brew.cards;
}}

function manaCurveData(cards) {{
  const buckets = {{}};
  for (let i = 0; i <= 7; i++) buckets[i] = {{ permanents: 0, spells: 0 }};
  cards.forEach(c => {{
    if (c.category === 'Lands' || c.category === 'Basic Lands') return;
    const b = Math.min(Math.round(c.cmc || 0), 7);
    if (c.category === 'Instants' || c.category === 'Sorceries') buckets[b].spells += c.quantity;
    else buckets[b].permanents += c.quantity;
  }});
  return Object.keys(buckets).map(k => ({{
    label: k === '7' ? '7+' : k, permanents: buckets[k].permanents, spells: buckets[k].spells,
  }}));
}}

function colorPipCounts(cards) {{
  const counts = {{ W: 0, U: 0, B: 0, R: 0, G: 0 }};
  cards.forEach(c => {{
    if (c.category === 'Lands' || c.category === 'Basic Lands') return;
    parseManaPips(c.mana_cost).forEach(p => {{
      WUBRG.forEach(col => {{ if (p.includes(col)) counts[col] += c.quantity; }});
    }});
  }});
  return counts;
}}

function renderDeckAnalysis() {{
  const cards = libraryCards();
  const total = cards.reduce((s, c) => s + c.quantity, 0);
  if (!total) {{
    document.getElementById('analysis-stat-line').textContent = 'Add some cards first.';
    document.getElementById('curve-chart').innerHTML = '';
    document.getElementById('color-breakdown').innerHTML = '';
    document.getElementById('sample-hand-stat').textContent = '';
    document.getElementById('sample-hand-cards').innerHTML = '';
    return;
  }}

  const allCmcs = cards.flatMap(c => Array(c.quantity).fill(c.cmc || 0));
  const avgCmc = allCmcs.reduce((s, v) => s + v, 0) / allCmcs.length;
  document.getElementById('analysis-stat-line').textContent = `Average mana value: ${{avgCmc.toFixed(2)}}`;

  const curve = manaCurveData(cards);
  const maxCount = Math.max(1, ...curve.map(b => b.permanents + b.spells));
  document.getElementById('curve-chart').innerHTML = curve.map(b => `
    <div class="curve-col" title="Mana value ${{b.label}}: ${{b.permanents + b.spells}} card(s)">
      <div class="curve-bar-wrap">
        <div class="curve-bar spells" style="height:${{b.spells / maxCount * 100}}%"></div>
        <div class="curve-bar permanents" style="height:${{b.permanents / maxCount * 100}}%"></div>
      </div>
      <div class="curve-label">${{b.label}}</div>
    </div>`).join('');

  const pips = colorPipCounts(cards);
  const totalPips = Math.max(1, Object.values(pips).reduce((s, v) => s + v, 0));
  document.getElementById('color-breakdown').innerHTML = WUBRG.map(c => `
    <div class="color-row">
      <img class="mana-icon" src="/static/mana/${{c}}.svg" alt="${{c}}" loading="lazy">
      <div class="color-bar-track" title="${{pips[c]}} pip(s) &middot; ${{Math.round(pips[c] / totalPips * 100)}}% of all symbols">
        <div class="color-bar" style="width:${{pips[c] / totalPips * 100}}%"></div>
      </div>
    </div>`).join('');

  const lands = cards.filter(c => c.category === 'Lands' || c.category === 'Basic Lands').reduce((s, c) => s + c.quantity, 0);
  const avgLandsInHand = 7 * lands / total;
  document.getElementById('sample-hand-stat').textContent = `Average number of lands in opening hand: ${{avgLandsInHand.toFixed(2)}}`;
}}

function drawSampleHand() {{
  const pool = [];
  libraryCards().forEach(c => {{ for (let i = 0; i < c.quantity; i++) pool.push(c); }});
  for (let i = pool.length - 1; i > 0; i--) {{
    const j = Math.floor(Math.random() * (i + 1));
    const tmp = pool[i]; pool[i] = pool[j]; pool[j] = tmp;
  }}
  document.getElementById('sample-hand-cards').innerHTML =
    pool.slice(0, 7).map(c => `<span class="hand-card">${{thumbHtml(c.scryfall_id, 'sample-hand-thumb card-thumb', undefined, c)}}${{isFoilCard(c.scryfall_id, c) ? '<span class="hand-star" title="Foil">\u2726</span>' : ''}}</span>`).join('');
}}

// Adding a batch of cards (Add All, the guided picker) used to re-render the whole builder once per card -- about
// 1.7 s of frozen page for a full 99-card batch. batchRender holds renders back and does a single one at the end.
let renderHold = 0, renderPending = false;
function batchRender(fn) {{
  renderHold++;
  try {{ fn(); }} finally {{
    renderHold--;
    if (!renderHold && renderPending) {{ renderPending = false; renderAll(); }}
  }}
}}
function renderAll() {{
  if (renderHold) {{ renderPending = true; return; }}
  renderGrid();
  renderCommanderSlot();
  renderDeckList();
  renderStats();
}}

fetch('/builder/collection-data')
  .then(r => r.json())
  .then(data => {{
    if (data.error) {{ showError(data.error); return; }}
    collection = data.cards;
    collectionIndex = {{}};
    collection.forEach(c => {{ collectionIndex[normalizeName(c.name)] = c; }});
    imageVersions = data.image_versions || {{}};
    surgeIds = new Set(data.surge || []);
    foilIds = new Set(collection.filter(c => c.foil && c.scryfall_id).map(c => c.scryfall_id));
    (data.flip_names || []).forEach(n => flipNames.add(n));
    for (const c of (data.cards || [])) if (c.scryfall_id && FLIP_LAYOUTS.includes(c.layout)) flippableIds.add(c.scryfall_id);
    annotateFilterCounts();
    renderAll();
    // A deck with no commander yet starts on the list of commanders you own -- the first thing to do.
    if (brew.format === 'commander' && !brew.commander && hasCommanderCards()) setCategoryFilter('Commander');
    loadTags();
    loadFlavorNames(0);
  }})
  .catch(() => showError('Could not load your collection.'));

document.getElementById('search').addEventListener('input', renderGrid);
document.getElementById('filter-category').addEventListener('change', () => {{
  updateCommanderPopularityControlsVisibility();
  renderGrid();
  renderCommanderSlot();
}});
document.getElementById('filter-color').addEventListener('change', renderGrid);
document.getElementById('filter-color-exact').addEventListener('change', renderGrid);
document.getElementById('edhrec-window').addEventListener('change', renderGrid);

// EDHREC data is deliberately never refreshed on a timer (see
// edhrec_data.py's module docstring) -- the only two times a background
// fetch runs at all are a one-time bootstrap (a window that's never been
// fetched at all, e.g. the very first time the Commander filter is ever
// opened) and an explicit click on the refresh icon. Either way it's a
// real live edhrec.com fetch taking several seconds, so this polls every
// 3s only WHILE the server reports one in progress, stopping the moment
// it's done (or after a generous safety cap, in case something wedges).
// ---- Commander completeness (see _score_commander in app.py): how much of a commander's deck your collection can fill
// with cards real decks play, instead of slot filler. Rated in the background; scores are kept until the collection changes.
{JOB_PROGRESS_JS}
let commanderScores = {{}};
let scoresPolling = false;
let sortDescending = false;
const gridSortSel = document.getElementById('grid-sort');
const sortDirBtn = document.getElementById('sort-dir');
function syncSortDir() {{
  sortDirBtn.innerHTML = sortDescending ? '&#8595;' : '&#8593;';
  sortDirBtn.title = sortDescending ? 'Descending (click for ascending)' : 'Ascending (click for descending)';
}}
syncSortDir();
// Each sort starts in the direction that puts the best first: completeness high to low, everything else low to high.
gridSortSel.addEventListener('change', () => {{ sortDescending = gridSortSel.value === 'complete'; syncSortDir(); renderGrid(); }});
sortDirBtn.addEventListener('click', () => {{ sortDescending = !sortDescending; syncSortDir(); renderGrid(); }});
// A commander's rating is just its percent, under the card image; the detail is in the hover.
function completenessChipHtml(card, category) {{
  if (category !== 'Commander' || !isCommanderEligible(card)) return '';
  const sc = commanderScores[normalizeName(card.name)];
  if (!sc) return '';
  if (sc.pct === undefined) return '<span class="pct-chip none" title="EDHREC has no deck data for this commander, so it can not be scored.">n/a</span>';
  const cls = sc.pct >= 85 ? 'good' : (sc.pct >= 70 ? 'ok' : 'bad');
  const tip = sc.pct + '% complete: ' + sc.backed + ' of the deck\u2019s ' + sc.nonland + ' non-land slots can be filled from your collection with cards EDHREC lists for '
    + card.name + ' decks. ' + sc.filler + ' would be slot filler' + (sc.empty ? ' and ' + sc.empty + ' would stay empty' : '') + '.'
    + (sc.core_total ? ' You own ' + sc.core_owned + ' of the ' + sc.core_total + ' signature cards EDHREC links most strongly to it.' : '')
    + (sc.deck_type ? ' Rated for its most common deck type on EDHREC (' + sc.deck_type + '), not every theme.' : '');
  return '<span class="pct-chip ' + cls + '" title="' + escapeHtml(tip) + '">' + sc.pct + '%</span>';
}}
// A thin stripe down the tile's left edge in the card's colors (split into segments for multicolor), like the deck tiles.
function ciStripeHtml(card) {{
  const colors = identityColors(card.color_identity);
  const step = 100 / colors.length;
  const bg = colors.length === 1 ? MANA_HEX[colors[0]]
    : 'linear-gradient(180deg, ' + colors.map((c, i) => MANA_HEX[c] + ' ' + (i * step) + '% ' + ((i + 1) * step) + '%').join(', ') + ')';
  return '<span class="ci-stripe" style="background:' + bg + '" aria-hidden="true"></span>';
}}
function thumbColHtml(card, category) {{
  const thumb = thumbHtml(card.scryfall_id, 'card-thumb', card.layout, card);
  const chip = completenessChipHtml(card, category);
  return chip ? '<div class="thumb-col">' + thumb + chip + '</div>' : thumb;
}}
function loadCommanderScores() {{
  fetch('/builder/commander-scores').then(r => r.json()).then(data => {{
    const had = Object.keys(commanderScores).length;
    commanderScores = data.scores || {{}};   // empty while a run is going: scores show once, when it is done
    const bar = document.getElementById('rate-progress');
    const status = document.getElementById('rate-status'), btn = document.getElementById('rate-commanders-btn');
    const rated = Object.values(commanderScores).filter(s => s.pct !== undefined).length;
    if (data.running) {{
      status.textContent = '';
      bar.innerHTML = jobBar('ratings', 'Scoring your commanders', data.done, data.total, 'done') + (data.current ? '<div class="ph-note">' + escapeHtml(data.current) + '</div>' : '');
      btn.disabled = true;
      btn.textContent = '\u2696 Scoring\u2026';
      if (!scoresPolling) {{ scoresPolling = true; setTimeout(() => {{ scoresPolling = false; loadCommanderScores(); }}, 4000); }}
    }} else {{
      bar.innerHTML = '';
      // Nothing is rated on its own: the button is the only way to start it, and it only re-rates what a collection change could touch.
      btn.disabled = !!rated && !data.pending;
      btn.textContent = !rated ? '\u2696 Score completeness' : (data.pending ? '\u2696 Re-score ' + data.pending + ' commander' + (data.pending === 1 ? '' : 's') : '\u2713 Scores up to date');
      btn.title = !rated ? 'Scores each commander you own by how much of its EDHREC deck your collection can fill. Takes a minute or two the first time.'
        : (data.pending ? 'Your collection changed since these were scored. This re-scores only the ' + data.pending + ' commanders whose colors the change touches, plus any new ones.' : 'Nothing has changed since these were rated.');
      status.textContent = rated ? rated + ' scored' : '';
    }}
    if (!data.running || had) renderGrid();   // while a run is going the grid only needs redrawing once, to drop old scores
  }}).catch(() => {{}});
}}
document.getElementById('rate-commanders-btn').addEventListener('click', () => {{
  document.getElementById('rate-status').textContent = 'Starting\u2026';
  fetch('/builder/commander-scores/start', {{ method: 'POST' }}).then(() => loadCommanderScores()).catch(() => {{}});
}});
loadCommanderScores();

let edhrecPolling = false;
function formatRelativeTime(epochSeconds) {{
  if (!epochSeconds) return null;
  const diff = Math.max(0, Date.now() / 1000 - epochSeconds);
  if (diff < 90) return 'just now';
  if (diff < 3600) return Math.round(diff / 60) + 'm ago';
  if (diff < 86400) return Math.round(diff / 3600) + 'h ago';
  return Math.round(diff / 86400) + 'd ago';
}}
function updateEdhrecStatus(data) {{
  const statusEl = document.getElementById('edhrec-status');
  const btn = document.getElementById('edhrec-refresh-btn');
  if (data.refreshing) {{
    statusEl.textContent = 'Refreshing rankings from EDHREC...';
    btn.disabled = true;
    return;
  }}
  btn.disabled = false;
  const win = (data.windows || {{}})[document.getElementById('edhrec-window').value];
  const when = win ? formatRelativeTime(win.fetched_at) : null;
  if (win && win.failed_at && (!win.fetched_at || win.failed_at > win.fetched_at)) {{
    statusEl.textContent = '\u26A0 Couldn\u2019t refresh rankings: ' + (win.failed_reason || 'EDHREC unavailable') + (when ? ` \u2014 showing the ones saved ${{when}}.` : '.');
    statusEl.style.color = 'var(--missing)';
    return;
  }}
  statusEl.style.color = '';
  statusEl.textContent = when ? `Rankings last updated ${{when}}` : '';
}}
function pollCommanderPopularity(attemptsLeft) {{
  fetch('/builder/commander-popularity')
    .then(r => r.json())
    .then(data => {{
      if (data.error) return;
      Object.assign(commanderPopularity, data.popularity || {{}});
      updateEdhrecStatus(data);
      renderGrid();
      if (data.refreshing && attemptsLeft > 0) {{
        edhrecPolling = true;
        setTimeout(() => pollCommanderPopularity(attemptsLeft - 1), 3000);
      }} else {{
        edhrecPolling = false;
      }}
    }})
    .catch(() => {{ edhrecPolling = false; }});
}}
function updateCommanderPopularityControlsVisibility() {{
  const isCommanderFilter = document.getElementById('filter-category').value === 'Commander';
  document.getElementById('commander-popularity-controls').style.display = isCommanderFilter ? 'flex' : 'none';
  if (isCommanderFilter) {{
    // Defaults on every time the Commander filter is chosen -- ranked
    // (most popular first) is almost always more useful than whatever
    // order the collection happened to load in. renderGrid() (called
    // right after this by the filter-category change listener) reads
    // the checkbox live, so setting it here is enough -- no extra
    // re-render needed.
    gridSortSel.value = 'rank'; sortDescending = false; syncSortDir();
    if (!edhrecPolling) pollCommanderPopularity(60);
  }} else if (gridSortSel.value === 'rank' || gridSortSel.value === 'complete') {{
    gridSortSel.value = 'name'; sortDescending = false; syncSortDir();
  }}
  [...gridSortSel.options].forEach(o => {{ if (o.dataset.cmd) {{ o.disabled = !isCommanderFilter; o.hidden = !isCommanderFilter; }} }});
}}
updateCommanderPopularityControlsVisibility();   // start with the commander-only sorts hidden
document.getElementById('edhrec-refresh-btn').addEventListener('click', () => {{
  const statusEl = document.getElementById('edhrec-status');
  const btn = document.getElementById('edhrec-refresh-btn');
  btn.disabled = true;
  fetch('/builder/commander-popularity/refresh', {{ method: 'POST' }})
    .then(r => r.json())
    .then(data => {{
      if (!data.started) {{
        const mins = Math.ceil((data.retry_after_seconds || 0) / 60);
        statusEl.textContent = `Refreshed too recently -- try again in about ${{mins}}m.`;
        btn.disabled = false;
        return;
      }}
      pollCommanderPopularity(60);
    }})
    .catch(() => {{ btn.disabled = false; }});
}});

const saveBtn = document.getElementById('save-btn');
// Saves the brew; resolves true once it is on disk.
function doSave() {{
  saveBtn.disabled = true;
  return fetch('/builder/save', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ deck_id: deckId, ...brew }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (data.error) {{ showError(data.error); return false; }}
      deckId = data.deck_id;
      lastSavedJson = JSON.stringify(brew);
      window.history.replaceState(null, '', '/builder?id=' + encodeURIComponent(deckId));
      updateSaveState();
      return true;
    }})
    .catch(() => {{ showError('Could not reach the server.'); return false; }})
    .finally(() => {{ saveBtn.disabled = false; }});
}}
saveBtn.addEventListener('click', doSave);

// The Save button says whether what is on screen is what is on disk: a pulsing dot and "Save changes" when it differs, a quiet
// "Saved ✓" once it matches. Checked on a short timer rather than from every place that edits the brew (cards, name, mix,
// theme, bracket, exclusions...), so nothing can be forgotten. The tab title gets a dot too, for when the tab is in the background.
const baseTitle = document.title;
function updateSaveState() {{
  const dirty = JSON.stringify(brew) !== lastSavedJson;
  const saved = !dirty && !!deckId;
  saveBtn.classList.toggle('dirty', dirty);
  saveBtn.classList.toggle('ghost', saved);
  const text = dirty ? 'Save changes' : (saved ? 'Saved \u2713' : 'Save');
  if (saveBtn.textContent !== text) saveBtn.textContent = text;
  const title = (dirty ? '\u2022 ' : '') + baseTitle;
  if (document.title !== title) document.title = title;
}}
setInterval(updateSaveState, 400);
updateSaveState();

// Leaving with unsaved changes (the Decks link, Back, closing the tab, reloading) asks first; the browser words the prompt itself.
// Saving first (Save, View full report) clears it.
let leavingOnPurpose = false;
window.addEventListener('beforeunload', (e) => {{
  if (leavingOnPurpose || JSON.stringify(brew) === lastSavedJson) return;
  e.preventDefault();
  e.returnValue = '';
}});

// A browser prompt cannot offer a third choice, so clicks on the app's own links (the Decks link) get a dialog of ours with
// Save and leave; Back, reload and closing the tab still get the browser's prompt above.
const leaveModal = document.getElementById('leave-modal');
const leaveError = document.getElementById('leave-error');
let leaveTo = '';
function closeLeave() {{ leaveModal.classList.remove('show'); leaveTo = ''; }}
function leaveNow(href) {{ leavingOnPurpose = true; window.location.href = href; }}
document.addEventListener('click', (e) => {{
  const a = e.target.closest && e.target.closest('a[href]');
  if (!a || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  if ((a.target && a.target !== '_self') || a.hasAttribute('download')) return;
  let u;
  try {{ u = new URL(a.href, window.location.href); }} catch (err) {{ return; }}
  // New deck asks even at the same address: a deck never saved is at /builder itself
  if (u.origin !== window.location.origin || (u.pathname === window.location.pathname && u.search === window.location.search && a.id !== 'new-deck-btn')) return;
  if (JSON.stringify(brew) === lastSavedJson) return;
  e.preventDefault();
  leaveTo = u.href;
  leaveError.style.display = 'none';
  leaveModal.classList.add('show');
  document.getElementById('leave-save').focus();
}}, true);
document.getElementById('leave-stay').addEventListener('click', closeLeave);
document.getElementById('leave-close').addEventListener('click', closeLeave);
document.getElementById('leave-discard').addEventListener('click', () => leaveNow(leaveTo));
document.getElementById('leave-save').addEventListener('click', () => {{
  const target = leaveTo;
  doSave().then(ok => {{
    if (ok) leaveNow(target);
    else {{ leaveError.textContent = 'Could not save, so you are still here. Try again, or leave without saving.'; leaveError.style.display = 'block'; }}
  }});
}});
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape' && leaveModal.classList.contains('show')) closeLeave(); }});

// ===== Price limit =====
// The settings are brew.price_limit, saved with the deck; the server does the limiting (brewlist/price_limit.py).
const plCard = document.getElementById('pl-card'), plTotal = document.getElementById('pl-total'), plCommander = document.getElementById('pl-commander');
function priceLimitOn() {{ return !!(brew.price_limit.card || brew.price_limit.total); }}
function showPriceLimit() {{
  const l = brew.price_limit;
  const parts = [l.card ? money(l.card) + ' a card' : '', l.total ? money(l.total) + ' deck' : ''].filter(Boolean);
  document.getElementById('pl-summary').textContent = parts.join(', ') || 'off';
}}
plCard.value = brew.price_limit.card || '';
plTotal.value = brew.price_limit.total || '';
plCommander.checked = brew.price_limit.commander !== false;
showPriceLimit();
[[plCard, 'card'], [plTotal, 'total']].forEach(([box, key]) => box.addEventListener('input', () => {{
  brew.price_limit[key] = Number(box.value) > 0 ? Number(box.value) : null;
  showPriceLimit();
}}));
plCommander.addEventListener('change', () => {{ brew.price_limit.commander = plCommander.checked; }});

// The price of a card you own, beside its name while a limit is on (a card to buy already says its price).
function ownPriceHtml(card) {{
  return priceLimitOn() && card.owned !== false && card.price != null
    ? '<span class="own-price" title="Today&#39;s price of your copy">' + money(card.price) + '</span>' : '';
}}
// What the deck comes to under the limit, from the server's note.
function priceNoteHtml(note) {{
  if (!note) return '';
  const who = note.commander ? 'commander included' : 'commander not counted';
  let text = 'Price limit: with these the deck comes to <b>' + money(note.cost) + '</b>' + (note.total ? ' of ' + money(note.total) : '') + ' (' + who + ').';
  if (note.over) text += ' That is <b>' + money(note.over) + ' over</b>: it is the cheapest deck the picker could fill from your cards.';
  if (note.card) text += ' No suggested card is over ' + money(note.card) + ', basic lands aside.';
  if (note.unpriced) text += ' ' + note.unpriced + (note.unpriced === 1 ? ' copy has no price and isn&#39;t counted.' : ' copies have no price and aren&#39;t counted.');
  return '<div class="hint price-note' + (note.over ? ' over' : '') + '">' + text + '</div>';
}}
// What n copies of a card add to the deck: the server's own figure where copies differ in price, else n times one.
function costOfCopies(c, n) {{ return c.costs && c.costs[n] != null ? c.costs[n] : (c.price || 0) * n; }}
// The running total in the step-by-step screen's footer: what is in the deck plus what is ticked.
function wizardPriceHtml() {{
  const note = wizard.meta.price;
  if (!note) return '';
  let sum = note.held;
  wizard.steps.forEach(step => {{
    wizardCards(step).forEach(c => {{ if (wizard.selected.has(wizardKey(c))) sum += costOfCopies(c, cardQty(c)); }});
    step.basics.forEach(b => {{ sum += costOfCopies(b, wizard.basicQty[b.name] || 0); }});
  }});
  const over = note.total && sum > note.total + 0.005;
  return ' &middot; <span class="wz-price' + (over ? ' over' : '') + '" title="Today&#39;s prices, ' + (note.commander ? 'commander included' : 'commander not counted') + '">about <b>'
    + money(sum) + '</b>' + (note.total ? ' of ' + money(note.total) + (over ? ' (over)' : '') : '') + '</span>';
}}
// Swaps the server left out because they would break the limit.
function priceDroppedHtml(n) {{
  return n ? '<div class="hint price-note">' + n + (n === 1 ? ' swap was' : ' swaps were') + ' left out: ' + (n === 1 ? 'it' : 'they') + ' would break your price limit.</div>' : '';
}}

// ===== Guided Suggest ("pick your own cards") =====
// The autopicker's choices come back pre-selected, grouped by deck role,
// along with the next-best alternates for each role -- the user reviews one
// role per step, swaps anything they disagree with, then everything chosen
// is added to the deck in one go (so Optimize/Analyze/Replace work as
// usual afterwards). Server side: /builder/suggest-pools.
//
// Spells first and Lands LAST on purpose: which lands/fixing a deck wants
// depends on the spells already chosen (color pips, colorless utility
// lands), so picking lands first would force that decision blind.
const WIZARD_ORDER = ['Synergy', 'Ramp', 'Draw', 'Interaction', 'Lands'];
const WIZARD_INFO = {{
  Synergy: {{ title: 'Creatures & Synergy', short: 'Synergy', blurb: 'The heart of the deck: creatures, win-conditions and the cards that make your commander work.' }},
  Ramp: {{ title: 'Ramp', short: 'Ramp', blurb: 'Mana rocks, mana creatures and land-fetching effects that get you to your big plays faster.' }},
  Draw: {{ title: 'Card Draw', short: 'Draw', blurb: 'Cards that keep your hand full.' }},
  Interaction: {{ title: 'Interaction', short: 'Interaction', blurb: 'Removal, counterspells and board wipes -- how you answer what your opponents do.' }},
  Lands: {{ title: 'Lands', short: 'Lands', blurb: 'Your mana base. Chosen last so it can match the spells you picked.' }},
}};
const wizardModal = document.getElementById('wizard-modal');
const wizardBody = document.getElementById('wizard-body');
const wizard = {{ steps: [], idx: 0, selected: new Set(), basicQty: {{}}, meta: {{}}, requestId: 0 }};
setupHoverPreview(wizardBody);

function wizardInfo(role) {{
  const info = WIZARD_INFO[role] || {{ title: role, short: role, blurb: '' }};
  // Constructed decks only have Lands/Synergy buckets, and "Synergy" reads
  // oddly without a commander to be synergistic with.
  if (role === 'Synergy' && brew.format !== 'commander') return Object.assign({{}}, info, {{ title: 'Spells & Threats', short: 'Spells', blurb: 'The heart of the deck: creatures, win-conditions and the spells that make it work.' }});
  return info;
}}
function wizardCards(step) {{ return step.picks.concat(step.alternates); }}
function wizardKey(card) {{ return normalizeName(card.name); }}
function wizardBasicCount(step) {{
  return (step.basics || []).reduce((n, b) => n + (wizard.basicQty[b.name] || 0), 0);
}}
function wizardBasicsHtml(step) {{
  if (!(step.basics || []).length) return '';
  return '<div class="wz-basics"><h4 class="wz-group-title">Basic lands</h4>'
    + '<div class="hint wz-tip">Split by the colored mana your picks need, after the nonbasic lands that earn a slot. Adjust freely &mdash; you can use up to the number you own.</div>'
    + '<div class="wz-basic-rows">' + step.basics.map(b => {{
      const q = wizard.basicQty[b.name] || 0;
      return '<div class="wz-basic" data-basic="' + escapeHtml(b.name) + '">'
        + thumbHtml(b.scryfall_id, 'card-thumb small')
        + '<span class="wz-basic-name">' + escapeHtml(b.name) + '</span>'
        + '<span class="hint wz-basic-meta">' + (b.pips || 0) + ' ' + escapeHtml(b.color) + ' pips &middot; ' + b.owned_quantity + ' available' + (priceLimitOn() && b.price != null && q ? ' &middot; ' + money(costOfCopies(b, q)) + ' for ' + q : '') + '</span>'
        + '<span class="wz-basic-step"><button type="button" class="btn ghost small qty-btn" data-basic-act="dec"' + (q <= 0 ? ' disabled' : '') + '>&minus;</button>'
        + '<b>' + q + '</b>'
        + '<button type="button" class="btn ghost small qty-btn" data-basic-act="inc"' + (q >= b.owned_quantity ? ' disabled' : '') + '>+</button></span>'
        + '</div>';
    }}).join('') + '</div></div>';
}}
function wizardStepSelectedCount(step) {{ return wizardCards(step).filter(c => wizard.selected.has(wizardKey(c))).reduce((n, c) => n + cardQty(c), 0) + wizardBasicCount(step); }}
function wizardTotalSelected() {{ return wizard.steps.reduce((n, s) => n + wizardStepSelectedCount(s), 0); }}

function wizardLoadPools(requestId) {{
  wizard.choosing = false;
  wizardBody.innerHTML = brewingHtml('Brewing your suggestions&hellip; <span style="opacity:.75">(checking your collection and EDHREC, may take a few seconds)</span>');
  document.getElementById('wizard-steps').innerHTML = '';
  setWizardFooter({{ back: false, next: false, accept: false, status: '' }});
  fetch('/builder/suggest-pools', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ deck_id: deckId,
      cards: brew.cards, commander: brew.commander, format: brew.format, target_format: brew.target_format,
      mix_targets: brew.mix_targets, mix_auto: mixAuto, intended_bracket: brew.intended_bracket,
      preferred_theme_tag_ids: brew.preferred_theme_tag_ids, preferred_theme_label: brew.preferred_theme_label,
      edhrec_theme: brew.edhrec_theme,
      excluded_set_codes: brew.excluded_set_codes, excluded_card_names: brew.excluded_card_names, price_limit: brew.price_limit,
    }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (requestId !== wizard.requestId || !wizardModal.classList.contains('show')) return; // closed/reopened while loading
      if (data.error) {{ closeWizard(); showError(data.error); return; }}
      applyMixCorrection(data.mix_correction);
      startWizard(data);
    }})
    .catch(() => {{
      if (requestId !== wizard.requestId) return;
      closeWizard();
      showError('Could not reach the server.');
    }});
}}

function openWizard() {{
  if (brew.format === 'commander' && !brew.commander) {{
    showError('Choose a commander first (click the star on an eligible card), then suggest cards.');
    return;
  }}
  const requestId = ++wizard.requestId;
  wizard.choosing = false;
  wizardModal.classList.add('show');
  document.getElementById('wizard-title').textContent = 'Suggest cards';
  document.getElementById('wizard-steps').innerHTML = '';
  setWizardFooter({{ back: false, next: false, accept: false, status: '' }});
  if (brew.format !== 'commander') {{ wizardLoadPools(requestId); return; }}
  // Commander decks first ask which way to build the commander (EDHREC's
  // tags for it), since each has its own synergies -- skipped when EDHREC
  // lists fewer than two, and never allowed to block the suggestions.
  wizardBody.innerHTML = brewingHtml('Looking up how this commander is built on EDHREC&hellip;');
  fetch('/builder/deck-types', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ commander: brew.commander, details: true }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (requestId !== wizard.requestId || !wizardModal.classList.contains('show')) return;
      const types = data.deck_types || [];
      if (types.length < 2) {{ wizardLoadPools(requestId); return; }}
      wizard.deckTypes = types;
      wizard.pickedType = (brew.edhrec_theme && types.some(t => t.slug === brew.edhrec_theme)) ? brew.edhrec_theme : types[0].slug;
      renderDeckTypeChoice();
    }})
    .catch(() => {{ if (requestId === wizard.requestId) wizardLoadPools(requestId); }});
}}

function renderDeckTypeChoice() {{
  wizard.choosing = true;
  document.getElementById('wizard-title').textContent = 'Suggest cards — choose a deck type';
  document.getElementById('wizard-steps').innerHTML = '';
  const num = v => (v == null ? '?' : Math.round(v));
  const tilts = [-9, -5, -1.5, 1.5, 5, 9];
  const html = '<div class="hint wz-tip">EDHREC lists the ways players build <b>' + escapeHtml(brew.commander.name) + '</b>, and each has its own card synergies. '
    + 'Picking one keeps the suggestions to a single plan instead of mixing them. You can change it later from the Deck type menu.</div>'
    + '<div class="wz-types">' + wizard.deckTypes.map((t, i) => {{
      const names = t.top_cards || [], ids = t.top_card_ids || [];
      const ownedCount = names.filter(n => collectionIndex[normalizeName(n)]).length;
      const fan = names.map((n, j) => ids[j] ? '<img class="wz-fan-card' + (collectionIndex[normalizeName(n)] ? '' : ' unowned') + '" src="' + scryfallImg(ids[j], 'small')
        + '" alt="" title="' + escapeHtml(n) + (collectionIndex[normalizeName(n)] ? '' : ' (not owned)') + '" style="--tilt:' + tilts[j % tilts.length] + 'deg;z-index:' + (10 - Math.abs(j - 2.5) * 2) + '" loading="lazy">' : '').join('');
      const bar = t.share ? Math.max(2, Math.round(t.share)) : 0;
      return '<div class="wz-type' + (t.slug === wizard.pickedType ? ' selected' : '') + '" data-type="' + escapeHtml(t.slug) + '">'
        + '<span class="wz-type-check">&#10003;</span>'
        + '<div class="wz-type-head"><b>' + escapeHtml(t.value) + '</b>' + (i === 0 ? ' <span class="wz-type-tag">most common</span>' : '') + '</div>'
        + '<div class="wz-type-share" title="' + escapeHtml(t.share_title) + '"><span class="wz-share-bar"><span style="width:' + bar + '%"></span></span>'
        + '<span class="wz-type-count">' + escapeHtml(t.share_label) + ' of tags</span></div>'
        + (fan ? '<div class="wz-fan">' + fan + '</div>' : '')
        + (names.length ? '<div class="wz-type-own">You own <b>' + ownedCount + '</b> of its top ' + names.length + ' cards</div>' : '')
        + (t.avg_creatures != null ? '<div class="wz-type-stats">avg ' + num(t.avg_creatures) + ' creatures &middot; ' + num(t.avg_planeswalkers) + ' planeswalkers</div>' : '')
        + '</div>';
    }}).join('') + '</div>';
  wizardBody.innerHTML = html;
  setWizardFooter({{ back: false, next: true, nextLabel: 'Continue →', accept: false, status: '' }});
}}

function confirmDeckType() {{
  const auto = wizard.deckTypes[0].slug;
  brew.edhrec_theme = wizard.pickedType === auto ? '' : wizard.pickedType;
  refreshAutoMix();
  renderDeckTypeSelect();
  wizardLoadPools(wizard.requestId);
}}

function startWizard(data) {{
  wizard.edhrecProblem = data.edhrec_problem || null;
  wizard.meta = {{ gcCap: data.gc_cap, gcExisting: data.gc_existing || 0, libraryTarget: data.library_target, libraryCount: data.library_count, deckType: data.deck_type || null, price: data.price_limit || null, short: data.short || null }};
  wizard.selected = new Set();
  wizard.basicQty = {{}};
  const byRole = {{}};
  (data.steps || []).forEach(s => {{ byRole[s.role] = s; }});
  wizard.steps = WIZARD_ORDER.filter(role => byRole[role]).map(role => {{
    const s = byRole[role];
    const step = {{
      role: role, needed: s.needed, target: s.target,
      picks: s.picks.map(c => Object.assign({{}}, c, {{ suggested: true }})),
      alternates: s.alternates.map(c => Object.assign({{}}, c, {{ suggested: false }})),
      basics: s.basics || [],
      note: s.note || '',
    }};
    step.basics.forEach(b => {{ wizard.basicQty[b.name] = b.quantity || 0; }});
    step.picks.forEach(c => wizard.selected.add(wizardKey(c)));
    return step;
  }}).filter(step => step.picks.length > 0 || step.basics.some(b => b.quantity > 0) || (step.needed > 0 && step.alternates.length > 0));
  wizard.idx = 0;
  if (!wizard.steps.length) {{
    document.getElementById('wizard-steps').innerHTML = '';
    wizardBody.innerHTML = '<div class="hint wz-loading">Nothing to suggest -- your deck may already be full, or nothing left fits the color/legality filters.</div>' + shortNoteHtml(wizard.meta.short);
    setWizardFooter({{ back: false, next: false, accept: false, status: '' }});
    return;
  }}
  renderWizard();
}}

function setWizardFooter(opts) {{
  document.getElementById('wizard-back').style.display = opts.back ? '' : 'none';
  document.getElementById('wizard-next').style.display = opts.next ? '' : 'none';
  document.getElementById('wizard-accept-all').style.display = opts.accept ? '' : 'none';
  document.getElementById('wizard-status').innerHTML = opts.status || '';
  if (opts.nextLabel) document.getElementById('wizard-next').textContent = opts.nextLabel;
}}

const FILLER_TIP = 'Only here to fill a slot: it is not on EDHREC&#39;s list for this commander&#39;s decks, or you had no more cards of your own for this job. The 500 most played cards in Commander are never counted as slot filler.';
function isFiller(card) {{ return card.basis === 'filler'; }}
// Keeps a fixed-position popup fully on screen: below its anchor if it fits, else above,
// else pinned to the bottom edge, and capped in height so it scrolls instead of running
// off the viewport. Call again whenever its content (and so its height) changes.
function placePopup(el, anchor, width) {{
  const margin = 8, r = anchor.getBoundingClientRect();
  el.style.maxHeight = Math.max(140, Math.min(320, window.innerHeight - 2 * margin)) + 'px';
  const h = el.offsetHeight;
  let top = r.bottom + 6;
  if (top + h > window.innerHeight - margin) {{
    const above = r.top - 6 - h;
    top = above >= margin ? above : Math.max(margin, window.innerHeight - margin - h);
  }}
  el.style.top = top + 'px';
  el.style.left = Math.max(margin, Math.min(r.left, window.innerWidth - width - margin)) + 'px';
}}

// A popup's list, a screenful at a time: `first` rows, then `step` more for each press of the button under them.
function pagedList(box, items, first, step, html) {{
  const list = document.createElement('div'), more = document.createElement('div');
  more.className = 'popup-more';
  box.append(list, more);
  let shown = 0;
  const draw = n => {{
    list.insertAdjacentHTML('beforeend', items.slice(shown, shown + n).map((it, i) => html(it, shown + i)).join(''));
    shown = Math.min(items.length, shown + n);
    const left = items.length - shown;
    more.innerHTML = left ? '<button type="button" class="btn ghost">Show ' + Math.min(step, left) + ' more (' + left + ' not shown)</button>' : '';
  }};
  // the click stops here: the button is redrawn, and a click on something no longer in the popup would read as one outside it
  more.addEventListener('click', e => {{ e.stopPropagation(); if (e.target.closest('button')) draw(step); }});
  draw(first);
}}
function notOwnedTagHtml(card) {{
  return collection.length && !collectionIndex[normalizeName(card.name)] ? '<span class="unowned-badge" title="Not in your collection">Not owned</span>' : '';
}}
function fillerBadgeHtml(card) {{
  return isFiller(card) ? '<span class="filler-badge" title="' + FILLER_TIP + '">Slot filler</span>' : '';
}}

// Multi-copy cards (Nazgul, Relentless Rats, ...) are suggested at their full
// allowed count, but you may want fewer. pickQty is the player's own number;
// until they touch the stepper the suggested quantity stands.
function cardQty(c) {{ return c.pickQty !== undefined ? c.pickQty : (c.quantity || 1); }}
function adjustableCopies(c) {{ return c.owned !== false && c.basis !== 'basic' && maxCopies(c.name) > 1; }}
function stepCopies(c, delta) {{
  c.pickQty = Math.max(1, Math.min(maxCopies(c.name), cardQty(c) + delta));
  return c.pickQty;
}}
function copiesStepperHtml(c, extraAttrs, cls) {{
  const q = cardQty(c), max = maxCopies(c.name);
  return '<span class="' + cls + '" title="How many copies to add (you own ' + max + ' usable)" ' + extraAttrs + '>'
    + '<button type="button" class="qty-mini" data-copies-act="dec"' + (q <= 1 ? ' disabled' : '') + '>&minus;</button>'
    + '<b>' + q + '</b>'
    + '<button type="button" class="qty-mini" data-copies-act="inc"' + (q >= max ? ' disabled' : '') + '>+</button></span>';
}}

function wizardTileHtml(card) {{
  const sel = wizard.selected.has(wizardKey(card));
  const gc = card.game_changer ? '<span class="wz-gc" title="On WotC&#39;s Game Changers list">GC</span>' : '';
  const badges = ownPriceHtml(card) + fillerBadgeHtml(card);
  return '<div class="wz-tile' + (sel ? ' selected' : '') + (isFiller(card) ? ' filler' : '') + '" data-key="' + escapeHtml(wizardKey(card)) + '" data-full="' + (scryfallImg(card.scryfall_id, 'normal') || '') + '">'
    + '<div class="wz-check" aria-hidden="true">&#10003;</div>'
    + '<button type="button" class="wz-avoid" title="Never suggest this card again for this deck" data-avoid="' + escapeHtml(wizardKey(card)) + '">&#128683;</button>'
    + thumbHtml(card.scryfall_id, 'card-thumb wz-img', card.layout)
    + '<div class="wz-name">' + escapeHtml(card.name) + (adjustableCopies(card) ? ' ' + copiesStepperHtml(card, 'data-copies-key="' + escapeHtml(wizardKey(card)) + '"', 'wz-copies') : (card.quantity > 1 ? ' <span class="wz-qty" title="This card allows several copies; all of them are suggested">&times;' + card.quantity + '</span>' : '')) + gc + '</div>'
    + '<div class="wz-reason" title="' + escapeHtml(card.reason) + '">' + escapeHtml(card.reason) + '</div>'
    + (badges ? '<div class="wz-badge-row">' + badges + '</div>' : '')
    + '</div>';
}}

function wizardGridHtml(cards) {{
  return '<div class="wz-grid">' + cards.map(wizardTileHtml).join('') + '</div>';
}}

function wizardGroupHtml(title, picks, alts) {{
  if (!picks.length && !alts.length) return '';
  let html = title ? '<h4 class="wz-group-title">' + escapeHtml(title) + '</h4>' : '';
  if (picks.length) html += wizardGridHtml(picks);
  if (alts.length) html += '<div class="wz-sub">Other options</div>' + wizardGridHtml(alts);
  return html;
}}

function renderWizard() {{
  const step = wizard.steps[wizard.idx];
  const info = wizardInfo(step.role);
  const last = wizard.idx === wizard.steps.length - 1;
  document.getElementById('wizard-title').textContent = 'Suggest cards — step ' + (wizard.idx + 1) + ' of ' + wizard.steps.length + ': ' + info.title;

  // Step chips: also the way to jump around / skip a step.
  document.getElementById('wizard-steps').innerHTML = wizard.steps.map((s, i) => {{
    const n = wizardStepSelectedCount(s);
    const done = s.needed > 0 && n >= s.needed;
    const pct = s.needed ? Math.min(100, Math.round(n / s.needed * 100)) : 100;
    return '<button type="button" class="wz-chip' + (i === wizard.idx ? ' active' : '') + (done ? ' done' : '') + '" data-step="' + i + '">'
      + '<span class="wz-chip-num">' + (done ? '&#10003;' : (i + 1)) + '</span>'
      + '<span class="wz-chip-text"><span class="wz-chip-label">' + escapeHtml(wizardInfo(s.role).short) + '</span>'
      + '<span class="wz-chip-count">' + n + '/' + s.needed + '</span></span>'
      + '<span class="wz-chip-bar"><span style="width:' + pct + '%"></span></span></button>';
  }}).join('');

  const n = wizardStepSelectedCount(step);
  const countClass = n < step.needed ? 'under' : (n === step.needed ? 'match' : 'over');
  const countNote = n < step.needed ? (step.needed - n) + ' short of the usual target'
    : (n === step.needed ? 'right on target' : (n - step.needed) + ' over the usual target');

  // Game Changers already in the deck count against the bracket cap too.
  let gcNote = '';
  if (wizard.meta.gcCap != null) {{
    const gcSelected = wizard.steps.reduce((total, s) => total + wizardCards(s).filter(c => c.game_changer && wizard.selected.has(wizardKey(c))).length, 0);
    const gcTotal = gcSelected + wizard.meta.gcExisting;
    if (gcTotal > wizard.meta.gcCap) {{
      gcNote = '<div class="wz-warn">Game Changers: ' + gcTotal + ' selected, but your intended bracket allows up to ' + wizard.meta.gcCap + '.</div>';
    }}
  }}

  const fillerSelected = wizardCards(step).filter(c => isFiller(c) && wizard.selected.has(wizardKey(c))).length;
  const fillerNote = fillerSelected
    ? ' &middot; <span class="filler-count" title="' + FILLER_TIP + '">' + fillerSelected + ' slot filler' + (fillerSelected === 1 ? '' : 's') + '</span>'
    : '';
  let html = edhrecBannerHtml(wizard.edhrecProblem) + '<div class="wz-intro"><span class="hint wz-blurb">' + escapeHtml(info.blurb) + '</span>'
    + '<span class="wz-count ' + countClass + '"><span class="wz-count-big"><b>' + n + '</b><span>/ ' + step.needed + '</span></span><span class="wz-count-note">' + countNote + fillerNote + '</span></span>'
    + '<span class="wz-tools">' + (wizard.meta.deckType ? '<button type="button" class="btn ghost small" data-wz="type" title="Pick a different EDHREC deck type for this commander (restarts the suggestions)">Deck type: ' + escapeHtml(wizard.meta.deckType.value || '') + ' &#9662;</button>' : '')
    + '<button type="button" class="btn ghost small" data-wz="none">Select none</button>'
    + '<button type="button" class="btn ghost small" data-wz="reset">Reset to suggested</button></span></div>'
    + gcNote
    + '<div class="hint wz-tip">Click a card to add or remove it. These are all your own cards; <b>Slot filler</b> means the card is only there to fill a slot: it isn&#39;t on EDHREC&#39;s list for your commander&#39;s decks, or you have no more cards for that job.</div>';

  if (wizard.meta.price && wizard.meta.price.over) html += priceNoteHtml(wizard.meta.price);
  if (step.note) html += '<div class="hint wz-tip" style="color:var(--accent);">' + escapeHtml(step.note) + '</div>';
  html += wizardBasicsHtml(step);
  if (step.role === 'Synergy') {{
    const isCreature = c => c.category === 'Creatures';
    html += wizardGroupHtml('Creatures', step.picks.filter(isCreature), step.alternates.filter(isCreature));
    html += wizardGroupHtml('Everything else', step.picks.filter(c => !isCreature(c)), step.alternates.filter(c => !isCreature(c)));
  }} else {{
    html += wizardGroupHtml(null, step.picks, step.alternates);
  }}
  const scrollTop = wizardBody.scrollTop;
  wizardBody.innerHTML = html;
  wizardBody.scrollTop = scrollTop;

  const total = wizard.meta.libraryCount + wizardTotalSelected();
  const over = total > wizard.meta.libraryTarget;
  setWizardFooter({{
    back: wizard.idx > 0, next: true, accept: !last, nextLabel: last ? 'Add ' + wizardTotalSelected() + ' cards to deck' : 'Next →',
    status: '<span class="wz-deckbar' + (over ? ' over' : '') + '"><span style="width:' + Math.min(100, Math.round(total / Math.max(1, wizard.meta.libraryTarget) * 100)) + '%"></span></span>'
      + '<span>Deck will have <b' + (over ? ' class="wz-over"' : '') + '>' + total + '</b> / ' + wizard.meta.libraryTarget + ' cards' + (over ? ' (over)' : '') + wizardPriceHtml() + '</span>',
  }});
}}

function wizardRefresh() {{ renderWizard(); }}

wizardBody.addEventListener('click', (e) => {{
  if (wizard.choosing) {{
    const typeEl = e.target.closest('[data-type]');
    if (typeEl) {{ wizard.pickedType = typeEl.dataset.type; renderDeckTypeChoice(); }}
    return;
  }}
  const basicBtn = e.target.closest('[data-basic-act]');
  if (basicBtn) {{
    const row = basicBtn.closest('[data-basic]');
    const step = wizard.steps[wizard.idx];
    const b = step.basics.find(x => x.name === row.dataset.basic);
    const delta = basicBtn.dataset.basicAct === 'inc' ? 1 : -1;
    wizard.basicQty[b.name] = Math.max(0, Math.min(b.owned_quantity, (wizard.basicQty[b.name] || 0) + delta));
    wizardRefresh();
    return;
  }}
  const copiesBtn = e.target.closest('[data-copies-act]');
  if (copiesBtn) {{
    const key = copiesBtn.closest('[data-copies-key]').dataset.copiesKey;
    const card = wizardCards(wizard.steps[wizard.idx]).find(c => wizardKey(c) === key);
    if (card) {{
      stepCopies(card, copiesBtn.dataset.copiesAct === 'inc' ? 1 : -1);
      wizard.selected.add(key);  // choosing a number means you want the card
      wizardRefresh();
    }}
    return;
  }}
  if (e.target.closest('a')) return; // purchase links just open
  const avoidBtn = e.target.closest('[data-avoid]');
  if (avoidBtn) {{
    const key = avoidBtn.dataset.avoid;
    const step = wizard.steps[wizard.idx];
    const card = wizardCards(step).find(c => wizardKey(c) === key);
    if (card) {{
      avoidCard(card.name);
      wizard.selected.delete(key);
      ['picks', 'alternates'].forEach(k => {{ step[k] = step[k].filter(c => wizardKey(c) !== key); }});
      wizardRefresh();
    }}
    return;
  }}
  const tool = e.target.closest('[data-wz]');
  if (tool) {{
    if (tool.dataset.wz === 'type') {{ openWizard(); return; }}
    const step = wizard.steps[wizard.idx];
    if (tool.dataset.wz === 'none') {{ wizardCards(step).forEach(c => wizard.selected.delete(wizardKey(c))); step.basics.forEach(b => {{ wizard.basicQty[b.name] = 0; }}); }}
    if (tool.dataset.wz === 'reset') {{
      wizardCards(step).forEach(c => wizard.selected.delete(wizardKey(c)));
      step.picks.forEach(c => wizard.selected.add(wizardKey(c)));
      step.basics.forEach(b => {{ wizard.basicQty[b.name] = b.quantity || 0; }});
    }}
    wizardRefresh();
    return;
  }}
  const tile = e.target.closest('.wz-tile');
  if (tile) {{
    const key = tile.dataset.key;
    if (wizard.selected.has(key)) wizard.selected.delete(key); else wizard.selected.add(key);
    wizardRefresh();
  }}
}});

document.getElementById('wizard-steps').addEventListener('click', (e) => {{
  const chip = e.target.closest('[data-step]');
  if (chip) {{ wizard.idx = Number(chip.dataset.step); renderWizard(); wizardBody.scrollTop = 0; }}
}});
document.getElementById('wizard-back').addEventListener('click', () => {{
  if (wizard.idx > 0) {{ wizard.idx -= 1; renderWizard(); wizardBody.scrollTop = 0; }}
}});
document.getElementById('wizard-next').addEventListener('click', () => {{
  if (wizard.choosing) {{ confirmDeckType(); return; }}
  if (wizard.idx < wizard.steps.length - 1) {{ wizard.idx += 1; renderWizard(); wizardBody.scrollTop = 0; }}
  else finishWizard();
}});
document.getElementById('wizard-accept-all').addEventListener('click', finishWizard);

function closeWizard() {{ wizard.requestId += 1; wizardModal.classList.remove('show'); }}
document.getElementById('wizard-close').addEventListener('click', closeWizard);
// Deliberately NOT closing on a click outside the box (unlike the Analyze
// modal): this one holds in-progress choices, and a stray click on the
// backdrop shouldn't throw them away.
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape' && wizardModal.classList.contains('show')) closeWizard(); }});

function finishWizard() {{
  const toAdd = [];
  wizard.steps.forEach(step => wizardCards(step).forEach(c => {{
    if (wizard.selected.has(wizardKey(c)) && !findCard(c.name)) toAdd.push(c);
  }}));
  let basicsAdded = 0;
  batchRender(() => {{
    toAdd.forEach(c => addCard(c, cardQty(c)));
    wizard.steps.forEach(step => step.basics.forEach(b => {{
      const n = wizard.basicQty[b.name] || 0;
      if (n > 0) {{ addCard(b, n); basicsAdded += n; }}
    }}));
  }});
  closeWizard();
  const panel = document.getElementById('suggestions-panel');
  const addedTotal = toAdd.reduce((n, c) => n + cardQty(c), 0) + basicsAdded;
  let html = '<div class="hint" style="margin:0 0 6px;">Added ' + addedTotal + ' card' + (addedTotal === 1 ? '' : 's') + (basicsAdded ? ' (including ' + basicsAdded + ' basic lands)' : '') + ' from your guided picks. Use Optimize, Analyze or the swap button on any card to keep refining.</div>';
  html += shortNoteHtml(wizard.meta.short);
  const fillers = toAdd.filter(isFiller);
  if (fillers.length) {{
    html += '<div class="filler-note" style="margin-top:8px;"><b>' + fillers.length + ' slot filler' + (fillers.length === 1 ? '' : 's') + ' added</b> (only there to fill a slot; worth a look): '
      + fillers.map(c => escapeHtml(c.name)).join(', ') + '.</div>';
  }}
  panel.innerHTML = html;
}}

document.getElementById('guided-suggest-btn').addEventListener('click', openWizard);

const suggestBtn = document.getElementById('suggest-btn');
suggestBtn.addEventListener('click', () => {{
  suggestBtn.disabled = true;
  // Same "don't leave the panel blank/stale while a live call is in
  // flight" fix as Optimize -- usually fast (local heuristics), but a
  // commander whose EDHREC synergy data isn't cached yet costs a real
  // live fetch first.
  document.getElementById('suggestions-panel').innerHTML = brewingHtml('Finding suggestions&hellip;');
  const batchBody = JSON.stringify({{ deck_id: deckId,
    cards: brew.cards, commander: brew.commander, format: brew.format, target_format: brew.target_format,
    mix_targets: brew.mix_targets, mix_auto: mixAuto, intended_bracket: brew.intended_bracket,
    preferred_theme_tag_ids: brew.preferred_theme_tag_ids, preferred_theme_label: brew.preferred_theme_label,
    edhrec_theme: brew.edhrec_theme,
    excluded_set_codes: brew.excluded_set_codes, excluded_card_names: brew.excluded_card_names, price_limit: brew.price_limit,
  }});
  fetch('/builder/suggest', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: batchBody,
  }})
    .then(r => r.json())
    .then(data => {{
      if (data.error) {{ showError(data.error); return; }}
      applyMixCorrection(data.mix_correction);
      const panel = document.getElementById('suggestions-panel');
      panel.innerHTML = edhrecBannerHtml(data.edhrec_problem) + '<h4 style="font-size:0.8rem;color:var(--text-dim);text-transform:uppercase;letter-spacing:0.03em;">Suggestions</h4>';
      if (!data.suggestions.length) {{
        panel.innerHTML += '<div class="hint" style="margin:0;">No suggestions -- your deck may already be full, or nothing left fits the color/legality filters' + (data.price_limit ? ' or your price limit' : '') + '.</div>' + shortNoteHtml(data.short);
        return;
      }}
      if (data.deck_type) {{
        panel.insertAdjacentHTML('beforeend', '<div class="hint" style="margin:0 0 6px;">Using EDHREC deck type: <b>' + escapeHtml(data.deck_type.value || '') + '</b>' + (data.deck_type.auto ? ' (most common &mdash; change it in the Deck type menu)' : '') + '</div>');
      }}
      panel.insertAdjacentHTML('beforeend', priceNoteHtml(data.price_limit) + shortNoteHtml(data.short));
      const fillerCount = data.suggestions.filter(isFiller).length;
      if (fillerCount) {{
        panel.insertAdjacentHTML('beforeend', '<div class="filler-note"><b>' + fillerCount + ' of ' + data.suggestions.length + '</b> picks are <b>slot fillers</b>, only there to fill a slot: not on EDHREC&#39;s list for your commander&#39;s decks, or filling a job you have no more cards for.</div>');
      }}
      // Tracks which suggestions haven't been individually added yet, so
      // "+ Add All" reflects reality instead of a stale snapshot -- without
      // this, adding every suggestion one-by-one via its own "+ Add" left
      // "+ Add All" sitting there with the original count, and clicking it
      // would try to re-add cards already in the deck.
      let remaining = data.suggestions.slice();
      const addAllBtn = Object.assign(document.createElement('button'), {{
        className: 'btn ghost small', style: 'margin-bottom:8px;margin-right:8px;',
        onclick: async () => {{
          // Spinner first (and let it paint), then add the whole batch with a single re-render.
          addAllBtn.disabled = true; addAllBtn.classList.add('busy'); addAllBtn.textContent = 'Adding\u2026';
          await new Promise(r => requestAnimationFrame(() => setTimeout(r, 0)));
          batchRender(() => remaining.forEach(sg => addCard(sg, cardQty(sg))));
          panel.innerHTML = '';
        }},
      }});
      const dismissAllBtn = Object.assign(document.createElement('button'), {{
        className: 'btn ghost small', textContent: 'Dismiss All', style: 'margin-bottom:8px;',
        title: 'Discard this batch of suggestions without adding any of them',
        onclick: () => {{ panel.innerHTML = ''; }},
      }});
      function refreshAddAllBtn() {{
        addAllBtn.textContent = `+ Add All (${{remaining.reduce((n, sg) => n + cardQty(sg), 0)}})`;
        addAllBtn.style.display = remaining.length ? '' : 'none';
        dismissAllBtn.style.display = remaining.length ? '' : 'none';
      }}
      refreshAddAllBtn();
      panel.append(addAllBtn, dismissAllBtn);
      // Grouped by card type (same order as a saved deck's own report --
      // see BUCKET_ORDER above) instead of one flat list, so a batch of
      // suggestions reads as organized sections rather than creatures,
      // lands, and instants all interleaved in whatever order the
      // heuristic happened to pick them.
      const byCategory = {{}};
      data.suggestions.forEach(s => {{ (byCategory[s.category] = byCategory[s.category] || []).push(s); }});
      const categoriesPresent = BUCKET_ORDER.filter(cat => byCategory[cat] && byCategory[cat].length);
      Object.keys(byCategory).forEach(cat => {{ if (!categoriesPresent.includes(cat)) categoriesPresent.push(cat); }});
      categoriesPresent.forEach(cat => {{
        const header = document.createElement('div');
        header.className = 'hint';
        header.style.cssText = 'margin:10px 0 4px;font-weight:600;';
        // Counted in cards, not rows: a basic-land row or a Nazgul row stands for several copies
        // (the header used to say "Lands (24)" for a batch that added 37 lands).
        let catRows = byCategory[cat].slice();
        const updateCatHeader = () => {{ header.textContent = `${{cat}} (${{catRows.reduce((n, sg) => n + cardQty(sg), 0)}})`; }};
        updateCatHeader();
        panel.appendChild(header);
        byCategory[cat].forEach(s => {{
          const row = document.createElement('div');
          row.className = 'suggestion-row';
          row.dataset.full = scryfallImg(s.scryfall_id, 'normal') || '';
          row.innerHTML = `<span class="row-name">${{thumbHtml(s.scryfall_id, 'card-thumb small', s.layout, s)}}<span>${{s.name}}${{foilMarkHtml(s.scryfall_id, s)}}${{adjustableCopies(s) ? ' ' + copiesStepperHtml(s, '', 'row-copies') : (s.quantity > 1 ? ' <b>&times;' + s.quantity + '</b>' : '')}} ${{colorIconsHtml(s.color_identity)}}${{ownPriceHtml(s)}}${{fillerBadgeHtml(s)}}<div class="reason">${{s.reason}}</div></span></span>`;
          const fillerPill = row.querySelector('.filler-badge');
          if (fillerPill) {{
            fillerPill.classList.add('filler-link');
            fillerPill.setAttribute('role', 'button');
            fillerPill.tabIndex = 0;
            fillerPill.title = 'Slot filler -- click to swap it: your cards on one side, cards to buy on the other';
            fillerPill.textContent = 'Slot filler \u25BE';
            const open = (ev) => {{
              ev.stopPropagation();
              openSwapBox(s, {{ skip: remaining.map(x => x.name), onPick: chosen => {{ addCard(chosen); dropRow(); }} }});
            }};
            fillerPill.addEventListener('click', open);
            fillerPill.addEventListener('keydown', (ev) => {{ if (ev.key === 'Enter' || ev.key === ' ') {{ ev.preventDefault(); open(ev); }} }});
          }}
          row.addEventListener('click', (ev) => {{
            const btn = ev.target.closest('[data-copies-act]');
            if (!btn) return;
            ev.stopPropagation();
            stepCopies(s, btn.dataset.copiesAct === 'inc' ? 1 : -1);
            const stepper = row.querySelector('.row-copies');
            stepper.querySelector('b').textContent = cardQty(s);
            stepper.querySelector('[data-copies-act="dec"]').disabled = cardQty(s) <= 1;
            stepper.querySelector('[data-copies-act="inc"]').disabled = cardQty(s) >= maxCopies(s.name);
            refreshAddAllBtn();
            updateCatHeader();
          }});
          const dropRow = () => {{
            row.remove();
            remaining = remaining.filter(x => x !== s);
            refreshAddAllBtn();
            catRows = catRows.filter(x => x !== s);
            if (!catRows.length) header.remove(); else updateCatHeader();
          }};
          const addBtn = Object.assign(document.createElement('button'), {{
            className: 'btn ghost tile-icon-btn', textContent: '+',
            title: 'Add to deck',
            onclick: () => {{ addCard(s, cardQty(s)); dropRow(); }},
          }});
          const avoidBtn = Object.assign(document.createElement('button'), {{
            className: 'btn ghost tile-icon-btn', textContent: '🚫', title: 'Never suggest this card again for this deck',
            onclick: () => {{ avoidCard(s.name); dropRow(); }},
          }});
          const actions = Object.assign(document.createElement('div'), {{ className: 'suggestion-actions' }});
          if (s.basis === 'basic') actions.append(addBtn); else actions.append(addBtn, avoidBtn);
          row.appendChild(actions);
          panel.appendChild(row);
        }});
      }});
    }})
    .catch(() => showError('Could not reach the server.'))
    .finally(() => {{ suggestBtn.disabled = false; }});
}});

// Swap proposals (an add and a cut each) with Apply / Apply All / Dismiss All; shared by Optimize Deck and New cards.
function renderSwapProposals(panel, data) {{
  if (!data.proposals.length) return;
  // Same "remaining reflects reality" pattern as Suggest's Add All --
  // applying one swap can change what a *later* swap in this same
  // batch would cut (two proposals could target the same filler
  // card), so re-fetching after Apply All is the honest way to
  // confirm the deck's actual state rather than trusting this batch.
  let remaining = data.proposals.slice();
  function applySwap(p) {{
    removeCard(p.remove.name);
    addCard(p.add);
    // Recorded onto the brew (not just applied) so Analyze Deck and
    // the full report can show an "Optimizations applied" log of the
    // swaps made. Labelled as already-done on purpose: it used to be
    // headed "Further Optimizations", which reads as still pending
    // (real, repeated user report: Terror of the Peaks listed after it
    // had been added).
    brew.further_optimizations.push(`+ ${{p.add.name}} (${{p.reason}}) — cut ${{p.remove.name}}`);
  }}
  const applyAllBtn = Object.assign(document.createElement('button'), {{
    className: 'btn ghost small', style: 'margin-bottom:8px;margin-right:8px;',
    onclick: () => {{ remaining.forEach(applySwap); panel.innerHTML = ''; }},
  }});
  const dismissAllBtn = Object.assign(document.createElement('button'), {{
    className: 'btn ghost small', textContent: 'Dismiss All', style: 'margin-bottom:8px;',
    title: 'Discard these swap proposals without applying any of them',
    onclick: () => {{ panel.innerHTML = ''; }},
  }});
  function refreshApplyAllBtn() {{
    applyAllBtn.textContent = `Apply All (${{remaining.length}})`;
    applyAllBtn.style.display = remaining.length ? '' : 'none';
    dismissAllBtn.style.display = remaining.length ? '' : 'none';
  }}
  refreshApplyAllBtn();
  panel.append(applyAllBtn, dismissAllBtn);
  data.proposals.forEach(p => {{
    const row = document.createElement('div');
    row.className = 'suggestion-row';
    row.dataset.full = scryfallImg(p.add.scryfall_id, 'normal') || '';
    // Shows what the combo actually DOES (produces), not just which
    // cards are involved -- a real user question this answers
    // directly: "i dont understand this combo" for a proposal that
    // previously only named the two cards with no payoff or
    // explanation. Same details-link convention the Analyze modal's
    // own Combo Reference section already uses.
    const producesText = (p.produces && p.produces.length) ? ` &rarr; ${{p.produces.join(', ')}}` : '';
    const detailsLink = p.url ? ` <a href="${{p.url}}" target="_blank" rel="noopener">(details)</a>` : '';
    row.innerHTML = `<span class="row-name">${{thumbHtml(p.add.scryfall_id, 'card-thumb small', p.add.layout, p.add)}}<span>+ ${{p.add.name}}${{foilMarkHtml(p.add.scryfall_id, p.add)}} ${{colorIconsHtml(p.add.color_identity)}}${{ownPriceHtml(p.add)}}<div class="reason">${{p.reason}}${{producesText}} &mdash; cuts ${{p.remove.name}}${{detailsLink}}</div></span></span>`;
    const applyBtn = Object.assign(document.createElement('button'), {{
      className: 'btn ghost small', textContent: 'Apply',
      onclick: () => {{
        applySwap(p);
        row.remove();
        remaining = remaining.filter(x => x !== p);
        refreshApplyAllBtn();
      }},
    }});
    row.appendChild(applyBtn);
    panel.appendChild(row);
  }});
}}

// Cards added to the collection since the brew was saved: swaps where a new card beats one already in the deck. Renders into
// `box` (a section of the Optimize results); resolves when done.
function checkNewCards(since, box) {{
  box.innerHTML = '<h4 style="font-size:0.8rem;color:var(--text-dim);text-transform:uppercase;letter-spacing:0.03em;">New cards</h4>';
  const head = document.createElement('div');
  head.className = 'hint';
  head.style.cssText = 'margin:0 0 8px;display:flex;flex-wrap:wrap;gap:6px;align-items:center;';
  const dateIn = Object.assign(document.createElement('input'), {{ type: 'date', value: since || '' }});
  dateIn.style.cssText = 'height:32px;box-sizing:border-box;padding:0 6px;font-size:0.8rem;';
  const go = Object.assign(document.createElement('button'), {{ className: 'btn ghost small', textContent: 'Check', onclick: () => checkNewCards(dateIn.value, box) }});
  go.style.cssText = 'height:32px;box-sizing:border-box;padding-top:0;padding-bottom:0;';
  head.append('Cards added to your collection since', dateIn, go);
  box.appendChild(head);
  if (!brew.cards.length) {{ head.append(' -- the deck has no cards to compare them with.'); return Promise.resolve(); }}
  if (!since) {{ head.append(' -- pick a date.'); return Promise.resolve(); }}
  const status = document.createElement('div');
  status.innerHTML = brewingHtml('Comparing new cards with the deck&hellip;');
  box.appendChild(status);
  return fetch('/builder/new-cards', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ deck_id: deckId,
      since, cards: brew.cards, commander: brew.commander, target_format: brew.target_format,
      intended_bracket: brew.intended_bracket, edhrec_theme: brew.edhrec_theme, excluded_set_codes: brew.excluded_set_codes,
      excluded_card_names: brew.excluded_card_names, further_optimizations: brew.further_optimizations, price_limit: brew.price_limit,
    }}),
  }})
    .then(r => r.json())
    .then(data => {{
      status.remove();
      if (data.error) {{ showError(data.error); return; }}
      const note = (html) => {{ const d = document.createElement('div'); d.className = 'hint'; d.style.margin = '0 0 8px'; d.innerHTML = html; box.appendChild(d); }};
      const plural = (n, w) => n + ' ' + w + (n === 1 ? '' : 's');
      if (!data.new) {{ note('No cards were added to your collection on or after ' + escapeHtml(data.since) + '.'); return; }}
      if (data.price_dropped) box.insertAdjacentHTML('beforeend', priceDroppedHtml(data.price_dropped));
      note(plural(data.new, 'card') + ' added since ' + escapeHtml(data.since) + '; ' + data.fit + ' could go in this deck (legal, in its colors, not already in it); ' + plural(data.proposals.length, 'swap') + ' would clearly improve it.');
      if (data.problem) {{ note(escapeHtml(data.problem)); return; }}
      renderSwapProposals(box, data);
      if (data.others && data.others.length) {{
        const d = document.createElement('details');
        d.style.cssText = 'margin:6px 0 10px;font-size:0.82rem;color:var(--text-dim);';
        d.innerHTML = '<summary style="cursor:pointer;">' + (data.proposals.length ? 'Other new cards that fit' : 'New cards that fit') + ' but beat nothing in the deck (' + data.others.length + ')</summary><div style="margin-top:6px;">' + data.others.map(c => escapeHtml(c.name)).join(', ') + '</div>';
        box.appendChild(d);
      }}
    }})
    .catch(() => {{ status.remove(); showError('Could not reach the server.'); }});
}}

// Optimize Deck: one-card-away combos (live Commander Spellbook call) and, for a saved brew, upgrades from cards added to the
// collection since it was last saved. The two run side by side and each fills its own section.
const optimizeBtn = document.getElementById('optimize-btn');
optimizeBtn.addEventListener('click', () => {{
  optimizeBtn.disabled = true;
  const panel = document.getElementById('suggestions-panel');
  panel.innerHTML = '';
  const comboBox = document.createElement('div');
  panel.appendChild(comboBox);
  const runs = [];
  if (savedOn) {{
    const newBox = document.createElement('div');
    newBox.style.marginTop = '12px';
    panel.appendChild(newBox);
    runs.push(checkNewCards(savedOn, newBox));
  }}
  // Real, user-reported gap: this can make a live Commander Spellbook API
  // call (genuinely a couple of seconds, not instant) with zero visual
  // feedback otherwise, so a slow-but-working request looked like "nothing
  // happened." Same loading-hint pattern the Analyze modal's own live
  // Commander Spellbook call uses.
  comboBox.innerHTML = brewingHtml('Checking for combos&hellip;');
  runs.push(fetch('/builder/optimize', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ deck_id: deckId,
      cards: brew.cards, commander: brew.commander, format: brew.format, target_format: brew.target_format,
      intended_bracket: brew.intended_bracket, edhrec_theme: brew.edhrec_theme, excluded_set_codes: brew.excluded_set_codes,
      excluded_card_names: brew.excluded_card_names, price_limit: brew.price_limit,
    }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (data.error) {{ comboBox.innerHTML = ''; showError(data.error); return; }}
      comboBox.innerHTML = '<h4 style="font-size:0.8rem;color:var(--text-dim);text-transform:uppercase;letter-spacing:0.03em;">Combo Optimizations</h4>';
      if (!data.proposals.length) {{
        comboBox.innerHTML += priceDroppedHtml(data.price_dropped) + '<div class="hint" style="margin:0;">No one-card-away combos found with a safe card to swap out -- your deck may already have every completable combo, or nothing left fits without bumping something already earning its slot.</div>';
        return;
      }}
      comboBox.insertAdjacentHTML('beforeend', priceDroppedHtml(data.price_dropped));
      renderSwapProposals(comboBox, data);
    }})
    .catch(() => {{ comboBox.innerHTML = ''; showError('Could not reach the server.'); }}));
  Promise.all(runs).finally(() => {{ optimizeBtn.disabled = false; }});
}});

// Unlike every other "reason" string in this page (all template-generated
// from a bounded set of phrases), AI-build log lines/reasons/summary are
// genuinely free-form model output -- escape before any innerHTML use.
function escapeHtml(s) {{
  const div = document.createElement('div');
  div.textContent = s == null ? '' : String(s);
  return div.innerHTML;
}}

// Maybeboard entries are informational + actionable (unlike the static
// Further Optimizations trail) -- each gets its own "+ Add" since the
// whole point is the player deciding, not the AI committing a swap it
// wasn't confident about. Re-run after adding one so the list reflects
// what's left, same "remaining reflects reality" pattern used elsewhere.
function renderMaybeboard() {{
  const list = brew.maybeboard || [];
  document.getElementById('maybeboard-block').style.display = list.length ? 'block' : 'none';
  const container = document.getElementById('maybeboard-list');
  container.innerHTML = '';
  list.forEach(c => {{
    const row = document.createElement('div');
    row.className = 'suggestion-row';
    row.dataset.full = scryfallImg(c.scryfall_id, 'normal') || '';
    const replacesNote = c.replaces ? ` &mdash; could replace ${{escapeHtml(c.replaces)}}` : '';
    row.innerHTML = `<span class="row-name">${{thumbHtml(c.scryfall_id, 'card-thumb small', layoutFor(c), c)}}<span>${{escapeHtml(c.name)}}${{foilMarkHtml(c.scryfall_id, c)}} ${{colorIconsHtml(c.color_identity)}}<div class="reason">${{escapeHtml(c.reason)}}${{replacesNote}}</div></span></span>`;
    const addBtn = Object.assign(document.createElement('button'), {{
      className: 'btn ghost tile-icon-btn', textContent: '+', title: 'Add to deck',
      onclick: () => {{
        addCard(c);
        brew.maybeboard = brew.maybeboard.filter(x => x !== c);
        renderMaybeboard();
      }},
    }});
    row.appendChild(addBtn);
    container.appendChild(row);
  }});
}}

// Confirmed live against Moxfield's and Archidekt's own decklist-import
// UI: both accept plain "qty Name" lines, and both accept an optional
// "(SET) CollectorNumber" suffix to pin the exact printing rather than
// defaulting to whichever one the site prefers. Neither needs the
// commander marked in the pasted text -- Moxfield sets it via its own
// separate "Commander" search field on the new-deck form, and Archidekt
// lets you flag it after import -- so this is one plain list, commander
// included, with a callout telling you its name to set manually.
function decklistLine(c) {{
  const printing = (c.set_code && c.collector_number) ? ` (${{c.set_code.toUpperCase()}}) ${{c.collector_number}}` : '';
  return `${{c.quantity}} ${{c.name}}${{printing}}`;
}}

function buildDecklistText() {{
  const lines = [];
  if (brew.commander) lines.push(decklistLine(brew.commander));
  brew.cards.forEach(c => lines.push(decklistLine(c)));
  return lines.join('\\n');
}}

// ---- Import Decklist: parse pasted text and rebuild a deck from the collection.
// Accepts our own Copy Decklist output ("1 Sol Ring (EOC) 57"), Moxfield/
// Archidekt style lines ("1x Sol Ring (eoc) 57 *F*", "[Ramp]"), plain names,
// and section headers (Commander / Deck / Sideboard / Maybeboard).
function parseDecklistText(text) {{
  const entries = [];
  let section = 'main';
  let sawCommanderHeader = false;
  (text || '').split(/\\r?\\n/).forEach(raw => {{
    let line = raw.replace(/[‘’]/g, "'").trim();
    if (!line || /^\\/\\//.test(line)) return;
    const hdr = line.match(/^(commanders?|deck|main(?:deck|board)?|sideboard|maybeboard|companion)\\s*:?$/i);
    if (hdr) {{
      const h = hdr[1].toLowerCase();
      section = h.startsWith('commander') ? 'commander' : (/side|maybe|companion/.test(h) ? 'skip' : 'main');
      if (section === 'commander') sawCommanderHeader = true;
      return;
    }}
    if (/^sb:\\s*/i.test(line)) return;               // Moxfield sideboard line
    if (section === 'skip') return;
    const m = line.match(/^(\\d+)\\s*x?\\s+(.+)$/i);
    const qty = m ? parseInt(m[1], 10) : 1;
    let name = m ? m[2] : line;
    name = name.replace(/\\s+\\*[A-Za-z]+\\*\\s*$/, '')          // *F* / *E* foil markers
      .replace(/\\s+\\[[^\\]]*\\]\\s*$/, '')                       // [Category]
      .replace(/\\s+\\^[^^]*\\^\\s*$/, '')                        // ^Tag^
      .replace(/\\s+\\(([A-Za-z0-9]{{2,6}})\\)(\\s+[\\w★-]+)?\\s*$/, '')  // (SET) 123
      .trim();
    if (name) entries.push({{ qty: qty, name: name, section: section }});
  }});
  return {{ entries: entries, sawCommanderHeader: sawCommanderHeader }};
}}

// Finds an owned card for a pasted name: exact, then either face of a
// double-faced card ("Sephiroth, Fabled SOLDIER" -> "A // B").
function findOwnedByName(name, index, faceIndex) {{
  const key = name.trim().toLowerCase();
  return index[key] || faceIndex[key] || null;
}}
function buildFaceIndex(index) {{
  const faces = {{}};
  Object.keys(index).forEach(k => {{
    if (k.indexOf(' // ') === -1) return;
    k.split(' // ').forEach(part => {{ if (!faces[part.trim()]) faces[part.trim()] = index[k]; }});
  }});
  return faces;
}}

// ---- Import Decklist dialog (restores a deck from pasted text) ----
const importModal = document.getElementById('import-modal');
const importText = document.getElementById('import-text');
function openImport() {{
  importText.value = '';
  importText.dataset.touched = '';
  document.getElementById('import-replace').checked = true;
  refreshImportStatus();
  importModal.classList.add('show');
  importText.focus();
}}
function closeImport() {{ importModal.classList.remove('show'); }}
function importPlan() {{
  const parsed = parseDecklistText(importText.value);
  const faceIndex = buildFaceIndex(collectionIndex);
  const first = parsed.entries[0] ? findOwnedByName(parsed.entries[0].name, collectionIndex, faceIndex) : null;
  const total = parsed.entries.reduce((n, e) => n + e.qty, 0);
  return {{ parsed: parsed, faceIndex: faceIndex, first: first, total: total }};
}}
function refreshImportStatus() {{
  const plan = importPlan();
  const box = document.getElementById('import-first-commander');
  // A whole deck led by its commander (Copy Decklist), or a lone commander-eligible card
  // pasted to start a deck -- unless that would swap out the commander of a deck being added to.
  const justOneCard = plan.parsed.entries.length === 1 && plan.total === 1
    && (!brew.commander || document.getElementById('import-replace').checked);
  const looksLikeCopy = !plan.parsed.sawCommanderHeader && plan.first && isCommanderEligible(plan.first) && (plan.total >= 99 || justOneCard);
  box.disabled = plan.parsed.sawCommanderHeader || !plan.first || !isCommanderEligible(plan.first);
  if (plan.parsed.sawCommanderHeader) box.checked = false;
  else if (importText.dataset.touched !== '1') box.checked = !!looksLikeCopy;
  document.getElementById('import-status').textContent = plan.parsed.entries.length
    ? plan.total + ' card' + (plan.total === 1 ? '' : 's') + ' on ' + plan.parsed.entries.length + ' line' + (plan.parsed.entries.length === 1 ? '' : 's') + (plan.parsed.sawCommanderHeader ? ' (commander section found)' : '')
    : 'Paste a decklist above (one card per line, like "1 Sol Ring (EOC) 57" or "Sol Ring").';
  document.getElementById('import-go').disabled = !plan.parsed.entries.length;
}}
function runImport() {{
  const plan = importPlan();
  const replace = document.getElementById('import-replace').checked;
  const firstIsCommander = document.getElementById('import-first-commander').checked && !plan.parsed.sawCommanderHeader;
  const missing = [], trimmed = [];
  let commanderCard = null;
  const wanted = {{}};   // normalized name -> {{ card, qty }}
  plan.parsed.entries.forEach((e, i) => {{
    const card = findOwnedByName(e.name, collectionIndex, plan.faceIndex);
    if (!card) {{ missing.push(e.qty > 1 ? e.qty + ' ' + e.name : e.name); return; }}
    if (e.section === 'commander' || (firstIsCommander && i === 0)) {{ if (!commanderCard) commanderCard = card; return; }}
    const key = normalizeName(card.name);
    (wanted[key] = wanted[key] || {{ card: card, qty: 0 }}).qty += e.qty;
  }});
  if (replace) brew.cards = [];
  if (commanderCard) setCommander(commanderCard);
  const commanderKey = commanderCard ? normalizeName(commanderCard.name) : null;
  let added = 0;
  Object.keys(wanted).forEach(key => {{
    if (key === commanderKey) return;
    const w = wanted[key];
    const cap = brew.format === 'commander' ? maxCopies(w.card.name) : Math.max(1, w.card.quantity || 1);
    const have = (findCard(w.card.name) || {{ quantity: 0 }}).quantity;
    const qty = Math.max(0, Math.min(w.qty, cap - have));
    if (qty < w.qty) trimmed.push(w.card.name + ' (' + w.qty + ' -> ' + (have + qty) + ')');
    if (qty <= 0) return;
    const existing = findCard(w.card.name);
    if (existing) existing.quantity += qty;
    else brew.cards.push({{
      name: w.card.name, quantity: qty, scryfall_id: w.card.scryfall_id, cmc: w.card.cmc, mana_cost: w.card.mana_cost,
      type_line: w.card.type_line, color_identity: w.card.color_identity, category: w.card.category,
      set_code: w.card.set_code, collector_number: w.card.collector_number,
    }});
    added += qty;
  }});
  renderAll();
  loadThemeOptions();
  loadDeckTypes();
  closeImport();
  const panel = document.getElementById('suggestions-panel');
  let html = '<div class="hint" style="margin:0 0 6px;"><b>Imported ' + added + ' card' + (added === 1 ? '' : 's') + '</b>'
    + (commanderCard ? ' plus the commander, ' + escapeHtml(commanderCard.name) : '') + '. Save the deck to keep it.</div>';
  if (missing.length) html += '<div class="filler-note" style="margin-bottom:6px;"><b>' + missing.length + ' line' + (missing.length === 1 ? '' : 's') + ' not in your collection (skipped):</b> ' + missing.map(escapeHtml).join(', ') + '.</div>';
  if (trimmed.length) html += '<div class="filler-note"><b>Trimmed to what the deck can hold (copies you own / allowed):</b> ' + trimmed.map(escapeHtml).join(', ') + '.</div>';
  panel.innerHTML = html;
}}

// ---- Tag search and "works with" (tag_synergy.py): Scryfall's Oracle Tags for the cards you own ----
// Flavor names (a crossover printing's own name, like "Chekov, Young Wayfinder" on a Tatyova) are looked up from Scryfall in the
// background the first time; keep asking until that finishes so search finds both names without a reload.
function loadFlavorNames(attempt) {{
  fetch('/builder/flavor-names').then(r => r.json()).then(data => {{
    let changed = false;
    collection.forEach(c => {{
      const fn = (data.names || {{}})[c.scryfall_id] || '';
      if (fn !== (c.flavor_name || '')) {{ c.flavor_name = fn; changed = true; }}
    }});
    if (changed) renderGrid();
    if (data.pending && attempt < 40) setTimeout(() => loadFlavorNames(attempt + 1), 5000);
    else if (collection.some(c => !c.artist)) loadArtists();   // looked up after the cards were sent
  }}).catch(() => {{}});
}}

function loadArtists() {{
  fetch('/builder/artists').then(r => r.json()).then(data => {{
    let changed = false;
    collection.forEach(c => {{
      const found = (data.artists || {{}})[c.name];
      if (found && found.artist !== c.artist) {{ Object.assign(c, found); changed = true; }}
    }});
    if (changed && document.getElementById('search').value.trim()) renderGrid();
  }}).catch(() => {{}});
}}

let tagList = [], cardTagMap = {{}};
const activeTags = new Set();
function loadTags() {{
  fetch('/builder/tags').then(r => r.json()).then(data => {{
    tagList = data.tags || []; cardTagMap = data.cards || {{}};
    renderGrid();
  }}).catch(() => {{}});
}}
// A small round button in the tile's corner stack (under the works-with button): opens a popover with all of the card's tags.
function tagButton(card) {{
  const have = (cardTagMap[normalizeName(card.name)] || []).filter(i => tagList[i]);
  if (!have.length) return null;
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'btn ghost tile-icon-btn tag-btn' + (have.some(i => activeTags.has(i)) ? ' on' : '');
  b.textContent = '\U0001F3F7';
  b.dataset.card = card.name;
  b.title = 'See this card\u2019s ' + have.length + ' tag' + (have.length === 1 ? '' : 's');
  return b;
}}
function synergyButton(name) {{
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'btn ghost tile-icon-btn syn-btn'; b.textContent = '🔗';
  b.title = 'Find cards in your collection that work with this one';
  b.addEventListener('click', (e) => {{ e.stopPropagation(); openSynergy(name); }});
  return b;
}}
const tagInput = document.getElementById('tag-input');
const tagDropdown = document.getElementById('tag-dropdown');
const tagChipsEl = document.getElementById('tag-chips');
function renderTagChips() {{
  tagChipsEl.innerHTML = [...activeTags].map(i => `<span class="tag-chip on removable" data-tag="${{i}}" title="Remove this tag filter">${{escapeHtml(tagList[i].label)}} &times;</span>`).join('');
}}
function setTag(i, on) {{
  if (on) activeTags.add(i); else activeTags.delete(i);
  renderTagChips(); renderGrid();
}}
function renderTagDropdown() {{
  const words = tagInput.value.trim().toLowerCase().split(/\\s+/).filter(Boolean);
  const matches = tagList.map((t, i) => [t, i]).filter(([t, i]) => !activeTags.has(i) && words.every(w => t.label.toLowerCase().includes(w))).slice(0, 40);
  tagDropdown.innerHTML = matches.length
    ? matches.map(([t, i]) => `<div class="theme-dropdown-item" data-tag="${{i}}"><span>${{escapeHtml(t.label)}}</span><span class="count">${{t.owned}} owned</span></div>`).join('')
    : '<div class="theme-dropdown-empty">' + (tagList.length ? 'No matching tags among your cards' : 'Tags are still loading...') + '</div>';
  tagDropdown.classList.add('show');
}}
tagInput.addEventListener('focus', renderTagDropdown);
tagInput.addEventListener('input', renderTagDropdown);
tagInput.addEventListener('blur', () => setTimeout(() => tagDropdown.classList.remove('show'), 150));
tagDropdown.addEventListener('mousedown', (e) => {{
  const item = e.target.closest('.theme-dropdown-item[data-tag]');
  if (!item) return;
  e.preventDefault();
  tagInput.value = '';
  setTag(Number(item.dataset.tag), true);
  tagDropdown.classList.remove('show');
}});
tagChipsEl.addEventListener('click', (e) => {{ const c = e.target.closest('[data-tag]'); if (c) setTag(Number(c.dataset.tag), false); }});
// The tags popover: all of a card's tags as clickable chips; picking one filters the grid to it.
const tagPopover = document.createElement('div');
tagPopover.className = 'tag-popover';
document.body.appendChild(tagPopover);
function closeTagPopover() {{ tagPopover.classList.remove('show'); }}
function openTagPopover(anchor, name) {{
  const have = (cardTagMap[normalizeName(name)] || []).filter(i => tagList[i]).sort((a, b) => tagList[a].owned - tagList[b].owned);
  tagPopover.innerHTML = '<h5>Tags on ' + escapeHtml(name) + '</h5><div class="tag-popover-chips">'
    + have.map(i => `<button type="button" class="tag-chip${{activeTags.has(i) ? ' on' : ''}}" data-tag="${{i}}" title="Show your ${{tagList[i].owned}} cards with this tag">${{escapeHtml(tagList[i].label)}} <span class="tag-count">${{tagList[i].owned}}</span></button>`).join('')
    + '</div><div class="hint" style="margin:8px 0 0;">Click a tag to show your cards that have it.</div>';
  tagPopover.classList.add('show');
  placePopup(tagPopover, anchor, 340);
}}
tagPopover.addEventListener('click', (e) => {{
  const c = e.target.closest('.tag-chip[data-tag]');
  if (!c) return;
  setTag(Number(c.dataset.tag), !activeTags.has(Number(c.dataset.tag)));
  closeTagPopover();
}});
document.getElementById('collection-grid').addEventListener('click', (e) => {{
  const pill = e.target.closest('.tag-btn, .tag-pill');
  if (!pill) return;
  e.stopPropagation();
  if (tagPopover.classList.contains('show') && tagPopover.dataset.owner === pill.dataset.card) {{ closeTagPopover(); return; }}
  tagPopover.dataset.owner = pill.dataset.card;
  openTagPopover(pill, pill.dataset.card);
}});
document.addEventListener('click', (e) => {{ if (!e.target.closest('.tag-popover, .tag-btn, .tag-pill')) closeTagPopover(); }});
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape') closeTagPopover(); }});
document.getElementById('collection-grid').addEventListener('scroll', closeTagPopover);


const synergyModal = document.getElementById('synergy-modal');
const synergyBody = document.getElementById('synergy-body');
let synergyRequest = 0;
function synTileHtml(c) {{
  const owned = collectionIndex[normalizeName(c.name)];
  const inDeck = !!findCard(c.name);
  return '<div class="syn-tile' + (inDeck ? ' in-deck' : '') + '" data-name="' + escapeHtml(c.name) + '" data-full="' + (scryfallImg(c.scryfall_id, 'normal') || '') + '">'
    + thumbHtml(c.scryfall_id, 'card-thumb syn-img', c.layout, c)
    + '<div class="syn-name">' + escapeHtml(c.name) + foilMarkHtml(c.scryfall_id, c) + '</div>'
    + '<div class="syn-reason">' + escapeHtml(c.reason) + '</div>'
    + '<button type="button" class="btn ghost small syn-add"' + (inDeck || !owned ? ' disabled' : '') + '>' + (inDeck ? '\u2713 In deck' : '+ Add') + '</button></div>';
}}
function openSynergy(name) {{
  const mine = ++synergyRequest;
  document.getElementById('synergy-title').textContent = 'Works with ' + name;
  synergyBody.innerHTML = brewingHtml('Looking through your collection&hellip;');
  synergyModal.classList.add('show');
  fetch('/builder/synergy', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ name: name, identity: (brew.format === 'commander' && brew.commander) ? brew.commander.color_identity : null, deck_names: brew.cards.map(c => c.name) }}),
  }}).then(r => r.json()).then(data => {{
    if (mine !== synergyRequest) return;
    if (data.error) {{ synergyBody.innerHTML = '<div class="hint">' + escapeHtml(data.error) + '</div>'; return; }}
    const tagChips = data.card.tags.map(t => '<span class="tag-chip static">' + escapeHtml(t) + '</span>').join('');
    let html = '<div class="syn-source"><div class="syn-source-name">' + escapeHtml(data.card.name) + '</div>'
      + (tagChips ? '<div class="syn-source-tags">' + tagChips + '</div>' : '<div class="hint" style="margin:0;">This card has no tags in Scryfall&#39;s data, so there is nothing to match it on.</div>') + '</div>';
    data.groups.forEach(g => {{
      html += '<h4 class="wz-group-title">' + escapeHtml(g.title) + ' <span class="syn-count">' + g.total + ' in your collection</span></h4>'
        + '<div class="hint syn-why">' + escapeHtml(g.why) + '</div><div class="syn-grid">' + g.cards.map(synTileHtml).join('') + '</div>';
    }});
    if (data.similar.length) {{
      html += '<h4 class="wz-group-title">Similar cards <span class="syn-count">' + data.similar_total + ' share its tags</span></h4>'
        + '<div class="hint syn-why">Cards that share its rarer tags.</div><div class="syn-grid">' + data.similar.map(synTileHtml).join('') + '</div>';
    }}
    if (!data.groups.length && !data.similar.length) html += '<div class="hint">Nothing in your collection (within your commander&#39;s colors) shares this card&#39;s tags or pairs with it.</div>';
    synergyBody.innerHTML = html;
  }}).catch(() => {{ if (mine === synergyRequest) synergyBody.innerHTML = '<div class="hint">Could not reach the server.</div>'; }});
}}
synergyBody.addEventListener('click', (e) => {{
  const add = e.target.closest('.syn-add');
  if (!add || add.disabled) return;
  const tile = add.closest('.syn-tile');
  const card = collectionIndex[normalizeName(tile.dataset.name)];
  if (!card) return;
  addCard(card);
  tile.classList.add('in-deck');
  add.disabled = true; add.textContent = '\u2713 In deck';
}});
setupHoverPreview(synergyBody);
document.getElementById('synergy-close').addEventListener('click', () => synergyModal.classList.remove('show'));
synergyModal.addEventListener('click', (e) => {{ if (e.target === synergyModal) synergyModal.classList.remove('show'); }});

const moreMenu = document.getElementById('more-menu');
document.addEventListener('click', (e) => {{ if (moreMenu.open && (!moreMenu.contains(e.target) || e.target.closest('.more-list .btn'))) moreMenu.open = false; }});
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape') moreMenu.open = false; }});
document.getElementById('import-decklist-btn').addEventListener('click', openImport);
document.getElementById('import-close').addEventListener('click', closeImport);
document.getElementById('import-cancel').addEventListener('click', closeImport);
document.getElementById('import-go').addEventListener('click', runImport);
importText.addEventListener('input', refreshImportStatus);
document.getElementById('import-replace').addEventListener('change', refreshImportStatus);
document.getElementById('import-first-commander').addEventListener('change', () => {{ importText.dataset.touched = '1'; }});
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape' && importModal.classList.contains('show')) closeImport(); }});


const copyDecklistBtn = document.getElementById('copy-decklist-btn');
copyDecklistBtn.addEventListener('click', () => {{
  if (!brew.cards.length && !brew.commander) {{ showError('Add some cards first.'); return; }}
  const text = buildDecklistText();
  const label = document.getElementById('save-label');
  const finish = () => {{
    // Total copies, not lines: a deck with 18 basics on 3 lines is 100 cards
    // (commander + 99), not "85".
    const libraryCopies = brew.cards.reduce((n, c) => n + c.quantity, 0);
    label.textContent = brew.commander
      ? `Copied ${{libraryCopies + 1}} cards (${{brew.commander.name}} on the first line + ${{libraryCopies}} others). Paste into Moxfield/Archidekt and set that first card as your commander -- don't add the commander again.`
      : `Copied ${{libraryCopies}} cards. Paste into Moxfield/Archidekt to import.`;
    label.style.display = 'block';
    setTimeout(() => {{ label.style.display = 'none'; }}, 6000);
  }};
  bwCopyText(text, 'Deck list').then((copied) => {{ if (copied) finish(); }});    // when the browser won't copy, the list opens in a box to copy by hand
}});

// Same "Group, Subgroup" binning as the compare report's In-Store CSV
// (see shopping_group() in brewlist_core.py -- ported here since this
// runs entirely client-side off brew.cards, no server round trip), but
// listing what you *own* (set/collector number) rather than what to buy.
function shoppingGroupOf(c) {{
  if (c.category === 'Lands' || c.category === 'Basic Lands') return ['Lands', ''];
  if ((c.type_line || '').includes('Artifact')) return ['Artifacts', ''];
  const names = {{ W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green' }};
  const colors = WUBRG.filter(col => (c.color_identity || []).includes(col));
  const subgroup = colors.length === 0 ? 'Colorless' : colors.length === 1 ? names[colors[0]] : 'Multicolor';
  return ['Colors', subgroup];
}}

function csvEscape(value) {{
  const s = String(value ?? '');
  if (/["\\n,]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
  return s;
}}

const exportCsvBtn = document.getElementById('export-csv-btn');
exportCsvBtn.addEventListener('click', () => {{
  const all = brew.commander ? [brew.commander, ...brew.cards] : brew.cards;
  if (!all.length) {{ showError('Add some cards first.'); return; }}
  const groupRank = {{ Colors: 0, Artifacts: 1, Lands: 2 }};
  const subgroupRank = {{ Multicolor: 0, White: 1, Blue: 2, Black: 3, Red: 4, Green: 5, Colorless: 99 }};
  const rows = all.map(c => {{
    const [group, subgroup] = shoppingGroupOf(c);
    return {{
      group, subgroup, qty: c.quantity, name: c.name, type: c.type_line || '',
      setCode: (c.set_code || '').toUpperCase(), cn: c.collector_number || '',
    }};
  }});
  rows.sort((a, b) => {{
    const ra = (groupRank[a.group] ?? 9) * 1000 + (subgroupRank[a.subgroup] ?? 50);
    const rb = (groupRank[b.group] ?? 9) * 1000 + (subgroupRank[b.subgroup] ?? 50);
    return ra - rb || a.name.localeCompare(b.name);
  }});
  const header = ['Group', 'Subgroup', 'Qty', 'Name', 'Type', 'Set Code', 'Collector #'];
  const lines = [header.map(csvEscape).join(',')];
  rows.forEach(r => lines.push([r.group, r.subgroup, r.qty, r.name, r.type, r.setCode, r.cn].map(csvEscape).join(',')));
  const csv = lines.join('\\r\\n');
  const blob = new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = (brew.deck_name || 'deck').replace(/[^A-Za-z0-9_-]+/g, '_') + '_cards.csv';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}});

const BRACKET_TAG_LABELS = {{ E: 'Exhibition', C: 'Core', P: 'Powerful', O: 'Oddball', S: 'Spicy', R: 'Ruthless', B: 'Banned' }};

const COLOR_NAMES = {{ W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green' }};
function deckColorIdentity() {{
  const colors = new Set();
  if (brew.commander) (brew.commander.color_identity || []).forEach(c => colors.add(c));
  brew.cards.forEach(c => (c.color_identity || []).forEach(x => colors.add(x)));
  const ordered = WUBRG.filter(c => colors.has(c));
  return ordered.length ? ordered : ['Colorless'];
}}

// Community-standard names for multicolor identities (Ravnica guilds, Alara
// shards, Khans wedges, the Guildpact Nephilim 4-color cycle, WUBRG), keyed
// by the WUBRG-ordered color letters. Verified against real card color
// identities (e.g. Glint-Eye Nephilim is actually {{U}}{{B}}{{R}}{{G}}), not
// guessed from memory. Mono-color and colorless have no guild-style name.
const COLOR_COMBO_NAMES = {{
  WU: 'Azorius', UB: 'Dimir', BR: 'Rakdos', RG: 'Gruul', WG: 'Selesnya',
  WB: 'Orzhov', UR: 'Izzet', BG: 'Golgari', WR: 'Boros', UG: 'Simic',
  WUG: 'Bant', WUB: 'Esper', UBR: 'Grixis', BRG: 'Jund', WRG: 'Naya',
  WBG: 'Abzan', WUR: 'Jeskai', UBG: 'Sultai', WBR: 'Mardu', URG: 'Temur',
  WBRG: 'Dune-Brood', UBRG: 'Glint-Eye', WURG: 'Ink-Treader', WUBG: 'Witch-Maw', WUBR: 'Yore-Tiller',
  WUBRG: '5-Color',
}};
function colorComboName(identity) {{
  const key = WUBRG.filter(c => identity.includes(c)).join('');
  return COLOR_COMBO_NAMES[key] || null;
}}
function colorIdentityLabel(identity) {{
  const names = identity.map(c => COLOR_NAMES[c] || c).join(' / ');
  const combo = identity.length >= 2 ? colorComboName(identity) : null;
  return combo ? `${{names}} <span class="combo-pill">${{combo}}</span>` : names;
}}

function statBadges(data) {{
  const badges = [
    {{ cls: 'highlight', label: `&#128176; ${{money(data.deck_value)}}`, tip: "Total deck value at today's market price" }},
  ];
  if (data.is_commander_format) {{
    const gcTip = data.game_changers_names.length
      ? 'Game Changers in this deck: ' + data.game_changers_names.join(', ')
      : 'On WotC\\'s official Commander Game Changers list -- none found in this deck';
    badges.push({{
      cls: data.game_changers ? 'highlight' : '',
      label: `&#9889; ${{data.game_changers}} Game Changer${{data.game_changers === 1 ? '' : 's'}}`,
      tip: gcTip,
    }});
    badges.push(data.banned_count
      ? {{ cls: 'warn', label: `&#9940; ${{data.banned_count}} not legal`, tip: 'Cards not legal in Commander (banned/restricted)' }}
      : {{ cls: 'good', label: '&#10003; Commander legal', tip: 'No Commander-banned or restricted cards found' }});
    if (data.bracket_tag) {{
      badges.push({{
        label: BRACKET_TAG_LABELS[data.bracket_tag] || data.bracket_tag,
        tip: "Commander Spellbook's own community power/style rating for this deck -- not the official WotC bracket system",
      }});
    }}
    if (data.wotc_bracket) {{
      badges.push({{
        label: `Bracket ${{data.wotc_bracket[0]}}`,
        tip: `Estimated from WotC's own published Bracket rules (Game Changers, mass land denial, combos, extra turns): ${{data.wotc_bracket[1]}}`,
      }});
    }}
    if (data.spellbook_unavailable) badges.push({{
      label: '&#128279; combos: lookup unavailable',
      tip: "Commander Spellbook couldn't be reached (no internet?), so combos, mass land denial and extra turns are unknown, not zero, and the bracket estimate may read low. Everything else here is unaffected.",
    }});
    else badges.push({{
      label: `&#128279; ${{data.combos_included}} combo${{data.combos_included === 1 ? '' : 's'}}, ${{data.combos_almost}} one away`,
      tip: `${{data.combos_included}} known combo(s) already in this deck, and ${{data.combos_almost}} more you're exactly one card away from completing (via Commander Spellbook)`,
    }});
  }}
  return badges;
}}

// Plain computed facts, not generated prose -- the same "no AI-generated
// guesses" rule as everywhere else in this app (Suggest's theme signal,
// budget alternatives). Just the objective numbers a real Rule 0 chat
// covers, laid out as statements instead of badges.
function rule0Items(data) {{
  const items = [`<b>Colors:</b> ${{colorIdentityLabel(deckColorIdentity())}}`];
  if (data.is_commander_format) {{
    if (data.wotc_bracket) {{
      items.push(`<b>Estimated Bracket ${{data.wotc_bracket[0]}}</b> (${{data.wotc_bracket[1]}}) -- WotC's own published rules, from this deck's Game Changers/combos/extra-turns/land-denial`);
    }}
    if (data.spellbook_unavailable) items.push(`<b>Combo data unavailable:</b> Commander Spellbook couldn't be reached, so mass land denial, extra turns and combos are unknown (not zero)`);
    items.push(`<b>Game Changers (${{data.game_changers}}):</b> ${{data.game_changers_names.length ? data.game_changers_names.join(', ') : 'none'}}`);
    const mldNames = data.mass_land_denial_names || [], xtNames = data.extra_turn_names || [];
    if (!data.spellbook_unavailable && data.flags_unknown) items.push('<b>Mass land denial and extra turns:</b> unknown (refresh the card database on Setup)');
    if (!data.spellbook_unavailable && !data.flags_unknown) items.push(`<b>Mass land denial:</b> ${{data.mass_land_denial ? 'Yes' + (mldNames.length ? ' (' + mldNames.map(escapeHtml).join(', ') + ')' : '') : 'No'}}`);
    if (!data.spellbook_unavailable) {{
      if (!data.flags_unknown) items.push(`<b>Extra-turn effects:</b> ${{data.extra_turn_count}}${{xtNames.length ? ' (' + xtNames.map(escapeHtml).join(', ') + ')' : ''}}`);
      items.push(`<b>Combos:</b> ${{data.combos_included}} already assembled, ${{data.combos_almost}} one card away`);
    }}
  }}
  items.push(`<b>Deck value:</b> ${{money(data.deck_value)}} (today's market)`);
  return items;
}}

// The player's own Rule 0 pitch (saved with the deck as brew.pitch). While they haven't written one, the box shows a draft
// written from the simulations (deck_pitch_draft); it is saved only once they change it. The button goes back to that draft.
let lastPitchDraft = '';
const pitchBox = document.getElementById('rule0-pitch');
const pitchNote = document.getElementById('rule0-pitch-note');
// as tall as what is in it, so a draft is never cut off
function fitPitchBox() {{
  pitchBox.style.height = 'auto';
  if (pitchBox.scrollHeight) pitchBox.style.height = (pitchBox.scrollHeight + 2) + 'px';
}}
// the button is only for going back from your own words, so it shows only while the box holds something else than the draft
const draftBtn = document.getElementById('rule0-pitch-draft-btn');
const isDraft = () => !!lastPitchDraft && pitchBox.value.trim() === lastPitchDraft.trim();
function showDraftButton() {{ draftBtn.style.display = lastPitchDraft && !isDraft() ? '' : 'none'; }}
pitchBox.addEventListener('input', () => {{ brew.pitch = isDraft() ? '' : pitchBox.value; fitPitchBox(); showDraftButton(); }});
const houseRulesBox = document.getElementById('rule0-house-rules');
houseRulesBox.addEventListener('input', () => {{ brew.house_rules = houseRulesBox.value; }});
draftBtn.addEventListener('click', async () => {{
  if (pitchBox.value.trim() && !await bwConfirm({{ title: 'Replace your pitch?', text: 'The generated draft takes its place, and what you wrote is lost.', ok: 'Replace' }})) return;
  brew.pitch = '';   // no longer yours, so it keeps up with the deck again
  pitchBox.value = lastPitchDraft;
  fitPitchBox();
  showDraftButton();
  pitchNote.textContent = 'Written from the simulations. Change it and yours is saved with the deck.';
}});
function showPitchFor(data) {{
  document.getElementById('pitch-block').style.display = data && data.is_commander_format === false ? 'none' : 'block';
  pitchNote.textContent = brew.pitch ? '' : 'A draft is written here once the simulations finish.';
}}
// Asked for when both clocks are in, so it says how and when the deck really won.
function writePitch(requestSeq, clock, fight) {{
  if (requestSeq !== analyzeRequestSeq || !lastAnalyzeData || lastAnalyzeData.is_commander_format === false) return;
  const d = lastAnalyzeData;
  fetch('/builder/pitch', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ cards: brew.cards, commander: brew.commander, clock, fight,
      facts: {{ combos_included: d.combos_included, wotc_bracket: d.wotc_bracket, game_changers: d.game_changers,
        mass_land_denial: d.mass_land_denial, extra_turn_count: d.extra_turn_count }} }}),
  }})
    .then(r => r.json())
    .then(res => {{
      if (requestSeq !== analyzeRequestSeq || !res.text) return;
      lastPitchDraft = res.text;
      if (brew.pitch) {{ pitchNote.textContent = ''; showDraftButton(); return; }}
      pitchBox.value = res.text;
      fitPitchBox();
      showDraftButton();
      pitchNote.textContent = 'Written from the simulations. Change it and yours is saved with the deck.';
    }})
    .catch(() => {{}});
}}

function renderComboReference(data) {{
  const included = data.combos_included_list || [];
  const almost = data.combos_almost_list || [];
  let html = '';
  // "uses" is only ever the specific named cards -- some real combos also
  // need a generic template slot (e.g. a permanent castable for one
  // colorless mana), a real extra card that just isn't a fixed one;
  // showing it here matters just as much as it does for Optimize's own
  // proposals (same reason).
  const comboLine = c => `${{c.uses.concat(c.requires || []).join(' + ')}}<span class="combo-arrow">&rarr;</span>${{c.produces.join(', ')}}`;
  if (included.length) {{
    html += '<div class="combo-group"><h5>Already in your deck</h5>' + included.map(c => `
      <div class="combo-item"><span class="combo-uses">${{comboLine(c)}}</span>${{c.url ? ` <a href="${{c.url}}" target="_blank" rel="noopener">(details)</a>` : ''}}</div>
    `).join('') + '</div>';
  }}
  if (almost.length) {{
    html += '<div class="combo-group"><h5>One card away</h5>' + almost.map(c => `
      <div class="combo-item">
        <span class="combo-uses">${{comboLine(c)}}</span>
        <div class="combo-missing">Missing: ${{(c.missing || []).join(', ') || '?'}}</div>
      </div>
    `).join('') + '</div>';
  }}
  document.getElementById('combo-reference').innerHTML = data.spellbook_unavailable
    ? '<div class="hint" style="margin:0;">Combo lookup unavailable right now (Commander Spellbook couldn\u2019t be reached). Combos are unknown, not absent.</div>'
    : (html || '<div class="hint" style="margin:0;">No known combos detected (via Commander Spellbook).</div>');
}}

let lastAnalyzeData = null;
// /builder/stats does a live Commander Spellbook combo lookup and can take
// several seconds. If the user closes the modal, changes the deck (e.g.
// clears cards/commander), and re-analyzes before the first request lands,
// the two responses can arrive out of order -- without this guard, the
// slower/older request's .then() clobbers the display with stale data
// even though a newer, correct response already rendered (or the deck is
// now empty). Only the response matching the current sequence number wins.
let analyzeRequestSeq = 0;
// Which of Analyze's loading stages are still running. Every stage is registered up front so the status line can
// say "2 of 5 done"; a stage that won't run (constructed decks) or fails is simply marked finished.
const ANALYZE_STAGES = {{ stats: 'deck stats and combos', mana: 'mana simulation', land: 'land-count table', clock: 'Turn Clock', fight: 'fight-back clock', resilience: 'resilience', matchups: 'matchups', tokens: 'tokens' }};
const analyzeBusy = {{ pending: new Set() }};
function renderAnalyzeBusy() {{
  const body = document.querySelector('#analyze-modal .modal-body');
  const total = Object.keys(ANALYZE_STAGES).length, left = analyzeBusy.pending.size;
  body.classList.toggle('analyzing', left > 0);
  document.getElementById('analyze-busy-text').textContent = left
    ? `Analyzing\u2026 ${{total - left}} of ${{total}} done \u00b7 working on ${{[...analyzeBusy.pending].map(k => ANALYZE_STAGES[k]).join(', ')}}`
    : '';
}}
function analyzeStage(seq, key, running) {{
  if (seq !== analyzeRequestSeq) return; // a newer Analyze has started; this one no longer counts
  if (running) analyzeBusy.pending.add(key); else analyzeBusy.pending.delete(key);
  renderAnalyzeBusy();
}}
function analyzeStart(seq) {{
  analyzeBusy.pending = new Set(Object.keys(ANALYZE_STAGES));
  renderAnalyzeBusy();
}}
const analyzeModal = document.getElementById('analyze-modal');
const analyzeBtn = document.getElementById('analyze-btn');
const printBattleCardBtn = document.getElementById('print-battle-card-btn');

// Analyze again only when the deck it would read has changed (or a part of the last one didn't load).
let analyzedDeck = null;   // the deck the panel below was made from
function analysisKey() {{
  return JSON.stringify([brew.format, brew.mix_targets, brew.commander && [brew.commander.name, brew.commander.scryfall_id],
    brew.cards.map(c => [c.name, c.quantity, c.scryfall_id]).sort()]);
}}
function analysisFailed(seq) {{ if (seq === analyzeRequestSeq) analyzedDeck = null; }}
function closeAnalyzeModal() {{ analyzeModal.classList.remove('show'); }}
document.getElementById('analyze-modal-close').addEventListener('click', closeAnalyzeModal);
analyzeModal.addEventListener('click', (e) => {{ if (e.target === analyzeModal) closeAnalyzeModal(); }});
document.addEventListener('keydown', (e) => {{ if (e.key === 'Escape' && analyzeModal.classList.contains('show')) closeAnalyzeModal(); }});

analyzeBtn.addEventListener('click', () => {{
  if (!brew.cards.length && !brew.commander) {{
    analyzeRequestSeq++; // invalidate any still-in-flight request from before the deck was emptied
    analyzedDeck = null;
    analyzeBusy.pending.clear();
    renderAnalyzeBusy();
    showError('Add some cards first.');
    return;
  }}
  const unchanged = analysisKey() === analyzedDeck;
  if (!unchanged) {{ lastAnalyzeData = null; lastPitchDraft = ''; }}
  pitchBox.value = brew.pitch || lastPitchDraft;
  fitPitchBox();
  showDraftButton();
  houseRulesBox.value = brew.house_rules || '';
  analyzeModal.classList.add('show');
  document.getElementById('analyze-modal-title').textContent = brew.deck_name || document.getElementById('deck-name').value || 'Analyze Deck';
  const hero = document.getElementById('analyze-hero');
  if (brew.format === 'commander' && brew.commander) {{
    const art = scryfallImg(brew.commander.scryfall_id, 'art_crop');
    hero.style.setProperty('--hero-art', art ? `url('${{art}}')` : 'none');
    hero.innerHTML = `<div class="an-hero-text"><div class="an-hero-label">Commander</div><div class="an-hero-name">${{escapeHtml(brew.commander.name)}}</div>${{colorIconsHtml(brew.commander.color_identity)}}</div>`
      + `<div class="an-hero-stripe">${{identityColors(brew.commander.color_identity).map(c => `<span style="background:${{MANA_HEX[c]}}"></span>`).join('')}}</div>`;
    if (art && window.bwFocal) bwFocal.apply(hero, brew.commander.scryfall_id);
  }} else {{
    hero.innerHTML = '';
  }}
  document.getElementById('ai-summary-block').style.display = brew.ai_summary ? 'block' : 'none';
  document.getElementById('ai-summary-text').textContent = brew.ai_summary || '';
  document.getElementById('further-optimizations-clear').onclick = () => {{
    brew.further_optimizations = [];
    document.getElementById('further-optimizations-block').style.display = 'none';
  }};
  const furtherOpts = brew.further_optimizations || [];
  document.getElementById('further-optimizations-block').style.display = furtherOpts.length ? 'block' : 'none';
  document.getElementById('further-optimizations-list').innerHTML = furtherOpts.map(t => `<li>&#10003; ${{escapeHtml(t)}}</li>`).join('');
  renderMaybeboard();
  if (unchanged) return;   // everything below still holds, a duel's result included
  analyzedDeck = analysisKey();
  renderDeckAnalysis();
  drawSampleHand();
  document.getElementById('analyze-badges').innerHTML = '';
  document.getElementById('rule0-list').innerHTML = '';
  document.getElementById('combo-reference').innerHTML = '';
  // deck-shape-breakdown is only ever written by renderDeckShape(), called
  // from the fetch below -- without clearing it here too, reopening the
  // modal on a changed deck briefly re-shows the PREVIOUS deck's bars
  // until the new response lands (this is what you saw).
  document.getElementById('deck-shape-breakdown').innerHTML = '';
  document.getElementById('mana-sim').innerHTML = '';
  document.getElementById('synergy-packages').innerHTML = '';
  document.getElementById('synergy-heading').style.display = 'none';
  document.getElementById('turn-clock').innerHTML = '';
  document.getElementById('resilience').innerHTML = '';
  document.getElementById('resilience-heading').style.display = 'none';
  resetDuel();
  document.getElementById('matchups').innerHTML = '';
  document.getElementById('matchups-heading').style.display = 'none';
  document.getElementById('tokens').innerHTML = '';
  document.getElementById('tokens-heading').style.display = 'none';
  document.getElementById('turn-clock-heading').style.display = 'none';
  document.getElementById('mana-sim-heading').style.display = 'none';
  printBattleCardBtn.disabled = true;
  const requestSeq = ++analyzeRequestSeq;
  analyzeStart(requestSeq);
  // These need nothing from the stats call (which waits on Commander Spellbook and can take 10 seconds), so they start now.
  runManaSim(requestSeq);
  loadMatchups(requestSeq);
  loadTokens(requestSeq);
  fetch('/builder/stats', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ cards: brew.cards, commander: brew.commander, format: brew.format, mix_targets: brew.mix_targets, deck_id: deckId, intended_bracket: brew.intended_bracket }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (requestSeq !== analyzeRequestSeq) return; // a newer analyze request has since started -- discard this stale response
      analyzeStage(requestSeq, 'stats', false);
      if (data.error || data.spellbook_unavailable) analysisFailed(requestSeq);
      if (data.error) {{ showError(data.error); ['clock', 'fight', 'resilience'].forEach(k => analyzeStage(requestSeq, k, false)); return; }}
      lastAnalyzeData = data;
      document.getElementById('analyze-badges').innerHTML = statBadges(data).map(b =>
        `<span class="bv-badge ${{b.cls || ''}}">${{b.label}}<span class="tooltip-popup">${{b.tip}}</span></span>`
      ).join('');
      document.getElementById('rule0-list').innerHTML = rule0Items(data).map(t => `<li>${{t}}</li>`).join('');
      showPitchFor(data);
      renderDeckShape(data);
      renderSynergy(data);
      renderComboReference(data);
      runTurnClock(requestSeq);
      printBattleCardBtn.disabled = false;
    }})
    .catch(() => {{
      if (requestSeq !== analyzeRequestSeq) return;
      analysisFailed(requestSeq);
      Object.keys(ANALYZE_STAGES).forEach(k => analyzeStage(requestSeq, k, false));
      showError('Could not reach the server.');
    }});
}});

// Actual role counts (Lands/Ramp/Draw/Interaction/Synergy -- see
// deck_builder.role_counts_for_entries) against the player's own stated
// target ratios (commander_deck_shape_targets -- the same numbers the AI
// builder itself targets, so this is a genuine "how close to the template"
// check, not a second, differently-tuned one). Constructed only gets a
// Lands target (role_targets' other keys are null there -- see its
// docstring), so those rows just show the raw count with no bar/target.
function renderDeckShape(data) {{
  const container = document.getElementById('deck-shape-breakdown');
  const counts = data.role_counts || {{}};
  const targets = data.role_targets || {{}};
  const order = ['Lands', 'Ramp', 'Draw', 'Interaction', 'Synergy'];
  container.innerHTML = order.map(role => {{
    const actual = counts[role] || 0;
    const target = targets[role];
    if (target === null || target === undefined) {{
      return `<div class="shape-row" title="${{ROLE_HELP[role] || ''}}"><span class="shape-label">${{role}}</span><span class="shape-count">${{actual}} card(s)</span></div>`;
    }}
    const ratio = target ? actual / target : (actual ? 2 : 0);
    let cls = 'near';
    if (ratio < 0.8) cls = 'under';
    else if (ratio > 1.3) cls = 'over';
    const widthPct = Math.min(100, ratio * 100);
    return `
      <div class="shape-row" title="${{actual}} of a ~${{target}} target. ${{ROLE_HELP[role] || ''}}">
        <span class="shape-label">${{role}}</span>
        <div class="shape-bar-track"><div class="shape-bar ${{cls}}" style="width:${{widthPct}}%"></div></div>
        <span class="shape-count">${{actual}} / ~${{target}}</span>
      </div>`;
  }}).join('') + karstenLineHtml(data) + colorSourcesHtml(data);
}}

// Mana goldfish (mana_sim.simulate_mana): thousands of shuffled games of just the mana game,
// run on the server right after Analyze and shown as on-curve odds per turn.
const MANA_SIM_GOOD = {{ 2: 95, 3: 88, 4: 78, 5: 66, 6: 55 }};
function runManaSim(requestSeq) {{
  fetch('/builder/mana-sim', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ cards: brew.cards, commander: brew.commander }}),
  }})
    .then(r => r.json())
    .then(sim => {{
      if (requestSeq !== analyzeRequestSeq) return;
      analyzeStage(requestSeq, 'mana', false);
      if (!sim || sim.error) {{ analysisFailed(requestSeq); analyzeStage(requestSeq, 'land', false); return; }}
      renderManaSim(sim);
      loadLandCurve(requestSeq);
    }})
    .catch(() => {{ analysisFailed(requestSeq); analyzeStage(requestSeq, 'mana', false); analyzeStage(requestSeq, 'land', false); }});
}}
function loadLandCurve(requestSeq) {{
  fetch('/builder/land-curve', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ cards: brew.cards, commander: brew.commander }}),
  }})
    .then(r => r.json())
    .then(curve => {{
      if (requestSeq !== analyzeRequestSeq) return;
      analyzeStage(requestSeq, 'land', false);
      if (!curve || curve.error) {{ analysisFailed(requestSeq); return; }}
      const wanted = new Set([curve.current - 4, curve.current - 2, curve.current, curve.current + 2, curve.current + 4]);
      const rows = curve.rows.filter(r => wanted.has(r.lands)).map(r =>
        `<tr><td>${{r.lands}} lands${{r.lands === curve.current ? ' <span class="hint" style="margin:0;">(yours)</span>' : ''}}</td><td>${{r.four_on_four}}%</td><td>${{r.five_on_five}}%</td><td>${{r.flood}}%</td></tr>`).join('');
      const lo = curve.rows.find(r => r.lands === curve.current - 4) || curve.rows[0];
      const hi = curve.rows.find(r => r.lands === curve.current + 4) || curve.rows[curve.rows.length - 1];
      const span = (hi.lands - lo.lands) || 1;
      const gain = ((hi.four_on_four - lo.four_on_four) / span).toFixed(1);
      const cost = ((hi.flood - lo.flood) / span).toFixed(1);
      document.getElementById('mana-sim').insertAdjacentHTML('beforeend',
        `<p class="hint" style="margin:12px 0 4px;"><b>Land count</b> &mdash; the same deck with more or fewer lands (${{curve.games.toLocaleString()}} games each). Around ${{curve.current}} lands, each extra land adds about <b>${{gain}}</b> points of four-mana-on-turn-4 odds and about <b>${{cost}}</b> points of flood odds.</p>`
        + `<table class="land-curve" style="width:100%;font-size:13px;border-collapse:collapse;"><thead><tr style="text-align:left;"><th>Lands</th><th title="Chance of at least four mana on turn 4">4 on T4</th><th title="Chance of at least five mana on turn 5">5 on T5</th><th title="Chance of 8 or more lands in your first 14 cards">Flood</th></tr></thead><tbody>${{rows}}</tbody></table>`);
    }})
    .catch(() => {{ analysisFailed(requestSeq); analyzeStage(requestSeq, 'land', false); }});
}}
// A headline number with a label and a line of detail -- the stat tiles at the top of the Analyze panels.
// `cls` colors the number: good / ok / bad (judged against a standard) or nothing (neutral).
function statTile(value, label, sub, cls, tip) {{
  return `<div class="stat-tile ${{cls || ''}}"${{tip ? ` title="${{escapeHtml(tip)}}"` : ''}}><div class="stat-value">${{value}}</div>`
    + `<div class="stat-label">${{label}}</div>${{sub ? `<div class="stat-sub">${{sub}}</div>` : ''}}</div>`;
}}
function statTilesHtml(tiles) {{ return '<div class="stat-tiles">' + tiles.filter(Boolean).join('') + '</div>'; }}

function renderManaSim(sim) {{
  const row = (label, pct, good, tip) => {{
    const cls = pct >= good ? 'near' : (pct >= good - 8 ? 'over' : 'under');
    return `<div class="shape-row" title="${{escapeHtml(tip)}}"><span class="shape-label">${{label}}</span>`
      + `<div class="shape-bar-track"><div class="shape-bar ${{cls}}" style="width:${{pct}}%"></div></div>`
      + `<span class="shape-count" style="white-space:nowrap;min-width:150px;">${{pct}}%</span></div>`;
  }};
  const curve = [2, 3, 4, 5, 6].map(t => row('Turn ' + t, sim.on_curve[t], MANA_SIM_GOOD[t],
    'In ' + sim.on_curve[t] + '% of ' + sim.games + ' games you have at least ' + t + ' mana available on turn ' + t
    + ' (average ' + sim.avg_mana[t] + '). Counts land drops, tapped lands, and the mana rocks, dorks and land-fetching spells cast along the way.')).join('');
  const colors = Object.entries(sim.color_by_turn_4).map(([c, p]) => (SOURCE_COLOR_HEX[c] ? `<span style="color:${{SOURCE_COLOR_HEX[c]}}">&#9679;</span> ${{p}}%` : '')).join(' &nbsp; ');
  const good = (v, hi, mid) => v >= hi ? 'good' : (v >= mid ? 'ok' : 'bad');
  const colorTile = `<div class="stat-tile span2" title="Chance each colour is available by turn 4"><div class="stat-colors">`
    + Object.entries(sim.color_by_turn_4).map(([c, p]) => (SOURCE_COLOR_HEX[c] ? `<span class="stat-color"><img class="mana-icon" src="/static/mana/${{c}}.svg" alt="${{c}}"><b class="${{good(p, 94, 85)}}">${{p}}%</b></span>` : '')).join('')
    + `</div><div class="stat-label">Colour available by turn 4</div></div>`;
  const tiles = statTilesHtml([
    sim.commander ? statTile(sim.commander.on_curve + '%', 'Commander on curve', 'mana value ' + sim.commander.mv + (sim.commander.life ? ' (paying ' + sim.commander.life + ' life)' : '') + ' &middot; within two turns of that: ' + sim.commander.within_two + '%', good(sim.commander.on_curve, 80, 65),
      sim.commander.name + ' can be cast on curve in ' + sim.commander.on_curve + '% of games.') : '',
    statTile(sim.avg_opening_lands, 'Opening lands', 'average &middot; ' + sim.mulligan_rate + '% of games mulligan (the first is free)', '', 'Opening hands average ' + sim.avg_opening_lands + ' lands.'),
    statTile(sim.stuck_on_two_turn_4 + '%', 'Stuck on turn 4', 'with two mana or less', sim.stuck_on_two_turn_4 <= 3 ? 'good' : (sim.stuck_on_two_turn_4 <= 8 ? 'ok' : 'bad'), 'Games with two mana or less on turn 4.'),
    colorTile,
  ]);
  document.getElementById('mana-sim-heading').style.display = '';
  document.getElementById('mana-sim').innerHTML =
    `<p class="hint" style="margin:0 0 10px;">${{sim.games.toLocaleString()}} simulated games of just the mana game (${{sim.lands}} lands, ${{sim.ramp}} mana rocks, dorks and land-fetching spells, plus your card draw): chance of having at least as much mana as the turn number.</p>`
    + tiles + curve
    + `<p class="hint" style="margin:10px 0 0;">Mana only &mdash; no spells are cast but ramp.${{sim.commander_mana ? ' ' + escapeHtml(sim.commander_mana) : ''}} It plays lands that enter tapped as tapped; checked against Karsten&rsquo;s land-only table with untapped basics, it agrees to within a point.</p>`;
}}

// Synergy packages (synergy.deck_synergy_packages): what the deck is built around, as enablers (cards that
// make the thing happen) and payoffs (cards that reward it), plus cards that belong to none of it.
function renderSynergy(data) {{
  const syn = data.synergy;
  const box = document.getElementById('synergy-packages');
  if (!syn || !(syn.packages.length || syn.thin.length || syn.off_plan_total)) return;
  const verdictClass = v => v === 'balanced' ? 'near' : 'over';
  const rows = syn.packages.map(p => {{
    const total = p.enablers + p.payoffs;
    const share = Math.round(p.enablers / total * 100);
    const tip = `${{p.blurb}}. Enablers (${{p.enablers}}): ${{p.enabler_cards.join(', ')}}${{p.enablers > p.enabler_cards.length ? '...' : ''}}. Payoffs (${{p.payoffs}}): ${{p.payoff_cards.join(', ') || 'none'}}${{p.payoffs > p.payoff_cards.length ? '...' : ''}}.`;
    return `<div class="shape-row" title="${{escapeHtml(tip)}}"><span class="shape-label" style="min-width:150px;">${{escapeHtml(p.name)}}</span>`
      + `<div class="shape-bar-track" style="display:flex;overflow:hidden;"><div class="shape-bar ${{verdictClass(p.verdict)}}" style="width:${{share}}%;border-radius:0;"></div>`
      + `<div class="shape-bar near" style="width:${{100 - share}}%;border-radius:0;opacity:0.55;"></div></div>`
      + `<span class="shape-count" style="min-width:120px;max-width:46%;line-height:1.25;">${{p.enablers}} enabler${{p.enablers === 1 ? '' : 's'}} &middot; ${{p.payoffs}} payoff${{p.payoffs === 1 ? '' : 's'}}${{p.verdict === 'balanced' ? '' : ' &middot; ' + p.verdict}}</span></div>`;
  }}).join('');
  const thin = syn.thin.length
    ? `<p class="hint" style="margin:8px 0 0;"><b>Payoffs with little to enable them:</b> ` + syn.thin.map(p =>
        `<span title="${{escapeHtml(p.payoff_cards.join(', '))}}">${{escapeHtml(p.name)}} (${{p.payoffs}} payoffs, ${{p.enablers}} enabler${{p.enablers === 1 ? '' : 's'}})</span>`).join('; ') + `. Those cards may sit idle in hand.</p>` : '';
  const off = syn.off_plan_total
    ? `<p class="hint" style="margin:8px 0 0;"><b>Outside every package above (${{syn.off_plan_total}}):</b> ${{syn.off_plan.map(c => escapeHtml(c.name)).join(', ')}}${{syn.off_plan_total > syn.off_plan.length ? '...' : ''}}. These are the likeliest filler among your non-land, non-ramp, non-draw, non-interaction cards.</p>` : '';
  document.getElementById('synergy-heading').style.display = '';
  box.innerHTML = (syn.packages.length ? `<p class="hint" style="margin:0 0 8px;">What the deck is built around, from card text. Each bar is enablers (left, bright) against payoffs (right); hover for the cards.</p>` + rows
      : `<p class="hint" style="margin:0 0 8px;">No package has both enablers and payoffs in this deck yet.</p>`) + thin + off;
}}

// Two-card combos can be left out of the Turn Clock and the panels after it. They start left out for a bracket 3 (or lower)
// deck, and each bracket's tick is remembered in this browser.
function comboBracket() {{ return brew.intended_bracket || ((lastAnalyzeData && lastAnalyzeData.wotc_bracket) || [])[0] || ''; }}
function pairsCounted() {{
  const said = localStorage.getItem('brewlist-two-card-combos-' + comboBracket());
  return said === null ? !['1-2', '3'].includes(comboBracket()) : said === '1';
}}
function clockCombos() {{
  const all = (lastAnalyzeData && lastAnalyzeData.combos_included_list) || [];
  return pairsCounted() ? all : all.filter(c => (c.uses || []).length > 2);
}}
function pairsToggleHtml() {{
  const all = (lastAnalyzeData && lastAnalyzeData.combos_included_list) || [];
  if (!all.some(c => (c.uses || []).length <= 2)) return '';
  return `<label class="hint" style="display:block;margin:0 0 8px;cursor:pointer;"><input type="checkbox" id="clock-pairs" ${{pairsCounted() ? 'checked' : ''}}> Count two-card combos</label>`;
}}
// Turn Clock (turn_clock.simulate_turn_clock): how soon the deck kills one opponent who does nothing.
function runTurnClock(requestSeq) {{
  fetch('/builder/turn-clock', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ cards: brew.cards, commander: brew.commander, combos: clockCombos() }}),
  }})
    .then(r => r.json())
    .then(clock => {{
      if (requestSeq !== analyzeRequestSeq) return;
      analyzeStage(requestSeq, 'clock', false);
      if (!clock || clock.error) {{
        analysisFailed(requestSeq);
        analyzeStage(requestSeq, 'fight', false); analyzeStage(requestSeq, 'resilience', false);
        writePitch(requestSeq, null, null);
        return;
      }}
      renderTurnClock(clock);
      lastClock = clock;
      const fought = fight => {{
        if (requestSeq !== analyzeRequestSeq) return;
        renderFightClock(fight, clock);
        analyzeStage(requestSeq, 'fight', false);
        writePitch(requestSeq, clock, fight && !fight.error ? fight : null);
      }};
      fetch('/builder/fight-clock', {{
        method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ cards: brew.cards, commander: brew.commander, combos: clockCombos() }}),
      }}).then(r => r.json()).then(fought).catch(() => fought(null));
      loadResilience(requestSeq);
      offerDuel(requestSeq);
    }})
    .catch(() => {{
      analysisFailed(requestSeq);
      ['clock', 'fight', 'resilience'].forEach(k => analyzeStage(requestSeq, k, false));
      writePitch(requestSeq, null, null);
    }});
}}
function loadMatchups(requestSeq) {{
  fetch('/builder/matchups', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ cards: brew.cards, commander: brew.commander }}),
  }})
    .then(r => r.json())
    .then(res => {{
      if (requestSeq !== analyzeRequestSeq) return;
      analyzeStage(requestSeq, 'matchups', false);
      if (!res || res.error) {{ analysisFailed(requestSeq); return; }}
      renderMatchups(res);
    }})
    .catch(() => {{ analysisFailed(requestSeq); analyzeStage(requestSeq, 'matchups', false); }});
}}
function muImg(id) {{ return scryfallImg(id, 'normal'); }}
{MATCHUPS_JS}
{TOKENS_JS}
function loadTokens(requestSeq) {{
  fetch('/builder/tokens', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ cards: brew.cards, commander: brew.commander }}),
  }})
    .then(r => r.json())
    .then(res => {{
      if (requestSeq !== analyzeRequestSeq) return;
      analyzeStage(requestSeq, 'tokens', false);
      if (!res || res.error) {{ analysisFailed(requestSeq); return; }}
      document.getElementById('tokens-heading').style.display = '';
      document.getElementById('tokens').innerHTML = tokensHtml(res);
    }})
    .catch(() => {{ analysisFailed(requestSeq); analyzeStage(requestSeq, 'tokens', false); }});
}}
// The builder's own wrapper: draw the panel into the Analyze modal.
function renderMatchups(res) {{
  document.getElementById('matchups-heading').style.display = '';
  document.getElementById('matchups').innerHTML = muRender(res, {{ intro: 'Cards an opponent could use against this deck.' }});
  prefetchMatchupImages();
}}
// The first hover of a card that isn't saved locally yet has to wait for it to download, and moving off in the
// meantime shows nothing. So fetch the panel's card images quietly in the background (a few at a time) as soon as
// it opens; after that every pill previews instantly, and they stay cached for next time.
function prefetchMatchupImages() {{
  const urls = [...new Set([...document.querySelectorAll('#matchups .mu-card[data-full]')].map(c => c.dataset.full))].filter(u => !hoverSeen.has(u));
  let next = 0;
  const worker = () => {{
    if (next >= urls.length || !document.getElementById('analyze-modal').classList.contains('show')) return;
    const u = urls[next++], img = new Image();
    img.onload = () => {{ hoverSeen.add(u); worker(); }};
    img.onerror = worker;
    img.src = u;
  }};
  for (let i = 0; i < 3; i++) worker();
}}
// Hover any named card in the Matchups panel to see it (same preview as the deck list).
(() => {{
  const box = document.getElementById('matchups');
  box.addEventListener('mousemove', (e) => {{
    const c = e.target.closest('.mu-card[data-full]');
    if (!c) {{ cancelHoverLoad(); hoverPreview.classList.remove('show'); return; }}
    wantHoverImage(c.dataset.full, null);
    const pad = 18, w = 240, h = Math.round(w * 1.4);
    let x = e.clientX + pad, y = e.clientY + pad;
    if (x + w > window.innerWidth) x = e.clientX - w - pad;
    if (y + h > window.innerHeight) y = window.innerHeight - h - pad;
    hoverPreview.style.left = x + 'px'; hoverPreview.style.top = Math.max(0, y) + 'px';
  }});
  box.addEventListener('mouseleave', () => {{ cancelHoverLoad(); hoverPreview.classList.remove('show'); }});
}})();
function loadResilience(requestSeq) {{
  fetch('/builder/resilience', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ cards: brew.cards, commander: brew.commander, combos: clockCombos() }}),
  }})
    .then(r => r.json())
    .then(res => {{
      if (requestSeq !== analyzeRequestSeq) return;
      analyzeStage(requestSeq, 'resilience', false);
      if (!res || res.error) {{ analysisFailed(requestSeq); return; }}
      renderResilience(res);
    }})
    .catch(() => {{ analysisFailed(requestSeq); analyzeStage(requestSeq, 'resilience', false); }});
}}
// Duel (duel.py): on demand, since it needs an opponent picked.
const DUEL_TYPICAL = '__typical__';
let duelRun = 0;
let lastClock = null;    // the Turn Clock's result, for what this deck does with no opponent playing back
function resetDuel() {{
  duelRun++;
  lastClock = null;
  document.getElementById('duel-heading').style.display = 'none';
  document.getElementById('duel').style.display = 'none';
  document.getElementById('duel-result').innerHTML = '';
  document.getElementById('duel-run').disabled = false;
}}
function offerDuel(requestSeq) {{
  fetch('/builder/duel/opponents')
    .then(r => r.json())
    .then(res => {{
      if (requestSeq !== analyzeRequestSeq) return;
      const select = document.getElementById('duel-opponent');
      const before = select.value;
      const decks = (res.decks || []).filter(d => d.id !== deckId);
      select.innerHTML = (decks.length ? '<optgroup label="Your saved decks">'
          + decks.map(d => `<option value="${{escapeHtml(d.id)}}">${{escapeHtml(d.name)}} (${{escapeHtml(d.commander)}})</option>`).join('') + '</optgroup>' : '')
        + `<option value="${{DUEL_TYPICAL}}">Typical EDHREC deck for a commander&hellip;</option>`;
      if ([...select.options].some(o => o.value === before)) select.value = before;
      showDuelCommander();
      document.getElementById('duel-heading').style.display = '';
      document.getElementById('duel').style.display = '';
    }})
    .catch(() => {{}});
}}
function showDuelCommander() {{
  document.getElementById('duel-commander').style.display = document.getElementById('duel-opponent').value === DUEL_TYPICAL ? '' : 'none';
}}
document.getElementById('duel-opponent').addEventListener('change', showDuelCommander);
let duelSearchTimer = null;
document.getElementById('duel-commander').addEventListener('input', (e) => {{
  clearTimeout(duelSearchTimer);
  const q = e.target.value.trim();
  if (q.length < 2) return;
  duelSearchTimer = setTimeout(() => {{
    fetch('/research/search?q=' + encodeURIComponent(q))
      .then(r => r.json())
      .then(res => {{
        document.getElementById('duel-commander-list').innerHTML = (res.results || []).map(c => `<option value="${{escapeHtml(c.name)}}"></option>`).join('');
      }})
      .catch(() => {{}});
  }}, 200);
}});
document.getElementById('duel-run').addEventListener('click', () => {{
  const choice = document.getElementById('duel-opponent').value;
  const commanderName = document.getElementById('duel-commander').value.trim();
  const box = document.getElementById('duel-result');
  if (choice === DUEL_TYPICAL && !commanderName) {{ box.innerHTML = '<p class="hint">Type the commander you want to play against.</p>'; return; }}
  const button = document.getElementById('duel-run');
  const run = ++duelRun;
  button.disabled = true;
  box.innerHTML = '<div class="progress-track"><div class="progress-fill" id="duel-progress"></div></div><p class="hint" id="duel-progress-label">Starting&hellip;</p>';
  const stop = why => {{ button.disabled = false; box.innerHTML = `<p class="hint">${{escapeHtml(why)}}</p>`; }};
  const watch = id => fetch('/builder/duel/progress/' + id)
    .then(r => r.json())
    .then(p => {{
      if (run !== duelRun) return;
      if (p.status === 'running') {{ showDuelProgress('duel' + run, p); setTimeout(() => watch(id), 400); return; }}
      if (p.status !== 'done') {{ stop(p.error || 'That game was lost track of. Try again.'); return; }}
      button.disabled = false;
      renderDuel(p.result);
    }})
    .catch(() => {{ if (run === duelRun) stop('Could not reach the server.'); }});
  fetch('/builder/duel', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify(Object.assign({{ cards: brew.cards, commander: brew.commander, combos: clockCombos() }},
      choice === DUEL_TYPICAL ? {{ opponent_commander: commanderName }} : {{ opponent_id: choice }})),
  }})
    .then(r => r.json())
    .then(res => {{
      if (run !== duelRun) return;
      if (res.error) {{ stop(res.error); return; }}
      watch(res.job_id);
    }})
    .catch(() => {{ if (run === duelRun) stop('Could not reach the server.'); }});
}});
function showDuelProgress(key, p) {{
  const fill = document.getElementById('duel-progress'), label = document.getElementById('duel-progress-label');
  if (!fill || !label) return;
  if (p.stage === 'deck') {{ label.textContent = 'Getting their typical deck\u2026'; return; }}
  fill.style.width = (p.total ? Math.round(100 * p.done / p.total) : 0) + '%';
  label.textContent = 'Playing the games: ' + p.done.toLocaleString() + ' of ' + p.total.toLocaleString() + ' \u00b7 ' + jobLeft(key, p.done, p.total, Date.now());
}}
function renderDuel(res) {{
  const tiles = statTilesHtml([
    statTile(res.win + '%', 'You get there first', res.win_turn ? 'typically on turn ' + res.win_turn : 'not in any game', '', 'Games in which you killed them (damage, commander damage, poison or a combo) before they killed you.'),
    statTile(res.loss + '%', 'They get there first', res.loss_turn ? 'typically on turn ' + res.loss_turn : 'not in any game', '', 'Games in which they killed you first.'),
    statTile(res.neither + '%', 'Nobody dies', 'by turn ' + res.max_turn, '', 'Games still going after ' + res.max_turn + ' turns each.'),
  ]);
  const them = res.them;
  const alone = lastClock ? lastClock.by_turn[12] : null;
  const count = (n, one, many) => n + ' ' + (n === 1 ? one : many);
  const line = (label, text) => `<li><b>${{label}}:</b> ${{text}}</li>`;
  document.getElementById('duel-result').innerHTML =
    `<p class="hint" style="margin:0 0 10px;">Against <b>${{escapeHtml(res.opponent)}}</b>: ${{count(them.creatures, 'creature', 'creatures')}}, ${{count(them.removal, 'removal card', 'removal cards')}}, ${{count(them.wipes, 'board wipe', 'board wipes')}}. ${{res.games.toLocaleString()}} games, half with you going first.</p>`
    + tiles
    + `<ul class="hint" style="margin:8px 0 0;padding-left:18px;">`
    + (alone === null ? '' : line('What the opponent costs you', `against an opponent who does nothing, you kill by turn 12 in ${{alone}}% of games; against this deck, in ${{res.win_by_12}}%.`))
    + line('Going first', `you win ${{res.win_first}}% going first and ${{res.win_second}}% going second.`)
    + line('Your creatures lost per game', `${{res.removed}} to targeted removal, ${{res.wiped}} to board wipes, ${{res.lost_in_combat}} in combat. Your commander is removed ${{res.commander_removed}} times a game.`)
    + line('Theirs lost per game', `${{res.their_removed}} to your removal, ${{res.their_wiped}} to your wipes, ${{res.their_lost_in_combat}} in combat.`)
    + `</ul>`
    + (res.note ? `<p class="hint" style="margin:8px 0 0;">${{escapeHtml(res.note)}}</p>` : '')
    + `<p class="hint" style="margin:8px 0 0;">A stress test, not a win rate: blocks, attacks and removal targets follow simple rules, nobody bluffs, and counterspells, combat tricks and planeswalker removal aren't played. Their combos aren't counted.</p>`;
}}
function renderResilience(res) {{
  const base = res.baseline;
  const killText = (s) => s.median_turn ? 'kills on turn ' + s.median_turn : 'rarely kills';
  const delta = (s) => (s.median_turn && base.median_turn) ? (s.median_turn - base.median_turn) : null;
  const row = (label, s, tip) => {{
    const d = delta(s);
    const cls = d === null ? 'under' : (d <= 1 ? 'near' : (d <= 2 ? 'over' : 'under'));
    const width = Math.max(4, Math.min(100, s.by_10));
    return `<div class="shape-row" title="${{escapeHtml(tip)}}"><span class="shape-label" style="min-width:210px;">${{label}}</span>`
      + `<div class="shape-bar-track"><div class="shape-bar ${{cls}}" style="width:${{width}}%"></div></div>`
      + `<span class="shape-count" style="white-space:nowrap;min-width:220px;">${{killText(s)}}${{d ? ' (+' + d + ')' : ''}} &middot; ${{s.by_10}}% by turn 10</span></div>`;
  }};
  const wipeDelay = delta(res.wipe);
  const advice = (res.protection + res.recursion === 0)
    ? `Nothing in the deck protects the board or brings it back, so a wipe on turn ${{res.wipe_turn}} costs ${{wipeDelay === null ? 'the game' : wipeDelay + ' turn' + (wipeDelay === 1 ? '' : 's')}}.`
    : `${{res.protection}} protection spell${{res.protection === 1 ? '' : 's'}} and ${{res.recursion}} reanimation spell${{res.recursion === 1 ? '' : 's'}} soften a wipe: it costs ${{wipeDelay === null ? 'the game' : wipeDelay + ' turn' + (wipeDelay === 1 ? '' : 's')}}.`;
  const delayTile = (label, s, tip) => {{
    const d = delta(s);
    const value = d === null ? 'Rarely' : (d <= 0 ? 'No delay' : '+' + d + (d === 1 ? ' turn' : ' turns'));
    return statTile(value, label, s.by_10 + '% still kill by turn 10', d === null ? 'bad' : (d <= 1 ? 'good' : (d <= 2 ? 'ok' : 'bad')), tip);
  }};
  const tiles = statTilesHtml([
    delayTile('Spot removal', res.spot, 'Each turn from turn 3 there is a ' + Math.round(res.spot_chance * 100) + '% chance an opponent removes your best creature.'),
    delayTile('Board wipe T' + res.wipe_turn, res.wipe, 'Every creature and token dies at the start of turn ' + res.wipe_turn + ' unless protected.'),
    delayTile('Wipe + spot', res.both, 'Both in the same game, the closest of these to a real table.'),
    delayTile('Commander removed', res.commander, 'Removed each time it is cast (twice), and recasting costs {2} more.'),
  ]);
  document.getElementById('resilience-heading').style.display = '';
  document.getElementById('resilience').innerHTML =
    `<p class="hint" style="margin:0 0 10px;">The same Turn Clock when opponents interact (${{res.games.toLocaleString()}} games each): how many turns later the kill comes than with no interaction (turn ${{base.median_turn || '?'}}).</p>`
    + tiles
    + row('No interaction', base, 'The baseline Turn Clock.')
    + row('Spot removal (' + Math.round(res.spot_chance * 100) + '% each turn)', res.spot, 'From turn 3, each turn there is a ' + Math.round(res.spot_chance * 100) + '% chance an opponent removes your best creature.')
    + row('Board wipe on turn ' + res.wipe_turn, res.wipe, 'Every creature and token dies at the start of turn ' + res.wipe_turn + ', unless a protection spell is in hand; reanimation spells bring creatures back. Planeswalkers, artifacts and enchantments survive.')
    + row('Wipe and spot removal', res.both, 'Both of the above in the same game, the closest of these to a real table.')
    + row('Commander removed when cast (twice)', res.commander, 'Each time the commander is cast it is removed at the end of that turn, and recasting costs {2} more. Its own effects and creatures that depend on it go with it.')
    + `<p class="hint" style="margin:8px 0 0;">${{advice}} Protection ${{res.protection}} &middot; reanimation ${{res.recursion}} &middot; card draw ${{res.draw}} &middot; threats (power 3+, token makers, drain) ${{res.threats}}${{res.combos ? ' &middot; ' + res.combos + ' combo' + (res.combos === 1 ? '' : 's') : ''}}.</p>`;
}}
function renderFightClock(fight, alone) {{
  const box = document.getElementById('fight-clock');
  if (!box) return;
  if (!fight || fight.error) {{ box.innerHTML = ''; return; }}
  box.innerHTML = `<p class="hint" style="margin:12px 0 6px;"><b>If they fight back</b> (${{fight.games.toLocaleString()}} games)</p>` + statTilesHtml([
    statTile(fight.median_turn ? 'Turn ' + fight.median_turn : fight.kill_rate + '%', 'Kills one opponent',
      (fight.median_turn ? 'in half of games' : 'of games by turn ' + fight.max_turn) + ' &middot; left alone: ' + (alone.median_turn ? 'turn ' + alone.median_turn : alone.kill_rate + '%'), '', 'The same deck against opponents who counter spells, remove and wipe creatures, attack you, make you discard and tax your spells.'),
    statTile(fight.table_median_turn ? 'Turn ' + fight.table_median_turn : fight.table_kill_rate + '%', 'Whole table dead',
      (fight.table_median_turn ? 'all ' + fight.opponents + ' opponents, in half of games' : 'of games by turn ' + fight.max_turn) + ' &middot; left alone: ' + (alone.table_median_turn ? 'turn ' + alone.table_median_turn : alone.table_kill_rate + '%'), '', ''),
    statTile(fight.died_rate + '%', 'You die first', 'of games', '', 'Share of games where their attacks take you to 0 life.'),
  ]) + `<p class="hint" style="margin:6px 0 0;">Assumed: each turn from turn ${{fight.rates.from_turn}}, a ${{Math.round(fight.rates.removal * 100)}}% chance of removal on your best creature; a board wipe in ${{Math.round(fight.rates.wipe_games * 100)}}% of games; ${{Math.round(fight.rates.counter * 100)}}% of your bigger spells countered; each opponent attacks you a third of the time and now and then destroys an artifact or enchantment of yours or brings a creature back from the graveyard; sometimes you discard a card or an artifact or enchantment of theirs makes your spells cost {{1}} more. Your counterspells, protection, fogs, discard, graveyard cards and artifact or enchantment removal answer them.</p>`;
}}
function renderTurnClock(clock) {{
  const turns = [];
  for (let t = 5; t <= clock.max_turn; t++) turns.push(t);
  const bars = turns.map(t => {{
    const pct = clock.by_turn[t];
    const tip = 'In ' + pct + '% of ' + clock.games + ' simulated games the deck has dealt ' + clock.life + ' damage to one do-nothing opponent by turn ' + t + '.';
    return `<div class="shape-row" title="${{escapeHtml(tip)}}"><span class="shape-label">By turn ${{t}}</span>`
      + `<div class="shape-bar-track"><div class="shape-bar near" style="width:${{pct}}%"></div></div>`
      + `<span class="shape-count" style="white-space:nowrap;min-width:150px;" title="${{escapeHtml('Chance the deck has killed all ' + clock.opponents + ' opponents by turn ' + t + '.')}}">${{pct}}% &middot; table ${{clock.table_by_turn[t]}}%</span></div>`;
  }}).join('');
  const never = clock.kill_rate < 60;
  const missed = clock.not_counted || [];
  const missedBox = missed.length
    ? `<div class="hint" style="margin:10px 0 0;padding:8px 10px;border-left:3px solid #d9a441;"><b>Not counted:</b> the games above are played as if your commander didn't say this. A line it reads only in part isn't listed.`
      + `<ul style="margin:4px 0 0;padding-left:18px;">${{missed.map(m => `<li><b>${{escapeHtml(m.card)}}:</b> ${{escapeHtml(m.text)}}</li>`).join('')}}</ul></div>`
    : '';
  const tiles = statTilesHtml([
    statTile(clock.median_turn ? 'Turn ' + clock.median_turn : '&mdash;', 'Kills one opponent',
      clock.median_turn ? 'in half of games' + (clock.fast_turn ? ' &middot; fastest tenth by turn ' + clock.fast_turn : '') + (clock.slow_turn ? ', slowest tenth by turn ' + clock.slow_turn : '') : 'fewer than half of games by turn ' + clock.max_turn,
      '', 'The turn by which half of the simulated games have dealt ' + clock.life + ' damage to one do-nothing opponent.'),
    statTile(clock.table_median_turn ? 'Turn ' + clock.table_median_turn : clock.table_kill_rate + '%', 'Whole table dead',
      clock.table_median_turn ? 'all ' + clock.opponents + ' opponents, in half of games' : 'of games by turn ' + clock.max_turn + ' (all ' + clock.opponents + ' opponents)', '',
      'Chance the deck kills all ' + clock.opponents + ' opponents: each needs ' + clock.life + ' damage, 21 from your commander, or 10 poison.'),
    statTile(clock.kill_rate + '%', 'Games that kill', 'one opponent by turn ' + clock.max_turn, '', 'Share of simulated games that kill an opponent within ' + clock.max_turn + ' turns.'),
    clock.combos ? statTile(clock.combo_kill_rate + '%', 'End by combo', clock.combos + ' assembled game-ending combo' + (clock.combos === 1 ? '' : 's'), '', 'Share of games that end with an assembled combo.') : '',
  ]);
  const fought = '<div id="fight-clock"><p class="hint" style="margin:12px 0 6px;"><b>If they fight back</b>: playing the games...</p></div>';
  document.getElementById('turn-clock-heading').style.display = '';
  document.getElementById('turn-clock').innerHTML = pairsToggleHtml() +
    `<p class="hint" style="margin:0 0 10px;">${{clock.games.toLocaleString()}} simulated games. Left alone, opponents start at ${{clock.life}} life and remove nothing${{clock.blocks ? '; from turn 4 the one you attack blocks with a few plain creatures' : ' and never block'}}. They are taken to cast a spell and draw a card each turn, for the cards that react to that. 21 commander damage, 10 poison or a winning combo also kills.</p>`
    + tiles
    + fought
    + '<p class="hint" style="margin:14px 0 6px;"><b>Left alone, turn by turn</b></p>'
    + bars
    + missedBox
    + (never ? `<p class="hint" style="margin:8px 0 0;"><b>Most games never kill.</b> The clock reads combat, tokens, equipment and auras, team boosts, extra combats, damage that scales with the board, direct life loss, burn aimed at a player, cast, landfall, attack and death triggers, sacrifice outlets, +1/+1 counters, damage when opponents draw, your graveyard and the combos you've already assembled, so a deck that wins another way looks slower than it is.</p>` : '')
    + `<p class="hint" style="margin:6px 0 0;">A ruler for comparing builds, not a prediction: it can't read choices and targeting, or abilities that cost cards or counters (discard, exile).</p>`;
  const pairs = document.getElementById('clock-pairs');
  if (pairs) pairs.onchange = () => {{
    localStorage.setItem('brewlist-two-card-combos-' + comboBracket(), pairs.checked ? '1' : '0');
    pairs.disabled = true;
    pairs.parentElement.append(' (playing the games again…)');
    runTurnClock(analyzeRequestSeq);
  }};
}}

// Per-color mana sources against Karsten's requirement (deck_builder.deck_color_sources):
// what the colour's more demanding spells need to be cast on curve, vs. the lands and
// cheap mana rocks/dorks that make it.
const SOURCE_COLOR_HEX = {{ W: '#e9dfae', U: '#6fa8e0', B: '#8a7a8f', R: '#e0735a', G: '#6fb07a' }};
function colorSourcesHtml(data) {{
  const rows = data.color_sources;
  if (!rows || !rows.length) return '';
  const body = rows.map(r => {{
    const gap = r.need - r.have;
    const cls = gap <= 0 ? 'near' : (gap <= 5 ? 'over' : 'under');
    const verdict = gap <= 0 ? 'enough' : (gap <= 5 ? 'a little short' : 'add ' + gap + ' more');
    const pct = Math.min(100, r.have / Math.max(1, r.need) * 100);
    const tip = r.have + ' ' + r.name + ' sources (lands that make it, plus mana rocks and dorks costing 2 or less). '
      + 'Karsten\u2019s requirement to cast most (80%) of your ' + r.name + ' spells on curve is ~' + r.need
      + '; the hardest is ' + r.hardest.card + ' at ~' + r.hardest.need + '.';
    return `<div class="shape-row" title="${{escapeHtml(tip)}}">`
      + `<span class="shape-label"><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${{SOURCE_COLOR_HEX[r.color]}};margin-right:6px;"></span>${{r.name[0].toUpperCase() + r.name.slice(1)}}</span>`
      + `<div class="shape-bar-track"><div class="shape-bar ${{cls}}" style="width:${{pct}}%"></div></div>`
      + `<span class="shape-count" style="white-space:nowrap;min-width:150px;">${{r.have}} / ~${{r.need}} &middot; ${{verdict}}</span></div>`;
  }}).join('');
  return `<div class="hint" style="margin:12px 0 4px;"><b>Colored sources</b> vs. Karsten&rsquo;s requirement (90&ndash;96% on-curve odds). A dual or tri-land counts toward every colour it makes, so one land can close several gaps:</div>` + body + manaFixesHtml(data);
}}

// Land swaps (deck_builder.mana_fixes): a basic for an owned dual/tri/fetch land that makes the short colors.
function manaFixesHtml(data) {{
  const fixes = data.mana_fixes || [];
  if (!fixes.length) return '';
  const rows = fixes.map((f, i) => {{
    const makes = f.makes.map(c => '+' + c).join(' ');
    return `<div class="shape-row" style="align-items:center;gap:8px;">`
      + `<span style="flex:1;font-size:13px;">Swap a <b>${{escapeHtml(f.remove)}}</b> for <b>${{escapeHtml(f.add.name)}}</b> `
      + `<span class="hint" style="margin:0;">(${{makes}}${{f.tapped ? ' &middot; enters tapped' : ''}}${{(f.also_in || []).length ? ' &middot; also in ' + escapeHtml(f.also_in.slice(0, 2).join(', ')) + (f.also_in.length > 2 ? ' +' + (f.also_in.length - 2) + ' more' : '') : ''}})</span></span>`
      + `<button type="button" class="btn ghost small" data-mana-fix="${{i}}">Apply</button></div>`;
  }}).join('');
  return `<div class="hint" style="margin:12px 0 4px;"><b>Land swaps from your collection</b> that close those gaps `
    + `<button type="button" class="btn ghost small" data-mana-fix="all" style="margin-left:8px;">Apply all</button></div>` + rows;
}}
function applyManaFix(fix) {{
  const nn = normalizeName(fix.remove);
  const basic = brew.cards.find(c => normalizeName(c.name) === nn);
  if (!basic) return false;
  if (basic.quantity > 1) basic.quantity -= 1; else brew.cards = brew.cards.filter(c => c !== basic);
  addCard(fix.add, 1);
  return true;
}}
document.getElementById('deck-shape-breakdown').addEventListener('click', (e) => {{
  const btn = e.target.closest('[data-mana-fix]');
  if (!btn || !lastAnalyzeData) return;
  const fixes = lastAnalyzeData.mana_fixes || [];
  const which = btn.dataset.manaFix === 'all' ? fixes : [fixes[Number(btn.dataset.manaFix)]];
  let done = 0;
  which.forEach(f => {{ if (f && applyManaFix(f)) done++; }});
  if (done) analyzeBtn.click();
}});

// Karsten's land formula on the deck as built (real average mana value and real
// cheap ramp/draw count), next to the number of lands it actually has.
function karstenLineHtml(data) {{
  const k = data.karsten;
  if (!k) return '';
  const diff = k.lands_actual - k.lands_formula;
  const verdict = Math.abs(diff) < 1.5 ? 'about right' : (diff < 0 ? 'light on lands' : 'heavy on lands');
  const mv = k.avg_mv.toFixed(2);
  const formula = karstenFormulaHtml({{ mv: k.avg_mv, cheap: k.cheap, raw: k.lands_formula, estimated: false }});
  return `<div class="hint karsten-note" style="margin:10px 0 0;" title="Frank Karsten's Commander formula for how many lands a deck needs">`
    + `<b>Karsten's land formula:</b> ${{formula}} lands `
    + `(you have ${{k.lands_actual}} &mdash; ${{verdict}}). Rules of thumb add 2&ndash;3 for a lands-matter plan.</div>`;
}}

// Delegated (badges are re-rendered wholesale on every Analyze click, so
// per-element listeners would leak/duplicate) hover-tooltip positioning
// for .bv-badge, same clamped-to-container idea as #hover-preview's own
// viewport clamping above. CSS alone can't do this: the badges live in a
// modal whose overflow-y:auto clips the X axis too, and no single fixed
// anchor (left:0, centered, right:0) avoids clipping for every badge --
// a badge near the row's start needs to open right-ish, one near the end
// needs to open left-ish. This measures each badge against .modal-box's
// actual bounds on hover and shifts the tooltip only as much as needed.
function positionBadgeTooltip(badge) {{
  const tip = badge.querySelector('.tooltip-popup');
  if (!tip) return;
  tip.style.left = '0px';
  tip.style.display = 'block';
  const pad = 10;
  const boxRect = document.querySelector('.modal-box').getBoundingClientRect();
  const tipRect = tip.getBoundingClientRect();
  let shift = 0;
  if (tipRect.right > boxRect.right - pad) shift -= (tipRect.right - (boxRect.right - pad));
  if (tipRect.left + shift < boxRect.left + pad) shift += (boxRect.left + pad - (tipRect.left + shift));
  tip.style.left = shift + 'px';
}}
const analyzeBadgesEl = document.getElementById('analyze-badges');
analyzeBadgesEl.addEventListener('mouseover', (e) => {{
  const badge = e.target.closest('.bv-badge');
  if (badge) positionBadgeTooltip(badge);
}});
analyzeBadgesEl.addEventListener('mouseout', (e) => {{
  const badge = e.target.closest('.bv-badge');
  if (!badge || badge.contains(e.relatedTarget)) return;
  const tip = badge.querySelector('.tooltip-popup');
  if (tip) tip.style.display = 'none';
}});

function buildBattleCardHtml(data) {{
  const name = brew.deck_name || document.getElementById('deck-name').value || 'Untitled brew';
  const commanderLine = brew.commander ? `Commander: ${{brew.commander.name}}` : 'No commander chosen';
  const badges = [];
  badges.push(colorIdentityLabel(deckColorIdentity()));
  if (data.is_commander_format && data.wotc_bracket) badges.push(`Bracket ${{data.wotc_bracket[0]}} (${{data.wotc_bracket[1]}})`);
  if (data.bracket_tag) badges.push(BRACKET_TAG_LABELS[data.bracket_tag] || data.bracket_tag);
  badges.push(`${{money(data.deck_value)}}`);
  const included = data.combos_included_list || [];
  const almost = data.combos_almost_list || [];
  const comboLine = c => `${{c.uses.concat(c.requires || []).join(' + ')}} \\u2192 ${{c.produces.join(', ')}}`;
  return `
    <h1>${{name}}</h1>
    <div class="bc-sub">${{commanderLine}}</div>
    <div class="bc-badges">${{badges.map(b => `<span>${{b}}</span>`).join('')}}</div>
    ${{pitchBox.value.trim() ? `<h2>The pitch</h2><p>${{escapeHtml(pitchBox.value.trim()).replace(/\\n/g, '<br>')}}</p>` : ''}}
    ${{brew.house_rules && brew.house_rules.trim() ? `<h2>House rules &amp; asks</h2><p>${{escapeHtml(brew.house_rules.trim()).replace(/\\n/g, '<br>')}}</p>` : ''}}
    <h2>Rule 0 Summary</h2>
    <ul>${{rule0Items(data).map(t => `<li>${{t}}</li>`).join('')}}</ul>
    <h2>Game Changers</h2>
    <ul>${{data.is_commander_format && data.game_changers_names.length ? data.game_changers_names.map(n => `<li>${{n}}</li>`).join('') : '<li>None</li>'}}</ul>
    <h2>Combo Reference</h2>
    ${{included.length ? included.map(c => `<div class="bc-combo">&#10003; ${{comboLine(c)}}</div>`).join('') : ''}}
    ${{almost.length ? almost.map(c => `<div class="bc-combo">&#9675; ${{comboLine(c)}} (needs: ${{(c.missing || []).join(', ')}})</div>`).join('') : ''}}
    ${{data.spellbook_unavailable ? '<div class="bc-combo">Combo lookup unavailable (Commander Spellbook could not be reached).</div>' : (!included.length && !almost.length ? '<div class="bc-combo">No known combos detected.</div>' : '')}}
    <h2>Ask the table</h2>
    <ul>
      <li>How long do you want this game to last?</li>
      <li>How does your deck usually close out the game?</li>
      <li>Is there anything &mdash; a card or a strategy &mdash; that would take the fun out of the game for you?</li>
    </ul>
  `;
}}

printBattleCardBtn.addEventListener('click', () => {{
  if (!lastAnalyzeData) return;
  const card = document.getElementById('battle-card');
  card.innerHTML = buildBattleCardHtml(lastAnalyzeData);
  card.classList.add('printing');
  window.print();
  card.classList.remove('printing');
}});

function pollReportProgress(jobId) {{
  fetch('/compare/progress/' + jobId)
    .then(r => r.json())
    .then(data => {{
      if (data.status === 'running') {{
        setTimeout(() => pollReportProgress(jobId), 400);
      }} else if (data.status === 'done') {{
        window.location.href = '/compare/result/' + jobId;
      }} else {{
        showError(data.error || 'Something went wrong building the report.');
        document.getElementById('report-btn').disabled = false;
      }}
    }})
    .catch(() => {{
      showError('Lost contact with the server.');
      document.getElementById('report-btn').disabled = false;
    }});
}}

const reportBtn = document.getElementById('report-btn');
function saveThenViewReport() {{
  if (!brew.cards.length) {{ showError('Add some cards first.'); return; }}
  reportBtn.disabled = true;
  fetch('/builder/save', {{
    method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ deck_id: deckId, ...brew }}),
  }})
    .then(r => r.json())
    .then(data => {{
      if (data.error) {{ throw new Error(data.error); }}
      deckId = data.deck_id;
      lastSavedJson = JSON.stringify(brew);
      window.history.replaceState(null, '', '/builder?id=' + encodeURIComponent(deckId));
      return fetch('/builder/report/start', {{
        method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ deck_id: deckId, draft_pitch: analysisKey() === analyzedDeck ? lastPitchDraft : '' }}),
      }});
    }})
    .then(r => r.json())
    .then(data => {{
      if (data.error) {{ throw new Error(data.error); }}
      pollReportProgress(data.job_id);
    }})
    .catch((e) => {{
      showError(e.message || 'Could not reach the server.');
      reportBtn.disabled = false;
    }});
}}
reportBtn.addEventListener('click', saveThenViewReport);
// Back from the report: the page comes back as it was left, with the button still disabled
window.addEventListener('pageshow', (e) => {{ if (e.persisted) reportBtn.disabled = false; }});
</script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------

def _hub_facts() -> dict:
    """What the launch page's tiles say: whether a collection is on file, how fresh the prices are, how many decks are saved."""
    meta = collection_meta()
    if meta and meta.get("uploaded"):
        collection_line = f'Collection: {meta.get("filename") or "collection.csv"}, uploaded {str(meta["uploaded"])[:10]}'
    elif meta:
        collection_line = "Collection: a previously uploaded file"
    else:
        collection_line = "No collection uploaded yet"
    built = price_index_built_at()
    prices_line = f'Prices updated {built.strftime("%Y-%m-%d")}' if built else "Card database not downloaded yet"
    try:
        projects = list_projects()
    except OSError:
        projects = []
    try:
        list_need = card_list.counts(card_list.load(os.path.join(DATA_DIR, "card_list.json")))["need"]
    except (OSError, ValueError, KeyError):
        list_need = 0
    art = random_hub_art(COLLECTION_PATH, 5)
    names = hub_art_names(COLLECTION_PATH)
    ensure_printing_info_async(art)        # in the background: the page never waits for Scryfall
    flavor = flavor_names_in_cache()       # a printing with another name on it is called both, as in the Legalizer
    art_names = {sid: f"{flavor[sid]} ({names[sid]})" if flavor.get(sid) else names[sid] for sid in art if sid in names}
    return {"has_collection": bool(meta), "collection_line": collection_line, "prices_line": prices_line, "decks": len(projects),
            "brews": sum(1 for p in projects if p.get("type") == "brew"), "list_need": list_need,
            "art": art, "art_names": art_names, "password": bool(access.password())}


@app.route("/", methods=["GET"])
def home():
    """The launch page: a tile for each part of Brewlist."""
    header_html, footer_html = _page_chrome("What are we brewing today?", None)
    return render_hub_page(PAGE_STYLE, header_html, footer_html, SHUTDOWN_BTN_SCRIPT + SERVER_WATCH_SCRIPT, _hub_facts())


@app.route("/setup", methods=["GET"])
def setup():
    """The collection upload, the card database, combos, pictures and updates (the gear in the tab row)."""
    return render_setup_page()


@app.route("/decks", methods=["GET"])
def decks():
    prefill = request.args.get("deck", "")
    return render_decks_page(prefill_url=prefill)


@app.route("/collection", methods=["GET"])
def collection_insights_page():
    """Where the collection is deep and where it's thin -- its own page, separate from the builder and compare."""
    header_html, footer_html = _page_chrome("Where your collection is deep, and where it's thin.", None, "collection")
    return render_collection_page(PAGE_STYLE, header_html, footer_html, SHUTDOWN_BTN_SCRIPT + SERVER_WATCH_SCRIPT)


@app.route("/research", methods=["GET"])
def commander_research_page():
    """Research any commander: how people build it, how much of that you own, and what that build is weak to."""
    header_html, footer_html = _page_chrome("Research any commander: how it's built, what you own of it, and what it's weak to.", None, "research")
    return render_research_page(PAGE_STYLE, header_html, footer_html, SHUTDOWN_BTN_SCRIPT + SERVER_WATCH_SCRIPT)


# --------------------------------------------------------------------------
# Fastest table kill (/fastest): the search runs for minutes on several cores, so it is a process of its own
# (brewlist/fastest.py); this keeps track of it and reads what it saves.
# --------------------------------------------------------------------------

_FAST_LOCK = threading.Lock()
_FAST_JOB: dict = {"running": False, "bracket": None, "blocks": True, "two_card": True, "budget": None, "improving": None, "done": 0, "total": 0, "stage": "", "error": None, "decks": [], "started": 0,
                   "queue": [], "queue_total": 0, "failed": []}    # the last three are "Run all brackets": what is still to come
_FAST_PROC: subprocess.Popen | None = None


def _fast_key_path() -> str:
    return os.path.join(DATA_DIR, "fastest_keys.json")


def _fast_keys() -> dict:
    try:
        with open(_fast_key_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _fast_mode(bracket: str, blocks: bool, two_card: bool = True, budget: float | None = None) -> str:
    """What the saved search key and the running job are filed under: each pair of settings keeps its own results."""
    return bracket + ("" if blocks else "-open") + ("" if two_card else "-nopairs") + ("" if budget is None else f"-under{budget:g}")


_FAST_PRICES: tuple = (None, None)    # (what they were read from, today's prices)


def _fast_add_prices(results: list[dict]) -> None:
    """What each deck costs today, for results saved before the search wrote that down."""
    global _FAST_PRICES
    missing = [r for r in results if r.get("price") is None]
    if not missing or not os.path.isfile(COLLECTION_PATH):
        return
    key, prices = _packing_key(), _FAST_PRICES[1]
    if _FAST_PRICES[0] != key:
        prices = Prices(load_collection(COLLECTION_PATH), scryfall_prices_in_index(), prices_data_in_index())
        _FAST_PRICES = (key, prices)
    for r in missing:
        total = prices.deck_cost(brew_to_card_entries({"commander": r["commander"], "cards": r["cards"]}))[0]
        if total:    # nothing priced (no price data yet) is no price to show
            r["price"] = round(total, 2)


def _fast_budget(value) -> float | None:
    """The budget a request names (None: unrestricted); a 400 for anything that isn't a price."""
    if value is None or value == "":
        return None
    budget = fastest.budget_amount(value)
    if budget is None:
        abort(400)
    return budget


def _fast_result(bracket: str, blocks: bool = True, two_card: bool = True, budget: float | None = None) -> dict | None:
    try:
        with open(fastest.results_path(DATA_DIR, bracket, blocks, two_card, budget), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _fast_watch(proc: subprocess.Popen) -> None:
    log = logging.getLogger("brewlist")
    ok, error, tail = False, None, []
    for line in proc.stdout:
        line = line.strip()
        try:
            message = json.loads(line) if line.startswith("{") else None
        except ValueError:
            message = None
        if message is None:
            tail = (tail + [line])[-15:]
        elif "p" in message:
            with _FAST_LOCK:
                _FAST_JOB.update(done=message["p"][0], total=message["p"][1], stage=message["p"][2], decks=message.get("decks") or [])
        else:
            ok, error = bool(message.get("ok")), message.get("error")
    code = proc.wait()
    failed = None if ok else error or f"it ended unexpectedly (code {code})"
    with _FAST_LOCK:
        if _FAST_PROC is not proc:    # stopped
            return
        if failed:
            log.error("FASTEST failed, bracket %s: %s\n%s", _FAST_JOB["bracket"], failed, "\n".join(tail))
        else:
            log.info("FASTEST done, bracket %s", _FAST_JOB["bracket"])
        if _FAST_JOB["queue_total"] and failed:     # one bracket failing doesn't end the night: note it and go on
            side = "" if _FAST_JOB["budget"] is None else f" (${_FAST_JOB['budget']:g} budget)"
            _FAST_JOB["failed"].append(f"Bracket {'5' if _FAST_JOB['bracket'] == '4+' else _FAST_JOB['bracket']}{side}: {failed}")
        while _FAST_JOB["queue"]:
            bracket, two_card, swap, budget = _FAST_JOB["queue"].pop(0)
            try:
                _fast_search(bracket, _FAST_JOB["blocks"], two_card, swap, started=_FAST_JOB["started"], budget=budget)
                return
            except Exception as e:  # noqa: BLE001 -- the same: note it and try the next
                log.error("FASTEST could not start bracket %s", bracket, exc_info=True)
                _FAST_JOB["failed"].append(f"Bracket {bracket}: {e}")
        _FAST_JOB.update(running=False, error="; ".join(_FAST_JOB["failed"]) or failed)


def _fast_stop() -> None:
    global _FAST_PROC
    with _FAST_LOCK:
        proc, _FAST_PROC = _FAST_PROC, None
        _FAST_JOB.update(running=False, error=None, queue=[], queue_total=0, failed=[])
    if proc and proc.poll() is None:
        proc.terminate()


atexit.register(_fast_stop)


@app.route("/legalizer", methods=["GET"])
def legalizer_page():
    """Paste a deck link, pick a bracket: what is not legal, why, and what could replace each card."""
    header_html, footer_html = _page_chrome("What in this deck isn't legal, and what could take its place.", None, "legalizer")
    return render_legalizer_page(PAGE_STYLE, header_html, footer_html, SHUTDOWN_BTN_SCRIPT + SERVER_WATCH_SCRIPT)


@app.route("/legalizer/load", methods=["POST"])
def legalizer_load():
    """Reads a Moxfield or Archidekt deck into a plain list the page keeps: {name, url, cards: [{name, quantity, section}]}."""
    body = request.get_json(silent=True) or {}
    text = str(body.get("url") or "").strip()
    if not text:
        return jsonify(error="Paste a Moxfield or Archidekt deck link."), 400
    source, deck_id, problem = _deck_link_ref(text)
    if problem:
        return jsonify(error=problem), 400
    try:
        deck = fetch_deck(source, deck_id)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    except Exception as e:  # noqa: BLE001 -- offline, the site is down or changed: say so instead of a server error
        return jsonify(error=f"Couldn't load that deck from {'Archidekt' if source == 'archidekt' else 'Moxfield'} ({type(e).__name__}). Check the link and your internet connection."), 502
    if not deck_is_commander_format(source, deck):
        return jsonify(error="That deck isn't a Commander deck. The Legalizer checks Commander decks."), 400
    entries = extract_entries(source, deck, False, False)
    url = f"https://archidekt.com/decks/{deck_id}" if source == "archidekt" else deck.get("publicUrl", f"https://moxfield.com/decks/{deck_id}")
    entries = [e for e in entries if e.section in ("commander", "mainboard")]
    printed = _printed_names(entries)
    cards = [{"name": e.name, "quantity": e.quantity, "section": "commander" if e.section == "commander" else "mainboard",
              "scryfall_id": e.scryfall_id, "printed": printed.get(e.name, "")} for e in entries]
    _name_listed_cards(url, printed)
    return jsonify(name=deck.get("name", deck_id), url=url, cards=cards, measured=measure_bracket(cards), yours=_owned_printed_names())


_OWNED_PRINTED: dict = {"key": None, "names": {}}


def _owned_printed_names() -> dict[str, dict]:
    """{card name: {"printed", "id"}} for cards in your collection whose copy (the printing the page shows) carries another name,
    so a replacement can be found in your binder. Kept until the collection or the looked-up names change."""
    flavor = flavor_names_in_cache()
    if not flavor or not os.path.isfile(COLLECTION_PATH):
        return {}
    key = (COLLECTION_PATH, os.path.getmtime(COLLECTION_PATH), len(flavor))
    if _OWNED_PRINTED["key"] != key:
        try:
            view = owned_collection_gameplay_view(load_collection(COLLECTION_PATH), gameplay_data_in_index())
        except ValueError:
            return {}
        _OWNED_PRINTED.update(key=key, names={c["name"]: {"printed": flavor[c["scryfall_id"]], "id": c["scryfall_id"]}
                                              for c in view if flavor.get(c["scryfall_id"])})
    return _OWNED_PRINTED["names"]


def _printed_names(entries) -> dict[str, str]:
    """{card name: the name on this deck's copy} for copies printed under another name (crossover and Secret Lair printings):
    the deck site lists them by that name, so it is the one the owner can find."""
    ensure_printing_info([e.scryfall_id for e in entries if e.scryfall_id], progress=False, timeout=10)
    flavor = flavor_names_in_cache()
    return {e.name: flavor[e.scryfall_id] for e in entries if flavor.get(e.scryfall_id)}


def _name_listed_cards(url: str, printed: dict[str, str]) -> None:
    """Card list entries saved for this deck learn (or forget) the printed name of the card they replace."""
    with card_list.LOCK:
        try:
            items = card_list.load(_card_list_path())
            named = card_list.name_replaced(items, url, printed)
            if named != items:
                card_list.save(_card_list_path(), named)
        except (ValueError, OSError):
            pass   # a list that can't be read or written is left alone; the deck still loads


def _legalizer_deck(body: dict) -> tuple[list[dict], str]:
    cards = [{"name": str(c.get("name") or ""), "quantity": int(c.get("quantity") or 1), "section": "commander" if c.get("section") == "commander" else "mainboard"}
             for c in (body.get("cards") or []) if isinstance(c, dict) and c.get("name")]
    return cards, str(body.get("bracket") or "")


@app.route("/legalizer/check", methods=["POST"])
def legalizer_check():
    """What is not legal in the deck the page holds, for the bracket picked. Local, so it can run again as often as the bracket changes."""
    cards, bracket = _legalizer_deck(request.get_json(silent=True) or {})
    if not cards:
        return jsonify(error="There is no deck to check."), 400
    try:
        return jsonify(check_deck(cards, bracket))
    except ValueError as e:
        return jsonify(error=str(e)), 400


@app.route("/legalizer/options", methods=["POST"])
def legalizer_options():
    """Swap-ins for one card: from the collection, and popular ones to buy (price and link)."""
    body = request.get_json(silent=True) or {}
    cards, bracket = _legalizer_deck(body)
    owned_view = []
    if os.path.isfile(COLLECTION_PATH):
        try:
            owned_view = owned_collection_gameplay_view(load_collection(COLLECTION_PATH), gameplay_data_in_index())
        except ValueError:
            owned_view = []
    try:
        found = replacement_options(cards, bracket, str(body.get("name") or ""), owned_view)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    ensure_printing_info([c.get("scryfall_id") for c in found["owned"] if c.get("scryfall_id")], progress=False, timeout=10)
    flavor = flavor_names_in_cache()
    for c in found["owned"]:
        c["printed"] = flavor.get(c.get("scryfall_id")) or ""     # what your copy is called, to find it by
    for c in found["buy"]:
        if c.get("price") is not None:
            c["price"] = round(float(c["price"]), 2)
        c["store_name"] = STORE_DISPLAY_NAMES.get(c.get("store"), c.get("store"))
    return jsonify(have_collection=bool(owned_view), **found)


def _card_list_path() -> str:
    return os.path.join(DATA_DIR, "card_list.json")


def _card_list_view(items: list[dict]) -> dict:
    """The saved list with what the page needs to draw each card (picture id, layout), and the totals."""
    gameplay = gameplay_data_in_index()
    yours = _owned_printed_names()
    out = []
    for x in items:
        info = gameplay.get(normalize_name(x["name"])) or {}
        own = yours.get(x["name"]) or {}
        out.append({**x, "scryfall_id": own.get("id") or info.get("scryfall_id"), "layout": info.get("layout", ""), "type_line": info.get("type_line", ""),
                    "name_as": own.get("printed", "")})
    return {"items": out, "counts": card_list.counts(items)}


def _card_names_by_front() -> dict[str, dict]:
    """{front-face normalized name: its index entry}, so "Delver of Secrets" finds "Delver of Secrets // Insectile Aberration"."""
    found: dict[str, dict] = {}
    for key, info in gameplay_data_in_index().items():
        found[key] = info
        if " // " in key:
            found.setdefault(key.split(" // ")[0], info)
    return found


@app.route("/cards/printings", methods=["GET"])
def card_printings():
    """Every printing of one card with its market price, for the lightbox. Only a card the database knows is looked up."""
    info = _card_names_by_front().get(normalize_name(request.args.get("name", "")[:200]))
    if not info:
        return jsonify(error="No printings to show for this card."), 404
    try:
        return jsonify(printings.fetch(info["name"], _printings_path()))
    except LookupError as e:
        return jsonify(error=str(e)), 502


def _printings_path() -> str:
    return os.path.join(DATA_DIR, "printings_cache.json")


def _legalizer_work_path() -> str:
    return os.path.join(DATA_DIR, "legalizer_work.json")


@app.route("/legalizer/work", methods=["GET"])
def legalizer_work_get():
    """The swaps saved on each deck: {deck link: {name, last, brackets: {bracket: {swaps, updated}}}}."""
    try:
        return jsonify(decks=legalizer_work.load(_legalizer_work_path()))
    except ValueError as e:
        return jsonify(error=str(e)), 500


@app.route("/legalizer/work", methods=["POST"])
def legalizer_work_save():
    """Saves the swaps made on one deck for one bracket: {"url", "name", "bracket", "swaps": [...]}; no swaps forgets that bracket's."""
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    url = str(body.get("url") or "").strip()
    if not url.startswith("https://") or len(url) > 300:
        return jsonify(error="No deck to save swaps for."), 400
    if not isinstance(body.get("swaps"), list):
        return jsonify(error="No swaps to save."), 400
    with legalizer_work.LOCK:
        try:
            decks = legalizer_work.load(_legalizer_work_path())   # a file that can't be read is left alone
        except ValueError as e:
            return jsonify(error=str(e)), 500
        try:
            decks = legalizer_work.set_swaps(decks, url, str(body.get("name") or "")[:120], str(body.get("bracket") or ""), body["swaps"])
        except ValueError as e:
            return jsonify(error=str(e)), 400
        try:
            legalizer_work.save(_legalizer_work_path(), decks)
        except OSError as e:
            return jsonify(error=f"Couldn't save ({type(e).__name__})."), 500
    return jsonify(decks=decks)


@app.route("/legalizer/list", methods=["GET"])
def card_list_get():
    """The saved card list: what was picked to get hold of, and what is marked off."""
    try:
        return jsonify(_card_list_view(card_list.load(_card_list_path())))
    except ValueError as e:
        return jsonify(error=str(e)), 500


@app.route("/legalizer/list", methods=["POST"])
def card_list_change():
    """One change to the list: {"action": "add", "cards": [{name, quantity}] or "text": "2 Sol Ring\\n...", "deck", "deck_url"},
    "status" (ids, status), "quantity" (id, quantity), "remove" (ids) or "clear" (status: "obtained": drop what is done)."""
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    action = body.get("action")
    ids = [str(i) for i in body.get("ids") or [] if isinstance(i, (str, int))]
    unknown: list[str] = []
    with card_list.LOCK:
        try:
            items = card_list.load(_card_list_path())   # a file that can't be read is left alone, never replaced by this change
        except ValueError as e:
            return jsonify(error=str(e)), 500
        if action == "add":
            wanted = [c for c in (body.get("cards") or []) if isinstance(c, dict)]
            if isinstance(body.get("text"), str):
                wanted += card_list.parse_lines(body["text"])
            names = _card_names_by_front()
            cards = []
            for c in wanted:
                info = names.get(normalize_name(str(c.get("name") or "")))
                if info:
                    out_info = names.get(normalize_name(str(c.get("replaces") or "")))
                    cards.append({"name": info["name"], "quantity": c.get("quantity"), "replaces": out_info["name"] if out_info else "",
                                  "replaces_as": str(c.get("replaces_as") or "")})
                else:
                    unknown.append(str(c.get("name") or "")[:80])
            if not cards:
                return jsonify(error="No card to add" + (": couldn't find " + ", ".join(unknown[:5]) if unknown else "") + "."), 400
            items, _ = card_list.add(items, cards, str(body.get("deck") or "")[:120], str(body.get("deck_url") or "")[:300] if str(body.get("deck_url") or "").startswith("https://") else "")
        elif action == "status":
            try:
                items = card_list.set_status(items, ids, str(body.get("status")))
            except ValueError as e:
                return jsonify(error=str(e)), 400
        elif action == "quantity":
            items = card_list.set_quantity(items, str(body.get("id")), body.get("quantity"))
        elif action == "remove":
            items = card_list.remove(items, ids)
        elif action == "clear" and body.get("status") == "obtained":
            items = card_list.remove(items, [x["id"] for x in items if x["status"] == body["status"]])
        else:
            return jsonify(error="Unknown change."), 400
        try:
            card_list.save(_card_list_path(), items)
        except OSError as e:
            return jsonify(error=f"Couldn't save the list ({type(e).__name__})."), 500
    return jsonify(unknown=unknown, **_card_list_view(items))


@app.route("/legalizer/list/export", methods=["GET"])
def card_list_export():
    """The list as "2 Sol Ring" lines for a store's bulk-entry box: ?status=need|obtained|all, ?deck= one deck."""
    status = request.args.get("status", "need")
    if status not in (*card_list.STATUSES, "all"):
        abort(400)
    try:
        items = card_list.load(_card_list_path())
    except ValueError as e:
        return jsonify(error=str(e)), 500
    deck = request.args.get("deck")
    entries = card_list.shown(items, status, deck if deck is not None and deck != "*" else None)
    gameplay = gameplay_data_in_index()
    whole = {x["name"].casefold() for x in entries if (gameplay.get(normalize_name(x["name"])) or {}).get("layout") in ("split", "aftermath", "flip")}
    return jsonify(text=card_list.export_text(entries, whole), cards=sum(x["quantity"] for x in entries))


@app.route("/fastest", methods=["GET"])
def fastest_page():
    header_html, footer_html = _page_chrome("Which deck from your cards finishes the table soonest.", None, "fastest")
    return render_fastest_page(PAGE_STYLE, header_html, footer_html, SHUTDOWN_BTN_SCRIPT + SERVER_WATCH_SCRIPT,
                               saved_combos=bool(spellbook_status() and bracket_flags_in_index()))


@app.route("/fastest/data", methods=["GET"])
def fastest_data():
    budget = _fast_budget(request.args.get("budget"))
    bracket = request.args.get("bracket", "3")
    blocks = request.args.get("blocks", "1") != "0"
    two_card = request.args.get("two_card", "1") != "0" or bracket in ("1-2", "3")
    if bracket not in fastest.BRACKETS:
        abort(400)
    with _FAST_LOCK:
        job = dict(_FAST_JOB)
    job["elapsed"] = round(time.time() - job["started"]) if job["running"] else 0
    result = _fast_result(bracket, blocks, two_card, budget)
    if result:
        _fast_add_prices(result["results"])
        gameplay = gameplay_data_in_index()

        def with_layout(card: dict) -> dict:
            return {**card, "layout": (gameplay.get(normalize_name(card["name"])) or {}).get("layout")}

        try:     # how popular each commander is on EDHREC (the saved rankings; nothing is fetched for this)
            popular = bulk_commander_popularity([r["commander"]["name"] for r in result["results"]])
        except Exception:  # noqa: BLE001 -- a nicety on the page; never fail it
            popular = {}
        for r in result["results"]:
            r["popularity"] = popular.get(r["commander"]["name"])
            r["commander"] = with_layout(r["commander"])
            r["cards"] = [with_layout(c) for c in r["cards"]]
            r["lookup"] = {c["name"]: c for c in r["cards"]}
            r["lookup"][r["commander"]["name"]] = r["commander"]
            for name in r["removed"]:     # cut cards aren't in the list any more
                info = gameplay.get(normalize_name(name)) or {}
                r["lookup"][name] = {"name": name, "scryfall_id": info.get("scryfall_id")}
    stale = bool(result) and _fast_keys().get(_fast_mode(bracket, blocks, two_card, budget)) != _packing_key()
    return jsonify(job=job, result=result, stale=stale, has_collection=os.path.isfile(COLLECTION_PATH))


def _keep_awake(pid: int) -> None:
    """A search can run for hours: on a Mac, hold off idle sleep until that process ends (the screen may still turn off).
    Elsewhere the computer's own sleep setting applies."""
    if sys.platform == "darwin":
        try:
            subprocess.Popen(["caffeinate", "-i", "-w", str(pid)])
        except OSError:
            pass


def _fast_search(bracket: str, blocks: bool, two_card: bool, swap: bool = False, started: float | None = None, budget: float | None = None) -> None:
    """Notes what the collection was like (so the page can say when results are out of date) and starts a search.
    Call with _FAST_LOCK held."""
    keys = {**_fast_keys(), _fast_mode(bracket, blocks, two_card, budget): _packing_key()}
    with open(_fast_key_path(), "w", encoding="utf-8") as f:
        json.dump(keys, f)
    _fast_launch(bracket, blocks, two_card, swap=swap, started=started, budget=budget)
    logging.getLogger("brewlist").info("FASTEST started, bracket %s, opponents %s%s%s%s", bracket, "block" if blocks else "never block",
                                       "" if two_card else ", no two-card combos", ", swapping all ten" if swap else "",
                                       "" if budget is None else f", ${budget:g} budget")


def _fast_launch(bracket: str, blocks: bool, two_card: bool, improving: str | None = None, swap: bool = False, started: float | None = None,
                 budget: float | None = None) -> None:
    """Starts the search, or with `improving` the swapping of one of its decks. Call with _FAST_LOCK held."""
    global _FAST_PROC
    args = ([sys.executable, "-m", "brewlist.fastest", bracket, DATA_DIR] + ([] if blocks else ["--open"]) + ([] if two_card else ["--no-pairs"])
            + ([] if budget is None else [f"--budget={budget:g}"]))
    _FAST_PROC = subprocess.Popen(
        args + ([f"--improve={improving}"] if improving else []) + (["--full"] if swap else []), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", cwd=APP_DIR,
    )
    _FAST_JOB.update(running=True, bracket=bracket, blocks=blocks, two_card=two_card, budget=budget, improving=improving, done=0, total=0, stage="Starting",
                     error=None, decks=[], started=started or time.time())
    _keep_awake(_FAST_PROC.pid)
    threading.Thread(target=_fast_watch, args=(_FAST_PROC,), daemon=True).start()


@app.route("/fastest/improve", methods=["POST"])
def fastest_improve():
    body = request.get_json(silent=True) or {}
    bracket, key, blocks = body.get("bracket"), body.get("key"), body.get("blocks", True) is not False
    two_card = body.get("two_card", True) is not False or bracket in ("1-2", "3")
    budget = _fast_budget(body.get("budget"))
    if bracket not in fastest.BRACKETS:
        abort(400)
    if not any(r["key"] == key for r in (_fast_result(bracket, blocks, two_card, budget) or {}).get("results", [])):
        return jsonify(error="That deck isn't in the results any more. Reload the page."), 404
    with _FAST_LOCK:
        if _FAST_JOB["running"]:
            return jsonify(error="Wait for the search that is running, or stop it first."), 409
        _FAST_JOB.update(queue=[], queue_total=0, failed=[])
        _fast_launch(bracket, blocks, two_card, improving=key, budget=budget)
    logging.getLogger("brewlist").info("FASTEST swapping one deck, bracket %s", bracket)
    return jsonify(started=True)


@app.route("/fastest/start", methods=["POST"])
def fastest_start():
    body = request.get_json(silent=True) or {}
    bracket, blocks = body.get("bracket"), body.get("blocks", True) is not False
    two_card = body.get("two_card", True) is not False or bracket in ("1-2", "3")
    asked = body.get("budgets", [None])    # which to search, one after another: a budget, or None for unrestricted
    if bracket not in fastest.BRACKETS or not isinstance(asked, list) or not asked:
        abort(400)
    budgets = [_fast_budget(b) for b in asked]
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet."), 400
    if not game_changers_in_index():
        return jsonify(error="The card database isn't built yet. Open Collection & Settings first."), 400
    with _FAST_LOCK:
        if _FAST_JOB["running"]:
            return jsonify(started=False)
        queue = [(bracket, two_card, False, budget) for budget in budgets[1:]]
        _FAST_JOB.update(queue=queue, queue_total=len(budgets) if queue else 0, failed=[])
        _fast_search(bracket, blocks, two_card, budget=budgets[0])
    return jsonify(started=True)


@app.route("/fastest/run-all", methods=["POST"])
def fastest_run_all():
    """Every bracket, one after another, for leaving overnight. `swap` also swaps cards in all ten decks of each (hours);
    `pairs` says, per bracket that has the choice, whether two-card combos are allowed; with `budget`, each bracket is searched
    held to it and then unrestricted."""
    body = request.get_json(silent=True) or {}
    blocks, swap = body.get("blocks", True) is not False, body.get("swap") is True
    pairs = body.get("pairs") or {}
    budget = _fast_budget(body.get("budget"))
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet."), 400
    if not game_changers_in_index():
        return jsonify(error="The card database isn't built yet. Open Collection & Settings first."), 400
    queue = [(b, b in ("1-2", "3") or pairs.get(b, True) is not False, swap, held)
             for b in fastest.BRACKETS for held in ([None] if budget is None else [budget, None])]
    with _FAST_LOCK:
        if _FAST_JOB["running"]:
            return jsonify(error="Wait for the search that is running, or stop it first."), 409
        bracket, two_card, _, held = queue[0]
        _FAST_JOB.update(queue=queue[1:], queue_total=len(queue), failed=[])
        _fast_search(bracket, blocks, two_card, swap, budget=held)
    return jsonify(started=True)


@app.route("/fastest/stop", methods=["POST"])
def fastest_stop():
    _fast_stop()
    return jsonify(stopped=True)


@app.route("/fastest/save", methods=["POST"])
def fastest_save():
    """Saves one of the search's decks as a brew and says where to open it."""
    body = request.get_json(silent=True) or {}
    bracket, key, blocks = body.get("bracket"), body.get("key"), body.get("blocks", True) is not False
    two_card = body.get("two_card", True) is not False or bracket in ("1-2", "3")
    budget = _fast_budget(body.get("budget"))
    if bracket not in fastest.BRACKETS:
        abort(400)
    found = next((r for r in (_fast_result(bracket, blocks, two_card, budget) or {}).get("results", []) if r["key"] == key), None)
    if not found:
        return jsonify(error="That deck isn't in the results any more. Reload the page."), 404
    deck_id = f"brew-{uuid.uuid4().hex[:12]}"
    name = found["commander"]["name"]
    mix = auto_deck_mix(name, gameplay_data_in_index().get(normalize_name(name)), None)["mix"]  # what the search built toward
    save_project(
        deck_id, type="brew", deck_name=f"{name.split(',')[0].split(' //')[0]} fastest ({bracket})",
        format="commander", target_format="standard", commander=found["commander"], cards=found["cards"], mix_targets=mix,
        intended_bracket=bracket, preferred_theme_tag_ids=[], preferred_theme_label="", edhrec_theme="", excluded_set_codes=[],
        excluded_card_names=[], ai_summary="", further_optimizations=[], maybeboard=[], pitch="", house_rules="",
        # a budget deck keeps its limit, so the builder's suggestions and swaps stay inside it
        **({} if budget is None else {"price_limit": {"card": None, "total": budget, "commander": True}}),
    )
    PICTURES.top_up()
    return jsonify(deck_id=deck_id)


@app.route("/research/search", methods=["GET"])
def commander_research_search():
    """Commanders by name, or (by=artist) by who painted them. A search by name answers at once from the database and says
    ("artist") whether the page should go on to ask by artist, which needs Scryfall."""
    owned_ids = _owned_print_ids()
    scope = request.args.get("scope", "all")
    window = request.args.get("window", "2years")
    query = request.args.get("q", "")[:200]
    by_artist = request.args.get("by") == "artist"
    offset = max(0, request.args.get("offset", 0, type=int))
    if by_artist:
        try:
            painted = printings.commanders_by_artist(query.split(), _printings_path(), word_starts=True)
        except LookupError as e:
            return jsonify(error=str(e)), 502
        results = painted_commanders(painted, owned_ids, window)
    else:
        results = search_commanders(query, owned_ids, limit=None, window=window)
    if scope == "owned":
        results = [r for r in results if r["owned"]]
    elif scope == "unowned":
        results = [r for r in results if not r["owned"]]
    page = 48 if by_artist else 24   # whole rows of the page's grid (8, 6, 4, 3 or 2 across)
    return jsonify(results=results[offset:offset + page], total=len(results), has_collection=bool(owned_ids), artist=len(query.strip()) >= 3)


@app.route("/research/all", methods=["GET"])
def commander_research_all():
    """Every commander, for a search that uses codes (t: o: c: ...) or a filter: the page matches them itself. One you own
    that the Deck Builder has scored says how much of its deck you could build ("build"); "scoring" means a score run is
    going, when no scores are shown."""
    commanders = commander_list(_owned_print_ids(), request.args.get("window", "2years"))
    scores, _names = _display_scores()
    for card in commanders:
        rating = card["owned"] and (scores.get(normalize_name(card["name"])) or scores.get(card["key"]))
        if rating and rating.get("pct") is not None:
            card["build"] = rating["pct"]
    with _SCORES_LOCK:
        scoring = _SCORES_JOB["running"]
    return jsonify(commanders=commanders, scoring=scoring)


@app.route("/research/printed", methods=["GET"])
def commander_research_printed():
    """What a search code needs that the database doesn't hold: which commanders are in a set (set=), or were painted by an
    artist (artist=; with plain=1 for words that were not marked as an artist's)."""
    try:
        if request.args.get("set"):
            return jsonify(by=printings.commanders_in_set(request.args["set"][:20], _printings_path()))
        words = request.args.get("artist", "")[:100].split()
        return jsonify(by=printings.commanders_by_artist(words, _printings_path(), word_starts=request.args.get("plain") == "1"))
    except LookupError as e:
        return jsonify(error=str(e)), 502


def _cached_commander_score(name: str) -> dict | None:
    try:
        with open(COMMANDER_SCORES_PATH, encoding="utf-8") as f:
            return ((json.load(f) or {}).get("scores") or {}).get(normalize_name(name))
    except (OSError, ValueError):
        return None


@app.route("/research/commander", methods=["GET"])
def commander_research_commander():
    name = request.args.get("name", "")
    summary = commander_summary(name, _owned_print_ids(), request.args.get("window", "2years"))
    if not summary:
        return jsonify(error="That commander isn't in the card database."), 404
    info = research_archetypes(summary["name"])
    return jsonify(commander=summary, archetypes=info["archetypes"], problem=info["problem"],
                   score=_cached_commander_score(summary["name"]))


@app.route("/research/deck", methods=["GET"])
def commander_research_deck():
    result = typical_deck(request.args.get("name", ""), request.args.get("theme", ""), _owned_print_ids())
    return jsonify(result)


_RESEARCH_SCORES: dict = {}


@app.route("/research/buildable", methods=["GET"])
def commander_research_buildable():
    """How much of a deck of the chosen type your own collection could fill with EDHREC-backed picks: the builder's
    commander score, worked out for that deck type (kept in memory per commander, type and collection)."""
    name = request.args.get("name", "")
    theme = request.args.get("theme") or None
    stamp = os.path.getmtime(COLLECTION_PATH) if os.path.isfile(COLLECTION_PATH) else None
    key = (normalize_name(name), theme, stamp)
    if key in _RESEARCH_SCORES:
        return jsonify(score=_RESEARCH_SCORES[key])
    gameplay = gameplay_data_in_index()
    row = gameplay.get(normalize_name(name)) or gameplay.get(normalize_name(name).split(" // ")[0])
    if not row or not os.path.isfile(COLLECTION_PATH):
        return jsonify(score={"status": "no-data"})
    try:
        owned_view = owned_collection_gameplay_view(load_collection(COLLECTION_PATH), gameplay)
        cmd_row = {**row, "category": "Creatures"}
        score = _score_commander(cmd_row, owned_view, gameplay, theme)
        _RESEARCH_SCORES[key] = score
        return jsonify(score=score)
    except Exception:  # noqa: BLE001 -- a nicety tile; never break the page over it
        return jsonify(score={"status": "no-data"})


@app.route("/store-prefs", methods=["POST"])
def store_prefs_save():
    """Saves which stores prices come from (the Decks page picker), as soon as a box is ticked. Prices everywhere --
    Compare, builder suggestions, Commander research, Matchups pills, Collection insights -- follow it."""
    selected = [s for s in request.form.getlist("stores") if s in PICKABLE_STORE_LABELS]
    if not selected:
        return jsonify(error="Pick at least one store."), 400
    save_store_prefs(selected)
    return jsonify(stores=selected)


@app.route("/collection/progress", methods=["GET"])
def collection_insights_progress():
    """What the collection page is waiting on, for its progress bars: a step of the insights, or (opening Browse for the first
    time) the lookup of your foil printings on Scryfall."""
    p = dict(insights_progress(), kind="insights")
    if not p["running"]:
        pp = printing_progress()
        if pp["running"]:
            return jsonify(running=True, kind="printings", step=pp["done"], total=pp["total"], label="Checking your foil printings on Scryfall")
    return jsonify(p)


@app.route("/collection/data", methods=["GET"])
def collection_insights_data():
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload your export on the Setup page first.")
    try:
        data = dict(get_insights(COLLECTION_PATH, os.path.getmtime(COLLECTION_PATH), load_collection, owned_collection_gameplay_view))
        data["price_stores"] = [STORE_DISPLAY_NAMES[s] for s in active_price_stores()]
        return jsonify(data)
    except ValueError as e:
        return jsonify(error=str(e))


@app.route("/collection/health", methods=["GET"])
def collection_health_data():
    """The collection health score (see collection_health.py), worked out from the saved commander ratings and the roles-by-color
    counts. Starts nothing: when ratings are missing or out of date it says so, and the page offers to run them."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload your export on the Setup page first.")
    try:
        insights = get_insights(COLLECTION_PATH, os.path.getmtime(COLLECTION_PATH), load_collection, owned_collection_gameplay_view)
    except ValueError as e:
        return jsonify(error=str(e))
    scores, old_names = _display_scores()
    with _SCORES_LOCK:
        job = dict(_SCORES_JOB)
    gameplay = gameplay_data_in_index()
    pending = 0
    if not job["running"]:
        try:
            owned_view = owned_collection_gameplay_view(load_collection(COLLECTION_PATH), gameplay)
            pending = len(_pending_commanders(_eligible_commander_rows(owned_view), owned_view, gameplay, scores, old_names)[0])
        except Exception:  # noqa: BLE001 -- the count is a nicety; the score itself still shows
            pending = 0
    with _PACK_LOCK:
        pack_job = dict(_PACK_JOB)
    saved = _load_packing()
    packing = {"running": pack_job["running"], "done": pack_job["done"], "total": pack_job["total"], "found": pack_job["found"],
               "current": pack_job["current"], "error": pack_job["error"],
               "result": saved, "stale": bool(saved) and saved.get("key") != _packing_key()}
    health = compute_health(insights, scores, gameplay)
    return jsonify(health=health, running=job["running"], done=job["done"], total=job["total"],
                   current=job["current"], pending=pending, packing=packing, fixes=cheap_fixes(health.get("weakest"), missing_for),
                   fix_price={"max": CHEAP_MAX, "rank": FIX_MAX_RANK})


@app.route("/collection/commander-ideas", methods=["GET"])
def collection_commander_ideas():
    """One color combination of the Collection health grid: every commander you own there ("mine", the number on the tile), and the
    most played ones ("commanders"), owned or not. How much of an unowned one you could build is worked out one at a time by the
    page, through /research/buildable."""
    asked = request.args.get("ci", "").upper()
    ci = "".join(ch for ch in "WUBRG" if ch in asked)
    owned_ids = _owned_print_ids()
    commanders = popular_in_colors(ci, owned_ids, limit=1000)     # the page shows a few and loads more
    scores, _ = _display_scores()
    mine = [{"name": c["name"], "id": owned_ids.get(normalize_name(c["name"]).split(" // ")[0]) or c["id"], "layout": c["layout"],
             "owned": True, "viable": c["viable"], "rank": commander_rank(c["name"]), "score": {k: c[k] for k in ("pct", "core_owned", "core_total")}}
            for c in owned_in_colors(scores, gameplay_data_in_index(), ci)]
    for c in commanders:
        s = scores.get(normalize_name(c["name"])) if c.get("owned") else None
        c["score"] = s if isinstance(s, dict) and "pct" in s else None
    return jsonify(ci=ci, commanders=commanders, mine=mine)


@app.route("/collection/finishes", methods=["GET"])
def collection_finishes():
    """The printings you own as a foil (or etched foil), and which of those are surge foils: what a page needs to mark a card picture
    as a foil (the star, the shimmer, a surge foil's moving bands) when all it knows of the card is a picture id. Small, so a page
    can ask for it as it opens. Cached on the collection file's date; the surge lookup is the cached Scryfall promo types."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(foil=[], surge=[])
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError:
        return jsonify(foil=[], surge=[])
    foil = sorted({p.scryfall_id for oc in owned.values() for p in oc.printings if p.scryfall_id and (p.foil or p.etched)})
    return jsonify(foil=foil, surge=sorted(surge_foil_ids(foil)))


@app.route("/collection/browse", methods=["GET"])
def collection_browse_data():
    """Every card you own with the facts the Browse cards view filters, sorts and adds up on the page."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload your export on the Setup page first.")
    try:
        get_insights(COLLECTION_PATH, os.path.getmtime(COLLECTION_PATH), load_collection, owned_collection_gameplay_view)
    except ValueError as e:
        return jsonify(error=str(e))
    data = browse_cards()
    if not data:
        return jsonify(error="Nothing to browse yet.")
    # Which foil printings are surge foils: only foils can be, so look up just those (cached after the first time).
    foil_ids = [x["id"] for c in data["cards"] for x in c.get("pr", []) if x.get("f")]
    ensure_printing_info(foil_ids, max_fetch=2000, need_pt=True)
    # Artists for the search box, of every printing owned; ones not saved yet are looked up behind and are there next load.
    painted = lambda c: [c.get("id")] + [x["id"] for x in c.get("pr", [])]
    ensure_printing_info_async([sid for c in data["cards"] for sid in painted(c)])
    saved = artists_in_cache()
    by_art = [(c, _art_by(painted(c), saved)) for c in data["cards"]]
    data = {**data, "cards": [{**c, "artist": "; ".join(by), **({"art_prints": by} if any(s != c.get("id") for s in by.values()) else {})}
                              for c, by in by_art]}
    hist = price_history.load(DATA_DIR)
    rel = _set_release_dates()
    cards = [dict(c, **price_history.card_changes([dict(x, rel=rel.get(x.get("set"))) for x in c.get("pr", [])], hist)) for c in data["cards"]] if hist else data["cards"]
    return jsonify(dict(data, cards=cards, surge=sorted(surge_foil_ids(foil_ids)), has_history=bool(hist)))


# ---- Price history of the cards you own (see price_history.py): the stored daily series, and the job that fetches them ----
_HIST_JOB: dict = {"running": False, "stage": None, "done": 0, "total": 0, "error": None}
_HIST_LOCK = threading.Lock()


def _set_release_dates() -> dict[str, str]:
    """{SET CODE: release date}: price history before a set's release date is preorder pricing and is left out."""
    return {code: v.get("release_date") for code, v in (sets_data_in_index() or {}).items() if v.get("release_date")}


def _owned_printings_for_history() -> list[dict] | None:
    """Every printing you own as {id, f, q, name, rel} (None if there is no collection); rel is the set's release date."""
    if not os.path.isfile(COLLECTION_PATH):
        return None
    get_insights(COLLECTION_PATH, os.path.getmtime(COLLECTION_PATH), load_collection, owned_collection_gameplay_view)
    data = browse_cards() or {}
    rel = _set_release_dates()
    return [dict(x, name=c["name"], rel=rel.get(x.get("set"))) for c in data.get("cards", []) for x in c.get("pr", [])]


@app.route("/collection/history/status", methods=["GET"])
def collection_history_status():
    hist = price_history.load(DATA_DIR)
    with _HIST_LOCK:
        job = dict(_HIST_JOB)
    with _JOBS_LOCK:  # "Update now" refreshes the whole card database: a page opened during one shows how far it is
        database = next((i for i, j in JOBS.items() if j.get("kind") == "database" and j.get("status") == "running"), None)
    return jsonify(has_history=bool(hist), printings=len(hist), updated=(_dt.date.fromtimestamp(price_history.mtime(DATA_DIR)).isoformat() if hist else None),
                   job=job, database=database)


@app.route("/collection/history/build", methods=["POST"])
def collection_history_build():
    """Fetches the price history of your printings from MTGJSON (a few hundred MB of download; done in a process of its own)."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload your export first."), 400
    with _HIST_LOCK:
        if _HIST_JOB["running"]:
            return jsonify(running=True, started=False)
        _HIST_JOB.update(running=True, stage="downloading", done=0, total=0, error=None)

    def _run():
        def _on_progress(done, total, stage=None):
            with _HIST_LOCK:
                _HIST_JOB.update(done=done, total=total, stage=stage or "downloading")
        err = None
        try:
            rebuild_price_index_isolated(on_progress=_on_progress, history_only=True)
        except Exception as e:  # noqa: BLE001 -- shown to the person on the page
            err = str(e) or e.__class__.__name__
        with _HIST_LOCK:
            _HIST_JOB.update(running=False, stage=None, error=err)

    threading.Thread(target=_run, daemon=True).start()
    return jsonify(running=True, started=True)


_COV_LOCK = threading.Lock()
_COV_JOB = {"running": False, "error": None, "done": 0, "total": 0}
_COV_STALL_SECONDS = 600   # an audit that says nothing for this long is stuck; one that is still counting is left to finish


def _cov_command() -> list[str]:
    return [sys.executable, "-m", "brewlist.coverage", "--data", DATA_DIR]


@app.route("/collection/coverage", methods=["GET"])
def collection_coverage():
    """How much of your collection the goldfish simulations read, line by line (brewlist/coverage.py)."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload your export first."), 400
    from brewlist import coverage as _coverage
    with _COV_LOCK:
        job = dict(_COV_JOB)
    if request.args.get("job"):   # the page asking how far a running audit is, without working out the whole report
        return jsonify(job=job)
    return jsonify(**_coverage.status(DATA_DIR), job=job)


@app.route("/collection/coverage/run", methods=["POST"])
def collection_coverage_run():
    """Audits the collection again in a process of its own: new and changed cards, or all of them after the rules changed."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload your export first."), 400
    with _COV_LOCK:
        if _COV_JOB["running"]:
            return jsonify(running=True, started=False)
        _COV_JOB.update(running=True, error=None, done=0, total=0)

    def _run():
        err, last, heard, stalled = None, "", [time.monotonic()], []
        try:
            proc = subprocess.Popen(_cov_command(), cwd=APP_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")

            def watch():
                while proc.poll() is None:
                    if time.monotonic() - heard[0] > _COV_STALL_SECONDS:
                        stalled.append(True)
                        proc.kill()
                    time.sleep(0.25)

            threading.Thread(target=watch, daemon=True).start()
            for line in proc.stdout:
                heard[0] = time.monotonic()
                count = re.fullmatch(r"\s*(\d+)/(\d+)\s*", line)
                if count:
                    with _COV_LOCK:
                        _COV_JOB.update(done=int(count[1]), total=int(count[2]))
                else:
                    last = line.strip() or last
            proc.wait()
            if stalled:
                err = "the audit stopped responding, so it was ended"
            elif proc.returncode:
                err = last[:300] or "the audit failed"
        except Exception as e:  # noqa: BLE001 -- shown on the page
            err = str(e) or e.__class__.__name__
        if err:
            LOG.error("Simulation audit failed: %s", err)
        with _COV_LOCK:
            _COV_JOB.update(running=False, error=err)

    threading.Thread(target=_run, daemon=True).start()
    return jsonify(running=True, started=True)



@app.route("/collection/history/total", methods=["GET"])
def collection_history_total():
    """What the collection you own today was worth on each past day, the change over 7/30/90 days, and the biggest movers."""
    try:
        prints = _owned_printings_for_history()
    except ValueError as e:
        return jsonify(error=str(e))
    if prints is None:
        return jsonify(error="No ManaBox collection on file yet.")
    hist = price_history.load(DATA_DIR)
    if not hist:
        return jsonify(has_history=False)
    ser = price_history.collection_series(prints, hist)
    dates, values = ser["dates"], ser["values"]
    changes = {str(days): price_history.collection_change(prints, hist, days) for days in (7, 30, 90)}
    cards = {}
    for x in prints:
        cards.setdefault(x["name"], []).append(x)
    movers = []
    for name, pr in cards.items():
        ch = price_history.card_changes(pr, hist)
        if ch["chg30"] is not None:
            movers.append({"name": name, "chg30": ch["chg30"], "chg7": ch["chg7"]})
    movers.sort(key=lambda m: m["chg30"])
    risers = [m for m in reversed(movers) if m["chg30"] > 0][:5]
    fallers = [m for m in movers if m["chg30"] < 0][:5]
    pictures = {c["name"]: c.get("id") for c in (browse_cards() or {}).get("cards", [])}   # the one Browse shows, for the hover
    for m in risers + fallers:
        m["id"] = pictures.get(m["name"])
    return jsonify(has_history=True, dates=dates, values=values, changes=changes, covered=ser["covered"], total_copies=ser["total_copies"], risers=risers, fallers=fallers,
                   **price_history.added_counts(prints, dates))


@app.route("/collection/history/card", methods=["GET"])
def collection_history_card():
    """The daily price of one printing you own (the finish the app values it at): f = 0 nonfoil, 1 foil, 2 etched."""
    sid = request.args.get("id", "")
    try:
        f = int(request.args.get("f", "0"))
    except ValueError:
        f = 0
    series = price_history.series_for(price_history.load(DATA_DIR).get(sid), f == 1, f == 2, _set_release_dates().get(request.args.get("s", "")))
    return jsonify(dates=[d for d, _p in series], prices=[p for _d, p in series])


@app.route("/collection/cards", methods=["GET"])
def collection_insights_cards():
    """The cards behind one number on the insights page (a role cell, theme, color, type...)."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet."), 400
    try:
        get_insights(COLLECTION_PATH, os.path.getmtime(COLLECTION_PATH), load_collection, owned_collection_gameplay_view)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    key = request.args.get("key", "")
    total = None
    if request.args.get("missing"):   # what you don't own runs to thousands: sent a screenful at a time, searched here
        page = missing_page(key, max(0, request.args.get("from", 0, type=int)), request.args.get("q", "")[:60])
        if page is None and cards_for(key) is not None:
            page = ([], 0)  # a real key with nothing popular left to add
        cards, total = page or (None, None)
    else:
        cards = cards_for(key)
    if cards is None:
        return jsonify(error="Nothing to show for that."), 404
    return jsonify(cards=cards, total=total)


@app.route("/collection/upload", methods=["POST"])
def collection_upload():
    """Standalone collection upload -- its own submit, decoupled from the
    Compare form (which used to bundle the file input, so choosing a new
    file and then navigating to /decks or /builder without also filling
    in a deck URL and clicking Compare silently dropped the upload)."""
    upload = request.files.get("manabox_csv")
    if not upload or not upload.filename:
        return jsonify(error="Choose a .csv file first."), 400
    # Check it is a ManaBox export BEFORE it replaces the collection on file: a wrong file used to overwrite a good
    # collection and then every page complained about it.
    tmp_path = f"{COLLECTION_PATH}.upload"
    upload.save(tmp_path)
    try:
        load_collection(tmp_path)
    except ValueError as e:
        os.remove(tmp_path)
        return jsonify(error=f"{e} Your existing collection was left as it was."), 400
    except Exception:  # noqa: BLE001 -- unreadable file (wrong encoding, not text at all)
        os.remove(tmp_path)
        return jsonify(error="Couldn't read that file as a ManaBox collection export (.csv). Your existing collection was left as it was."), 400
    os.replace(tmp_path, COLLECTION_PATH)
    meta = {
        "filename": upload.filename,
        "uploaded": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }
    with open(COLLECTION_META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f)
    PICTURES.top_up()
    return jsonify(ok=True, **meta)


@app.route("/project/commander", methods=["POST"])
def project_commander():
    """Fills in the commander of a saved comparison made before its tile showed art (asks Moxfield/Archidekt once,
    then keeps the answer with the project). A failed lookup is not retried for a day."""
    body = request.get_json(silent=True) or {}
    deck_id = body.get("deck_id") or ""
    project = load_project(deck_id)
    if not project or project.get("type") == "brew":
        return jsonify(commander=None)
    if project.get("commander"):
        return jsonify(commander=project["commander"])
    failed = project.get("commander_lookup_failed") or 0
    if time.time() - failed < 86400:
        return jsonify(commander=None)
    try:
        commander = _commander_summary(_project_entries(project, deck_id))
    except Exception:  # noqa: BLE001 -- offline, deleted deck, site changed: the tile just stays plain
        commander = None
    if commander:
        save_project(deck_id, _touch=False, commander=commander)
    else:
        save_project(deck_id, _touch=False, commander_lookup_failed=time.time())
    return jsonify(commander=commander)


@app.route("/project/bracket", methods=["POST"])
def project_bracket():
    """Estimates one saved deck's bracket for its Decks page tile. {"offline": true} when Commander Spellbook can't be
    asked; nothing is remembered then."""
    body = request.get_json(silent=True) or {}
    deck_id = body.get("deck_id") or ""
    project = load_project(deck_id)
    if not project:
        return jsonify(bracket=None)
    value, stale = _known_bracket(project)
    if not stale:
        return jsonify(bracket=_bracket_badge(value, project))
    sig = _deck_signature(project)
    try:
        if project.get("type") == "brew":
            entries = brew_to_card_entries(project)
        else:
            entries = _project_entries(project, deck_id)
    except Exception:  # noqa: BLE001 -- offline, deleted deck, site changed: try again tomorrow
        save_project(deck_id, _touch=False, bracket=_bracket_record(value, sig, keep=86400))
        return jsonify(bracket=_bracket_badge(value, project))
    if not any(e.section == "commander" for e in entries):
        save_project(deck_id, _touch=False, bracket=_bracket_record(None, sig))    # not a Commander deck
        return jsonify(bracket=None)
    estimate = deck_wotc_bracket(entries)
    if estimate is None:
        return jsonify(bracket=_bracket_badge(value, project), offline=True)
    save_project(deck_id, _touch=False, bracket=_bracket_record(estimate, sig))
    return jsonify(bracket=_bracket_badge(list(estimate), project))


@app.route("/project/built", methods=["POST"])
def project_built():
    """The Built checkbox on a deck's tile. Body: {deck_id, built}. A compared deck keeps its card list while built."""
    body = request.get_json(silent=True) or {}
    deck_id = str(body.get("deck_id") or "")
    project = load_project(deck_id) if deck_id else {}
    if not project:
        return jsonify(error="That deck isn't saved any more."), 404
    fields: dict = {"built": bool(body.get("built"))}
    if fields["built"] and project.get("type") != "brew":
        try:
            fields["built_cards"] = _card_list_of(_project_entries(project, deck_id))
        except Exception:  # noqa: BLE001 -- the deck site is down or the deck is gone: say so instead of a server error
            return jsonify(error="Couldn't read that deck's card list from its site. Check your connection, or compare it again first."), 400
    save_project(deck_id, _touch=False, **fields)
    return jsonify(ok=True)


@app.route("/built/taken", methods=["GET"])
def built_taken_cards():
    """Which cards the built decks hold, for the "In <deck>" labels. ?deck= leaves that deck's own cards out."""
    cards = {built_front(name): decks for name, decks in _taken_cards(request.args.get("deck", "")).items()}
    return jsonify(cards=cards, any_built=any(p.get("built") for p in list_projects()), use_built=_use_built())


@app.route("/built/use", methods=["POST"])
def built_use():
    use = bool((request.get_json(silent=True) or {}).get("use_built"))
    with open(BUILT_PREFS_PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"use_built": use}, f)
    os.replace(BUILT_PREFS_PATH + ".tmp", BUILT_PREFS_PATH)
    return jsonify(ok=True)


@app.route("/project/delete", methods=["POST"])
def project_delete():
    body = request.get_json(silent=True) or {}
    deck_id = body.get("deck_id")
    if not deck_id:
        return jsonify(error="Missing deck_id."), 400
    delete_project(deck_id)
    return jsonify(ok=True)


@app.route("/builder", methods=["GET"])
def builder():
    return render_builder_page(deck_id=request.args.get("id"))


def _art_by(ids, saved: dict[str, str]) -> dict[str, str]:
    """{artist: printing they painted}. The first printing given wins, so put the one already pictured first."""
    by: dict[str, str] = {}
    for sid in ids:
        if sid in saved:
            by.setdefault(saved[sid], sid)
    return by


def _add_artists(cards: list[dict]) -> None:
    """Puts "artist" on each card: who painted any printing of it you own, as far as looked up (the search box reads it). Where one
    of them painted a printing other than the one pictured, "art_prints" says which, so a search for them can show it."""
    saved = artists_in_cache()
    for c in cards:
        shown, foils = c.get("scryfall_id"), set(c.pop("foil_print_ids", []))
        by = _art_by([shown, *c.pop("print_ids", [])], saved)
        c["artist"] = "; ".join(by)
        if any(sid != shown for sid in by.values()):
            c["art_prints"] = by
            c["art_foil"] = [sid for sid in by.values() if sid in foils]


@app.route("/builder/artists", methods=["GET"])
def builder_artists():
    """{card name: artists}, for a page that loaded while they were still being looked up."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(artists={})
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError:
        return jsonify(artists={})
    cards = owned_collection_gameplay_view(owned, gameplay_data_in_index())
    _add_artists(cards)
    return jsonify(artists={c["name"]: {k: c[k] for k in ("artist", "art_prints", "art_foil") if k in c} for c in cards if c["artist"]})


@app.route("/builder/collection-data", methods=["GET"])
def builder_collection_data():
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload one from the home page first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    # Art data for printings of cards owned more than once is fetched in the
    # background (cached forever after); the view below uses whatever is cached
    # so far to show the nicer printing.
    cards = owned_collection_gameplay_view(owned, gameplay_data_in_index())
    printed = [sid for c in cards for sid in c["print_ids"]]
    # Also look up the printing each card is shown with, for its flavor name (searchable: "Chekov" finds Tatyova's Star Trek printing).
    # Which of the foils shown are surge foils (promo types, cached after the first look; like the art data it fills in in the background).
    foil_ids = [c.get("scryfall_id") for c in cards if c.get("foil") and c.get("scryfall_id")]
    ensure_printing_info_async(printed + foil_ids, need_pt=True)
    flavor = flavor_names_in_cache()
    for c in cards:
        c["flavor_name"] = flavor.get(c.get("scryfall_id")) or ""
    _add_artists(cards)
    foil_ids += [sid for c in cards for sid in c.get("art_foil", [])]     # an artist search pictures these too
    sets = sets_data_in_index()
    for c in cards:
        c["set_release"] = (sets.get((c.get("set_code") or "").upper()) or {}).get("release_date", "")
    image_versions = scryfall_image_versions([(c.get("scryfall_id"), c.get("set_code")) for c in cards])
    # Front-face names of every card with a second image, so a double-faced card gets its flip button wherever it
    # shows up (an unowned suggestion, a saved deck) and not only when it's in the collection.
    flip_names = sorted({(g.get("name") or "").lower().split(" // ")[0] for g in gameplay_data_in_index().values()
                         if g.get("layout") in ("transform", "modal_dfc")})
    return jsonify(cards=cards, image_versions=image_versions, flip_names=flip_names, surge=sorted(surge_foil_ids(foil_ids)))


@app.route("/builder/tags", methods=["GET"])
def builder_tags():
    """Scryfall's Oracle Tags for the cards you own (see tag_synergy.tag_listing): the tag list with counts, and each
    owned card's tags -- for the builder's tag search and the chips on tiles."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(tags=[], cards={})
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    rows = owned_collection_gameplay_view(owned, gameplay_data_in_index())
    return jsonify(tag_synergy.tag_listing([r["name"] for r in rows]))


@app.route("/builder/synergy", methods=["POST"])
def builder_synergy():
    """Owned cards that work with one card (see tag_synergy.related_cards). Body: {name, identity: [colors]|null,
    deck_names: [names already in the deck]}."""
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    if not name:
        return jsonify(error="Pick a card first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except (OSError, ValueError) as e:
        return jsonify(error=str(e)), 400
    rows = owned_collection_gameplay_view(owned, gameplay_data_in_index())
    identity = set(body["identity"]) if isinstance(body.get("identity"), list) else None
    deck_names = {normalize_name(n) for n in (body.get("deck_names") or [])}
    return jsonify(tag_synergy.related_cards(name, rows, identity, deck_names))


# --------------------------------------------------------------------------
# Commander completeness: how well your collection can build each commander you own without slot filler.
# Runs the real autobuild for the commander on its own (Auto mix, standard EDHREC deck type) and counts what it
# filled the non-land slots with. A background job rates every eligible commander once and keeps the result,
# redoing it only when the collection or the card database changes.
# --------------------------------------------------------------------------

COMMANDER_SCORES_PATH = os.path.join(DATA_DIR, "commander_scores.json")
_SCORES_LOCK = threading.Lock()
_SCORES_JOB: dict = {"running": False, "done": 0, "total": 0, "current": None}
_BACKED_BASES = ("combo", "synergy", "theme", "edhrec")
_SCORE_WORKERS = 4


def _mtime_str(path: str) -> str:
    try:
        return str(int(os.path.getmtime(path)))
    except OSError:
        return "0"


def _index_key() -> str:
    return f"{_mtime_str(PRICE_INDEX_PATH)}:5"


def _legacy_key() -> str:
    return f"{_mtime_str(COLLECTION_PATH)}:{_mtime_str(PRICE_INDEX_PATH)}:4"


def _load_cache() -> tuple[dict, set | None]:
    """(scores, the owned card names they were rated against). The names let a changed collection re-rate only the commanders
    the change could affect; None means 'same as now' (a cache written before names were kept)."""
    try:
        with open(COMMANDER_SCORES_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}, None
    if data.get("key") == _index_key():
        return data.get("scores", {}), set(data.get("names") or [])
    if data.get("key") == _legacy_key():
        return data.get("scores", {}), None
    return {}, None


def _save_cache(scores: dict, names: set) -> None:
    tmp = f"{COMMANDER_SCORES_PATH}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"key": _index_key(), "names": sorted(names), "scores": scores}, f)
    os.replace(tmp, COMMANDER_SCORES_PATH)


def _display_scores() -> tuple[dict, set | None]:
    """(scores, owned names) for the pages. While a run is going there are none: it saves its progress every few commanders
    (so an interrupted run can resume), and a part-finished set shown live shifts under your eyes."""
    with _SCORES_LOCK:
        running = _SCORES_JOB["running"]
    scores, names = _load_cache()
    return ({} if running else scores), names


def _eligible_commander_rows(owned_view: list[dict]) -> list[dict]:
    return [
        r for r in owned_view
        if commander_eligible(r["type_line"], r.get("oracle_text"))
        and (r.get("legalities") or {}).get("commander") in (None, "Legal")
    ]


def _pending_commanders(rows: list[dict], owned_view: list[dict], gameplay: dict, scores: dict, old_names: set | None) -> tuple[list[dict], set]:
    """The commanders that still need rating: ones never rated, plus rated ones whose colours a collection change touches (a new
    or removed card can only change the deck of a commander whose colour identity contains the card's). Returns (rows, current names)."""
    names = {normalize_name(r["name"]) for r in owned_view}
    if old_names is None:
        old_names = names
    changed = (names - old_names) | (old_names - names)
    changed_ci = []
    for n in changed:
        row = gameplay.get(n)
        changed_ci.append(None if row is None else set(row.get("color_identity") or []))
    pending = []
    for r in rows:
        n = normalize_name(r["name"])
        if n not in scores:
            pending.append(r)
            continue
        cid = set(r.get("color_identity") or [])
        if any(c is None or c <= cid for c in changed_ci):
            pending.append(r)
    return pending, names


def _score_commander(row: dict, owned_view: list[dict], gameplay: dict, theme: str | None = None, used_out: list | None = None) -> dict:
    """Builds the commander's deck from your collection and reports how much of it is real: {pct, backed, filler, empty,
    nonland, deck_type} -- or {"status": "no-data"} when EDHREC has nothing on the commander."""
    cmd = {k: row.get(k) for k in ("name", "scryfall_id", "type_line", "color_identity", "cmc", "mana_cost", "category", "set_code", "collector_number")}
    cmd["quantity"] = 1
    wip = brew_to_card_entries({"commander": cmd, "cards": []})
    mix = auto_deck_mix(row["name"], gameplay.get(normalize_name(row["name"])), theme)["mix"]
    meta: dict = {}
    sug = suggest_builder_cards(
        wip, owned_view, "commander", None, target_size=100, commander_color_identity=row.get("color_identity"),
        max_suggestions=100, mix_targets=mix, gameplay=gameplay, meta_out=meta, edhrec_theme=theme,
        use_combos=False,   # the rating is about EDHREC's deck for the commander; no Commander Spellbook round trip per commander
    )
    if used_out is not None:  # the owned cards this build uses (basics are never used up), for packing several decks into one collection
        used_out.extend(normalize_name(s["name"]) for s in sug if s.get("owned", True) and not (s.get("type_line") or "").startswith("Basic"))
    nonland_slots = max(1, 99 - mix["Lands"])
    owned_nonland = [s for s in sug if s["role"] != "Lands" and s.get("owned", True)]
    backed = sum(1 for s in owned_nonland if s["basis"] in _BACKED_BASES)
    filler = sum(1 for s in owned_nonland if s["basis"] == "filler")
    if meta.get("edhrec_problem") or sum(1 for s in owned_nonland if s["basis"] == "other") > len(owned_nonland) / 2:
        return {"status": "no-data"}
    # The signature cards: EDHREC's 40 strongest synergies with this commander, and how many of them you own.
    core_owned = core_total = 0
    try:
        syn = A_edhrec_synergy(row["name"])
        owned_names = set()
        for r in owned_view:
            owned_names.add(normalize_name(r["name"]))
            owned_names.add(normalize_name(r["name"].split(" // ")[0]))
        top = sorted(syn.values(), key=lambda c: -c["synergy"])[:40]
        core_total = len(top)
        core_owned = sum(1 for c in top if normalize_name(c["name"]) in owned_names)
    except Exception:  # noqa: BLE001
        pass
    return {
        "pct": round(100 * backed / nonland_slots), "backed": backed, "filler": filler,
        "empty": max(0, nonland_slots - len(owned_nonland)), "nonland": nonland_slots,
        "deck_type": ((meta.get("deck_type") or {}).get("value")),
        "core_owned": core_owned, "core_total": core_total,
    }


def A_edhrec_synergy(commander_name: str) -> dict:
    return edhrec_commander_view(commander_name, None).get("synergy_data") or {}


def _commander_scores_worker() -> None:
    try:
        owned = load_collection(COLLECTION_PATH)
        gameplay = gameplay_data_in_index()
        owned_view = owned_collection_gameplay_view(owned, gameplay)
        rows = _eligible_commander_rows(owned_view)
        scores, old_names = _load_cache()
        todo, names = _pending_commanders(rows, owned_view, gameplay, scores, old_names)
        try:  # most-played commanders first, so the useful scores arrive early
            pop = bulk_commander_popularity([r["name"] for r in todo])
            rank = {normalize_name(n): ((p.get("rank") or {}).get("2years") or 10**6) for n, p in pop.items()}
        except Exception:  # noqa: BLE001
            rank = {}
        todo.sort(key=lambda r: (rank.get(normalize_name(r["name"]), 10**6), r["name"]))
        keep_names = old_names if old_names is not None else names   # an interrupted run stays resumable
        with _SCORES_LOCK:
            _SCORES_JOB.update(running=True, done=0, total=len(todo), current=None)
        from concurrent.futures import ThreadPoolExecutor, as_completed

        def rate(r: dict) -> dict:
            with _SCORES_LOCK:
                _SCORES_JOB["current"] = r["name"]
            try:
                return _score_commander(r, owned_view, gameplay)
            except Exception as e:  # noqa: BLE001 -- one odd commander never stops the rest
                return {"status": "error", "error": str(e)[:120]}
        # Most of a rating is waiting on Commander Spellbook, so a few run side by side. Results are stored (and the file saved)
        # only here, on this one thread.
        with ThreadPoolExecutor(max_workers=_SCORE_WORKERS) as pool:
            futures = {pool.submit(rate, r): r for r in todo}
            for fut in as_completed(futures):
                scores[normalize_name(futures[fut]["name"])] = fut.result()
                with _SCORES_LOCK:
                    _SCORES_JOB["done"] += 1
                    done = _SCORES_JOB["done"]
                if done % 10 == 0:
                    _save_cache(scores, keep_names)
        _save_cache(scores, names)
    finally:
        with _SCORES_LOCK:
            _SCORES_JOB.update(running=False, current=None)


# --------------------------------------------------------------------------
# Decks you could build at the same time (the Collection health card). Works through the viable commanders best first, building
# each from the cards the earlier ones left (collection_health.pack_decks), and keeps the answer until the collection changes.
# Only ever runs when asked.
# --------------------------------------------------------------------------

PACKING_PATH = os.path.join(DATA_DIR, "deck_packing.json")
_PACK_LOCK = threading.Lock()
_PACK_JOB: dict = {"running": False, "done": 0, "total": 0, "found": 0, "current": None, "error": None}


def _packing_key() -> str:
    return f"{_mtime_str(COLLECTION_PATH)}:{_index_key()}"


def _load_packing() -> dict | None:
    try:
        with open(PACKING_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _packing_worker() -> None:
    log = logging.getLogger("brewlist")
    try:
        t0 = time.time()
        owned = load_collection(COLLECTION_PATH)
        gameplay = gameplay_data_in_index()
        owned_view = owned_collection_gameplay_view(owned, gameplay)
        scores, _ = _load_cache()
        candidates = viable_in_order(scores, gameplay)
        rows = {normalize_name(r["name"]): r for r in _eligible_commander_rows(owned_view)}

        def score(row: dict, view: list[dict]):
            used: list[str] = []
            return _score_commander(row, view, gameplay, used_out=used), used

        def progress(done: int, total: int, found: int, current: str) -> None:
            with _PACK_LOCK:
                _PACK_JOB.update(done=done, total=total, found=found, current=current)

        key = _packing_key()
        result = pack_decks(candidates, rows, owned_view, score, progress)
        result.update(key=key, seconds=round(time.time() - t0))
        tmp = f"{PACKING_PATH}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(result, f)
        os.replace(tmp, PACKING_PATH)
        log.info("PACKING done: %s decks from %s commanders in %ss", len(result["decks"]), result["candidates"], result["seconds"])
    except Exception as e:  # noqa: BLE001
        log.error("PACKING failed", exc_info=e)
        with _PACK_LOCK:
            _PACK_JOB["error"] = str(e)[:160]
    finally:
        with _PACK_LOCK:
            _PACK_JOB.update(running=False, current=None)


@app.route("/collection/packing/start", methods=["POST"])
def collection_packing_start():
    """Starts working out how many decks could be built at once. Needs the commander ratings (it only tries the viable ones)."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet."), 400
    scores, _ = _load_cache()
    if not scores:
        return jsonify(error="Rate your commanders first."), 400
    with _PACK_LOCK:
        if _PACK_JOB["running"] or _SCORES_JOB["running"]:
            return jsonify(started=False)
        _PACK_JOB.update(running=True, done=0, total=0, found=0, current=None, error=None)
    threading.Thread(target=_packing_worker, daemon=True).start()
    return jsonify(started=True)


@app.route("/builder/commander-scores", methods=["GET"])
def builder_commander_scores():
    """The saved ratings, the job's progress, and (when no job is running) how many commanders a collection change means
    should be re-rated. Nothing here starts any work."""
    with _SCORES_LOCK:
        job = dict(_SCORES_JOB)
    scores, old_names = _display_scores()
    pending = 0
    if not job["running"] and os.path.isfile(COLLECTION_PATH):
        try:
            gameplay = gameplay_data_in_index()
            owned_view = owned_collection_gameplay_view(load_collection(COLLECTION_PATH), gameplay)
            pending = len(_pending_commanders(_eligible_commander_rows(owned_view), owned_view, gameplay, scores, old_names)[0])
        except Exception:  # noqa: BLE001
            pending = 0
    return jsonify(scores=scores, running=job["running"], done=job["done"], total=job["total"], current=job["current"], pending=pending)


@app.route("/builder/commander-scores/start", methods=["POST"])
def builder_commander_scores_start():
    """Starts rating the commanders that need it (never rated, or touched by a collection change). Only ever runs when asked."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet."), 400
    with _SCORES_LOCK:
        if _SCORES_JOB["running"]:
            return jsonify(running=True, started=False)
        _SCORES_JOB.update(running=True, done=0, total=0, current=None)
    threading.Thread(target=_commander_scores_worker, daemon=True).start()
    return jsonify(running=True, started=True)


@app.route("/builder/flavor-names", methods=["GET"])
def builder_flavor_names():
    """Flavor names by Scryfall id for the printings looked up so far, and whether the lookup is still running -- the page keeps
    asking until it has finished, so names appear without a reload."""
    return jsonify(names=flavor_names_in_cache(), pending=printing_info_fetch_running())


@app.route("/builder/commander-popularity", methods=["GET"])
def builder_commander_popularity():
    """How often each of the player's own eligible commanders is actually
    played as one on EDHREC -- real rank (not just Top 100; see
    edhrec_data.py's module docstring for the full-ranking-chain approach)
    in each of 3 time windows, for every commander that's been played at
    all in that window. Also reports refresh status (last-fetched time per
    window, whether a background fetch is currently running) so the client
    can show "last updated" and drive the refresh icon's state -- this
    module deliberately never refreshes on a timer (see its docstring), so
    that status is the only thing telling the player whether the data is
    ever going to change without them clicking refresh."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload one from the home page first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    cards = owned_collection_gameplay_view(owned, gameplay_data_in_index())
    # Same full commander rule as the client's isCommanderEligible (CR
    # 903.3): a legendary creature, OR any card whose own text says it
    # "can be your commander" -- without the second half, a real,
    # commander-eligible card (e.g. Jace, Multiverse Architect) that isn't
    # a creature would never get an EDHREC popularity rank fetched for it.
    names = [
        c["name"] for c in cards
        if commander_eligible(c["type_line"], c.get("oracle_text"))
    ]
    popularity = bulk_commander_popularity(names)
    status = edhrec_top_list_status()
    return jsonify(
        popularity={normalize_name(n): p for n, p in popularity.items()},
        refreshing=status["refreshing"],
        windows=status["windows"],
    )


@app.route("/builder/commander-popularity/refresh", methods=["POST"])
def builder_commander_popularity_refresh():
    """Manual refresh -- the UI's refresh icon. Never fires automatically
    (see edhrec_data.py's module docstring); throttled server-side
    (edhrec_refresh_all's own cooldown, persisted across restarts) so
    repeated clicks can't hammer edhrec.com, which has no official
    rate-limit contract to lean on."""
    result = edhrec_refresh_all()
    return jsonify(result)


@app.route("/builder/sets", methods=["GET"])
def builder_sets():
    """Every set the owned collection has cards from, name + release date
    labeled, sorted newest-first -- backs the builder's Set Selection
    filter. Independent of any particular brew (unlike /builder/themes),
    so this is a plain GET with no request body."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload one from the home page first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    sets = owned_set_options(owned_collection_gameplay_view(owned, gameplay_data_in_index()), sets_data_in_index())
    return jsonify(sets=sets)


@app.route("/builder/save", methods=["POST"])
def builder_save():
    body = request.get_json(silent=True) or {}
    cards = body.get("cards")
    if not isinstance(cards, list):
        abort(400)
    deck_id = body.get("deck_id") or f"brew-{uuid.uuid4().hex[:12]}"
    save_project(
        deck_id,
        type="brew",
        deck_name=body.get("deck_name") or "Untitled brew",
        format="commander",
        target_format=body.get("target_format") or "standard",
        commander=body.get("commander"),
        cards=cards,
        mix_targets=body.get("mix_targets") or {},
        intended_bracket=body.get("intended_bracket") or "",
        preferred_theme_tag_ids=body.get("preferred_theme_tag_ids") or [],
        preferred_theme_label=body.get("preferred_theme_label") or "",
        edhrec_theme=body.get("edhrec_theme") or "",
        excluded_set_codes=body.get("excluded_set_codes") or [],
        excluded_card_names=body.get("excluded_card_names") or [],
        price_limit=body.get("price_limit") or {},
        ai_summary=body.get("ai_summary") or "",
        further_optimizations=body.get("further_optimizations") or [],
        maybeboard=body.get("maybeboard") or [],
        pitch=body.get("pitch") or "",
        house_rules=body.get("house_rules") or "",
    )
    PICTURES.top_up()
    return jsonify(deck_id=deck_id)


def _excluded_set_codes(body: dict) -> set[str] | None:
    """Parses the Set Selection filter's excluded_set_codes list out of a
    /builder/suggest, /builder/themes, or /builder/replace request body --
    shared so the three routes stay in sync. None (not an empty set) when
    nothing's excluded, matching _filter_candidates' own "falsy = no
    restriction" convention."""
    codes = {str(c).upper() for c in (body.get("excluded_set_codes") or []) if c}
    return codes or None


def _mix_targets_from(body: dict) -> dict[str, int] | None:
    """The Deck mix targets box (Lands/Ramp/Draw/Interaction) from a request
    body, or None when empty -- same parsing /builder/suggest has always done."""
    raw = body.get("mix_targets") or {}
    return {
        role: int(raw[role]) for role in ("Lands", "Ramp", "Draw", "Interaction")
        if role in raw and isinstance(raw[role], (int, float))
    } or None


def _excluded_card_names(body: dict) -> set[str] | None:
    """Parses the "never suggest this again" list (see the deck-row/
    suggestion-row avoid buttons) out of a /builder/suggest, /builder/
    optimize, /builder/themes, or /builder/replace request body -- same
    "falsy = no restriction" convention as _excluded_set_codes."""
    names = {normalize_name(str(n)) for n in (body.get("excluded_card_names") or []) if n}
    names |= _held_back(str(body.get("deck_id") or ""))
    return names or None


def _clock_entries(wip_entries, suggestions, gameplay):
    built = list(wip_entries) + [
        CardEntry(name=s["name"], quantity=s.get("quantity", 1), type_line=s["type_line"], is_foil=False,
                  section="mainboard", cmc=s.get("cmc") or 0)
        for s in suggestions
    ]
    for e in built:
        if not e.cmc and e.section != "commander":
            e.cmc = (gameplay.get(normalize_name(e.name)) or {}).get("cmc") or 0
    return built


# Points of "kills by turn 8" an engine plan may cost before the standard shape is kept. Over 600 games luck alone moves the
# gap a couple of points, so anything smaller is a tie, and a tie goes to the plan.
PLAN_CLOCK_TOLERANCE = 4.0


def _plan_guard(body, commander, wip_entries, gameplay, mix_targets, suggestions, build, pools_out, meta_out):
    """An engine commander's Auto mix moves slots from generic Interaction/Draw to Synergy (see deck_builder.auto_deck_mix).
    That helps some decks and hurts others, and the goldfish is the only measure the app has, so build the standard shape too
    and keep the plan-shifted build only if its kill-by-turn-8 odds aren't clearly lower. Returns (suggestions, mix_targets,
    note-or-None); the note is set when the standard shape was kept."""
    try:
        card = gameplay.get(normalize_name(commander["name"]))
        plain = auto_deck_mix(commander["name"], card, body.get("edhrec_theme") or None, plan_shift=False)["mix"]
    except Exception:  # noqa: BLE001
        return suggestions, mix_targets, None
    if plain.get("Interaction") == mix_targets.get("Interaction") and plain.get("Draw") == mix_targets.get("Draw"):
        return suggestions, mix_targets, None   # no plan shift in play for this commander
    plain_mix = {**mix_targets, "Interaction": plain["Interaction"], "Draw": plain["Draw"]}
    try:
        alt = build(plain_mix, pools=None, meta={})
        if not alt:
            return suggestions, mix_targets, None
        decks = [_clock_entries(wip_entries, picks, gameplay) for picks in (suggestions, alt)]
        shares = sim_pool.killed_by(decks, 8, games=600)   # both at once, on several cores: one after another took a minute
        if shares is None:
            shares = [(simulate_turn_clock(deck, games=600) or {}).get("by_turn", {}).get(8) for deck in decks]
        shifted_t8, plain_t8 = shares
    except Exception:  # noqa: BLE001 -- a guardrail, never a reason to fail a build
        return suggestions, mix_targets, None
    if shifted_t8 is None or plain_t8 is None or shifted_t8 + PLAN_CLOCK_TOLERANCE >= plain_t8:
        return suggestions, mix_targets, None
    if pools_out is not None:
        pools_out.clear()
    if meta_out is not None:
        meta_out.clear()
    note = (
        f"Kept the standard Interaction and Draw: giving more slots to {commander['name'].split(',')[0]}'s plan made the goldfish kill by turn 8 "
        f"less likely ({shifted_t8:.0f}% against {plain_t8:.0f}%)."
    )
    return build(plain_mix), plain_mix, note


def _run_suggest(body: dict, pools_out: dict | None = None, meta_out: dict | None = None):
    """Shared by /builder/suggest and /builder/suggest-pools: same request
    shape, same pipeline, so the guided flow can never drift from what the
    one-click Suggest would have picked. Returns (suggestions, None) on
    success or (None, (error_message, status)) when the request can't be
    served."""
    deck_format = "commander"
    if not os.path.isfile(COLLECTION_PATH):
        return None, ("No ManaBox collection on file yet -- upload one from the home page first.", 400)
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return None, (str(e), 400)
    gameplay = gameplay_data_in_index()
    owned_view = owned_collection_gameplay_view(owned, gameplay)
    wip_entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    commander = body.get("commander") or {}
    raw_mix = body.get("mix_targets") or {}
    mix_targets = {
        role: int(raw_mix[role]) for role in ("Lands", "Ramp", "Draw", "Interaction")
        if role in raw_mix and isinstance(raw_mix[role], (int, float))
    } or None
    target_size = 100 if deck_format == "commander" else 60
    excluded = _excluded_card_names(body)
    limit, prices, view, excluded = _price_rules(body, owned, owned_view, wip_entries, excluded, gameplay)

    def _build(mix, pools=pools_out, meta=meta_out, view=view, excluded=excluded):
        return suggest_builder_cards(
            wip_entries, view, deck_format, body.get("target_format"),
            target_size=target_size,
            commander_color_identity=commander.get("color_identity") if deck_format == "commander" else None,
            # Request everything still needed in one go (suggest_builder_cards
            # caps this to however many slots are actually left) rather than
            # the function's own small per-call default -- a fresh deck should
            # get one big reviewable batch, not require clicking Suggest ~7
            # times to reach a full 99/100 or 60/60.
            max_suggestions=target_size,
            mix_targets=mix,
            intended_bracket=body.get("intended_bracket") or None,
            preferred_theme_tag_ids=body.get("preferred_theme_tag_ids") or None,
            preferred_theme_label=body.get("preferred_theme_label") or None,
            excluded_set_codes=_excluded_set_codes(body),
            gameplay=gameplay,
            excluded_card_names=excluded,
            pools_out=pools,
            edhrec_theme=body.get("edhrec_theme") or None,
            meta_out=meta,
            price_lists=None if limit is None else prices.by_name,
            stand_ins=True,
        )

    suggestions = _build(mix_targets)
    plan_kept_standard = None
    if body.get("mix_auto") and deck_format == "commander" and mix_targets and suggestions and commander.get("name"):
        suggestions, mix_targets, plan_kept_standard = _plan_guard(
            body, commander, wip_entries, gameplay, mix_targets, suggestions, _build, pools_out, meta_out)
    # Auto (Karsten) mix: the Lands number was estimated before any cards were
    # picked. Check it against the deck that actually came out (real average mana
    # value, real cheap ramp/draw) and, if it is off by 2+ lands, rebuild once with
    # the corrected number. The caller is told, so it can update the mix shown.
    if body.get("mix_auto") and deck_format == "commander" and mix_targets and suggestions:
        built = list(wip_entries) + [
            CardEntry(name=s["name"], quantity=s.get("quantity", 1), type_line=s["type_line"], is_foil=False,
                      section="mainboard", cmc=s.get("cmc") or 0)
            for s in suggestions
        ]
        for e in built:
            if not e.cmc and e.section != "commander":
                e.cmc = (gameplay.get(normalize_name(e.name)) or {}).get("cmc") or 0
        deck_label = (((meta_out or {}).get("deck_type")) or {}).get("value") or ""
        adjust = 2 if deck_label.strip().lower() in LANDS_MATTER_TYPES else 0
        fix = karsten_correction(built, mix_targets.get("Lands", 0), adjust)
        if fix:
            first_lands = mix_targets.get("Lands", 0)
            if pools_out is not None:
                pools_out.clear()
            if meta_out is not None:
                meta_out.clear()
            mix_targets = {**mix_targets, "Lands": fix["Lands"]}
            suggestions = _build(mix_targets)
            if meta_out is not None:
                meta_out["mix_correction"] = {
                    "Lands": fix["Lands"], "was": first_lands,
                    "formula": {"mv": fix["avg_mv"], "cheap": fix["cheap"], "raw": fix["formula"], "adjust": adjust,
                                "why": ["lands-matter deck"] if adjust else [], "lands": fix["Lands"], "estimated": False},
                    "explain": (
                        f"Rebuilt with {fix['Lands']} lands instead of {first_lands}: the first pass came out at average mana value "
                        f"{fix['avg_mv']} with {fix['cheap']} cheap ramp/draw cards, which Karsten's formula "
                        f"({KARSTEN_BASE} + {KARSTEN_PER_MV} x {fix['avg_mv']} - {KARSTEN_PER_CHEAP} x {fix['cheap']} = {fix['formula']}"
                        f"{' +' + str(adjust) + ' lands-matter' if adjust else ''}) puts at {fix['Lands']}."
                    ),
                }
                if pools_out is not None:
                    pools_out["mix_correction"] = meta_out["mix_correction"]
    if plan_kept_standard and meta_out is not None:
        fix = meta_out.setdefault("mix_correction", {"Lands": mix_targets.get("Lands"), "was": mix_targets.get("Lands")})
        fix["Interaction"], fix["Draw"] = mix_targets["Interaction"], mix_targets["Draw"]
        fix.setdefault("explain", plan_kept_standard)
        if pools_out is not None:
            pools_out["mix_correction"] = fix
    if limit is not None:
        suggestions = _within_price(limit, prices, view, excluded, wip_entries, gameplay, suggestions, pools_out, meta_out,
                                    lambda v, x, pools, seen: _build(mix_targets, pools=pools, meta=seen, view=v, excluded=x))
    return suggestions, None


def _price_rules(body: dict, owned: dict, owned_view: list, wip_entries: list, excluded: set | None, gameplay: dict):
    """(limit, prices, your cards as the picker should see them, names it must not pick) for a request with a price limit on;
    without one, the cards and names come back as they were and limit is None. See brewlist/price_limit.py."""
    limit = parse_limit(body.get("price_limit"))
    if limit is None:
        return None, None, owned_view, excluded
    prices = Prices(owned, scryfall_prices_in_index(), prices_data_in_index())
    in_deck = {normalize_name(e.name) for e in wip_entries}
    view, left_out = apply_card_limit(limit, prices, owned_view, list(gameplay), in_deck)
    return limit, prices, view, (excluded or set()) | left_out


def _within_price(limit, prices, view, excluded, wip_entries, gameplay, suggestions, pools_out, meta_out, build):
    """Brings the suggestions within the total (when there is one), writes each card's price on it, and notes what the deck
    comes to, for the page to say."""
    fit = None
    if limit.total and suggestions:
        base = prices.deck_total(limit, wip_entries)[0]
        in_deck = {normalize_name(e.name) for e in wip_entries}
        shorts = {id(suggestions): (meta_out or pools_out or {}).get("short")}   # each trial's empty slots, by its picks

        def trial(v, x, pools):
            seen: dict = {}
            picks = build(v, x, pools, seen)
            shorts[id(picks)] = seen.get("short")
            return picks

        fit = fit_total(limit, prices, view, excluded or set(), list(gameplay), in_deck, base, trial,
                        first=(suggestions, dict(pools_out or {})), want_pools=pools_out is not None)
        suggestions = fit.picks
        if pools_out is not None:
            pools_out.pop("short", None)
            pools_out.update(merge_pools(fit))
        for out in (meta_out, pools_out):   # the empty slots of the build that was kept, not of the first one tried
            if out is not None:
                out.pop("short", None)
                if shorts.get(id(suggestions)):
                    out["short"] = shorts[id(suggestions)]
    cost, unpriced = prices.deck_total(limit, wip_entries, suggestions)
    note = {"card": limit.card, "total": limit.total, "commander": limit.commander, "held": prices.deck_total(limit, wip_entries)[0],
            "cost": cost, "over": round(max(0.0, cost - limit.total), 2) if limit.total else 0, "unpriced": unpriced}
    if meta_out is not None:
        meta_out["price_limit"] = note
    shown = list(suggestions)
    if pools_out is not None:
        pools_out["price_limit"] = note
        for step in pools_out.get("steps", []):
            shown += step["picks"] + step["alternates"] + step["unowned_alternates"] + step.get("basics", [])
    in_already = {normalize_name(e.name): e for e in wip_entries}
    for card in shown:
        if card.get("owned") is False:   # a card to buy was priced by the picker
            continue
        card["price"] = prices.deck_price(card["name"], 1, card.get("scryfall_id"))
        if "owned_quantity" in card or card.get("quantity", 1) > 1:
            # copies don't all cost the same (the ones past your cheapest printing are dearer ones), so the screen's running
            # total gets what 0, 1, 2... more copies add rather than multiplying one price
            name = normalize_name(card["name"])
            here = in_already.get(name)
            have, sid = (here.quantity, here.scryfall_id) if here else (0, card.get("scryfall_id"))
            most = max(card.get("owned_quantity", 0), card.get("quantity", 1), prices.owned[name].total if name in prices.owned else 0)
            already = prices.value(card["name"], have, sid)[0]
            card["costs"] = [round(prices.value(card["name"], have + n, sid)[0] - already, 2) for n in range(most + 1)]
    return suggestions


@app.route("/builder/suggest", methods=["POST"])
def builder_suggest():
    body = request.get_json(silent=True) or {}
    meta: dict = {}
    suggestions, err = _run_suggest(body, meta_out=meta)
    if err:
        return jsonify(error=err[0]), err[1]
    return jsonify(suggestions=suggestions, deck_type=meta.get("deck_type"), mix_correction=meta.get("mix_correction"),
                   edhrec_problem=meta.get("edhrec_problem"), price_limit=meta.get("price_limit"),
                   short=meta.get("short"))


@app.route("/builder/suggest-pools", methods=["POST"])
def builder_suggest_pools():
    """Backs the guided "pick your own cards" flow: the exact same picks
    /builder/suggest would make (pre-selected client-side), plus for each
    deck role (Synergy/Ramp/Draw/Interaction/Lands) the next-best owned
    alternates and the best cards NOT owned -- see suggest_builder_cards'
    `pools_out`. Same request body as /builder/suggest."""
    body = request.get_json(silent=True) or {}
    pools: dict = {}
    meta: dict = {}
    _, err = _run_suggest(body, pools_out=pools, meta_out=meta)
    if err:
        return jsonify(error=err[0]), err[1]
    pools["deck_type"] = meta.get("deck_type")
    pools["edhrec_problem"] = meta.get("edhrec_problem")
    return jsonify(pools)


def _playable_combos(body: dict, totals: dict) -> list[dict]:
    """The deck's assembled combos, timed by the bracket it is meant for (or reads as): see turn_clock.hold_early_combos."""
    bracket = body.get("intended_bracket") or (totals.get("wotc_bracket") or [None])[0]
    return hold_early_combos((totals.get("combos") or {}).get("included") or [], bracket)


def _pitch_draft_for(body: dict, entries, facts: dict):
    """The Rule 0 draft (see deck_builder.deck_pitch_draft). `facts` also carries the simulations' results once there are any."""
    commander = body.get("commander") or {}
    deck_label = None
    if commander.get("name"):
        try:
            deck_label = ((edhrec_commander_view(commander["name"], body.get("edhrec_theme") or None).get("deck_type")) or {}).get("value")
        except Exception:  # noqa: BLE001 -- the pitch is a nicety; never fail Analyze over it
            deck_label = None
    try:
        return deck_pitch_draft(entries, commander.get("name"), commander.get("type_line"), deck_label, facts)
    except Exception:  # noqa: BLE001
        return None


@app.route("/builder/pitch", methods=["POST"])
def builder_pitch():
    """The Rule 0 draft the page asks for when its simulations have finished, so it says what they found."""
    body = request.get_json(silent=True) or {}
    entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    gameplay = gameplay_data_in_index()
    for e in entries:
        info = gameplay.get(normalize_name(e.name)) or {}
        e.cmc, e.mana_cost = info.get("cmc") or 0, info.get("mana_cost") or ""
    facts = dict(body.get("facts") or {}, clock=body.get("clock"), fight=body.get("fight"))
    draft = _pitch_draft_for(body, entries, facts) if entries else None
    return jsonify(text=(draft or {}).get("text", ""))


@app.route("/builder/auto-mix", methods=["POST"])
def builder_auto_mix():
    """The Auto deck-mix preset: Command Zone shape with Lands from Karsten's
    formula for the chosen commander and deck type (see deck_builder.auto_deck_mix)."""
    body = request.get_json(silent=True) or {}
    name = (body.get("commander") or {}).get("name")
    card = gameplay_data_in_index().get(normalize_name(name)) if name else None
    return jsonify(auto_deck_mix(name, card, body.get("edhrec_theme") or None))


@app.route("/builder/deck-types", methods=["POST"])
def builder_deck_types():
    """The ways EDHREC says the chosen commander is built (its "tags":
    Nekusar -> Wheels, Group Slug, ...), most common first, for the deck-type
    picker. Each entry: {slug, value, count, share, share_label, share_title (see
    edhrec_data.theme_shares), auto (the default, most common one)}. `details=1` also fetches each of the
    top few deck types' own EDHREC page for the guided flow's choice step --
    average creature/planeswalker counts and the cards that define the build
    (cached after the first time, so only the first look at a commander is
    slow)."""
    body = request.get_json(silent=True) or {}
    commander = body.get("commander") or {}
    name = commander.get("name")
    if not name:
        return jsonify(deck_types=[])
    profile = commander_profile(name)
    themes = profile.get("themes") or []
    deck_types = [
        {"slug": t["slug"], "value": t.get("value"), "count": t.get("count"), "auto": i == 0, **share}
        for i, (t, share) in enumerate(zip(themes[:10], theme_shares(themes)))
    ]
    if body.get("details") and deck_types:
        from concurrent.futures import ThreadPoolExecutor

        def detail(dt: dict) -> dict:
            page = commander_theme_page(name, dt["slug"])
            cards = sorted((page.get("cards") or {}).values(), key=lambda c: -c["synergy"])
            return {
                **dt,
                "avg_planeswalkers": page.get("avg_planeswalkers"),
                "avg_creatures": page.get("avg_creatures"),
                "num_decks": page.get("num_decks"),
                "top_cards": [c["name"] for c in cards[:6]],
                "top_card_ids": [(gameplay_data_in_index().get(normalize_name(c["name"])) or {}).get("scryfall_id") for c in cards[:6]],
            }

        with ThreadPoolExecutor(max_workers=6) as pool:
            deck_types = list(pool.map(detail, deck_types[:8]))
    return jsonify(deck_types=deck_types, edhrec_problem=None if deck_types else commander_data_problem(name))


@app.route("/builder/optimize", methods=["POST"])
def builder_optimize():
    """Second-pass combo optimizer for a deck that's already built (see
    optimize_builder_combos) -- proposed add/remove swaps for real, owned,
    one-card-away combos that a plain Suggest batch can miss entirely,
    since Suggest's own combo-completion signal only ever sees combos as
    they stood at the *start* of that call. Same request shape as
    /builder/suggest; not auto-applied client-side."""
    body = request.get_json(silent=True) or {}
    deck_format = "commander"
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload one from the home page first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    owned_view = owned_collection_gameplay_view(owned, gameplay_data_in_index())
    wip_entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    commander = body.get("commander") or {}
    limit, prices, view, excluded = _price_rules(body, owned, owned_view, wip_entries, _excluded_card_names(body), {})
    proposals = optimize_builder_combos(
        wip_entries, view, deck_format, body.get("target_format"),
        commander_color_identity=commander.get("color_identity") if deck_format == "commander" else None,
        intended_bracket=body.get("intended_bracket") or None,
        excluded_set_codes=_excluded_set_codes(body),
        excluded_card_names=excluded,
        edhrec_theme=body.get("edhrec_theme") or None,
    )
    dropped = 0
    if limit is not None:
        proposals, dropped = swaps_within(limit, prices, wip_entries, proposals)
    return jsonify(proposals=proposals, price_dropped=dropped)



@app.route("/builder/new-cards", methods=["POST"])
def builder_new_cards():
    """Cards added to the collection since a date (the brew's last save, unless the player picks another) that would improve this
    brew -- see new_card_upgrades. Same request shape as /builder/optimize plus `since` (YYYY-MM-DD). Nothing is applied."""
    body = request.get_json(silent=True) or {}
    since = str(body.get("since") or "")[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", since):
        return jsonify(error="Pick the date to look back from."), 400
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload one from the home page first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    # New = every copy was added on or after that day. A card with an older copy (or one with no date) was already there when
    # the brew was made, so Suggest has seen it.
    new_names = set()
    for name, card in owned.items():
        dates = [lot[2] for p in card.printings for lot in p.lots]
        if dates and None not in dates and min(dates) >= since:
            new_names.add(name)
    owned_view = owned_collection_gameplay_view(owned, gameplay_data_in_index())
    wip_entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    commander = body.get("commander") or {}
    # Combo pieces Optimize added are named in the brew's log ("+ Name (reason) -- cut Other"): never offered as cuts.
    kept = {m.group(1) for line in body.get("further_optimizations") or [] if (m := re.match(r"\+ (.+?) \(", str(line)))}
    limit, prices, view, excluded = _price_rules(body, owned, owned_view, wip_entries, _excluded_card_names(body), {})
    result = new_card_upgrades(
        new_names, wip_entries, view, body.get("target_format"),
        commander.get("color_identity"),
        intended_bracket=body.get("intended_bracket") or None,
        excluded_set_codes=_excluded_set_codes(body),
        excluded_card_names=excluded,
        edhrec_theme=body.get("edhrec_theme") or None,
        protected_names=kept,
    )
    if limit is not None:
        result["proposals"], result["price_dropped"] = swaps_within(limit, prices, wip_entries, result["proposals"])
    return jsonify(since=since, **result)


@app.route("/builder/themes", methods=["POST"])
def builder_themes():
    """Oracle Tags themes (see list_theme_options) with enough owned,
    legal, color-correct candidates to be worth offering in the builder's
    "Preferred theme" picker -- recomputed whenever the commander/colors
    change client-side, same request shape as /builder/suggest."""
    body = request.get_json(silent=True) or {}
    deck_format = "commander"
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload one from the home page first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    owned_view = owned_collection_gameplay_view(owned, gameplay_data_in_index())
    wip_entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    commander = body.get("commander") or {}
    themes = list_theme_options(
        wip_entries, owned_view, deck_format, body.get("target_format"),
        commander_color_identity=commander.get("color_identity") if deck_format == "commander" else None,
        excluded_set_codes=_excluded_set_codes(body),
        excluded_card_names=_excluded_card_names(body),
    )
    return jsonify(themes=themes)


@app.route("/builder/replace", methods=["POST"])
def builder_replace():
    """Swap-ins for one card of the deck (or one Suggest offered), see suggest_replacements: `replacements` are cards you own,
    `buy` are popular cards you don't, each with a pill per store. `skip` names cards already on offer. No live Commander
    Spellbook call, since this backs a box opened on one card, not a full re-suggest."""
    body = request.get_json(silent=True) or {}
    deck_format = "commander"
    card_name = body.get("card_name")
    if not card_name:
        return jsonify(error="Missing card_name."), 400
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload one from the home page first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    owned_view = owned_collection_gameplay_view(owned, gameplay_data_in_index())
    wip_entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    commander = body.get("commander") or {}
    limit, prices, view, excluded = _price_rules(body, owned, owned_view, wip_entries, _excluded_card_names(body), {})
    skip = {normalize_name(n) for n in [card_name, *(body.get("skip") or [])]}

    def swaps(**more):
        return suggest_replacements(
            card_name, body.get("category") or "", wip_entries, view, deck_format, body.get("target_format"),
            commander_color_identity=commander.get("color_identity") if deck_format == "commander" else None,
            excluded_set_codes=_excluded_set_codes(body),
            excluded_card_names=(excluded or set()) | skip,
            edhrec_theme=body.get("edhrec_theme") or None,
            intended_bracket=body.get("intended_bracket") or None,
            match_deck_theme=True, match_function=True,
            role=body.get("role") or None,   # a stand-in is swapped for the job it is filling
            limit=1000,   # the box shows a few and loads more
            **more,
        )

    replacements, found = swaps(), swaps(buy=True, popular_only=True)
    room = None
    if limit is not None and limit.total:   # what the total leaves once this card is out; a deck already over can still swap down
        gone = next((e for e in wip_entries if normalize_name(e.name) == normalize_name(card_name)), None)
        out = prices.value(card_name, gone.quantity, gone.scryfall_id)[0] if gone else 0
        room = max(limit.total - prices.deck_total(limit, wip_entries)[0] + out, out)
    if limit is not None:
        replacements = [r for r in (affordable(prices, r, room) for r in replacements) if r]
    most = min((x for x in (limit and limit.card, room) if x is not None), default=None)
    offers, gameplay, buy = prices_data_in_index() if found else {}, gameplay_data_in_index(), []
    for c in found:
        links = buy_links(offers.get(normalize_name(c["name"])))
        if not links or (most is not None and links[0]["price"] > most + 0.005):
            continue
        buy.append({**c, "owned": False, "links": links, "price": links[0]["price"], "price_url": links[0]["url"],
                    "layout": (gameplay.get(normalize_name(c["name"])) or {}).get("layout") or ""})
    return jsonify(replacements=replacements, buy=buy, limited=limit is not None)


@app.route("/builder/stats", methods=["POST"])
def builder_stats():
    """Live Game Changers/legality/bracket/combos/deck-value summary for
    the current work-in-progress brew, reusing build_comparison() exactly
    like a saved brew's full report does (see _run_brew_report_job) --
    every card in a brew is owned by construction, so this is really just
    "what would the compare-flow header stats say about this list right
    now," without paying for the full HTML render. On-demand (a button),
    not run on every card add/remove, since it makes a live Commander
    Spellbook call (combos/bracket) each time."""
    body = request.get_json(silent=True) or {}
    deck_format = "commander"
    entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    if not entries:
        return jsonify(error="Add some cards first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400

    is_commander_format = deck_format == "commander"
    _, _, totals = build_comparison(entries, owned, ignore_basics=False, is_commander_format=is_commander_format)
    combos = totals.get("combos") or {}
    # Deck-shape breakdown for the Analyze modal -- actual role counts
    # (Lands/Ramp/Draw/Interaction/Synergy) against the player's own
    # stated target ratios (see commander_deck_shape_targets), the same
    # numbers the AI builder itself now targets -- so a hand-built deck
    # (or one you've since tweaked after an AI build) gets the identical
    # "how close is this to the template" comparison, not a second,
    # differently-tuned one.
    target_size = 100 if is_commander_format else 60
    color_sources = deck_color_sources(entries) if is_commander_format else None
    try:
        synergy = deck_synergy_packages(entries) if is_commander_format else None
    except Exception:  # noqa: BLE001 -- a nicety panel; never fail Analyze over it
        synergy = None
    mana_fixes_list = []
    if color_sources and body.get("commander"):
        try:
            identity = set(((gameplay_data_in_index().get(normalize_name(body["commander"].get("name") or "")) or {}).get("color_identity")) or [])
            held = _held_back(str(body.get("deck_id") or ""))
            lands = [r for r in owned_collection_gameplay_view(owned, gameplay_data_in_index())
                     if r["category"] == "Lands" and normalize_name(r["name"]) not in held]
            mana_fixes_list = mana_fixes(entries, lands, color_sources, identity)
            # Decks share one collection, so say when a suggested land is already in another saved deck.
            elsewhere: dict[str, list[str]] = {}
            for other in list_projects():
                if other.get("type") != "brew" or (body.get("deck_id") and other.get("deck_id") == body.get("deck_id")):
                    continue
                for c in other.get("cards") or []:
                    elsewhere.setdefault(normalize_name(c.get("name") or ""), []).append(other.get("deck_name") or "another deck")
            for fix in mana_fixes_list:
                fix["also_in"] = sorted(set(elsewhere.get(normalize_name(fix["add"]["name"]), [])))
        except Exception:  # noqa: BLE001 -- a suggestion nicety; never fail Analyze over it
            mana_fixes_list = []
    return jsonify(
        deck_value=totals["deck_value"],
        game_changers=totals["game_changers"],
        game_changers_names=totals["game_changers_names"],
        banned_count=totals["banned_count"],
        bracket_tag=totals.get("bracket_tag"),
        wotc_bracket=totals.get("wotc_bracket"),
        combos_included=len(combos.get("included") or []),
        combos_almost=combos.get("almost_total") or 0,
        # Full combo detail (uses/produces/url for "included"; uses/missing
        # for "almost") and the two other rule-0-relevant flags WotC's own
        # bracket rules key off of -- all for the Analyze modal's combo
        # reference section and rule-0 summary, not just the badge counts
        # the old Bracket & Value panel showed.
        combos_included_list=_playable_combos(body, totals),    # the Turn Clock panels send these back
        combos_almost_list=combos.get("almost_included") or [],
        mass_land_denial=totals.get("mass_land_denial") or False,
        mass_land_denial_names=totals.get("mass_land_denial_names") or [],
        extra_turn_names=totals.get("extra_turn_names") or [],
        extra_turn_count=totals.get("extra_turn_count") or 0,
        # Commander Spellbook couldn't be reached (offline, or the service is down): combos, mass land denial and
        # extra turns are then unknown rather than zero, and the page says so instead of showing 0.
        spellbook_unavailable=bool(is_commander_format and totals.get("combos") is None),
        flags_unknown=bool(totals.get("flags_unknown")),   # combos can be known (saved list) while these aren't
        is_commander_format=is_commander_format,
        role_counts=role_counts_for_entries(entries),
        karsten=deck_karsten(entries) if is_commander_format else None,
        color_sources=color_sources,
        synergy=synergy,
        mana_fixes=mana_fixes_list,
        pitch_draft=_pitch_draft_for(body, entries, {      # for the deck-style badge; the words come from /builder/pitch
            "combos_included": len(combos.get("included") or []), "wotc_bracket": totals.get("wotc_bracket"),
            "game_changers": totals.get("game_changers"), "mass_land_denial": totals.get("mass_land_denial"),
            "extra_turn_count": totals.get("extra_turn_count"),
        }) if is_commander_format else None,
        role_targets=deck_shape_targets_with_mix(
            deck_format, target_size, _mix_targets_from(body),
            commander_card=gameplay_data_in_index().get(normalize_name((body.get("commander") or {}).get("name") or "")),
        ),
    )


@app.route("/builder/mana-sim", methods=["POST"])
def builder_mana_sim():
    """The mana goldfish for the Analyze modal (see mana_sim.simulate_mana)."""
    body = request.get_json(silent=True) or {}
    entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    result = simulate_mana(entries) if entries else None
    if not result:
        return jsonify(error="Not enough cards to simulate yet.")
    return jsonify(result)


@app.route("/builder/land-curve", methods=["POST"])
def builder_land_curve():
    """How the deck's mana changes with its land count (see mana_sim.land_count_curve)."""
    body = request.get_json(silent=True) or {}
    entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    try:
        result = land_count_curve(entries) if entries else None
    except Exception:  # noqa: BLE001
        result = None
    return jsonify(result or {"error": "Not enough cards to simulate yet."})


@app.route("/builder/resilience", methods=["POST"])
def builder_resilience():
    """The Turn Clock under a board wipe and under commander removal (see turn_clock.simulate_resilience)."""
    body = request.get_json(silent=True) or {}
    entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    try:
        result = simulate_resilience(entries, combos_included=body.get("combos") or [], spread=True) if entries else None
    except Exception:  # noqa: BLE001 -- a nicety panel; never break Analyze over it
        result = None
    return jsonify(result or {"error": "Not enough cards to simulate yet."})


def _duel_opponents() -> list[dict]:
    """Saved Commander brews with enough cards to play against."""
    out = []
    for p in list_projects():
        cards = p.get("cards") or []
        if p.get("type") == "brew" and p.get("commander") and sum(int(c.get("quantity") or 1) for c in cards) >= 40:
            out.append({"id": p.get("deck_id"), "name": p.get("deck_name") or "Brew", "commander": (p["commander"].get("name") or "").split(" // ")[0]})
    return out


@app.route("/builder/duel/opponents", methods=["GET"])
def builder_duel_opponents():
    return jsonify(decks=_duel_opponents())


def _run_duel_job(job_id, entries, foe: dict | None, foe_commander: str, combos: list):
    def _set(**changes):
        with _JOBS_LOCK:
            job = JOBS.get(job_id)
            if job:
                job.update(changes)

    try:
        note = None
        if foe_commander:
            _set(stage="deck")     # EDHREC's typical deck may have to be fetched first
            found = duel.typical_entries(foe_commander)
            if found.get("error"):
                return _set(status="error", error=found["error"])
            theirs, name, note = found["entries"], found["name"], found["note"]
        else:
            theirs, name = brew_to_card_entries(foe), foe.get("deck_name") or "Brew"
        _set(stage="games")
        result = duel.simulate_duel(entries, theirs, combos_included=combos, on_progress=lambda done, total: _set(done=done))
        if not result:
            return _set(status="error", error="Both decks need at least 40 cards besides the commander.")
        result.update(opponent=name, note=note)
        _set(status="done", result=result)
    except Exception:  # noqa: BLE001 -- a nicety panel; never break Analyze over it
        app.logger.exception("duel failed")
        _set(status="error", error="Could not play that matchup.")


@app.route("/builder/duel", methods=["POST"])
def builder_duel():
    """This deck against another real one, both played out (see duel.py): a saved brew, or EDHREC's typical deck. Starts the
    games as a job; /builder/duel/progress says how far they are and hands over the result."""
    body = request.get_json(silent=True) or {}
    entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    if not entries:
        return jsonify(error="Add some cards first.")
    foe_commander, foe = str(body.get("opponent_commander") or ""), None
    if not foe_commander:
        foe = load_project(str(body.get("opponent_id") or ""))
        if not foe or foe.get("type") != "brew":
            return jsonify(error="Pick a deck to play against.")
    job_id = uuid.uuid4().hex
    with _JOBS_LOCK:
        for old in [i for i, j in JOBS.items() if j.get("kind") == "duel" and j.get("status") != "running"]:  # never collected
            del JOBS[old]
        JOBS[job_id] = {"status": "running", "done": 0, "total": duel.GAMES, "stage": None, "html": None, "error": None,
                        "result": None, "kind": "duel"}
    threading.Thread(target=_run_duel_job, args=(job_id, entries, foe, foe_commander, body.get("combos") or []), daemon=True).start()
    return jsonify(job_id=job_id)


@app.route("/builder/duel/progress/<job_id>", methods=["GET"])
def builder_duel_progress(job_id):
    with _JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job or job.get("kind") != "duel":
            return jsonify(status="not_found"), 404
        out = {k: job[k] for k in ("status", "done", "total", "stage", "error", "result")}
        if job["status"] != "running":
            del JOBS[job_id]
    return jsonify(out)


_ART_FOCUS_LOCK = threading.Lock()


def _art_focus_marks() -> dict:
    """data/art_focus.json, where card art was fixed by hand: {scryfall id: [x, y], or a height alone}, each 0..1.
    {} when there is no file; raises OSError or ValueError when there is one that can't be read."""
    try:
        with open(os.path.join(DATA_DIR, "art_focus.json"), encoding="utf-8") as f:
            marks = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(marks, dict):
        raise ValueError("art_focus.json is not an object")
    return marks


def _is_art_point(v) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(_is_fraction(n) for n in v)


def _is_fraction(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1


@app.route("/art-credits", methods=["POST"])
def art_credits():
    """Who drew these pictures: {"ids": [scryfall ids]} -> {"credits": {id: artist}}. See art_credit."""
    body = request.get_json(silent=True)
    ids = body.get("ids") if isinstance(body, dict) else None
    ids = [i for i in ids if isinstance(i, str) and re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", i)] if isinstance(ids, list) else []
    return jsonify({"credits": artists_for(ids[:150])})


@app.route("/art-focus", methods=["GET"])
def art_focus():
    """The hand-set points focal.py uses in place of its own guess."""
    try:
        marks = _art_focus_marks()
    except (OSError, ValueError):
        return jsonify({})
    return jsonify({k: v for k, v in marks.items() if _is_fraction(v) or _is_art_point(v)})


@app.route("/art-focus", methods=["POST"])
def art_focus_save():
    """Save one picture's point, {"id": scryfall id, "point": [x, y]}; "point": null goes back to automatic."""
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    art_id, point = body.get("id"), body.get("point")
    if not (isinstance(art_id, str) and re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", art_id)):
        return jsonify({"error": "not a card id"}), 400
    if "point" not in body or not (point is None or _is_art_point(point)):
        return jsonify({"error": "not a point"}), 400
    with _ART_FOCUS_LOCK:
        try:
            marks = _art_focus_marks()
        except (OSError, ValueError):
            # leave a file we can't read as it is rather than replace every saved point with this one
            return jsonify({"error": "data/art_focus.json can't be read"}), 500
        if point is None:
            marks.pop(art_id, None)
        else:
            marks[art_id] = point
        os.makedirs(DATA_DIR, exist_ok=True)
        path = os.path.join(DATA_DIR, "art_focus.json")
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(marks, f, indent=1)
        os.replace(path + ".tmp", path)
    return jsonify({"ok": True})


def _owned_print_ids() -> dict[str, str]:
    """{front-face normalized name: the Scryfall id of the printing you own} for every card in the collection; {} when
    there is no collection yet. Also tells the Matchups and Commander research pages which cards you own."""
    out: dict[str, str] = {}
    if not os.path.isfile(COLLECTION_PATH):
        return out
    try:
        for c in owned_collection_gameplay_view(load_collection(COLLECTION_PATH), gameplay_data_in_index()):
            if c.get("scryfall_id"):
                out.setdefault(normalize_name(c["name"]).split(" // ")[0], c["scryfall_id"])
    except (OSError, ValueError):
        return {}
    return out


@app.route("/builder/matchups", methods=["POST"])
def builder_matchups():
    """What the deck is weak to and strong against, for the Analyze modal (see matchups.py). Local data only."""
    body = request.get_json(silent=True) or {}
    cards = body.get("cards") or []
    if not cards:
        return jsonify(error="Add some cards first.")
    try:
        return jsonify(analyze_matchups(cards, body.get("commander"), _owned_print_ids()))
    except Exception:  # noqa: BLE001 -- a nicety panel; never break Analyze over it
        return jsonify(error="Could not work out matchups for this deck.")


@app.route("/builder/tokens", methods=["POST"])
def builder_tokens():
    """The tokens, emblems and game cards the deck's cards can make (see tokens.py). Asks Scryfall once per new card, then local."""
    body = request.get_json(silent=True) or {}
    cards = body.get("cards") or []
    if not cards and not body.get("commander"):
        return jsonify(error="Add some cards first.")
    try:
        return jsonify(deck_token_data.deck_tokens(cards, body.get("commander")))
    except Exception:  # noqa: BLE001 -- a nicety panel; never break Analyze over it
        return jsonify(error="Could not work out the tokens for this deck.")


@app.route("/builder/turn-clock", methods=["POST"])
def builder_turn_clock():
    """The Turn Clock goldfish for the Analyze modal (see turn_clock.simulate_turn_clock)."""
    body = request.get_json(silent=True) or {}
    entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    try:
        result = simulate_turn_clock(entries, combos_included=body.get("combos") or []) if entries else None
    except Exception:  # noqa: BLE001 -- a nicety panel; never break Analyze over it
        app.logger.exception("turn clock failed")
        result = None
    if not result:
        return jsonify(error="Not enough cards to simulate yet.")
    return jsonify(result)


@app.route("/builder/fight-clock", methods=["POST"])
def builder_fight_clock():
    """The Turn Clock against opponents who fight back (turn_clock.simulate_fight_clock), loaded after the plain one."""
    body = request.get_json(silent=True) or {}
    entries = brew_to_card_entries({"commander": body.get("commander"), "cards": body.get("cards") or []})
    try:
        result = simulate_fight_clock(entries, combos_included=body.get("combos") or [], spread=True) if entries else None
    except Exception:  # noqa: BLE001 -- a nicety panel; never break Analyze over it
        app.logger.exception("fight clock failed")
        result = None
    if not result:
        return jsonify(error="Not enough cards to simulate yet.")
    return jsonify(result)


@app.route("/builder/report/start", methods=["POST"])
def builder_report_start():
    body = request.get_json(silent=True) or {}
    deck_id = body.get("deck_id")
    if not deck_id:
        return jsonify(error="Save the deck first."), 400
    brew = load_project(deck_id)
    if not brew or brew.get("type") != "brew":
        return jsonify(error="That brew could not be found."), 404
    entries = brew_to_card_entries(brew)
    if not entries:
        return jsonify(error="Add some cards first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400

    is_commander_format = brew.get("format") == "commander"
    job_id = uuid.uuid4().hex
    with _JOBS_LOCK:
        JOBS[job_id] = {"status": "running", "done": 0, "total": 0, "stage": None, "html": None, "error": None, "kind": "report"}

    threading.Thread(
        target=_run_brew_report_job,
        args=(job_id, entries, owned, deck_id, brew.get("deck_name") or "Brew", is_commander_format),
        kwargs={
            "ai_summary": brew.get("ai_summary") or "", "further_optimizations": brew.get("further_optimizations") or [],
            "maybeboard": brew.get("maybeboard") or [], "pitch": brew.get("pitch") or str(body.get("draft_pitch") or ""),
            "house_rules": brew.get("house_rules") or "",
        },
        daemon=True,
    ).start()

    return jsonify(job_id=job_id)


@app.route("/images/check", methods=["POST"])
def images_check():
    """Setup's "Check for new card pictures" button: the once-a-day picture check (see scryfall_image_versions), now. Asks Scryfall
    for the current version of every recently released printing you own; a page loaded afterwards gets any replaced picture."""
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload your export first."), 400
    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    printings = [(p.scryfall_id, p.set_code) for oc in owned.values() for p in oc.printings]
    result = check_image_versions(printings)
    gp = gameplay_data_in_index()
    names = {p.scryfall_id: (gp.get(nm) or {}).get("name") or nm for nm, oc in owned.items() for p in oc.printings}
    changed = sorted({names.get(sid, sid) for sid in result["changed"]})
    if result["offline"] and not result["checked"]:
        text = "Couldn't reach Scryfall. Check your internet connection and try again."
    else:
        text = f"Checked {result['checked']:,} recently released cards you own. "
        if changed:
            shown = ", ".join(changed[:8]) + (f" and {len(changed) - 8} more" if len(changed) > 8 else "")
            text += f"New picture on Scryfall for {len(changed):,}: {shown}. You'll see {'it' if len(changed) == 1 else 'them'} the next time you open a page."
        else:
            text += "No new pictures since the last check."
        if result["offline"]:
            text += " Scryfall stopped answering partway through; try again for the rest."
    return jsonify(text=text, checked=result["checked"], changed=changed, offline=result["offline"])


@app.route("/price-index/refresh", methods=["POST"])
def refresh_price_index():
    """Force-rebuilds the local card database (see ensure_price_index
    in brewlist_core.py) regardless of how fresh it already is -- the home
    page's "Refresh Database" button. Runs in the same background-job +
    polling machinery as a deck comparison, but has no follow-up /compare/result
    step (see compare_progress's self-cleanup for jobs with no "html")."""
    job_id = uuid.uuid4().hex
    with _JOBS_LOCK:
        # One at a time: two rebuilds would download into the same temporary files.
        running = next((i for i, j in JOBS.items() if j.get("kind") == "database" and j.get("status") == "running"), None)
        if running:
            return jsonify(job_id=running)
        for old in [i for i, j in JOBS.items() if j.get("kind") == "database"]:     # an earlier failure nobody came back to
            del JOBS[old]
        JOBS[job_id] = {"status": "running", "done": 0, "total": 0, "stage": None, "html": None, "error": None, "kind": "database"}

    def _run():
        def _on_progress(done, total, stage=None):
            with _JOBS_LOCK:
                job = JOBS.get(job_id)
                if job:
                    job["done"] = done
                    job["total"] = total
                    job["stage"] = stage
        try:
            # In a process of its own: parsing MTGJSON's files blocks for many seconds and would starve the page's health check.
            rebuild_price_index_isolated(on_progress=_on_progress)
            with _JOBS_LOCK:
                job = JOBS.get(job_id)
                if job:
                    job["status"] = "done"
        except Exception as e:  # noqa: BLE001 -- surface any failure to the polling client
            with _JOBS_LOCK:
                job = JOBS.get(job_id)
                if job:
                    job["status"] = "error"
                    job["error"] = str(e)

    threading.Thread(target=_run, daemon=True).start()
    return jsonify(job_id=job_id)


@app.route("/combos/status", methods=["GET"])
def combo_status():
    return jsonify(text=_combo_status_text(spellbook_status()))


@app.route("/combos/download", methods=["POST"])
def download_combos():
    """Setup's "Download Combos" button: the same background job and polling as "Refresh Database" below. One at a time."""
    job_id = uuid.uuid4().hex
    with _JOBS_LOCK:
        running = next((i for i, j in JOBS.items() if j.get("kind") == "combos" and j.get("status") == "running"), None)
        if running:
            return jsonify(job_id=running)
        for old in [i for i, j in JOBS.items() if j.get("kind") == "combos"]:
            del JOBS[old]
        JOBS[job_id] = {"status": "running", "done": 0, "total": 0, "stage": None, "html": None, "error": None, "kind": "combos"}

    def _run():
        def _on_progress(done, total, stage=None):
            with _JOBS_LOCK:
                job = JOBS.get(job_id)
                if job:
                    job.update(done=done, total=total, stage=stage)
        try:
            download_spellbook_combos_isolated(on_progress=_on_progress)
            with _JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id]["status"] = "done"
        except Exception as e:  # noqa: BLE001 -- surface any failure to the polling client
            with _JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id].update(status="error", error=str(e))

    threading.Thread(target=_run, daemon=True).start()
    return jsonify(job_id=job_id)


# ---- card images: served from a local cache so cards you've already looked at still show with no internet ----
# Every page asks for /img/<size>/<face>/<a>/<b>/<id>.jpg (the same path Scryfall's image host uses). A hit is read
# from data/image_cache; a miss is fetched from Scryfall once, saved, and served. Offline, only the misses are blank.
_COMPRESSIBLE = ("text/html", "text/css", "text/plain", "application/json", "application/javascript", "text/javascript", "image/svg+xml")


@app.after_request
def _compress(resp):
    """(Defined before applog.init and _serve_card_images_locally on purpose: Flask runs these in reverse order, so this is the last to touch a response, after those have rewritten the page.)
    Sends pages and data gzipped to a browser that accepts it. Flask's own server sends everything as it is, which made a phone on Wi-Fi
    wait on megabytes (the Deck Builder's collection data alone is about 4 MB; compressed it is a fraction of that)."""
    try:
        if (resp.status_code != 200 or resp.direct_passthrough or "Content-Encoding" in resp.headers
                or "gzip" not in request.headers.get("Accept-Encoding", "")
                or not (resp.mimetype or "").startswith(_COMPRESSIBLE)):
            return resp
        data = resp.get_data()
        if len(data) < 1024:
            return resp
        resp.set_data(gzip.compress(data, compresslevel=5))
        resp.headers["Content-Encoding"] = "gzip"
        resp.headers.add("Vary", "Accept-Encoding")
    except (RuntimeError, OSError):
        pass
    return resp


LOG = applog.init(app, DATA_DIR)   # data/app.log: errors, slow requests, what the browser saw (see applog.py)
IMAGE_CACHE_DIR = os.path.join(DATA_DIR, "image_cache")
_IMG_SIZES = {"small", "normal", "large", "art_crop", "border_crop", "png"}
_IMG_ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_IMG_UPSTREAM = threading.BoundedSemaphore(8)  # a screen of tiles asks for dozens at once; be polite to Scryfall
SCRYFALL_IMG_HOST = "https://cards.scryfall" + ".io/"  # joined so the page rewrite below never touches this line



# ---- sideways cards -------------------------------------------------------------------------------------------------
# Scryfall serves split cards, Rooms and the front of Battles as a normal portrait picture with the card turned on its
# side. For a big view (hover preview, lightbox) the page asks for ".jpg?r=1", and for those cards this returns the same
# picture turned the right way up (an SVG that carries the JPEG), so the card reads horizontally. Anything else is
# returned unchanged, so the page never has to know which cards are sideways.
_IMG_DIMS = {"small": (146, 204), "normal": (488, 680), "large": (672, 936), "png": (745, 1040)}
_ORIENT_PATH = os.path.join(DATA_DIR, "orient_cache.json")
_orient_lock = threading.Lock()
_orient_cache: dict = {"loaded": False, "ids": {}, "known_for": None, "landscape_ids": set(), "failed": {}}


def _is_sideways_card(layout: str | None, front_type_line: str | None) -> bool:
    return layout == "split" or (front_type_line or "").startswith("Battle")


def _landscape_known() -> dict:
    """Printings we can classify without asking Scryfall: the card database's one printing per card, and every printing you
    own of a sideways card. Rebuilt when the card database or your collection changes."""
    gp = gameplay_data_in_index()
    mtime = os.path.getmtime(COLLECTION_PATH) if os.path.isfile(COLLECTION_PATH) else 0
    key = (id(gp), mtime)
    if _orient_cache["known_for"] != key:
        known: dict[str, bool] = {}
        names = set()
        for g in gp.values():
            sid = g.get("scryfall_id")
            sideways = _is_sideways_card(g.get("layout"), g.get("type_line"))
            if sid:
                known[sid] = known.get(sid, False) or sideways  # a double-faced card has a row per face; any sideways one counts
            if sideways:
                names.add(normalize_name(g["name"]))
                names.add(normalize_name(g["name"]).split(" // ")[0])
        if names and os.path.isfile(COLLECTION_PATH):
            try:
                for nm, oc in load_collection(COLLECTION_PATH).items():
                    if nm in names or nm.split(" // ")[0] in names:
                        for pr in oc.printings:
                            known[pr.scryfall_id] = True
            except Exception:  # noqa: BLE001 -- a bad collection just means fewer known printings
                pass
        _orient_cache["landscape_ids"] = known
        _orient_cache["known_for"] = key
    return _orient_cache["landscape_ids"]


def _printing_is_sideways(sid: str) -> bool:
    known = _landscape_known()
    if known.get(sid) is True:
        return True
    with _orient_lock:
        if not _orient_cache["loaded"]:
            try:
                with open(_ORIENT_PATH, encoding="utf-8") as f:
                    _orient_cache["ids"] = json.load(f)
            except (OSError, ValueError):
                _orient_cache["ids"] = {}
            _orient_cache["loaded"] = True
        cached = _orient_cache["ids"].get(sid)
    if cached is not None:
        return bool(cached)
    if sid in known:  # a printing of a card the database knows is upright
        return False
    if time.time() - _orient_cache["failed"].get(sid, 0) < 600:  # asked recently and couldn't (offline): don't wait again
        return False
    # Any other printing (a decklist's own printing, say): ask Scryfall once and remember the answer.
    try:
        with _IMG_UPSTREAM:
            req = urllib.request.Request(f"https://api.scryfall.com/cards/{sid}", headers={"User-Agent": "brewlist/1.0 (personal use)", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                card = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        _orient_cache["failed"][sid] = time.time()
        return False  # offline or unknown: show it as served, and try again in a few minutes
    faces = card.get("card_faces") or []
    # Scryfall calls an Aftermath card "split" too, but its picture is upright (the lower half is printed sideways on the card).
    sideways = "Aftermath" not in (card.get("keywords") or []) and _is_sideways_card(card.get("layout"), (faces[0].get("type_line") if faces else card.get("type_line")))
    with _orient_lock:
        _orient_cache["ids"][sid] = sideways
        try:
            tmp = f"{_ORIENT_PATH}.{uuid.uuid4().hex}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(_orient_cache["ids"], f)
            os.replace(tmp, _ORIENT_PATH)
        except OSError:
            pass
    return sideways


def _turned_upright_svg(jpeg_path: str, size: str) -> bytes:
    """The picture turned a quarter turn clockwise (a sideways card's top edge is on the left of the file), as an SVG."""
    w, h = _IMG_DIMS[size]
    with open(jpeg_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("ascii")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {h} {w}" width="{h}" height="{w}">'
            f'<image href="data:image/jpeg;base64,{data}" width="{w}" height="{h}" transform="translate({h} 0) rotate(90)"/></svg>').encode("utf-8")

def _fetch_card_image(url: str) -> tuple[bytes, str, int | None]:
    """(picture, content type, None) from Scryfall's image host, or (b"", "", the status to answer with).

    A request that drops is made once more: a single hiccup left a launch tile without its art. Not after a 404 (there is no
    such picture), and not after a slow failure (offline and hanging: a second wait would only double it). The reason goes to
    the log, which otherwise shows a bare 502."""
    for attempt in (1, 2):
        started = time.monotonic()
        try:
            with _IMG_UPSTREAM:
                req = urllib.request.Request(url, headers={"User-Agent": "brewlist/1.0 (personal use)"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    ctype = resp.headers.get("Content-Type", "")
                    data = resp.read(8_000_001)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return b"", "", 404
            reason = f"HTTP {e.code}"
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            reason = str(getattr(e, "reason", e))
        else:
            if ctype.startswith("image/") and data and len(data) <= 8_000_000:
                return data, ctype, None
            reason = f"not a picture ({ctype or 'no type'}, {len(data)} bytes)"
        again = attempt == 1 and time.monotonic() - started < 5
        LOG.warning("image %s: %s%s", url, reason, " -- asking again" if again else " -- giving up")
        if not again:
            break
        time.sleep(0.5)
    return b"", "", 502


def _picture_url(size: str, face: str, sid: str, version: str) -> str:
    return f"{SCRYFALL_IMG_HOST}{size}/{face}/{sid[0]}/{sid[1]}/{sid}.jpg" + (f"?{version}" if version else "")


# ---- saving pictures ahead of time (Settings; picture_store.py) ----
PICTURE_SAVE_PATH = os.path.join(DATA_DIR, "picture_save.json")


def _pictures_wanted() -> tuple[dict[str, bool], list[tuple[str, str]]]:
    """What the bulk download saves: ({printing id: has a back}, [(id, set code)]) of your cards and your saved decks'."""
    owned, printings = [], []
    if os.path.isfile(COLLECTION_PATH):
        for name, card in load_collection(COLLECTION_PATH).items():
            for p in card.printings:
                owned.append((name, p.scryfall_id))
                printings.append((p.scryfall_id, p.set_code))
    projects = list_projects()
    printings += [(c["scryfall_id"], c.get("set_code") or "") for p in projects for c in picture_store.deck_cards(p)]
    gameplay = gameplay_data_in_index()
    cards = picture_store.wanted(owned, projects, lambda name: (gameplay.get(normalize_name(name)) or {}).get("layout", ""))
    return cards, printings


PICTURES = picture_store.PictureSaver(
    cache_dir=lambda: IMAGE_CACHE_DIR, state_path=lambda: PICTURE_SAVE_PATH, gather=_pictures_wanted,
    fetch=lambda size, face, sid, version: _fetch_card_image(_picture_url(size, face, sid, version)),
    version_of=lambda sid: cached_image_version(sid), learn_versions=lambda printings: learn_image_versions(printings))


@app.route("/pictures/save", methods=["POST"])
def pictures_save():
    PICTURES.start()
    return jsonify(PICTURES.status())


@app.route("/pictures/stop", methods=["POST"])
def pictures_stop():
    PICTURES.stop()
    return jsonify(PICTURES.status())


@app.route("/pictures/status", methods=["GET"])
def pictures_status():
    return jsonify(PICTURES.status())


@app.route("/img/<size>/<face>/<a>/<b>/<sid>.jpg", methods=["GET"])
def card_image(size, face, a, b, sid):
    # The version Scryfall reports for a recently changed picture arrives as "?1796805556" (the pages append it to the
    # image address, see scryfall_image_versions) or as "?v=1796805556"; each version is cached as a file of its own, so
    # a replaced picture is fetched again instead of the old copy being served for good.
    version = request.args.get("v", "") or next((k for k, v in request.args.items() if v == "" and re.fullmatch(r"\d{1,14}", k)), "")
    if (size not in _IMG_SIZES or face not in ("front", "back") or not _IMG_ID_RE.match(sid)
            or a != sid[0] or b != sid[1] or (version and not re.fullmatch(r"\d{1,14}", version))):
        abort(404)
    # A page that doesn't know about versions (most of them) asks for the plain address; the version Brewlist last found for
    # this printing is used anyway, so every page shows the same, current picture. The browser is told to check back
    # (a cheap "not modified" answer) instead of keeping that address for a month, since the answer can change.
    implicit = False
    if not version:
        version = cached_image_version(sid)
        implicit = bool(version)
    plain = picture_store.path_for(IMAGE_CACHE_DIR, size, face, sid)
    path = picture_store.path_for(IMAGE_CACHE_DIR, size, face, sid, version)
    if not os.path.isfile(path):
        data, ctype, failure = _fetch_card_image(_picture_url(size, face, sid, version))
        if failure:
            if implicit and os.path.isfile(plain):
                path = plain  # the picture before the version was known beats no picture
            else:
                return Response(status=failure, headers={"Cache-Control": "no-store"})
        else:
            try:
                picture_store.write(path, data)
            except OSError:
                return Response(data, mimetype=ctype.split(";")[0], headers={"Cache-Control": "no-store"})
    if request.args.get("r") == "1" and face == "front" and size in _IMG_DIMS and _printing_is_sideways(sid):
        return Response(_turned_upright_svg(path, size), mimetype="image/svg+xml",
                        headers={"Cache-Control": "no-cache" if implicit else "public, max-age=2592000"})
    resp = send_file(path, mimetype="image/jpeg", max_age=0 if implicit else 60 * 60 * 24 * 30)
    if implicit:
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.after_request
def _add_theme_switch(resp):
    """The light/dark button and the theme picked in Settings, on every page (the comparison report included)."""
    if resp.mimetype == "text/html" and not resp.direct_passthrough:
        resp.set_data(looks.apply(add_app_head(add_theme(resp.get_data(as_text=True))), looks.current(LOOK_PATH)))
    return resp


@app.route("/settings/look", methods=["POST"])
def set_look():
    if not looks.save(LOOK_PATH, (request.get_json(silent=True) or {}).get("look")):
        return jsonify(error="There is no theme by that name."), 400
    return jsonify(ok=True)


@app.after_request
def _keep_app_pictures(resp):
    """The app's own pictures are asked for once a day at most. Flask marks every file in static/ "ask again each time", and a
    device drawing a surge foil's moving bands did: the server's window filled with requests for that one picture."""
    if request.path.startswith("/static/") and request.path.endswith((".png", ".svg", ".jpg")) and resp.status_code in (200, 304):
        resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.route("/manifest.webmanifest")
def web_manifest():
    """What a phone or tablet reads to install Brewlist as an app (it needs the page served over https to offer to)."""
    resp = jsonify(MANIFEST)
    resp.mimetype = "application/manifest+json"
    return resp


@app.route("/sw.js")
def service_worker():
    resp = make_response(SERVICE_WORKER)
    resp.mimetype = "text/javascript"
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.after_request
def _add_art_credit_line(resp):
    """Artist and copyright on every cropped picture."""
    if resp.mimetype == "text/html" and not resp.direct_passthrough:
        resp.set_data(add_art_credit(resp.get_data(as_text=True)))
    return resp


@app.after_request
def _serve_card_images_locally(resp):
    """Point every card image in the app's own pages at /img (above) instead of straight at Scryfall's host."""
    if resp.mimetype == "text/html" and not resp.direct_passthrough:
        body = resp.get_data(as_text=True)
        if "cards.scryfall.io/" in body:
            resp.set_data(body.replace("https://cards.scryfall.io/", "/img/"))
    return resp


@app.route("/update/check", methods=["POST"])
def check_for_updates():
    """Runs `git pull` in the app's own directory -- the home page's "Check
    for Updates" button. Synchronous (a git pull on a small text repo is
    fast, no need for the job-polling machinery the price index download
    uses). See update_from_git in brewlist_core.py for what each field of
    the response means."""
    return jsonify(update_from_git(APP_DIR))


_BAD_DECK_LINK = ("That doesn't look like a Moxfield or Archidekt deck link. Paste the address of the deck, like "
                  "https://moxfield.com/decks/... or https://archidekt.com/decks/...")


def _deck_link_ref(text: str) -> tuple[str, str, str | None]:
    """(site, deck id, problem) for a pasted Moxfield or Archidekt link or deck id; the problem is text for the user, or None."""
    # A web address has to be one of the two sites; anything else (another site, a search page) isn't sent anywhere.
    if re.match(r"(?i)https?://", text) and not re.search(r"(?i)(moxfield\.com|archidekt\.com)/", text):
        return "", "", _BAD_DECK_LINK
    source, deck_id = parse_deck_ref(text)
    # A link is "moxfield.com/decks/<id>" or "archidekt.com/decks/<id>" (or just the id): anything else, like a few words of
    # text, is rejected here instead of being sent to the site as a web address.
    if not deck_id or not re.fullmatch(r"[A-Za-z0-9_\-]{3,64}", deck_id):
        return "", "", _BAD_DECK_LINK
    return source, deck_id, None


@app.route("/compare/start", methods=["POST"])
def compare_start():
    list_text = request.form.get("card_list") or ""
    listed = bool(list_text.strip())
    if not listed:
        deck_url_input = (request.form.get("moxfield_url") or "").strip()
        if not deck_url_input:
            return jsonify(error="A Moxfield or Archidekt deck link is required, or paste the deck's card list."), 400
        source, deck_id, problem = _deck_link_ref(deck_url_input)
        if problem:
            if re.match(r"(?i)https?://", deck_url_input) and not re.search(r"(?i)(moxfield\.com|archidekt\.com)/", deck_url_input):
                return jsonify(error="Brewlist can only read Moxfield and Archidekt links. For any other site, paste the deck's card list here "
                                     "(or use the “Compare this deck” bookmark on that page).", paste=True), 400
            return jsonify(error=problem), 400
        project_key = deck_key(source, deck_id)

    include_sideboard = "include_sideboard" in request.form
    include_maybeboard = "include_maybeboard" in request.form
    break_out_basics = "break_out_basics" in request.form

    selected_stores = [s for s in request.form.getlist("stores") if s in PICKABLE_STORE_LABELS]
    save_store_prefs(selected_stores)

    # Collection upload is its own standalone action now (see
    # /collection/upload) -- Compare only ever reads whatever's already on
    # file, matching the two-step Setup-then-Decks flow.
    if not os.path.isfile(COLLECTION_PATH):
        return jsonify(error="No ManaBox collection on file yet -- upload your export on the Collection & Settings page first."), 400

    keep, notice = {}, ""
    if listed:
        commander = (request.form.get("list_commander") or "").strip()[:120]
        got = pasted_list.read_list(list_text, commander)
        if got["problem"]:
            return jsonify(error=got["problem"]), 400
        entries = got["entries"]
        is_commander_format = pasted_list.is_commander_deck(entries)
        deck_url = (request.form.get("list_url") or "").strip()[:300]
        deck_url = deck_url if re.match(r"(?i)https?://", deck_url) else ""
        name = (request.form.get("list_name") or "").strip()[:120] or got["name"][:120]
        project_key = request.form.get("list_id") or ""
        if not (project_key.startswith("list-") and load_project(project_key)):
            project_key = pasted_list.list_key(deck_url, name, entries)
        deck_name = name or next((e.name for e in entries if e.section == "commander"), "Pasted list")
        keep = {"list_text": list_text[:pasted_list.MAX_TEXT], "list_commander": commander}
        notice = pasted_list.notice_html(got["unresolved"], got["commander_missing"])
        wanted = {"sideboard": include_sideboard, "maybeboard": include_maybeboard}
        entries = [e for e in entries if wanted.get(e.section, True)]
    else:
        try:
            deck = fetch_deck(source, deck_id)
        except ValueError as e:
            return jsonify(error=str(e)), 400
        except Exception as e:  # noqa: BLE001 -- offline, the site is down or changed: say so instead of a server error
            return jsonify(error=f"Couldn't load that deck from {'Archidekt' if source == 'archidekt' else 'Moxfield'} ({type(e).__name__}). Check the link and your internet connection."), 502

        deck_name = deck.get("name", deck_id)
        if source == "archidekt":
            deck_url = f"https://archidekt.com/decks/{deck_id}"
        else:
            deck_url = deck.get("publicUrl", f"https://moxfield.com/decks/{deck_id}")
        entries = extract_entries(source, deck, include_sideboard, include_maybeboard)
        is_commander_format = deck_is_commander_format(source, deck)

    try:
        owned = load_collection(COLLECTION_PATH)
    except ValueError as e:
        return jsonify(error=str(e)), 400

    project = load_project(project_key)
    reserved = project.get("reserved") or {}
    options = {
        "include_sideboard": include_sideboard,
        "include_maybeboard": include_maybeboard,
        "break_out_basics": break_out_basics,
    }

    job_id = uuid.uuid4().hex
    with _JOBS_LOCK:
        JOBS[job_id] = {"status": "running", "done": 0, "total": 0, "stage": None, "html": None, "error": None, "kind": "compare"}

    threading.Thread(
        target=_run_compare_job,
        args=(job_id, entries, owned, break_out_basics, reserved, project_key, deck_name, deck_url, options),
        kwargs={"is_commander_format": is_commander_format, "stores": selected_stores or None, "keep": keep, "notice": notice},
        daemon=True,
    ).start()

    return jsonify(job_id=job_id)


@app.route("/compare/progress/<job_id>", methods=["GET"])
def compare_progress(job_id):
    with _JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return jsonify(status="not_found"), 404
        status, done, total, error = job["status"], job["done"], job["total"], job["error"]
        stage = job.get("stage")
        # Deck-comparison jobs keep their finished HTML around for the
        # follow-up GET /compare/result/<job_id> to serve and clean up. Jobs
        # with no such follow-up (e.g. a bare price-index refresh) have
        # nothing to fetch afterward, so they're self-cleaning here instead.
        if status in ("done", "error") and not job.get("html"):
            del JOBS[job_id]
    return jsonify(status=status, done=done, total=total, stage=stage, error=error)


@app.route("/compare/result/<job_id>", methods=["GET"])
def compare_result(job_id):
    with _JOBS_LOCK:
        job = JOBS.get(job_id)
        if job and job["status"] == "done":
            del JOBS[job_id]  # single-use: the report is now fully in the client's hands
    if not job:
        return render_decks_page(error="That comparison has expired or wasn't found -- try again.")
    if job["status"] != "done":
        return render_decks_page(error=job.get("error") or "That comparison hasn't finished yet -- try again.")
    html_report = job["html"]
    cut = html_report.rfind("</body>")
    if cut != -1:
        html_report = html_report[:cut] + REPORT_EXTRAS + html_report[cut:]
    return Response(html_report, mimetype="text/html")


@app.route("/api/overrides/<deck_id>", methods=["POST"])
def save_overrides(deck_id):
    body = request.get_json(silent=True) or {}
    reserved = body.get("reserved") or {}
    if not isinstance(reserved, dict):
        abort(400)
    # normalize keys/values defensively -- the browser already sends normalized
    # names, but don't trust the client for what ends up on disk.
    clean = {}
    for k, v in reserved.items():
        try:
            clean[normalize_name(str(k))] = int(v)
        except (ValueError, TypeError):
            continue

    project = load_project(deck_id)
    save_project(
        deck_id,
        deck_name=project.get("deck_name", deck_id),
        deck_url=project.get("deck_url", f"https://moxfield.com/decks/{deck_id}"),
        options=project.get("options", {}),
        reserved=clean,
    )
    return {"ok": True, "reserved_count": len(clean)}


APP_STARTED_AT = time.time()
_last_activity = time.time()   # the last time a person (not just an open tab's /health ping) used the app
_last_dirty = 0.0              # the last time an open page reported unsaved work
_IDLE_EXIT_SECONDS: float | None = None


# --------------------------------------------------------------------------
# Optional password (BREWLIST_PASSWORD), for when the server is opened to other devices. Unset, none of this does anything.
# --------------------------------------------------------------------------
_LOGIN_THROTTLE = access.Throttle()


def _auth_salt() -> str:
    return access.salt(os.path.join(DATA_DIR, "auth_salt"))


@app.before_request
def _require_password():
    pw = access.password()
    if not pw or request.path in ("/login", "/logout", *PUBLIC_PATHS) or request.path.startswith("/static/"):
        return None
    if access.cookie_ok(request.cookies.get(access.COOKIE), _auth_salt(), pw):
        return None
    if request.method == "GET" and "text/html" in request.headers.get("Accept", ""):
        return redirect("/login?" + urllib.parse.urlencode({"next": request.full_path.rstrip("?")}))
    return jsonify(error="Sign in required.", login="/login"), 401


def _login_page(error: str = "", target: str = "/") -> str:
    msg = f'<div class="error" style="display:block;">{_esc(error)}</div>' if error else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/static/logo.svg"><title>Brewlist -- Sign in</title>
<style>{PAGE_STYLE}
input[type="password"] {{ width: 100%; padding: 10px 12px; border-radius: 8px; border: 1px solid var(--card-border); background: var(--bg); color: var(--text); font-size: 0.95rem; margin-bottom: 16px; }}
form .btn {{ padding: 11px 18px; }}
</style></head>
<body><main style="max-width:420px;padding-top:12vh;">
  <div class="wordmark" style="justify-content:center;margin-bottom:18px;"><img class="logo" src="/static/logo.svg" alt=""><h1>Brewlist</h1></div>
  <form class="card" method="post" action="/login">
    {msg}
    <label for="password">Password</label>
    <input type="password" id="password" name="password" autocomplete="current-password" autofocus required>
    <input type="hidden" name="next" value="{_esc(target)}">
    <button type="submit" class="btn" style="width:100%;">Sign in</button>
  </form>
</main>
<script>if (location.hash.startsWith('#list=')) document.querySelector('form').action = '/login' + location.hash;  // a card list the bookmark handed over</script>
</body></html>"""


@app.route("/login", methods=["GET", "POST"])
def login():
    pw = access.password()
    target = access.safe_next(request.values.get("next"))
    if not pw:
        return redirect(target)
    if request.method == "GET":
        return _login_page(target=target)
    who = request.remote_addr or "?"
    if _LOGIN_THROTTLE.locked(who):
        return _login_page("Too many wrong tries. Wait a minute and try again.", target), 429
    if access.password_ok(request.form.get("password", ""), pw):
        _LOGIN_THROTTLE.clear(who)
        resp = make_response(redirect(target))
        resp.set_cookie(access.COOKIE, access.token(_auth_salt(), pw), max_age=access.COOKIE_DAYS * 86400, httponly=True, samesite="Lax")
        return resp
    _LOGIN_THROTTLE.fail(who)
    time.sleep(0.5)       # a guess costs half a second
    return _login_page("That password isn't right.", target), 401


@app.route("/logout", methods=["GET", "POST"])
def logout():
    resp = make_response(redirect("/login" if access.password() else "/"))
    resp.delete_cookie(access.COOKIE)
    return resp


@app.before_request
def _note_activity():
    """Every request except the page watcher's /health ping counts as activity. The ping counts only when the page says it
    was touched in the last few minutes (active=1) -- an untouched tab left open must not keep the server alive."""
    global _last_activity, _last_dirty
    now = time.time()
    if request.path == "/health":
        if request.args.get("active") == "1":
            _last_activity = now
        if request.args.get("dirty") == "1":
            _last_dirty = now
        return
    _last_activity = now


def _running_work() -> list[str]:
    """Each long job the server is busy with, and what stopping the server now would do to it. Shut Down says this before it
    asks, and the idle exit waits while there is anything here. Quick background cache fills aren't listed: they pick
    themselves up."""
    work = []
    with _FAST_LOCK:
        job = dict(_FAST_JOB)
    if job["running"]:
        kept = "decks it has finished are kept." if job["decks"] and job["done"] else "it will have to start over."
        more = f" {len(job['queue'])} more search(es) are waiting and won't run." if job["queue"] else ""
        work.append(f"Fastest table kill search (bracket {job['bracket']}): {kept}{more}")
    with _SCORES_LOCK:
        job = dict(_SCORES_JOB)
    if job["running"]:
        count = f" ({job['done']} of {job['total']})" if job["total"] else ""
        # saved every ten commanders (_commander_scores_worker), and a later run rates only the ones still missing
        kept = ("all but the last few ratings are saved, and running it again does the rest." if job["done"] >= 10
                else "it will have to start over.")
        work.append(f"Rating your commanders{count}: {kept}")
    pictures = PICTURES.status()
    if pictures["running"]:
        count = f" ({pictures['done']} of {pictures['total']})" if pictures["total"] else ""
        work.append(f"Saving card pictures{count}: the ones already saved are kept.")
    with _PACK_LOCK:
        if _PACK_JOB["running"]:
            work.append("Working out how many decks you could build at once: it will have to start over.")
    with _HIST_LOCK:
        if _HIST_JOB["running"]:
            work.append("Price history download: you will have to run it again.")
    with _JOBS_LOCK:
        kinds = {j.get("kind") for j in JOBS.values() if j.get("status") == "running"}
    with _COV_LOCK:
        if _COV_JOB["running"]:
            work.append("Simulation audit: you will have to run it again.")
    if "database" in kinds:
        work.append("Card database refresh: you will have to run it again.")
    if "combos" in kinds:
        work.append("Combo list download: you will have to run it again.")
    if kinds & {"compare", "report"}:
        work.append("A deck comparison or report: you will have to run it again.")
    return work


def _idle_seconds_left() -> float | None:
    """Seconds until the idle exit fires, or None when it is off. A page holding unsaved work gets three times the grace, and
    nothing idles out while a background job is running."""
    if _IDLE_EXIT_SECONDS is None:
        return None
    now = time.time()
    if _running_work():
        return _IDLE_EXIT_SECONDS
    limit = _IDLE_EXIT_SECONDS * (3 if now - _last_dirty < 90 else 1)
    return limit - (now - _last_activity)


@app.route("/favicon.ico")
def favicon():
    """Browsers ask for /favicon.ico on their own (on a page's first load, whatever its <link rel="icon"> says); answer with the logo
    instead of a 404 that would land in the app log every time."""
    return send_file(os.path.join(APP_DIR, "static", "logo.svg"), mimetype="image/svg+xml", max_age=86400)


@app.route("/health")
def health():
    """Tiny liveness check for the page-side watcher (see SERVER_WATCH_SCRIPT). `started`
    changes when the server is restarted, so an open page can tell; `idle_exit_in` lets it warn
    shortly before the idle exit."""
    left = _idle_seconds_left()
    return jsonify(ok=True, started=APP_STARTED_AT, idle_exit_in=None if left is None else round(left))


# Idle exit: the server quits once nobody has used it for a while (default 4 hours; BREWLIST_IDLE_EXIT_MINUTES=N
# changes it, 0 or "off" turns it off). Open pages ping /health every ~10 s, but those pings only count when the page
# was actually touched (mouse, keys, scroll), so a forgotten tab no longer keeps the server running. Off by default
# for Docker (the container would just be restarted), which sets NO_BROWSER and binds 0.0.0.0.
_IDLE_EXIT_MIN_SECONDS = 120
_IDLE_EXIT_DEFAULT_MINUTES = 240


def _idle_exit_watcher(poll_seconds: float = 15.0) -> None:
    while True:
        time.sleep(poll_seconds)
        left = _idle_seconds_left()
        if left is not None and left <= 0:
            idle = time.time() - _last_activity
            print(f"Nothing has used Brewlist for {int(idle // 60)} min -- shutting down (BREWLIST_IDLE_EXIT_MINUTES).")
            _fast_stop()    # os._exit runs no cleanup, and a search would otherwise carry on alone
            os._exit(0)


def _start_idle_exit_if_configured() -> None:
    global _IDLE_EXIT_SECONDS
    raw = os.environ.get("BREWLIST_IDLE_EXIT_MINUTES", "").strip().lower()
    if raw in ("0", "off", "no", "false"):
        return
    if not raw:
        if os.environ.get("NO_BROWSER") or os.environ.get("HOST", "127.0.0.1") not in ("127.0.0.1", "localhost"):
            return  # a container or a network-facing server: leave it running
        raw = str(_IDLE_EXIT_DEFAULT_MINUTES)
    try:
        seconds = max(_IDLE_EXIT_MIN_SECONDS, float(raw) * 60)
    except ValueError:
        print(f"Ignoring BREWLIST_IDLE_EXIT_MINUTES={raw!r} (not a number).")
        return
    _IDLE_EXIT_SECONDS = seconds
    print(f"Idle exit on: the server stops after {seconds / 60:.0f} min with nothing used (BREWLIST_IDLE_EXIT_MINUTES=0 turns it off).")
    threading.Thread(target=_idle_exit_watcher, daemon=True).start()


@app.route("/shutdown/check", methods=["GET"])
def shutdown_check():
    """What stopping the server now would interrupt, for the Shut Down button to say before it asks."""
    work = _running_work()
    return jsonify(warning="Still running, and shutting down stops it:\n" + "\n".join("\u2022 " + w for w in work) if work else None)


@app.route("/shutdown", methods=["POST"])
def shutdown():
    # os._exit() rather than a graceful stop: this is a personal local dev
    # server, not something with in-flight work worth waiting on, and it
    # guarantees the process actually dies instead of lingering.
    import threading

    def _die():
        logging.getLogger("brewlist").info("STOP pid=%s (Shut Down button)", os.getpid())
        _fast_stop()
        os._exit(0)

    threading.Timer(0.2, _die).start()
    return {"ok": True}


def _find_free_port(start: int = 5050, attempts: int = 50) -> int:
    """First port >= start that isn't already bound -- macOS's AirPlay
    Receiver often squats on 5000, so 5050 is a friendlier default. Pure
    stdlib (socket), so this behaves identically on macOS/Windows/Linux."""
    port = start
    for _ in range(attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
        port += 1
    return start  # give up scanning -- let Flask's own bind error surface


def _open_browser_when_ready(url: str, timeout: float = 15.0) -> None:
    """Polls `url` until the server actually answers, then opens the user's
    default browser -- webbrowser.open() picks the right mechanism per OS
    on its own (macOS 'open', Windows os.startfile, Linux xdg-open/$BROWSER),
    so this needs no OS-specific code. Runs in a background thread since
    app.run() below blocks the main one."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url, timeout=0.5)
        except urllib.error.HTTPError:
            pass    # it answered: with a password set, that answer is "sign in first"
        except (urllib.error.URLError, OSError):
            time.sleep(0.3)
            continue
        webbrowser.open(url)
        return
    # Gave up without ever opening anything -- previously silent, so a
    # real failure (e.g. a denied macOS Local Network permission blocking
    # urlopen()'s own hostname resolution, even for 127.0.0.1 in some
    # edge cases) looked identical to the app just not starting at all.
    # The server itself may well be fine; say so and give the one thing
    # that always works regardless of what broke the auto-open.
    print(f"Could not open your browser automatically -- open {url} yourself.")


def _announce_network_access(port: int) -> None:
    """When the server is open to other devices: the addresses to use from them, and whether a password is asked for."""
    ip = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))      # no packet is sent: this only picks the interface a local address would leave by
            ip = s.getsockname()[0]
    except OSError:
        pass
    print("\nBrewlist is open to other devices on this network.")
    if ip:
        print(f"  From another device: http://{ip}:{port}")
    if sys.platform == "darwin":
        print(f"  or by name:          http://{socket.gethostname().split('.')[0]}.local:{port}")
    if access.password():
        print("  A password is required (BREWLIST_PASSWORD).\n")
    else:
        print("  NO PASSWORD is set, so anyone on this network can use it, change your decks and shut it down.")
        print("  Set BREWLIST_PASSWORD=... to require one.\n")


if __name__ == "__main__":
    explicit_port = os.environ.get("PORT")
    port = int(explicit_port) if explicit_port else _find_free_port()
    # NO_BROWSER: set by the Docker image (no browser to open in a
    # container) -- webbrowser.open() can raise on a truly headless system
    # with no known browser command, which would otherwise print a scary
    # traceback to the container logs on every launch for no benefit.
    if not os.environ.get("NO_BROWSER"):
        # Literal IP, not the "localhost" hostname -- still goes through
        # getaddrinfo() resolution, which macOS's Local Network permission
        # can gate for the whole process (confirmed live: a user who hit
        # "Don't Allow" on that prompt had the server start fine but the
        # auto-open silently never fire, since every poll attempt below
        # just failed and got swallowed by the except clause). 127.0.0.1
        # needs no resolution at all, so this now works regardless of
        # that permission's state.
        threading.Thread(target=_open_browser_when_ready, args=(f"http://127.0.0.1:{port}",), daemon=True).start()
    threading.Thread(target=_check_for_updates_on_launch, daemon=True).start()
    threading.Thread(target=_read_collection_ahead, daemon=True).start()
    _start_idle_exit_if_configured()
    # use_reloader=False: the reloader runs the app in a child process and
    # respawns it on exit, which would silently undo the /shutdown route above.
    # debug=True is kept for friendly in-browser tracebacks if something breaks -- but only while the server answers this
    # computer alone: the debugger is a console that runs code, so it is never on when other devices can reach the server.
    # threaded=True: the progress-polling requests need to be served while a
    # background thread is doing the actual (slow) Scryfall pricing work.
    # HOST: defaults to loopback-only (matches this being a personal local
    # app you double-click, not something meant reachable on the network by
    # default) -- the Docker image sets HOST=0.0.0.0 so the container's
    # published port actually works, since 127.0.0.1 inside a container
    # isn't reachable from outside it.
    host = os.environ.get("HOST", "127.0.0.1")
    if not access.is_loopback(host):
        _announce_network_access(port)
    app.run(debug=access.is_loopback(host), use_reloader=False, threaded=True, port=port, host=host)
