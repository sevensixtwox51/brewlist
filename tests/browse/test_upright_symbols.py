"""Outrun and Wildfire slant their headings, buttons and tabs. The words are meant to lean; the gear, the info marks and the
icons beside the words are not."""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
from brewlist import cardbox, sitenav  # noqa: E402

failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


def css(name):
    with open(os.path.join(ROOT, "static", "looks", name + ".css"), encoding="utf-8") as f:
        return f.read()


def ranges(face):
    found = re.search(r"unicode-range:\s*([^;]+);", face)
    spans = []
    for part in (found.group(1) if found else "").split(","):
        low, _, high = part.strip()[2:].partition("-")
        if low:
            spans.append((int(low, 16), int(high or low, 16)))
    return spans


faces = re.findall(r'@font-face\s*\{[^}]*font-family:\s*"bw-upright"[^}]*\}', css("common"))
check("there is an upright face for symbols", len(faces) == 2, len(faces))
check("it answers for italic, so nothing slants it", faces and all("font-style: italic" in f and "local(" in f for f in faces), faces)
covered = lambda ch: any(low <= ord(ch) <= high for f in faces for low, high in ranges(f))
missing = [c for c in "×⚙↻↺↑↓←→⇄⚖⚒✎✓✕▾⏹⬇⚡🔍🎲📋💾🖼🔄🚫🏷🖨📥" if not covered(c)]
check("every symbol the app puts in a button is covered", not missing, missing)
check("letters and digits are left to the theme's own font", not any(covered(c) for c in "Aa09$ .:-"))
for name in ("outrun", "wildfire"):
    stack = re.search(r"--serif:\s*([^;]+);", css(name)).group(1)
    check(f"{name}: slanted headings and buttons take symbols from it", stack.startswith('"bw-upright"'), stack)
check("outrun: so do the badges on the deck tiles", re.search(r'\.kind-badge \{[^}]*font-family:\s*"bw-upright"', css("outrun")))
check("the gear has its own wrapper in the tab row", "<span>&#9881;</span></a>" in sitenav.site_nav("decks"))
check("which Outrun stands back up inside the slanted tab", re.search(r"\.site-gear > span \{[^}]*inline-block[^}]*skewX\(14deg\)", css("outrun")))
info = re.search(r"\.ph-info \{([^}]*)\}", cardbox.CARDBOX_CSS).group(1)
check("an info mark in a heading is not slanted", "font-style: normal" in info, info)
check("nor turned into a capital by a heading in capitals", "text-transform: none" in info, info)
print("FAILURES:", failures or "none")
