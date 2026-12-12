"""EDHREC commander-popularity lookups -- how often a given legendary
creature is actually played as a Commander, and its rank among the site's
own full ranking, in three time windows (2 years / month / week).

EDHREC has no official public API for this. Every function here parses the
same JSON its own site's "Load More" button fetches -- confirmed live, not
guessed. The first ~100 entries come from the __NEXT_DATA__ blob React
embeds in the server-rendered HTML of e.g. edhrec.com/commanders/month;
that page's own cardlist carries a "more": "commanders/month-pastmonth-1
.json" pointer, fetchable at https://json.edhrec.com/pages/<that path> --
which itself carries the *next* page's "more" pointer, and so on until a
page comes back with "more": null. Following that chain all the way
(confirmed live: 45-68 pages depending on window, ~100 commanders per page,
tailing off around rank 5,000+ at 1 deck each) gives a real, complete rank
for essentially any commander that's been played at all in that window --
not just a Top 100, which is all the first version of this module used
(a real gap: a user found a card ranked #102 on EDHREC's own "Load More"
view that this module reported as unranked).

Fetching the full chain for all 3 windows is ~150-190 small JSON requests
-- a couple seconds of network time total (see the docstring on
_fetch_full_top_list for the measured per-page cost). Per direct user
request, this is NOT refreshed on a timer -- the cache is written once
(bootstrapped automatically the first time it's ever empty) and then only
updated again when the user explicitly asks for it (the UI's refresh
icon), specifically so this never silently re-hits edhrec.com just because
the app happened to run again, and to keep total request volume against a
site with no official API/rate-limit contract as low as it can reasonably
be. A manual refresh is itself throttled (_MIN_MANUAL_REFRESH_INTERVAL,
persisted across restarts) so mashing the button can't hammer it either.
Either way, nothing here blocks a page load waiting on a fetch --
ensure_top_lists_async/refresh_all always run the actual HTTP calls in a
background thread and return immediately; the client re-polls a few times
to pick up the finished result, same "never let a live third-party call
block or break the app" discipline find_deck_combos() (Commander
Spellbook) already follows.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from .brewlist_core import PROJECT_DIR, normalize_name

CACHE_PATH = os.path.join(PROJECT_DIR, "data", "edhrec_cache.json")

_USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
_REQUEST_TIMEOUT = 15
_PAGE_DELAY = 0.1  # be a polite scraper -- no official API to rate-limit against
_MAX_PAGES = 150  # real depth is 45-68 pages (verified live) -- this is a safety cap, not the expected trip count

# window name -> EDHREC's own URL path suffix. "2years" is the site's
# default /commanders page; the other two are literal sub-paths of it.
WINDOWS = {"2years": "", "month": "/month", "week": "/week"}
# Where each window lives in EDHREC's JSON feed (the default "past 2 years" page is
# commanders/year there; plain "commanders" is not served as JSON).
_JSON_WINDOW_PATHS = {"2years": "commanders/year", "month": "commanders/month", "week": "commanders/week"}

# Deliberately NOT time-based auto-refresh -- per direct user request, this
# cache is refreshed only when the user clicks the refresh control (or on
# the very first-ever use, when there's nothing cached yet at all), never
# silently on a timer just because the app happened to run again. The
# minimum gap enforced between two manual refreshes, specifically to avoid
# hammering a site with no official API/rate-limit contract if someone
# mashes the refresh button -- persisted in the cache file itself (not just
# in memory) so it survives an app restart too.
_MIN_MANUAL_REFRESH_INTERVAL = 15 * 60

_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.DOTALL
)

_refresh_lock = threading.Lock()
_refreshing: set[str] = set()  # windows currently being refreshed by a background thread
_refresh_failures: dict[str, dict] = {}  # window -> {"at", "reason"} for a refresh that failed


def _fetch_next_data(url: str) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT, "Accept": "text/html"})
    try:
        with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    m = _NEXT_DATA_RE.search(html)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except ValueError:
        return None


# How the last fetch of each JSON path went ("ok", "http 404", "http 403", "network",
# "bad data"), so the UI can say WHY EDHREC data is missing instead of showing nothing.
_fetch_status: dict[str, str] = {}


def _fetch_json_page(path: str) -> dict | None:
    req = urllib.request.Request(f"https://json.edhrec.com/pages/{path}", headers={"User-Agent": _USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        _fetch_status[path] = "ok"
        return data
    except urllib.error.HTTPError as e:
        _fetch_status[path] = f"http {e.code}"
    except (urllib.error.URLError, TimeoutError, OSError):
        _fetch_status[path] = "network"
    except ValueError:
        _fetch_status[path] = "bad data"
    return None


def _fetch_page_data(path: str) -> dict | None:
    """EDHREC's data for a page path like "commanders/edgar-markov" or
    "commanders/edgar-markov/vampires" -- the dict the website used to embed as
    props.pageProps.data (cardlists in container.json_dict, tag_counts,
    planeswalker/creature/basic/nonbasic averages, panels.mana_curve). The site
    has since dropped that embedded blob (its pages carry no __NEXT_DATA__ any
    more, so every commander not already cached came back empty), but the same
    data is served as JSON at json.edhrec.com/pages/<path>.json, which is tried
    first; the old page scrape stays as a fallback."""
    page = _fetch_json_page(f"{path}.json")
    if page and ((page.get("container") or {}).get("json_dict") or {}).get("cardlists") is not None:
        return page
    data = _fetch_next_data(f"https://edhrec.com/{path}")
    try:
        return data["props"]["pageProps"]["data"]
    except (KeyError, TypeError):
        return None


# The parsed cache, kept in memory and re-read only when the file changed. It is tens of megabytes, and a single commander
# lookup reads it several times -- parsing it every time cost more than everything else a commander rating does.
_mem_lock = threading.Lock()
_mem: dict = {"sig": None, "data": None}


def _file_sig() -> tuple | None:
    try:
        st = os.stat(CACHE_PATH)
    except OSError:
        return None
    return (CACHE_PATH, st.st_mtime_ns, st.st_size)


def _load_cache() -> dict:
    sig = _file_sig()
    if sig is None:
        return {}
    with _mem_lock:
        if _mem["sig"] == sig:
            return _mem["data"]
    try:
        with open(CACHE_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    with _mem_lock:
        _mem.update(sig=sig, data=data)
    return data


# Serializes cache writes. Several deck-type pages are fetched in parallel
# (see commander_theme_page), and a shared ".tmp" file plus a load-modify-save
# cycle per thread both lose: one thread renames the temp file out from under
# another, and each save overwrites entries the others just added.
_cache_write_lock = threading.RLock()


def _save_cache(cache: dict) -> None:
    with _cache_write_lock:
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        tmp = f"{CACHE_PATH}.{os.getpid()}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f)
        os.replace(tmp, CACHE_PATH)
        with _mem_lock:   # what was just written is what is on disk: keep it, so the next read does not parse it again
            _mem.update(sig=_file_sig(), data=cache)


try:
    import fcntl
except ImportError:      # Windows
    fcntl = None
    try:
        import msvcrt
    except ImportError:
        msvcrt = None


@contextlib.contextmanager
def _cache_lock():
    """One writer of the cache file at a time, across threads AND processes. The fastest-deck search's worker processes fill
    this file as well, and a thread lock alone let one of them write back an older copy over a fresh refresh of the rankings."""
    with _cache_write_lock:
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        with open(CACHE_PATH + ".lock", "a+b") as held:
            if fcntl is not None:
                fcntl.flock(held, fcntl.LOCK_EX)
            elif msvcrt is not None:
                while True:
                    try:
                        held.seek(0)
                        msvcrt.locking(held.fileno(), msvcrt.LK_LOCK, 1)   # waits ten seconds, then raises: ask again
                        break
                    except OSError:
                        continue
            try:
                yield
            finally:
                if fcntl is not None:
                    fcntl.flock(held, fcntl.LOCK_UN)
                elif msvcrt is not None:
                    held.seek(0)
                    msvcrt.locking(held.fileno(), msvcrt.LK_UNLCK, 1)


def _update_cache(change) -> None:
    """Applies `change(cache)` to the newest copy of the cache and saves it: nothing another writer stored is lost."""
    with _cache_lock():
        cache = _load_cache()      # read again inside the lock: the file is the newest copy whenever it has changed
        change(cache)
        _save_cache(cache)


def _store_cache_entry(section: str, key: str, entry: dict) -> None:
    """Adds one entry to the on-disk cache, re-reading the file under the lock
    so concurrent writers don't clobber each other's entries."""
    _update_cache(lambda cache: cache.setdefault(section, {}).__setitem__(key, entry))


def _cardviews_to_entries(cardviews: list[dict]) -> list[dict]:
    return [
        {"name": c.get("name", ""), "slug": c.get("slug", ""), "rank": c.get("rank"), "num_decks": c.get("num_decks")}
        for c in cardviews
    ]


def _fetch_full_top_list(window: str) -> list[dict] | None:
    """Follows EDHREC's own "more" pagination chain from the main
    /commanders[/month|/week] page all the way to the end (a page with
    "more": null), collecting every page's cardviews. Measured live: each
    JSON page is ~30KB and takes well under 200ms including _PAGE_DELAY;
    a full chain (45-68 pages) finishes in a few seconds. Best-effort
    partial results -- if the first page fails, returns None; if a later
    page fails, returns whatever pages were already collected rather than
    discarding all of it."""
    suffix = WINDOWS[window]
    data = _fetch_page_data(_JSON_WINDOW_PATHS[window]) or _fetch_page_data(f"commanders{suffix}")
    if not data:
        return None
    try:
        cardlist = data["container"]["json_dict"]["cardlists"][0]
    except (KeyError, IndexError, TypeError):
        return None
    entries = _cardviews_to_entries(cardlist.get("cardviews") or [])
    more = cardlist.get("more")
    pages = 1
    while more and pages < _MAX_PAGES:
        time.sleep(_PAGE_DELAY)
        page = _fetch_json_page(more)
        if page is None:
            break  # network hiccup mid-chain -- keep what we already have
        entries.extend(_cardviews_to_entries(page.get("cardviews") or []))
        more = page.get("more")
        pages += 1
    return entries


def _refresh_window_in_background(window: str) -> None:
    def run():
        try:
            entries = _fetch_full_top_list(window)
            if entries is None:
                # best-effort -- leave whatever (possibly stale, possibly absent) cache entry there was,
                # but remember that it failed so the UI can say so
                path = _JSON_WINDOW_PATHS[window] + ".json"
                _refresh_failures[window] = {"at": time.time(), "reason": _problem_text([_fetch_status.get(_JSON_WINDOW_PATHS[window] + ".json", "")])}
                return
            _refresh_failures.pop(window, None)
            _update_cache(lambda cache: cache.setdefault("top", {}).__setitem__(window, {"fetched_at": time.time(), "cards": entries}))
        finally:
            with _refresh_lock:
                _refreshing.discard(window)
    threading.Thread(target=run, daemon=True).start()


def ensure_top_lists_async(cache: dict | None = None) -> dict:
    """Non-blocking: bootstraps any of the 3 windows that have NEVER been
    fetched at all (a cold start -- e.g. this is the very first time the
    Commander filter has ever been opened) in a background thread, then
    immediately returns the cache as it currently stands. Deliberately does
    NOT refresh a window just because it's old -- see the module docstring
    and _MIN_MANUAL_REFRESH_INTERVAL: once bootstrapped, a window only
    updates again when refresh_all() is explicitly called (the UI's refresh
    icon). Callers serving a live web request should always use this,
    never the blocking fetch directly, and re-poll shortly after to pick up
    the finished background result."""
    if cache is None:
        cache = _load_cache()
    with _refresh_lock:
        for window in WINDOWS:
            if window in cache.get("top", {}) or window in _refreshing:
                continue
            _refreshing.add(window)
            _refresh_window_in_background(window)
    return cache


def is_refreshing() -> bool:
    with _refresh_lock:
        return bool(_refreshing)


def top_list_status(cache: dict | None = None) -> dict:
    """{"refreshing": bool, "windows": {window: {"fetched_at": float|None,
    "count": int}}} -- backs the UI's "last updated" display and refresh
    button state."""
    if cache is None:
        cache = _load_cache()
    windows = {}
    for window in WINDOWS:
        entry = cache.get("top", {}).get(window)
        windows[window] = {
            "fetched_at": entry.get("fetched_at") if entry else None,
            "count": len(entry.get("cards", [])) if entry else 0,
            "failed_at": (_refresh_failures.get(window) or {}).get("at"),
            "failed_reason": (_refresh_failures.get(window) or {}).get("reason"),
        }
    return {"refreshing": is_refreshing(), "windows": windows}


def refresh_all() -> dict:
    """Manual refresh -- the UI's refresh icon calls this. Kicks off a
    background refresh of all 3 windows (skipping any already mid-refresh)
    regardless of how old they are, EXCEPT throttled by
    _MIN_MANUAL_REFRESH_INTERVAL since the last manual refresh, persisted
    in the cache file itself so the cooldown survives an app restart, not
    just an in-memory guard a restart would reset. Returns {"started":
    bool, "retry_after_seconds": int|None} -- retry_after_seconds is only
    set when throttled."""
    now = time.time()
    with _cache_lock():
        cache = _load_cache()
        elapsed = now - cache.get("last_manual_refresh_at", 0)
        if elapsed < _MIN_MANUAL_REFRESH_INTERVAL:
            return {"started": False, "retry_after_seconds": round(_MIN_MANUAL_REFRESH_INTERVAL - elapsed)}
        cache["last_manual_refresh_at"] = now
        _save_cache(cache)
    with _refresh_lock:
        for window in WINDOWS:
            if window in _refreshing:
                continue
            _refreshing.add(window)
            _refresh_window_in_background(window)
    return {"started": True, "retry_after_seconds": None}


def _build_name_index(cache: dict) -> dict[str, dict[str, dict]]:
    """{window: {normalized_name: card}} -- built once per bulk lookup so
    looking up N commanders is O(N + total ranked entries) instead of
    O(N x total ranked entries) from a fresh linear scan per name (the
    full ranking chain is thousands of entries per window, not a Top 100
    anymore)."""
    index: dict[str, dict[str, dict]] = {}
    for window, entry in cache.get("top", {}).items():
        index[window] = {c["name"].strip().lower(): c for c in entry.get("cards", [])}
    return index


def commander_popularity(name: str, cache: dict | None = None, index: dict[str, dict[str, dict]] | None = None) -> dict | None:
    """Returns {"num_decks": int, "slug": str, "url": str, "rank": {window:
    int, ...}} for one commander -- `rank`/`num_decks` cover every window
    this card actually appears in (played at least once as a commander in
    that window; with the full ranking chain this is now most real
    commanders, not just a Top 100). None if the card doesn't appear in any
    cached window at all (never raises).

    `index`, if given (see _build_name_index), is used instead of scanning
    `cache` fresh -- a caller doing many lookups (bulk_commander_popularity)
    should always pass one; a single ad-hoc lookup can omit both and this
    builds a throwaway index from a freshly-loaded cache."""
    if index is None:
        if cache is None:
            cache = _load_cache()
        index = _build_name_index(cache)
    nm = name.strip().lower()
    # A double-faced card is stored by its full name ("Sephiroth, Fabled SOLDIER
    # // Sephiroth, One-Winged Angel") but EDHREC ranks it under just one face
    # ("Sephiroth, Fabled SOLDIER", #24) -- try the full name, then each face.
    variants = [nm] + [part.strip() for part in nm.split("//") if part.strip()] if "//" in nm else [nm]
    ranks: dict[str, int] = {}
    slug = None
    num_decks = None
    for window, by_name in index.items():
        c = next((by_name[v] for v in variants if v in by_name), None)
        if c:
            ranks[window] = c["rank"]
            slug = slug or c["slug"]
            if num_decks is None:
                num_decks = c["num_decks"]
    if not ranks:
        return None
    return {
        "num_decks": num_decks,
        "slug": slug,
        "url": f"https://edhrec.com/commanders/{slug}" if slug else None,
        "rank": ranks,
    }


def bulk_commander_popularity(names: list[str]) -> dict[str, dict]:
    """Looks up popularity for many commanders against the cached full
    rankings -- a pure in-memory operation once the daily cache is warm, no
    per-name network calls at all (unlike the old Top-100-only version,
    the full ranking chain means there's no per-card fallback fetch left to
    do: a card missing from every window's full list genuinely hasn't been
    played as a commander at all in any of them). Also kicks off a
    background refresh of anything stale via ensure_top_lists_async, so a
    cold cache fills itself in for the next call rather than staying empty
    forever."""
    cache = ensure_top_lists_async()
    index = _build_name_index(cache)
    results: dict[str, dict] = {}
    for name in names:
        popularity = commander_popularity(name, index=index)
        if popularity is not None:
            results[name] = popularity
    return results


def _slugify(name: str) -> str:
    """Best-effort fallback slug guess, used only when a commander doesn't
    show up anywhere in the cached rankings (so commander_synergy_cards has
    no real slug to reuse from commander_popularity) -- reverse-engineered
    from real slugs on the live site: lowercase, apostrophes dropped
    outright, every other run of non-alphanumeric characters collapsed to
    one hyphen. See commander_popularity's docstring for confirmed
    examples (DFCs, in-name hyphens, etc.)."""
    s = name.lower().replace("'", "")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


_SYNERGY_CACHE_MAX_AGE = 90 * 24 * 3600  # commander synergy data drifts slowly -- 90 days is plenty


def commander_synergy_cards(commander_name: str) -> dict[str, dict]:
    """Real, per-commander card synergy data straight from that commander's
    own EDHREC page -- {normalized_card_name: {"name", "synergy" (float,
    roughly -1..1, how over/under-represented this card is in decks with
    this commander versus the overall population), "num_decks"}}. This is
    the actual free, non-AI alternative to an LLM's guess at "what goes
    well with this commander": a statistical signal computed by EDHREC from
    tens of thousands of real decklists, not a generic Oracle-Tag category
    match and not a model's reasoning. Confirmed live for Sauron, the Dark
    Lord: Call of the Ring at 0.70 synergy (in 30,733 of 39,251 decks
    running that commander), a real, specific number no generic tag could
    produce.

    Combines every cardlist on the commander's page (High Synergy Cards,
    Top Cards, and every type-category breakdown -- Creatures, Instants,
    etc., confirmed live to run up to 50 cards deep each) rather than just
    the curated top-10 "High Synergy" list, since most owned collections
    won't contain those exact top picks -- the full category lists are
    what actually let this catch real overlap with what a player owns.
    Deduped by name, keeping the highest synergy score seen if a card
    appears in more than one list (it commonly does, e.g. in both a
    category list and "Top Cards").

    Cached indefinitely per commander once fetched (synergy data drifts
    slowly -- new sets shift it gradually, not day to day) -- best-effort,
    returns {} on any failure rather than raising, same as the rest of
    this module. Does not participate in the Top-100/full-ranking refresh
    machinery above; a commander not yet cached is fetched synchronously
    on first use (typically under a second for one page)."""
    nm = commander_name.strip().lower()
    cache = _load_cache()
    synergy_cache = cache.setdefault("synergy", {})
    cached = synergy_cache.get(nm)
    now = time.time()
    # An entry written before themes were stored ("themes" missing) is
    # treated as stale so commander_profile() can get them -- one extra page
    # fetch per commander, once.
    if cached and "themes" in cached and now - cached.get("fetched_at", 0) < _SYNERGY_CACHE_MAX_AGE:
        return cached.get("cards") or {}

    # Reuse a real slug from the cached rankings when this commander is in
    # them (nearly always, for anything actually played) rather than
    # guessing -- only fall back to _slugify for a commander so obscure or
    # new it doesn't show up in any of the 3 full ranking chains yet.
    popularity = commander_popularity(commander_name)
    candidates = [popularity["slug"]] if popularity and popularity.get("slug") else []
    if " // " in commander_name:
        candidates.append(_slugify(commander_name.split(" // ")[0]))
    candidates.append(_slugify(commander_name))

    cards: dict[str, dict] = {}
    themes: list[dict] = []
    avg_planeswalkers = None
    found = False
    for slug in candidates:
        page_data = _fetch_page_data(f"commanders/{slug}")
        if not page_data:
            continue
        try:
            cardlists = page_data["container"]["json_dict"]["cardlists"]
        except (KeyError, TypeError):
            continue
        found = True
        # EDHREC's own labels for what players build this commander as
        # (e.g. Cloud, Ex-SOLDIER: Equipment 3108, Voltron 1800 decks),
        # most-played first, and the average number of planeswalkers in
        # those decks (Cloud 0, Atraxa 5).
        themes = [
            {"slug": t.get("slug"), "value": t.get("value"), "count": t.get("count")}
            for t in (page_data.get("tag_counts") or []) if t.get("slug")
        ]
        pw = page_data.get("planeswalker")
        avg_planeswalkers = pw if isinstance(pw, (int, float)) else None
        for cl in cardlists:
            for c in cl.get("cardviews") or []:
                card_name = c.get("name") or ""
                card_nm = normalize_name(card_name)
                synergy = c.get("synergy")
                if not card_nm or synergy is None:
                    continue
                existing = cards.get(card_nm)
                if existing is None or synergy > existing["synergy"]:
                    cards[card_nm] = {"name": card_name, "synergy": synergy, "num_decks": c.get("num_decks")}
        break  # first slug that actually resolves to a real page wins

    if found:
        _store_cache_entry("synergy", nm, {"fetched_at": now, "cards": cards, "themes": themes, "avg_planeswalkers": avg_planeswalkers})
        return cards
    # Fetch failed (offline, rate-limited): keep serving an older cached
    # copy rather than dropping to nothing.
    return (cached or {}).get("cards") or cards


def commander_profile(commander_name: str) -> dict:
    """What EDHREC says this commander is played as: {"themes": [{"slug",
    "value", "count"}, ...] most-played first, "avg_planeswalkers": float or
    None}. Shares commander_synergy_cards's cache (and fetch). Empty values
    when EDHREC has nothing for the commander."""
    commander_synergy_cards(commander_name)
    entry = _load_cache().get("synergy", {}).get(commander_name.strip().lower()) or {}
    return {"themes": entry.get("themes") or [], "avg_planeswalkers": entry.get("avg_planeswalkers")}


def theme_shares(themes: list[dict]) -> list[dict]:
    """How popular each of a commander's deck types is, as a share of all its TAGS (not of all its decks): most decks
    carry no tag, so a share of decks reads tiny and says little about which way people build it. One entry per theme,
    in order: {"share": percent, "share_label": "33%" / "<1%", "share_title": "3,441 decks tagged this way (10,319 tags
    on this commander in all)"}. `themes` must be the whole list, or the shares are of the wrong total."""
    total = sum(t.get("count") or 0 for t in themes)
    out = []
    for t in themes:
        count = t.get("count") or 0
        share = 100 * count / total if total else 0
        out.append({"share": round(share, 1), "share_label": "<1%" if share < 1 else f"{round(share)}%",
                    "share_title": f"{count:,} decks tagged this way ({total:,} tags on this commander in all)"})
    return out


