"""Collection health: do you own enough variety to build a range of Commander decks?

A read-only summary on top of two things the app already has: the per-commander ratings the Deck Builder keeps
(data/commander_scores.json: how much of EDHREC's deck for that commander your collection can fill, and how many of its
signature cards you own) and the roles-by-color counts from collection_insights. It reads them and changes nothing.

Four parts, each 0-100, blended into one headline number (a fifth, "decks you could build at once", is worked out on request by
pack_decks below and kept apart from the score, since it takes minutes):

  reach     how many of your commanders could be built to a decent standard ("viable")
  colors    how many of the 32 color combinations have at least one viable commander
  spread    how many different plans (EDHREC's deck types: tokens, aristocrats, spellslinger...) those commanders cover
  roles     whether the colors a viable commander plays have enough ramp, card draw and interaction to fill a deck

Everything here is about commanders you own: the ratings only exist for those. The thresholds are plain constants below so
what counts as "viable" is one edit away.
"""

from __future__ import annotations

from collections import Counter

from .brewlist_core import normalize_name

COLOR_ORDER = "WUBRG"

# A commander is "viable" when your collection fills at least this much of its EDHREC deck with cards that deck really plays
# (the median commander scores about 77, so this is a bar, not a formality) and you own at least this share of its 40
# strongest synergy cards (the median is about a quarter).
VIABLE_PCT = 75
VIABLE_CORE = 0.25

# What counts as "full marks" for each part.
REACH_FULL = 40     # viable commanders
SPREAD_FULL = 15    # different deck types among them
# Cards of one role a deck wants from the colors it plays (single-color cards of its colors, plus colorless ones).
ROLE_TARGETS = {"Ramp": 10, "Card draw": 10, "Interaction": 10}
_INTERACTION_ROWS = ("Spot removal", "Board wipes", "Counterspells")

WEIGHTS = {"reach": 0.30, "colors": 0.25, "spread": 0.20, "roles": 0.25}
GRADES = [(85, "Excellent"), (70, "Strong"), (55, "Solid"), (40, "Patchy"), (0, "Thin")]

_GUILDS = {
    "": "Colorless", "W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green",
    "WU": "Azorius", "UB": "Dimir", "BR": "Rakdos", "RG": "Gruul", "WG": "Selesnya",
    "WB": "Orzhov", "UR": "Izzet", "BG": "Golgari", "WR": "Boros", "UG": "Simic",
    "WUB": "Esper", "UBR": "Grixis", "BRG": "Jund", "WRG": "Naya", "WUG": "Bant",
    "WBG": "Abzan", "WUR": "Jeskai", "UBG": "Sultai", "WBR": "Mardu", "URG": "Temur",
    "WUBR": "Yore-Tiller", "UBRG": "Glint-Eye", "WBRG": "Dune-Brood", "WURG": "Ink-Treader", "WUBG": "Witch-Maw",
    "WUBRG": "Five-color",
}


def _combos() -> list[str]:
    out = []
    for mask in range(32):
        out.append("".join(c for i, c in enumerate(COLOR_ORDER) if mask >> i & 1))
    return sorted(out, key=lambda s: (len(s), [COLOR_ORDER.index(c) for c in s]))


def _grade(score: float) -> str:
    return next(label for floor, label in GRADES if score >= floor)


def _rated_commanders(scores: dict, gameplay: dict) -> tuple[list[dict], int]:
    """Every commander with a usable rating, and how many were rated but had no EDHREC data (those say nothing either way)."""
    out, no_data = [], 0
    for key, s in (scores or {}).items():
        if not isinstance(s, dict) or "pct" not in s:
            no_data += 1
            continue
        g = gameplay.get(key)
        if not g:
            continue
        ci = "".join(c for c in COLOR_ORDER if c in (g.get("color_identity") or []))
        total = s.get("core_total") or 0
        core_share = (s.get("core_owned") or 0) / total if total else 1.0
        out.append({"name": g["name"], "ci": ci, "pct": s["pct"], "core_owned": s.get("core_owned") or 0, "core_total": total,
                    "core_share": core_share, "deck_type": s.get("deck_type"), "id": g.get("scryfall_id"), "layout": g.get("layout")})
    return out, no_data


