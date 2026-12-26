#!/usr/bin/env python3
"""Draws the 8-bit Quest theme's font, static/fonts/brewpixel.ttf, from the little pictures below. The letters are
Brewlist's own, so no font has to be downloaded or licensed. Each letter is 5 pixels wide and 7 tall; small letters use the
capital shapes. Run it again after changing a letter."""
from __future__ import annotations

import os
import struct

LETTERS = {
    "A": ".###. #...# #...# ##### #...# #...# #...#", "B": "####. #...# #...# ####. #...# #...# ####.",
    "C": ".###. #...# #.... #.... #.... #...# .###.", "D": "####. #...# #...# #...# #...# #...# ####.",
    "E": "##### #.... #.... ####. #.... #.... #####", "F": "##### #.... #.... ####. #.... #.... #....",
    "G": ".###. #...# #.... #.### #...# #...# .###.", "H": "#...# #...# #...# ##### #...# #...# #...#",
    "I": "##### ..#.. ..#.. ..#.. ..#.. ..#.. #####", "J": "..### ...#. ...#. ...#. ...#. #..#. .##..",
    "K": "#...# #..#. #.#.. ##... #.#.. #..#. #...#", "L": "#.... #.... #.... #.... #.... #.... #####",
    "M": "#...# ##.## #.#.# #.#.# #...# #...# #...#", "N": "#...# ##..# ##..# #.#.# #..## #..## #...#",
    "O": ".###. #...# #...# #...# #...# #...# .###.", "P": "####. #...# #...# ####. #.... #.... #....",
    "Q": ".###. #...# #...# #...# #.#.# #..#. .##.#", "R": "####. #...# #...# ####. #.#.. #..#. #...#",
    "S": ".#### #.... #.... .###. ....# ....# ####.", "T": "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    "U": "#...# #...# #...# #...# #...# #...# .###.", "V": "#...# #...# #...# #...# #...# .#.#. ..#..",
    "W": "#...# #...# #...# #.#.# #.#.# #.#.# .#.#.", "X": "#...# #...# .#.#. ..#.. .#.#. #...# #...#",
    "Y": "#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..", "Z": "##### ....# ...#. ..#.. .#... #.... #####",
    "0": ".###. #...# #..## #.#.# ##..# #...# .###.", "1": "..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.",
    "2": ".###. #...# ....# ...#. ..#.. .#... #####", "3": "####. ....# ....# .###. ....# ....# ####.",
    "4": "...#. ..##. .#.#. #..#. ##### ...#. ...#.", "5": "##### #.... ####. ....# ....# #...# .###.",
    "6": ".###. #.... #.... ####. #...# #...# .###.", "7": "##### ....# ...#. ..#.. .#... .#... .#...",
    "8": ".###. #...# #...# .###. #...# #...# .###.", "9": ".###. #...# #...# .#### ....# ....# .###.",
    ".": "..... ..... ..... ..... ..... .##.. .##..", ",": "..... ..... ..... ..... .##.. .##.. .#...",
    ":": "..... .##.. .##.. ..... .##.. .##.. .....", ";": "..... .##.. .##.. ..... .##.. .##.. .#...",
    "!": "..#.. ..#.. ..#.. ..#.. ..#.. ..... ..#..", "?": ".###. #...# ....# ...#. ..#.. ..... ..#..",
    "'": "..#.. ..#.. ..... ..... ..... ..... .....", "\"": ".#.#. .#.#. ..... ..... ..... ..... .....",
    "-": "..... ..... ..... .###. ..... ..... .....", "+": "..... ..#.. ..#.. ##### ..#.. ..#.. .....",
    "/": "....# ....# ...#. ..#.. .#... #.... #....", "(": "...#. ..#.. .#... .#... .#... ..#.. ...#.",
    ")": ".#... ..#.. ...#. ...#. ...#. ..#.. .#...", "&": ".##.. #..#. #..#. .##.. #.#.# #..#. .##.#",
    "%": "##..# ##..# ...#. ..#.. .#... #..## #..##", "#": ".#.#. .#.#. ##### .#.#. ##### .#.#. .#.#.",
    "$": "..#.. .#### #.#.. .###. ..#.# ####. ..#..", ">": ".#... ..#.. ...#. ....# ...#. ..#.. .#...",
    "<": "...#. ..#.. .#... #.... .#... ..#.. ...#.", "|": "..#.. ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    "·": "..... ..... ..... .##.. .##.. ..... .....", "×": "..... #...# .#.#. ..#.. .#.#. #...# .....",
    "’": "..#.. ..#.. ..... ..... ..... ..... .....", "=": "..... ..... ##### ..... ##### ..... .....",
}
PIXEL, ADVANCE, EM, ASCENT, DESCENT = 100, 600, 800, 800, 200
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "fonts", "brewpixel.ttf")