def _feed_healthy() -> bool:
    """Whether EDHREC's JSON feed answers at all (a page that certainly exists),
    to tell "this commander has no page" apart from "the feed is blocked/changed"."""
    return _fetch_json_page("commanders/year.json") is not None


def _problem_text(statuses: list[str]) -> str:
    if any(st == "network" for st in statuses):
        return "Couldn't reach EDHREC (network problem)"
    codes = [st for st in statuses if st.startswith("http ")]
    if codes:
        # EDHREC's feed answers 403 (not 404) for a page that doesn't exist, so a refusal only
        # means "blocked / site changed" when a page that certainly exists is refused too.
        if codes[0] in ("http 403", "http 404") and _feed_healthy():
            return "EDHREC has no page for this commander (it may be too new or have too few decks)"
        return f"EDHREC refused the request ({codes[0]}) -- the site may have changed or be blocking requests"
    if any(st == "bad data" for st in statuses):
        return "EDHREC returned data in a format this app doesn't understand -- the site may have changed"
    return "EDHREC data isn't available for this commander right now"


def commander_data_problem(commander_name: str) -> str | None:
    """None when EDHREC data for this commander is in hand; otherwise a short,
    human-readable reason it is missing (offline, no page for it, blocked, or the
    site's format changed), from how the last fetches went. Builds still work
    without it -- they use the collection only -- but the player should be told."""
    entry = _load_cache().get("synergy", {}).get(commander_name.strip().lower()) or {}
    if entry.get("cards"):
        return None
    pop = commander_popularity(commander_name)
    slugs = ([pop["slug"]] if pop and pop.get("slug") else []) + [_slugify(commander_name)]
    statuses = [_fetch_status.get(f"commanders/{sl}.json", "") for sl in slugs]
    return _problem_text([st for st in statuses if st and st != "ok"])


