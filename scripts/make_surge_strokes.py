"""Makes static/surge_strokes.png, the stroke pattern a surge foil's colors show through.

A real surge foil is covered in fine streaks that slant up to the right and fade in and out along their length. The
colors in the Browse lightbox are painted through this image (as a mask), so only the streaks pick them up.

The idea of a pre-made streak texture used as a mask comes from phase-rs/phase's gen-surge-foil-texture.py; this one is
written from scratch: value noise squeezed across the streak (so it stretches along it), three sizes of it added up,
the whole thing sheared a little so the streaks curve, and an edge ramp so they end softly. The result is white with the
streak strength as its alpha, so a browser needs no luminance masking.

    python3 scripts/make_surge_strokes.py            # writes static/surge_strokes.png
    python3 scripts/make_surge_strokes.py out.png 38 7   # path, angle in degrees, seed
"""
import math
import os
import random
import struct
import sys
import zlib

W, H = 360, 504
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static", "surge_strokes.png")
ANGLE = float(sys.argv[2]) if len(sys.argv) > 2 else 38.0
SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 7

rng = random.Random(SEED)
lattice: dict = {}


def corner(i: int, j: int, layer: int) -> float:
    key = (i, j, layer)
    if key not in lattice:
        lattice[key] = rng.random()
    return lattice[key]


def ease(t: float) -> float:
    return t * t * (3 - 2 * t)


def noise(u: float, v: float, layer: int) -> float:
    i, j = math.floor(u), math.floor(v)
    fu, fv = ease(u - i), ease(v - j)
    top = corner(i, j, layer) + (corner(i + 1, j, layer) - corner(i, j, layer)) * fu
    bottom = corner(i, j + 1, layer) + (corner(i + 1, j + 1, layer) - corner(i, j + 1, layer)) * fu
    return top + (bottom - top) * fv


theta = math.radians(ANGLE)
along = (math.cos(theta), -math.sin(theta))   # up and to the right
across = (math.sin(theta), math.cos(theta))

# (weight, length of a streak, width of a streak): long thin ones carry the look, short fine ones add grain
LAYERS = ((0.5, 110.0, 12.0), (0.32, 52.0, 6.0), (0.18, 24.0, 3.0))

values = []
for y in range(H):
    for x in range(W):
        a = x * along[0] + y * along[1]
        c = x * across[0] + y * across[1]
        v = sum(w * noise(a / length, c / width, k) for k, (w, length, width) in enumerate(LAYERS))
        bend = noise(a / 170.0 + c / 80.0, c / 30.0, 9)  # lets a streak thin out and swell along its length
        values.append(v * (0.55 + 0.45 * bend))

low, high = min(values), max(values)
rows = []
for y in range(H):
    row = bytearray([0])  # PNG filter: none
    for x in range(W):
        v = (values[y * W + x] - low) / (high - low)
        strength = max(0.0, min(1.0, (v - 0.36) / 0.42)) ** 1.5  # only the upper part is a streak; soft edges
        row += bytes([255, int(255 * strength)])
    rows.append(bytes(row))


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 4, 0, 0, 0))  # 8-bit grey + alpha
       + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))
with open(OUT, "wb") as f:
    f.write(png)
print(os.path.normpath(OUT), len(png), "bytes")