def _is_viable(c: dict) -> bool:
    return c["pct"] >= VIABLE_PCT and c["core_share"] >= VIABLE_CORE


def _shortfall(c: dict) -> float:
    """How far a commander is from viable (0 = viable): the two gaps, each as a share of its bar."""
    return max(0.0, VIABLE_PCT - c["pct"]) / VIABLE_PCT + max(0.0, VIABLE_CORE - c["core_share"]) / VIABLE_CORE


def owned_in_colors(scores: dict, gameplay: dict, ci: str) -> list[dict]:
    """Your rated commanders with exactly this color identity: the viable ones first, best filled first, then the rest, closest
    first. The same ratings as the grid, so the counts agree."""
    rated, _ = _rated_commanders(scores, gameplay)
    here = [dict(c, viable=_is_viable(c)) for c in rated if c["ci"] == ci]
    return sorted(here, key=lambda c: (not c["viable"], -c["pct"] if c["viable"] else _shortfall(c), c["name"]))


def _role_counts(insights: dict) -> dict[str, dict[str, int]]:
    """{"Ramp": {"W": n, ..., "C": n}, "Card draw": ..., "Interaction": ...}: the single-color and colorless cards you own."""
    rows = {r["role"]: r["cells"] for r in (insights.get("roles") or {}).get("rows", [])}
    out: dict[str, dict[str, int]] = {}
    for role, src in (("Ramp", ("Ramp",)), ("Card draw", ("Card draw",)), ("Interaction", _INTERACTION_ROWS)):
        out[role] = {c: sum((rows.get(r) or {}).get(c, {}).get("n", 0) for r in src) for c in (*COLOR_ORDER, "C")}
    return out


def _available(ci: str, role_n: dict[str, int]) -> int:
    return role_n["C"] + sum(role_n[c] for c in ci)