def _cards_from_cardlists(cardlists: list[dict]) -> dict[str, dict]:
    """{normalized_card_name: {"name", "synergy", "num_decks"}} from an EDHREC
    page's cardlists, deduped keeping the highest synergy seen (same shape and
    rule commander_synergy_cards has always used)."""
    cards: dict[str, dict] = {}
    for cl in cardlists:
        for c in cl.get("cardviews") or []:
            card_name = c.get("name") or ""
            card_nm = normalize_name(card_name)
            synergy = c.get("synergy")
            if not card_nm or synergy is None:
                continue
            existing = cards.get(card_nm)
            if existing is None or synergy > existing["synergy"]:
                cards[card_nm] = {"name": card_name, "synergy": synergy, "num_decks": c.get("num_decks")}
    return cards


def commander_theme_page(commander_name: str, theme_slug: str) -> dict:
    """One of the deck types EDHREC lists for a commander (its "tags":
    Nekusar -> wheels, group-slug, ...), straight from
    edhrec.com/commanders/<commander>/<theme>: {"cards": {normalized_name:
    {"name", "synergy", "num_decks"}}, "avg_planeswalkers", "avg_creatures",
    "num_decks"} -- the same card-list shape as commander_synergy_cards but
    scored against ONLY the decks built that way. The commander's general
    page blends every deck type (Atraxa: the Planeswalkers build shares just
    3 of its top 25 cards with the general page, and averages 18
    planeswalkers to Infect's 2), so recommending from it mixes plans.
    Cached per (commander, theme) like the general page; {} on any failure."""
    nm = commander_name.strip().lower()
    key = f"{nm}|{theme_slug}"
    cache = _load_cache()
    theme_cache = cache.setdefault("theme_synergy", {})
    cached = theme_cache.get(key)
    now = time.time()
    # Entries cached before the basic/nonbasic averages were stored are
    # refetched once.
    if cached and "avg_nonbasic" in cached and "mana_curve" in cached and now - cached.get("fetched_at", 0) < _SYNERGY_CACHE_MAX_AGE:
        return cached

    popularity = commander_popularity(commander_name)
    candidates = [popularity["slug"]] if popularity and popularity.get("slug") else []
    if " // " in commander_name:
        candidates.append(_slugify(commander_name.split(" // ")[0]))
    candidates.append(_slugify(commander_name))

    for slug in candidates:
        page = _fetch_page_data(f"commanders/{slug}/{theme_slug}")
        if not page:
            continue
        try:
            cardlists = page["container"]["json_dict"]["cardlists"]
            num_decks = page["container"]["json_dict"]["card"].get("num_decks")
        except (KeyError, TypeError):
            continue
        pw, cre = page.get("planeswalker"), page.get("creature")
        entry = {
            "fetched_at": now,
            "cards": _cards_from_cardlists(cardlists),
            "avg_planeswalkers": pw if isinstance(pw, (int, float)) else None,
            "avg_creatures": cre if isinstance(cre, (int, float)) else None,
            # Average land split in real decks of this build (Krenko: 29 basic /
            # 5 nonbasic; Cloud: 11 / 24) -- how many nonbasic lands to run.
            "avg_basic": page.get("basic") if isinstance(page.get("basic"), (int, float)) else None,
            "avg_nonbasic": page.get("nonbasic") if isinstance(page.get("nonbasic"), (int, float)) else None,
            # Average mana curve of real decks of this build: {"1": 9, "2": 21, ...}
            # = cards at each mana value in the average deck's nonland cards.
            "mana_curve": (page.get("panels") or {}).get("mana_curve") or {},
            "num_decks": num_decks,
        }
        _store_cache_entry("theme_synergy", key, entry)
        return entry
    return cached or {}