def _glyph(picture: str):
    """(glyf bytes, points, contours, left edge) for one letter: one rectangle per run of pixels in a row."""
    boxes = []
    for row, line in enumerate(picture.split()):
        x = 0
        while x < len(line):
            if line[x] != "#":
                x += 1
                continue
            start = x
            while x < len(line) and line[x] == "#":
                x += 1
            bottom = (6 - row) * PIXEL
            boxes.append((start * PIXEL, bottom, x * PIXEL, bottom + PIXEL + 2))    # 2 up: no hairline between rows
    if not boxes:
        return b"", 0, 0, 0
    points = []
    for x0, y0, x1, y1 in boxes:
        points += [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]    # clockwise
    data = struct.pack(">hhhhh", len(boxes), min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    data += b"".join(struct.pack(">H", 4 * i + 3) for i in range(len(boxes)))
    data += struct.pack(">H", 0) + bytes([1] * len(points))    # no instructions; every point on the line
    for axis in (0, 1):
        last = 0
        for p in points:
            data += struct.pack(">h", p[axis] - last)
            last = p[axis]
    return data + b"\0" * (-len(data) % 4), len(points), len(boxes), min(b[0] for b in boxes)


def _cmap(codes: dict) -> bytes:
    segments = []    # [first code, last code, delta]
    for code in sorted(codes):
        delta = codes[code] - code
        if segments and segments[-1][1] == code - 1 and segments[-1][2] == delta:
            segments[-1][1] = code
        else:
            segments.append([code, code, delta])
    segments.append([0xFFFF, 0xFFFF, 1])
    n = len(segments)
    power = 2 ** (n.bit_length() - 1)
    body = struct.pack(">HHHH", n * 2, power * 2, power.bit_length() - 1, (n - power) * 2)
    body += b"".join(struct.pack(">H", s[1]) for s in segments) + b"\0\0"
    body += b"".join(struct.pack(">H", s[0]) for s in segments)
    body += b"".join(struct.pack(">H", s[2] & 0xFFFF) for s in segments)
    body += b"\0\0" * n
    table = struct.pack(">HHH", 4, len(body) + 6, 0) + body
    return struct.pack(">HHHHI", 0, 1, 3, 1, 12) + table


def _checksum(data: bytes) -> int:
    data += b"\0" * (-len(data) % 4)
    return sum(struct.unpack(f">{len(data) // 4}I", data)) & 0xFFFFFFFF


def build() -> bytes:
    pictures = ["##### #...# #...# #...# #...# #...# #####", ""] + list(LETTERS.values())    # .notdef, space, the rest
    glyphs = [_glyph(p) for p in pictures]
    codes = {32: 1, 160: 1}
    for gid, char in enumerate(LETTERS, start=2):
        codes[ord(char)] = gid
        if char.isalpha() and char.isupper():
            codes[ord(char.lower())] = gid
    count = len(glyphs)
    glyf = b"".join(g[0] for g in glyphs)
    offsets = [0]
    for g in glyphs:
        offsets.append(offsets[-1] + len(g[0]))
    top = 7 * PIXEL + 2
    names = {1: "BrewPixel", 2: "Regular", 4: "BrewPixel", 6: "BrewPixel"}
    records, strings = b"", b""
    for name_id, text in names.items():
        raw = text.encode("utf-16-be")
        records += struct.pack(">HHHHHH", 3, 1, 0x409, name_id, len(raw), len(strings))
        strings += raw
    tables = {
        "OS/2": struct.pack(">HhHHH10hh10s4I4sHHHhhhHHIIhhHHH", 4, ADVANCE, 400, 5, 0, 400, 400, 0, 100, 400, 400, 0, 400, 50, 300, 0, b"\0" * 10,
                            1, 0, 0, 0, b"BREW", 0x40, 32, max(codes), ASCENT, -DESCENT, 0, ASCENT, DESCENT, 1, 0, 500, 700, 0, 32, 1),
        "cmap": _cmap(codes),
        "glyf": glyf,
        "head": struct.pack(">IIIIHHqqhhhhHHhhh", 0x00010000, 0x00010000, 0, 0x5F0F3CF5, 0x000B, EM, 0, 0, 0, 0, 5 * PIXEL, top, 0, 8, 2, 1, 0),
        "hhea": struct.pack(">IhhhHhhhhhhhhhhhH", 0x00010000, ASCENT, -DESCENT, 0, ADVANCE, 0, 0, 5 * PIXEL, 1, 0, 0, 0, 0, 0, 0, 0, count),
        "hmtx": b"".join(struct.pack(">Hh", ADVANCE, g[3]) for g in glyphs),
        "loca": b"".join(struct.pack(">I", o) for o in offsets),
        "maxp": struct.pack(">IHHHHHHHHHHHHHH", 0x00010000, count, max(g[1] for g in glyphs), max(g[2] for g in glyphs), 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0),
        "name": struct.pack(">HHH", 0, len(names), 6 + len(records)) + records + strings,
        "post": struct.pack(">IIhhIIIII", 0x00030000, 0, -100, 50, 0, 0, 0, 0, 0),
    }
    n = len(tables)
    power = 2 ** (n.bit_length() - 1)
    header = struct.pack(">IHHHH", 0x00010000, n, power * 16, power.bit_length() - 1, (n - power) * 16)
    offset, directory, body, head_at = 12 + 16 * n, b"", b"", 0
    for tag in sorted(tables):
        data = tables[tag]
        if tag == "head":
            head_at = offset
        directory += struct.pack(">4sIII", tag.encode(), _checksum(data), offset, len(data))
        padded = data + b"\0" * (-len(data) % 4)
        body += padded
        offset += len(padded)
    font = bytearray(header + directory + body)
    font[head_at + 8:head_at + 12] = struct.pack(">I", (0xB1B0AFBA - _checksum(bytes(font))) & 0xFFFFFFFF)
    return bytes(font)


if __name__ == "__main__":
    bad = [c for c, p in LETTERS.items() if [len(row) for row in p.split()] != [5] * 7]
    if bad:
        raise SystemExit(f"letters that are not 5 by 7: {bad}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(build())
    print("wrote", OUT, os.path.getsize(OUT), "bytes")