def compute_health(insights: dict, scores: dict, gameplay: dict) -> dict:
    """`insights` is collection_insights' result (for the roles), `scores` the commander ratings, `gameplay` the card database."""
    rated, no_data = _rated_commanders(scores, gameplay)
    viable = [c for c in rated if _is_viable(c)]
    result: dict = {"rated": len(rated), "no_data": no_data, "viable": len(viable),
                    "thresholds": {"pct": VIABLE_PCT, "core": int(VIABLE_CORE * 100)}}
    if not rated:
        return result

    # ---- reach -----------------------------------------------------------------------------------------------
    reach = min(1.0, len(viable) / REACH_FULL)

    # ---- colors: the 32 combinations ---------------------------------------------------------------------------
    by_ci_viable: dict[str, list[dict]] = {}
    by_ci_all: dict[str, list[dict]] = {}
    for c in rated:
        by_ci_all.setdefault(c["ci"], []).append(c)
        if _is_viable(c):
            by_ci_viable.setdefault(c["ci"], []).append(c)
    combos = []
    for ci in _combos():
        v = sorted(by_ci_viable.get(ci, []), key=lambda c: (-c["pct"], c["name"]))
        a = sorted(by_ci_all.get(ci, []), key=lambda c: (_shortfall(c), c["name"]))
        closest = next((c for c in a if not _is_viable(c)), None) if not v else None
        combos.append({"ci": ci, "label": _GUILDS.get(ci, ci), "viable": len(v), "owned": len(a),
                       "top": [{"name": c["name"], "id": c["id"], "pct": c["pct"]} for c in v[:5]],
                       "closest": ({"name": closest["name"], "id": closest["id"], "pct": closest["pct"],
                                    "core_owned": closest["core_owned"], "core_total": closest["core_total"],
                                    "gap": _shortfall(closest)} if closest else None)})
    covered = sum(1 for c in combos if c["viable"])
    colors = covered / len(combos)

    # ---- spread: deck types among the viable commanders ---------------------------------------------------------
    types = Counter(c["deck_type"] for c in viable if c["deck_type"])
    spread = min(1.0, len(types) / SPREAD_FULL)
    archetypes = [{"name": n, "count": k} for n, k in sorted(types.items(), key=lambda kv: (-kv[1], kv[0]))]

    # ---- roles --------------------------------------------------------------------------------------------------
    role_n = _role_counts(insights)
    floors = []
    by_ci_floor: dict[str, list[float]] = {}
    for c in viable:
        worst = min(min(1.0, _available(c["ci"], role_n[r]) / t) for r, t in ROLE_TARGETS.items())
        floors.append(worst)
        by_ci_floor.setdefault(c["ci"], []).append(worst)
    roles = (sum(floors) / len(floors)) if floors else 0.0
    # The weakest single spots: each color a viable commander plays, and each role in it.
    played = sorted({c for ci in by_ci_viable for c in ci})
    weak = []
    for col in (played if played else list(COLOR_ORDER)):
        for r, t in ROLE_TARGETS.items():
            have_color, have_colorless = role_n[r][col], role_n[r]["C"]
            weak.append({"color": col, "role": r, "have": have_color + have_colorless, "colorless": have_colorless,
                         "target": t, "ratio": (have_color + have_colorless) / t})
    weak.sort(key=lambda w: (w["ratio"], w["color"], w["role"]))
    weakest = [w for w in weak if w["ratio"] < 1][:4]

    parts = {"reach": reach, "colors": colors, "spread": spread, "roles": roles}
    headline = round(100 * sum(WEIGHTS[k] * v for k, v in parts.items()))

    # ---- what would help most -----------------------------------------------------------------------------------
    tips = []
    near = [c for c in combos if not c["viable"] and c["closest"]]
    near.sort(key=lambda c: (c["closest"]["gap"], c["ci"]))
    for c in near[:3]:
        cl = c["closest"]
        tips.append({"kind": "color", "text": f"{c['label'] or 'Colorless'} ({''.join(c['ci']) or 'C'}) has no viable commander yet. "
                     f"Closest is {cl['name']}: {cl['pct']}% filled, {cl['core_owned']} of {cl['core_total']} signature cards owned."})
    for w in weakest[:2]:
        tips.append({"kind": "role", "text": f"{_GUILDS[w['color']]} {w['role'].lower()}: {w['have']} usable card{'' if w['have'] == 1 else 's'} "
                     f"({w['colorless']} of them colorless) against about {w['target']} a deck wants."})

    result.update({
        "score": headline, "grade": _grade(headline),
        "parts": {
            "reach": {"score": round(100 * reach), "viable": len(viable), "full": REACH_FULL, "rated": len(rated)},
            "colors": {"score": round(100 * colors), "covered": covered, "total": len(combos)},
            "spread": {"score": round(100 * spread), "types": len(types), "full": SPREAD_FULL},
            "roles": {"score": round(100 * roles), "targets": ROLE_TARGETS},
        },
        "weights": WEIGHTS, "combos": combos, "archetypes": archetypes, "weakest": weakest, "tips": tips,
        "role_counts": role_n,
    })
    return result


# ---- decks you could build at the same time ---------------------------------------------------------------------
PACK_MAX_DECKS = 60         # stop counting here (the answer is then "at least")


def viable_in_order(scores: dict, gameplay: dict) -> list[dict]:
    """Viable commanders, best first: the order pack_decks tries them in."""
    rated, _ = _rated_commanders(scores, gameplay)
    return sorted((c for c in rated if _is_viable(c)), key=lambda c: (-c["pct"], -c["core_share"], c["name"]))


def _score_is_viable(s: dict) -> bool:
    if not isinstance(s, dict) or "pct" not in s:
        return False
    total = s.get("core_total") or 0
    share = (s.get("core_owned") or 0) / total if total else 1.0
    return s["pct"] >= VIABLE_PCT and share >= VIABLE_CORE


