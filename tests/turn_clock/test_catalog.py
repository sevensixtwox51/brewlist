"""docs/turn-clock-catalog.md must match the code: every example card is read the way its row says, and every field
the engine has is listed."""
import os
import re

from brewlist import brewlist_core as core, turn_clock as clock
from brewlist.deck_builder import brew_to_card_entries

DOC = os.path.join(core.PROJECT_DIR, "docs", "turn-clock-catalog.md")
SECTIONS = {"## Abilities read from the card": "profile", "## Effects inside a trigger or ability": "effects",
            "## Card-level readings": "card"}

failures = []


def fail(message):
    failures.append(message)
    print("FAIL", message)


rows = {"profile": [], "effects": [], "card": []}
bookkeeping = set()
section = None
for line in open(DOC, encoding="utf-8"):
    if line.startswith("## "):
        section = SECTIONS.get(line.strip())
    if line.startswith("Bookkeeping fields"):
        bookkeeping = set(re.findall(r"`(\w+)`", line))
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if section and line.startswith("|") and len(cells) == 4 and "`" in cells[1]:
        rows[section].append((cells[0], re.findall(r"`(\w+)`", cells[1]), [n.strip() for n in cells[2].split(";")]))

index = core.gameplay_data_in_index()
names = sorted({n for found in rows.values() for _, _, examples in found for n in examples})
for name in names:
    if core.normalize_name(name) not in index:
        fail(f"{name}: not in the card index")
known = [n for n in names if core.normalize_name(n) in index]
entries = brew_to_card_entries({"format": "commander", "commander": None, "cards": [
    {"name": n, "quantity": 1, "type_line": index[core.normalize_name(n)].get("type_line") or "",
     "color_identity": [], "mana_cost": index[core.normalize_name(n)].get("mana_cost"),
     "cmc": index[core.normalize_name(n)].get("cmc")} for n in known]})
by_name = {e.name: e for e in entries}
walkers = {e.name for e in entries if "Planeswalker" in e.type_line}
two_faced = {e.name for e in entries if index[core.normalize_name(e.name)].get("layout") in ("transform", "prepare")}
creatures = {e.name for e in entries if "Creature" in e.type_line}
stats = clock.ensure_card_stats(sorted(creatures | walkers | two_faced), walkers, two_faced)


def profile_of(name):
    """The card's profile as the game would get it, with its back face and prepared spell."""
    entry, info = by_name[name], index[core.normalize_name(name)]
    profile = clock._profile(entry, info, stats, keep=True)
    if profile["transform"] or profile["dies_to"] == "land":
        profile["back"] = clock._back_profile(entry, info, stats)
    if info.get("layout") == "prepare":
        profile["prepare"] = clock._prepared_spell(entry, stats, True)
    return profile


def holds(value, field):
    """Whether any effect nested in a reading has `field` set."""
    if isinstance(value, dict):
        if "each" in value and "tokens" in value and value.get(field):
            return True
        return any(holds(v, field) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(holds(v, field) for v in value)
    return False


def card_of(name):
    """The card as `_prepare` puts it in the deck."""
    deck = clock._prepare([by_name[name]], None)[0]
    return deck[0] if deck else {}


def lookup(kind, name):
    if kind == "profile":
        profile = profile_of(name)
        faces = [profile, profile.get("back") or {}]  # an emblem or a way back can be printed on the back face
        return lambda field: any(face.get(field) for face in faces)
    if kind == "effects":
        entry, info = by_name[name], index[core.normalize_name(name)]
        profile = profile_of(name)
        spells = clock._chapters(entry, info, stats)[0] if "Saga" in entry.type_line else []
        return lambda field: holds([profile, spells], field)
    card = card_of(name)
    return lambda field: bool(card.get(field))


for kind, found in rows.items():
    if not found:
        fail(f"no rows read for {kind}: has a section heading changed?")
    for what, fields, examples in found:
        has = {n: lookup(kind, n) for n in examples if n in by_name}
        for field in fields:
            if not any(check(field) for check in has.values()):
                fail(f"{what}: no example is read with `{field}` ({'; '.join(examples)})")
        for name, check in has.items():
            if not any(check(field) for field in fields):
                fail(f"{what}: {name} has none of {', '.join(fields)}")

# every field the code has must be listed
vanilla = brew_to_card_entries({"format": "commander", "commander": None, "cards": [
    {"name": "Grizzly Bears", "quantity": 1, "type_line": "Creature — Bear", "color_identity": ["G"],
     "mana_cost": "{1}{G}", "cmc": 2}]})[0]
every_field = set(clock._profile(vanilla, {"oracle_text": ""}, {}, keep=True))
listed = {f for _, fields, _ in rows["profile"] for f in fields} | bookkeeping
for field in sorted(every_field - listed):
    fail(f"profile field `{field}` is missing from the catalog")
every_effect = set(clock._effects_in("")) - {"counters"}
listed = {f for _, fields, _ in rows["effects"] for f in fields}
for field in sorted(every_effect - listed):
    fail(f"effect `{field}` is missing from the catalog")

print(f"{sum(len(v) for v in rows.values())} catalog rows, {len(names)} example cards")
print("FAILURES:", len(failures) if failures else "none")
