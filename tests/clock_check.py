"""Check how the Turn Clock reads cards. Run from the repository; everything stays on this computer.

  python3 tests/clock_check.py read "Pain for All" "Vexing Devil"   a card's text beside what the clock takes from it
  python3 tests/clock_check.py changed       cards in your collection read differently from the last commit
  python3 tests/clock_check.py decks         your saved decks' clocks, last commit against now
  python3 tests/clock_check.py search [file] the cards a Fastest table kill search swapped in, to check against their text

Run `changed` and `decks` after editing a reading and before committing: only the cards you meant to touch should move.
"""
from __future__ import annotations

import csv
import glob
import json
import os
import subprocess
import sys
import tempfile

NOISE = 0.5   # percent
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if os.environ.get("CLOCK_CODE") is None:
    sys.path.insert(0, ROOT)

from brewlist import brewlist_core as core, turn_clock as clock  # noqa: E402
from brewlist.deck_builder import brew_to_card_entries  # noqa: E402


def entries_for(names: list[str]):
    index = core.gameplay_data_in_index()
    cards = []
    for name in names:
        info = index.get(core.normalize_name(name))
        if info:
            cards.append({"name": name, "quantity": 1, "type_line": info.get("type_line") or "",
                          "color_identity": info.get("color_identity") or [], "mana_cost": info.get("mana_cost"), "cmc": info.get("cmc")})
    return brew_to_card_entries({"format": "commander", "commander": None, "cards": cards})


def plain(value):
    """A reading as JSON, without the parts that are empty (so a newly added field doesn't count as a change)."""
    if isinstance(value, dict):
        return {k: plain(v) for k, v in sorted(value.items()) if v}
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def readings(names: list[str]) -> dict:
    index = core.gameplay_data_in_index()
    entries = entries_for(names)
    stats = clock.ensure_card_stats([e.name for e in entries if any(t in e.type_line for t in ("Creature", "Planeswalker"))])
    out = {}
    for entry in entries:
        info = index[core.normalize_name(entry.name)]
        ritual = clock._ritual_of(entry.type_line, info.get("oracle_text") or "") if hasattr(clock, "_ritual_of") else None
        reading = plain(clock._profile(entry, info, stats) or {})
        out[entry.name] = {**reading, **({"ritual": plain(ritual)} if ritual else {})}
    return out


def owned_names() -> list[str]:
    with open(os.path.join(core.PROJECT_DIR, "data", "collection.csv"), encoding="utf-8-sig") as f:
        return sorted({row.get("Name") or "" for row in csv.DictReader(f)} - {""})


def saved_decks() -> dict:
    out = {}
    for path in sorted(glob.glob(os.path.join(core.PROJECT_DIR, "data", "projects", "brew-*.json"))):
        with open(path, encoding="utf-8") as f:
            deck = json.load(f)
        result = clock.simulate_turn_clock(brew_to_card_entries(deck), games=600)
        if result:
            out[os.path.basename(path)] = {"name": deck.get("deck_name") or "Untitled", "median": result["median_turn"],
                                           "by 8": result["by_turn"][8], "table by 12": result["table_kill_rate"]}
    return out


def dumped(what: str, code: str) -> dict:
    """The measurement made in a fresh process by the code in `code`. Hash order is fixed: a few choices in a game
    follow the order of a set, which would otherwise show as a difference between two runs of the same code."""
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "out.json")
        subprocess.run([sys.executable, os.path.abspath(__file__), "_dump", what, out], cwd=code, check=True,
                       env={**os.environ, "PYTHONPATH": code, "CLOCK_CODE": code, "PYTHONHASHSEED": "0"})
        with open(out, encoding="utf-8") as f:
            return json.load(f)


def at_last_commit(what: str) -> dict:
    with tempfile.TemporaryDirectory() as old:
        archive = subprocess.run(["git", "archive", "HEAD", "brewlist"], cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", old], input=archive, check=True)
        os.symlink(os.path.join(ROOT, "data"), os.path.join(old, "data"))
        return dumped(what, old)


def measure(what: str) -> dict:
    return readings(owned_names()) if what == "changed" else saved_decks()


def show_cards(names: list[str]) -> None:
    index = core.gameplay_data_in_index()
    found = readings(names)
    for name in names:
        info = index.get(core.normalize_name(name))
        if not info:
            print(f"## {name}: not in the card index")
            continue
        print(f"## {name}\n   text: {(info.get('oracle_text') or '').replace(chr(10), ' / ')}\n   read: {found.get(name) or 'nothing'}")


def show_search(path: str | None) -> None:
    paths = [path] if path else sorted(glob.glob(os.path.join(core.PROJECT_DIR, "data", "fastest_[0-9]*.json")))
    for found in paths:
        with open(found, encoding="utf-8") as f:
            results = json.load(f)["results"]
        for deck in results:
            print(f"\n===== {os.path.basename(found)}: {deck['commander']['name']} ({len(deck['added'])} cards swapped in)")
            show_cards(deck["added"])


def moved(a, b) -> bool:
    """Whether a deck's clock really changed. Two runs of the same code can be a few tenths of a percent apart."""
    if not a or not b:
        return a != b
    return a["median"] != b["median"] or any(abs((a[k] or 0) - (b[k] or 0)) > NOISE for k in ("by 8", "table by 12"))


def main() -> int:
    command, rest = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if command == "_dump":
        with open(rest[1], "w", encoding="utf-8") as f:
            json.dump(measure(rest[0]), f)
    elif command == "read" and rest:
        show_cards(rest)
    elif command in ("changed", "decks"):
        before, now = at_last_commit(command), dumped(command, ROOT)
        differ = [k for k in sorted(set(before) | set(now))
                  if (moved(before.get(k), now.get(k)) if command == "decks" else before.get(k) != now.get(k))]
        for key in differ:
            if command == "decks":
                a, b = before.get(key) or {}, now.get(key) or {}
                print(f"{(b or a)['name']:24}" + "".join(f"   {k} {a.get(k)} -> {b.get(k)}" for k in ("median", "by 8", "table by 12")))
            else:
                print(f"## {key}\n   was: {before.get(key)}\n   now: {now.get(key)}")
        print(f"{len(differ)} of {len(now)} {'decks' if command == 'decks' else 'cards'} differ from the last commit")
    elif command == "search":
        show_search(rest[0] if rest else None)
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