def pack_decks(candidates: list[dict], rows_by_name: dict, owned_view: list[dict], score_fn, on_progress=None) -> dict:
    """How many of the viable commanders can be built at the same time, no two decks sharing a card you own only once.

    Goes through `candidates` best first. Each one is built from what is left after the decks accepted so far: score_fn(row, view)
    -> (score, names), where `view` is the owned cards minus those already used, `score` is the commander rating for that build and
    `names` the normalized names of the owned non-basic cards it used. A deck that still reads as viable is kept and its cards are
    set aside (one copy each; a card you own twice can go in two decks). Basic lands are never used up. Best-first is not the
    arrangement that fits the most decks, so the count is a floor.
    Returns {"decks": [...], "tried": n, "candidates": n, "stopped": "all" | "cap"}."""
    used: dict[str, int] = {}
    decks: list[dict] = []
    tried = 0
    stopped = "all"
    for i, cand in enumerate(candidates):
        if len(decks) >= PACK_MAX_DECKS:
            stopped = "cap"
            break
        if on_progress:
            on_progress(i, len(candidates), len(decks), cand["name"])
        key = normalize_name(cand["name"])
        row = rows_by_name.get(key)
        if row is None or (row.get("quantity") or 1) - used.get(key, 0) <= 0:
            continue  # not owned as a commander, or an earlier deck already uses its only copy
        view = []
        for r in owned_view:
            u = used.get(normalize_name(r["name"]), 0)
            if not u:
                view.append(r)
            elif (r.get("quantity") or 1) - u > 0:
                view.append(dict(r, quantity=(r.get("quantity") or 1) - u))
        score, names = score_fn(row, view)
        tried += 1
        if not _score_is_viable(score):
            continue
        used[key] = used.get(key, 0) + 1
        for n in names:
            used[n] = used.get(n, 0) + 1
        decks.append({"name": cand["name"], "id": cand.get("id"), "ci": cand["ci"], "pct": score["pct"], "core_owned": score.get("core_owned", 0),
                      "core_total": score.get("core_total", 0), "deck_type": score.get("deck_type")})
    return {"decks": decks, "tried": tried, "candidates": len(candidates), "stopped": stopped}


# ---- cheap fixes for the thinnest role-and-color spots ----------------------------------------------------------
CHEAP_MAX = 3.0          # dollars: what counts as cheap (the cheapest nonfoil among the stores picked on the Decks page)
FIX_MAX_RANK = 10000     # EDHREC popularity rank: popular enough that people really play it
FIX_COLOR_PICKS = 4      # cards of the color itself shown per spot
FIX_ANY_PICKS = 2        # colorless cards (they fit any deck) shown per spot
_FIX_ROLES = {"Ramp": ("Ramp",), "Card draw": ("Card draw",), "Interaction": ("Spot removal", "Board wipes", "Counterspells")}


def cheap_fixes(weakest: list[dict], missing_for) -> list[dict]:
    """For each thin spot (from compute_health's "weakest"), the cheapest popular cards you do not own that fill it.
    `missing_for(key)` is collection_insights.missing_for: the most popular cards of a role and color you do not own, with prices.
    Colored picks come first, then a couple of colorless ones; each spot shows at most FIX_COLOR_PICKS + FIX_ANY_PICKS cards."""
    out = []
    for w in weakest or []:
        def pick(color: str, limit: int, any_color: bool) -> list[dict]:
            seen, cards = set(), []
            for role in _FIX_ROLES.get(w["role"], ()):
                if role == "Counterspells" and color != "U":
                    continue  # counterspells are a blue job
                for c in missing_for(f"role:{role}:{color}") or []:
                    rank = c.get("rank")
                    if c.get("price") is None or c["price"] > CHEAP_MAX or rank is None or rank > FIX_MAX_RANK or c["name"] in seen:
                        continue
                    seen.add(c["name"])
                    cards.append(dict(c, any=any_color))
            cards.sort(key=lambda c: c["rank"])
            return cards[:limit]
        cards = pick(w["color"], FIX_COLOR_PICKS, False) + pick("C", FIX_ANY_PICKS, True)
        cards.sort(key=lambda c: c["rank"])
        out.append({"color": w["color"], "role": w["role"], "have": w["have"], "target": w["target"],
                    "need": max(1, w["target"] - w["have"]), "cards": cards})
    return out
