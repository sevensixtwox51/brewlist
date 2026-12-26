#!/usr/bin/env python3
"""Draws the scenes of the five color themes into static/looks/art/. All of it is Brewlist's own drawing; the same seeds give
the same pictures every time.

Each theme gets the same set of pieces, placed by static/looks/common.css:
  top     1600x300  behind the title and tabs; its middle (x 720-1060) is the gap between the title and the buttons
  perch    360x44   figures standing on the line under the tabs
  floor   1600x260  along the very end of the page
  corner   150x150  top right of each panel
  foot     170x90   bottom left of each panel
  left, right 90x900  down the two edges of the window
"""
from __future__ import annotations

import math
import os
import random

from stamp_art import stamp

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "looks", "art")


# ---------------------------------------------------------------- shapes

def n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def path(d, fill="none", stroke=None, sw=1.0, op=None, cap="round"):
    extra = f' stroke="{stroke}" stroke-width="{n(sw)}" stroke-linecap="{cap}" stroke-linejoin="round"' if stroke else ""
    return f'<path d="{d}" fill="{fill}"{extra}{f" opacity=\"{op}\"" if op is not None else ""}/>'


def circle(x, y, r, fill, stroke=None, sw=1.0, op=None):
    return ellipse(x, y, r, r, fill, 0, stroke, sw, op)


def ellipse(x, y, rx, ry, fill, rot=0, stroke=None, sw=1.0, op=None):
    extra = f' stroke="{stroke}" stroke-width="{n(sw)}"' if stroke else ""
    turn = f' transform="rotate({n(rot)} {n(x)} {n(y)})"' if rot else ""
    return f'<ellipse cx="{n(x)}" cy="{n(y)}" rx="{n(rx)}" ry="{n(ry)}" fill="{fill}"{extra}{turn}{f" opacity=\"{op}\"" if op is not None else ""}/>'


def poly(points, fill, stroke=None, sw=1.0, op=None):
    return path("M" + " L".join(f"{n(x)} {n(y)}" for x, y in points) + " Z", fill, stroke, sw, op)


def group(parts, x=0, y=0, s=1.0, rot=0, flip=False, op=None):
    turn = f"translate({n(x)} {n(y)})" + (f" rotate({n(rot)})" if rot else "") + (f" scale({n(-s if flip else s)} {n(s)})")
    return f'<g transform="{turn}"{f" opacity=\"{op}\"" if op is not None else ""}>{"".join(parts)}</g>'


def glow(name, x, y, r, color, strength=1.0):
    return (f'<radialGradient id="{name}"><stop offset="0" stop-color="{color}" stop-opacity="{strength}"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient><circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="url(#{name})"/>')


def bez(p, t):
    u = 1 - t
    return tuple(u ** 3 * p[0][i] + 3 * u * u * t * p[1][i] + 3 * u * t * t * p[2][i] + t ** 3 * p[3][i] for i in (0, 1))


def heading(p, t):
    a, b = bez(p, max(0, t - .01)), bez(p, min(1, t + .01))
    return math.atan2(b[1] - a[1], b[0] - a[0])


def taper(p, w0, w1, fill, op=None, steps=24):
    """A stroke along the curve `p` that is w0 wide at one end and w1 at the other."""
    left, right = [], []
    for k in range(steps + 1):
        t = k / steps
        (x, y), a, w = bez(p, t), heading(p, t), (w0 + (w1 - w0) * t) / 2
        left.append((x - math.sin(a) * w, y + math.cos(a) * w))
        right.append((x + math.sin(a) * w, y - math.cos(a) * w))
    return poly(left + right[::-1], fill, op=op)


def leaf(x, y, size, angle, fill, rib="#1d3311"):
    d = f"M0 0C{n(size * .25)} {n(-size * .42)} {n(size * .72)} {n(-size * .34)} {n(size)} 0C{n(size * .72)} {n(size * .34)} {n(size * .25)} {n(size * .42)} 0 0Z"
    return group([path(d, fill), path(f"M0 0L{n(size * .8)} 0", stroke=rib, sw=max(.5, size * .05), op=.45)], x, y, rot=angle)


def vine(p, w, stem, leaves, rng, every=14, size=13):
    """A climbing or hanging vine: a tapering stem with leaves alternating along it."""
    parts = [taper(p, w, max(1, w * .3), stem)]
    length = sum(math.dist(bez(p, k / 20), bez(p, (k + 1) / 20)) for k in range(20))
    count = max(2, int(length / every))
    for k in range(1, count + 1):
        t = k / count
        x, y = bez(p, t)
        a = math.degrees(heading(p, t)) + (62 if k % 2 else -62) + rng.uniform(-18, 18)
        parts.append(leaf(x, y, size * rng.uniform(.75, 1.2) * (1 - .25 * t), a, rng.choice(leaves)))
    return "".join(parts)


def branches(x, y, angle, length, width, depth, color, rng, spread=.75):
    """A bare branch that forks and forks again."""
    end = (x + math.cos(angle) * length, y + math.sin(angle) * length)
    bend = rng.uniform(-.35, .35)
    mid = (x + math.cos(angle + bend) * length * .5, y + math.sin(angle + bend) * length * .5)
    parts = [taper([(x, y), mid, mid, end], width, width * .58, color, steps=8)]
    if depth > 0:
        for turn in (-spread, spread * .7):
            parts.append(branches(end[0], end[1], angle + turn * rng.uniform(.6, 1.25), length * rng.uniform(.62, .8), width * .58, depth - 1, color, rng, spread))
    return "".join(parts)


def save(name, w, h, parts):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{"".join(parts)}</svg>\n')


# ---------------------------------------------------------------- green: the forest

GREENS = ("#3f7a2c", "#5c9a37", "#2f6127", "#79b045")
BARK, BARK_DARK = "#6b4a2b", "#4a321d"


def grass(x, y, h, rng, color=None):
    return "".join(path(f"M{n(x + d)} {n(y)}Q{n(x + d + lean * .2)} {n(y - h * .6)} {n(x + d + lean)} {n(y - h * rng.uniform(.6, 1.1))}",
                        stroke=color or rng.choice(GREENS), sw=1.6) for d, lean in [(k * 2.6 - 6, rng.uniform(-9, 9)) for k in range(6)])


def fern(x, y, length, angle, rng):
    end = (x + math.cos(angle) * length, y + math.sin(angle) * length)
    p = [(x, y), (x + math.cos(angle - .35) * length * .45, y + math.sin(angle - .35) * length * .45), (end[0], end[1] - length * .12), end]
    parts = [taper(p, 3, .8, "#4d7f2f")]
    for k in range(2, 13):
        t = k / 13
        (px, py), a = bez(p, t), math.degrees(heading(p, t))
        for side in (-58, 58):
            parts.append(leaf(px, py, length * .26 * (1 - t * .8), a + side, "#5c9a37"))
    return "".join(parts)


def owl(x, y, s=1.0):
    p = [ellipse(0, -25, 18, 26, "#8a5a34"), ellipse(0, -20, 11.5, 18, "#d9b887")]
    p += [path(f"M{-6 + 6 * k} {-22 + j * 8}l3 3l3 -3", stroke="#8a5a34", sw=1.3) for j in range(3) for k in range(2)]
    p += [path("M-16 -38C-27 -22 -22 -6 -8 0C-12 -14 -10 -28 -5 -36Z", "#6b4226"), path("M16 -38C27 -22 22 -6 8 0C12 -14 10 -28 5 -36Z", "#6b4226")]
    p += [circle(0, -50, 19, "#8a5a34"), path("M-17 -58L-19 -76L-5 -67Z", "#6b4226"), path("M17 -58L19 -76L5 -67Z", "#6b4226")]
    for side in (-8.5, 8.5):
        p += [circle(side, -50, 9.5, "#ead3a8"), circle(side, -50, 6, "#f5b52a"), circle(side, -50, 3, "#160d06"), circle(side + 1.4, -51.6, 1.1, "#fff")]
    p += [path("M-3 -45L0 -37L3 -45Z", "#e08a2a"), path("M-8 0v4M-11 0l-2 4M8 0v4M11 0l2 4", stroke="#e0a040", sw=2.4)]
    return group(p, x, y, s)


def fox(x, y, s=1.0, flip=False):
    p = [path("M-14 -4C-40 2 -44 -26 -30 -30C-34 -16 -24 -10 -6 -12Z", "#d9712c"), path("M-30 -30C-36 -28 -39 -20 -37 -15C-33 -17 -29 -22 -30 -30Z", "#f6eee0"),
         path("M-16 0C-20 -22 -6 -34 6 -32C16 -30 16 -12 14 0Z", "#d9712c"), path("M4 -30C16 -24 14 -10 11 0L4 0C8 -10 4 -20 0 -26Z", "#f6eee0"),
         path("M-2 -40L-1 -58L9 -47L17 -47L26 -58L27 -39C26 -30 18 -28 13 -25C8 -29 -1 -30 -2 -40Z", "#d9712c"),
         path("M2 -34C7 -30 10 -29 13 -26C17 -30 22 -31 25 -35C20 -36 16 -36 13 -33C10 -36 6 -36 2 -34Z", "#f6eee0"),
         path("M1 -54L2 -46L6 -48ZM24 -54L23 -46L19 -48Z", "#3a2114"), circle(13, -27, 2.2, "#1c1008"), circle(7, -40, 1.8, "#1c1008"), circle(19, -40, 1.8, "#1c1008"),
         path("M3 0v-9M11 0v-9", stroke="#3a2114", sw=4)]
    return group(p, x, y, s, flip=flip)


def frog(x, y, s=1.0, flip=False):
    p = [path("M-12 -2C-24 -2 -22 -14 -10 -10", stroke="#3f8a2e", sw=4.5), path("M12 -2C24 -2 22 -14 10 -10", stroke="#3f8a2e", sw=4.5),
         ellipse(0, -9, 14, 10, "#63b23c"), ellipse(0, -5, 9, 5, "#d7e58a"), circle(-7, -18, 5.5, "#63b23c"), circle(7, -18, 5.5, "#63b23c"),
         circle(-7, -19, 3, "#fdf3b0"), circle(7, -19, 3, "#fdf3b0"), circle(-7, -19, 1.6, "#111"), circle(7, -19, 1.6, "#111"),
         path("M-8 -11Q0 -6 8 -11", stroke="#2a5c1c", sw=1.3), path("M-7 -3l-4 3M7 -3l4 3", stroke="#3f8a2e", sw=3)]
    return group(p, x, y, s, flip=flip)


def snail(x, y, s=1.0, flip=False):
    p = [path("M-18 0C-12 -6 6 -5 14 -6C20 -8 18 -18 22 -20C27 -18 25 -4 20 0Z", "#c9b784"), path("M20 -18L18 -28M23 -19L27 -28", stroke="#c9b784", sw=1.8),
         circle(18, -29, 1.8, "#3a2a12"), circle(27.5, -29, 1.8, "#3a2a12"), circle(-2, -14, 13, "#b4652f"),
         path("M-2 -14a3 3 0 0 1 5 2a6 6 0 0 1-9 2a9 9 0 0 1 3-13a12 12 0 0 1 14 8", stroke="#f0c58a", sw=1.8)]
    return group(p, x, y, s, flip=flip)


def butterfly(x, y, s=1.0, color="#f0a028", rot=0):
    p = []
    for side in (1, -1):
        p.append(group([path("M0 -2C8 -20 26 -20 22 -6C20 1 10 1 0 1Z", color, "#2a1a0a", 1.4), path("M0 2C12 2 20 8 14 16C8 20 2 12 0 4Z", color, "#2a1a0a", 1.4),
                        circle(15, -9, 3, "#fff3c4"), circle(10, 10, 2.4, "#2a1a0a")], s=1, flip=side < 0))
    p += [ellipse(0, 1, 1.8, 10, "#2a1a0a"), path("M0 -8Q-3 -16 -7 -18M0 -8Q3 -16 7 -18", stroke="#2a1a0a", sw=1.1)]
    return group(p, x, y, s, rot)


def dragonfly(x, y, s=1.0, rot=0):
    p = [ellipse(side * 12, dy, 13, 3.6, "#bfeaf2", side * tilt, "#4a8fa8", .8, .75) for side in (-1, 1) for dy, tilt in ((-3, 12), (4, -8))]
    p += [ellipse(0, 9, 1.8, 15, "#2b9d8f"), circle(0, -5, 4, "#1f6f66"), circle(-2.4, -8, 2.2, "#d6432f"), circle(2.4, -8, 2.2, "#d6432f")]
    return group(p, x, y, s, rot)


def ladybug(x, y, s=1.0, rot=0):
    p = [circle(0, -7, 4, "#171310"), circle(0, 0, 8, "#cf3a27"), path("M0 -8V8", stroke="#171310", sw=1.2)]
    p += [circle(a, b, 1.9, "#171310") for a, b in ((-4, -2), (4, -2), (-3, 4), (3, 4))]
    p += [path("M-7 -3l-4-3M7 -3l4-3M-7 3l-4 3M7 3l4 3", stroke="#171310", sw=1.2)]
    return group(p, x, y, s, rot)


def mushroom(x, y, s=1.0, cap="#c4452e"):
    p = [path("M-5 0C-3 -8 -3 -14 -4 -18H4C3 -14 3 -8 5 0Z", "#eadfc2"), path("M-15 -17C-14 -36 14 -36 15 -17C8 -14 -8 -14 -15 -17Z", cap),
         circle(-6, -25, 2.4, "#fbf1d8"), circle(4, -28, 1.8, "#fbf1d8"), circle(8, -21, 2, "#fbf1d8")]
    return group(p, x, y, s)


def snake(p, width, rng):
    parts = [taper(p, width * .35, width, "#6f9b2e", steps=40)]
    for k in range(3, 38, 2):
        x, y = bez(p, k / 40)
        parts.append(circle(x, y, width * (.12 + .16 * k / 40), "#e2c34a"))
    (x, y), a = bez(p, 1), math.degrees(heading(p, 1))
    head = [ellipse(width * .55, 0, width * .95, width * .62, "#6f9b2e"), circle(width * .8, -width * .22, width * .16, "#ffd23c"), circle(width * .84, -width * .22, width * .07, "#111"),
            path(f"M{n(width * 1.45)} 0l{n(width * .7)} 0l{n(width * .3)} {n(-width * .25)}M{n(width * 2.15)} 0l{n(width * .3)} {n(width * .25)}", stroke="#d3402c", sw=1.4)]
    parts.append(group(head, x, y, rot=a))
    return "".join(parts)


def squirrel(x, y, s=1.0, flip=False):
    p = [path("M-8 -4C-34 -2 -34 -40 -16 -42C-4 -43 -4 -28 -14 -30C-22 -30 -18 -14 -6 -14Z", "#a5562a"), path("M-12 -6C-28 -12 -28 -34 -17 -36", stroke="#c9743c", sw=3),
         ellipse(0, -13, 9, 13, "#a5562a"), ellipse(3, -10, 5, 8, "#ecd9b4"), circle(5, -30, 8, "#a5562a"), path("M1 -36L0 -46L7 -38Z", "#a5562a"),
         circle(8, -31, 1.8, "#140b05"), ellipse(12, -16, 3.6, 4.6, "#8a6a32"), path("M8.5 -19h7", stroke="#5a421c", sw=3), path("M2 -18Q9 -14 11 -18", stroke="#7d3f1f", sw=2.6)]
    return group(p, x, y, s, flip=flip)


def stag(x, y, s=1.0, flip=False, color="#6a4a2c"):
    rng = random.Random(7)
    p = [taper([(a, -52), (a + k, -34), (a - k, -18), (a + k * .6, 0)], 8, 3, color) for a, k in ((-28, -4), (-18, 5), (16, -4), (27, 6))]
    p += [ellipse(0, -55, 34, 18, color), taper([(22, -60), (34, -68), (36, -82), (42, -92)], 17, 9, color), ellipse(50, -93, 13, 7.5, color, 16),
          path("M40 -98L30 -108L43 -101Z", color), path("M-32 -62L-42 -68L-33 -54Z", "#e9dcc0"), circle(52, -95, 1.6, "#120c06"), circle(61, -90, 2.2, "#120c06")]
    for a, x0 in ((-2.25, 42), (-1.35, 47)):
        p.append(branches(x0, -99, a, 22, 4.5, 2, "#d8c79b", rng, .62))
    return group(p, x, y, s, flip=flip)


def canopy(rng, x0, x1, y, depth, count):
    """Leaf clusters along the top edge."""
    parts = []
    for _ in range(count):
        x, cy = rng.uniform(x0, x1), y + rng.uniform(-14, depth)
        for _ in range(7):
            parts.append(leaf(x + rng.uniform(-16, 16), cy + rng.uniform(-9, 9), rng.uniform(16, 30), rng.uniform(0, 360), rng.choice(GREENS)))
    return "".join(parts)


def forest():
    rng = random.Random(5)
    top = []
    for x0, x1 in ((0, 60), (1540, 1600)):
        top.append(taper([(x0 + 30, 300), (x0 + 10, 200), (x1 - 10, 110), (x0 + 20, -10)], 46, 26, BARK_DARK))
    top.append(canopy(rng, 0, 1600, -4, 20, 190))
    top.append(canopy(rng, 1090, 1600, 4, 26, 30))
    top.append(canopy(rng, 0, 200, 8, 30, 14))
    for x, length, bend in ((96, 190, 30), (190, 80, -18), (330, 40, 14), (520, 34, -12), (705, 122, 22), (742, 66, -16), (1075, 150, -28),
                            (1150, 70, 18), (1420, 170, 24), (1500, 100, -20)):
        top.append(vine([(x, 0), (x + bend, length * .35), (x - bend, length * .68), (x + bend * .3, length)], 3.4, "#4f7a2c", GREENS, rng))
    # the bough the owl and the others sit on, growing in from behind the buttons
    top.append(taper([(1190, 30), (1070, 120), (890, 104), (728, 118)], 22, 5, BARK))
    top.append(taper([(1190, 30), (1070, 126), (890, 110), (728, 120)], 6, 2, BARK_DARK))
    top.append(taper([(900, 108), (870, 122), (850, 124), (826, 138)], 7, 2, BARK))
    for x, y, a in ((730, 118, 200), (748, 120, 100), (826, 138, 150), (840, 132, 40), (1040, 92, -30), (1090, 74, 60), (975, 108, 70), (795, 116, -110)):
        top.append(vine([(x, y), (x + math.cos(math.radians(a)) * 12, y + math.sin(math.radians(a)) * 12),
                         (x + math.cos(math.radians(a)) * 22, y + math.sin(math.radians(a)) * 22), (x + math.cos(math.radians(a)) * 34, y + math.sin(math.radians(a)) * 34)],
                        2, BARK, GREENS, rng, 10, 15))
    top += [owl(868, 108, .98), squirrel(778, 112, .95), snake([(1070, 72), (1000, 70), (1060, 150), (972, 128)], 11, rng),
            butterfly(738, 56, .9, "#f0a028", -16), butterfly(952, 52, .72, "#6fc3e8", 18), butterfly(1112, 138, .8, "#e8739a", -8),
            dragonfly(1040, 40, .95, 58), ladybug(914, 103, .7, -80)]
    save("overgrowth-top", 1600, 300, top)

    perch = [grass(x, 44, rng.uniform(8, 16), rng) for x in range(6, 360, 17)]
    perch += [mushroom(34, 43, .9), mushroom(52, 44, .6, "#d98b34"), snail(104, 43, .82), frog(170, 43, 1.02),
              fern(214, 45, 38, -2.2, rng), fern(218, 45, 34, -.95, rng), fox(300, 43, .72, True), ladybug(246, 39, .55, 30), butterfly(140, 13, .5, "#f0a028", 14)]
    save("overgrowth-perch", 360, 44, perch)

    floor = []
    for x in (90, 620, 1180, 1520):
        floor.append(taper([(x, 40), (x - 14, 110), (x + 8, 160), (x, 232)], 26, 46, BARK_DARK))
        for dx, dip in ((-190, 6), (-90, 24), (100, 18), (210, 2)):
            floor.append(taper([(x, 214), (x + dx * .25, 196), (x + dx * .6, 262 - dip), (x + dx, 248 - dip)], 26, 2, BARK if dx % 20 else BARK_DARK))
        floor.append(vine([(x - 6, 230), (x + 26, 170), (x - 26, 110), (x + 6, 44)], 4, "#4f7a2c", GREENS, rng))
        floor.append(canopy(rng, x - 60, x + 60, 34, 24, 16))
    floor += [grass(x, 260 - rng.uniform(0, 12), rng.uniform(14, 34), rng) for x in range(0, 1600, 13)]
    floor += [fern(x, 255, rng.uniform(52, 92), a, rng) for x in (30, 250, 470, 760, 990, 1300, 1450) for a in (-2.25, -1.55, -.85)]
    floor += [stag(400, 238, 1.05), fox(905, 236, 1.1), frog(212, 244, 1.25), snail(1068, 240, 1.15, True), squirrel(568, 236, 1.1, True),
              frog(1372, 244, 1.0, True), butterfly(520, 120, 1.0, "#f0a028", 12), butterfly(1010, 150, .85, "#6fc3e8", -20), dragonfly(820, 130, 1.1, -64)]
    floor += [mushroom(x, 248, s, c) for x, s, c in ((160, 1.3, "#c4452e"), (182, .85, "#d98b34"), (720, 1.0, "#d98b34"), (742, 1.5, "#c4452e"), (1250, 1.2, "#8a5a9a"), (1272, .8, "#c4452e"))]
    for k in range(14):    # a line of ants
        x, y = 640 + k * 17, 250 - abs(math.sin(k * .7)) * 6
        floor.append(group([circle(-4, 0, 2.3, "#20140c"), circle(0, 0, 1.8, "#20140c"), circle(3.6, 0, 2.1, "#20140c"), path("M-2 1l-3 4M0 1v4M2 1l3 4", stroke="#20140c", sw=.9)], x, y))
    save("overgrowth-floor", 1600, 260, floor)

    corner = [vine([(0, 5), (50, 0), (100, 13), (144, 7)], 3, BARK, GREENS, rng, 12, 11), vine([(143, 6), (150, 50), (136, 90), (144, 148)], 3, BARK, GREENS, rng, 12, 11),
              ladybug(137, 20, .62, 160)]
    save("overgrowth-corner", 150, 150, corner)
    foot = [taper([(3, 0), (12, 40), (0, 66), (12, 84)], 6, 4, BARK), taper([(6, 86), (50, 93), (90, 82), (168, 88)], 6, 1.5, BARK_DARK),
            vine([(4, 80), (12, 58), (0, 36), (8, 8)], 2, "#4f7a2c", GREENS, rng, 11, 9), mushroom(20, 90, .36), mushroom(29, 90, .26, "#d98b34"), grass(46, 90, 8, rng), grass(10, 90, 9, rng)]
    save("overgrowth-foot", 170, 90, foot)

    for name, flip in (("overgrowth-left", False), ("overgrowth-right", True)):
        side = [taper([(6, 0), (26, 300), (-6, 600), (10, 900)], 44, 44, BARK_DARK), taper([(16, 0), (34, 300), (4, 600), (20, 900)], 8, 8, BARK)]
        side += [vine([(24, y), (60, y + 60), (-4, y + 110), (30, y + 190)], 4, "#4f7a2c", GREENS, rng) for y in range(-20, 900, 180)]
        side += [leaf(34, y, rng.uniform(20, 34), rng.uniform(-40, 40), rng.choice(GREENS)) for y in range(20, 900, 46)]
        side += [ladybug(34, 250, .9, 20), mushroom(30, 520, .9), butterfly(52, 380, .7, "#e8739a", 30)]
        save(name, 90, 900, [group(side, 90, 0, flip=True)] if flip else side)


# ---------------------------------------------------------------- white: the citadel on the plains

MARBLE, SHADE, GOLD, GOLD_DARK = "#f4efe0", "#cfc5a8", "#d9ad3c", "#9a7620"


def dove(x, y, s=1.0, flip=False):
    p = [path("M-16 2C-8 -2 0 -4 8 -2C12 -8 18 -7 19 -3L24 -2L19 1C16 8 4 9 -4 6L-18 10Z", "#fbf8ee", "#b9ae8c", .8),
         path("M-4 -2C-10 -18 2 -22 6 -28C10 -18 8 -8 6 -1Z", "#fbf8ee", "#b9ae8c", .8), circle(15, -3, 1.2, "#3a3426")]
    return group(p, x, y, s, flip=flip)


def banner(x, y, w, h):
    p = [path(f"M0 0H{w}V{h}L{n(w / 2)} {n(h - w * .45)}L0 {h}Z", MARBLE, GOLD_DARK, 1.6), path(f"M{n(w * .38)} 0H{n(w * .62)}V{n(h - w * .5)}L{n(w / 2)} {n(h - w * .62)}L{n(w * .38)} {n(h - w * .5)}Z", GOLD),
         path(f"M{n(w * .14)} {n(h * .4)}L{n(w / 2)} {n(h * .3)}L{n(w * .86)} {n(h * .4)}", stroke=GOLD_DARK, sw=3),
         path(f"M-6 0H{w + 6}", stroke=GOLD_DARK, sw=4), circle(-7, 0, 3.4, GOLD), circle(w + 7, 0, 3.4, GOLD)]
    return group(p, x - w / 2, y)


def tower(x, base, w, h, roof=True):
    p = [path(f"M{n(x - w / 2)} {base}V{base - h}H{n(x + w / 2)}V{base}Z", MARBLE, SHADE, 1),
         path(f"M{n(x + w * .14)} {base}V{base - h}H{n(x + w / 2)}V{base}Z", SHADE, op=.5)]
    p += [path(f"M{n(x - w * .12)} {base - h * f}v{-h * .11}a{n(w * .12)} {n(w * .12)} 0 0 1 {n(w * .24)} 0v{h * .11}Z", "#8d7f5c") for f in (.25, .55)]
    if roof:
        p += [path(f"M{n(x - w * .65)} {base - h}L{n(x)} {n(base - h - w * 1.25)}L{n(x + w * .65)} {base - h}Z", GOLD, GOLD_DARK, 1),
              path(f"M{n(x)} {n(base - h - w * 1.25)}v-10", stroke=GOLD_DARK, sw=1.6), path(f"M{n(x)} {n(base - h - w * 1.25 - 10)}l11 3l-11 4Z", "#fbf8ee", GOLD_DARK, .8)]
    return "".join(p)


def citadel(cx, base, s=1.0):
    p = [path(f"M-150 0V-30H150V0Z", MARBLE, SHADE, 1)]
    p += [path(f"M{x} -30v-7h8v7Z", MARBLE, SHADE, .8) for x in range(-148, 142, 16)]
    for side in (-1, 1):
        p += [tower(side * 136, 0, 24, 56), tower(side * 92, 0, 20, 70), tower(side * 54, 0, 28, 62, False)]
        p += [path(f"M{side * 54 - 16} -62a16 16 0 0 1 32 0Z", GOLD, GOLD_DARK, 1)]
    p += [path("M-38 0V-62H38V0Z", MARBLE, SHADE, 1), path("M-34 -62C-34 -108 34 -108 34 -62Z", GOLD, GOLD_DARK, 1.2),
          path("M-14 -63C-14 -92 -6 -100 0 -102M14 -63C14 -92 6 -100 0 -102", stroke=GOLD_DARK, sw=1), path("M0 -101v-18", stroke=GOLD_DARK, sw=2.4), circle(0, -121, 4, GOLD),
          path("M-13 0V-26a13 15 0 0 1 26 0V0Z", "#8d7f5c"), path("M-30 -40v-9a5 6 0 0 1 10 0v9ZM20 -40v-9a5 6 0 0 1 10 0v9Z", "#8d7f5c")]
    return group(p, cx, base, s)


def soldier(x, y, s=1.0):
    p = [path("M-4 -8V0M4 -8V0", stroke="#6c5f3e", sw=3.4), path("M-8 -8L-5 -24H5L8 -8Z", MARBLE, GOLD_DARK, 1), circle(0, -29, 5, "#e6c39a"),
         path("M-6 -30a6 7 0 0 1 12 0Z", GOLD, GOLD_DARK, 1), path("M0 -37v-4", stroke=GOLD_DARK, sw=1.6),
         path("M11 0V-40", stroke="#8a6a32", sw=2), path("M11 -46l-3 7h6Z", "#e8eef2", "#6f7c86", .8),
         path("M-15 -23H-1V-14C-1 -8 -5 -5 -8 -3C-11 -5 -15 -8 -15 -14Z", GOLD, GOLD_DARK, 1.2), path("M-15 -18L-8 -13L-1 -18", stroke=MARBLE, sw=2.4)]
    return group(p, x, y, s)


def wheat(x, y, h, rng):
    lean = rng.uniform(-7, 7)
    p = [path(f"M{n(x)} {n(y)}Q{n(x)} {n(y - h * .6)} {n(x + lean)} {n(y - h)}", stroke="#b8932e", sw=1.4)]
    for k in range(5):
        for side in (-1, 1):
            p.append(ellipse(x + lean * (1 - k * .08) + side * 2.6, y - h + k * 4.6, 1.8, 4, "#d9ad3c", side * 24))
    return "".join(p)


def column(x, base, h, w):
    p = [path(f"M{n(x - w / 2)} {base}V{base - h}H{n(x + w / 2)}V{base}Z", MARBLE, SHADE, 1)]
    p += [path(f"M{n(x - w / 2 + w * f)} {base - 8}V{base - h + 8}", stroke=SHADE, sw=2) for f in (.25, .5, .75)]
    p += [path(f"M{n(x - w * .78)} {base - h}H{n(x + w * .78)}V{base - h - 9}H{n(x - w * .78)}Z", MARBLE, GOLD_DARK, 1),
          circle(x - w * .55, base - h + 2, w * .17, MARBLE, GOLD_DARK, 1.2), circle(x + w * .55, base - h + 2, w * .17, MARBLE, GOLD_DARK, 1.2),
          path(f"M{n(x - w * .72)} {base}H{n(x + w * .72)}V{base - 9}H{n(x - w * .72)}Z", MARBLE, GOLD_DARK, 1)]
    return "".join(p)


def laurel(p, rng):
    return vine(p, 2.4, GOLD_DARK, ("#c9a43c", "#d9bc5a", "#a98a2a"), rng, 9, 12)


def citadel_scene():
    rng = random.Random(9)
    top = []
    for k in range(36):    # first light, fanning out from behind the dome
        a = math.pi * (k / 35)
        top.append(poly([(890, 40), (890 + math.cos(a - .022) * 900, 40 + math.sin(a - .022) * 900), (890 + math.cos(a + .022) * 900, 40 + math.sin(a + .022) * 900)],
                        "#f2cd5c", op=.13 if k % 2 else .07))
    top.append(glow("sun", 890, 44, 190, "#ffe7a0", .75))
    top += [banner(x, 0, 34, h) for x, h in ((715, 104), (1065, 104), (1432, 118), (1536, 150))]
    top.append(citadel(890, 146, .93))
    top.append(path("M620 148H1160", stroke=GOLD_DARK, sw=3))
    top.append(path("M660 154H1120", stroke=GOLD, sw=1.5, op=.7))
    for k in range(1, 4):    # doves in an exact chevron
        top += [dove(782 - k * 3, 22 + k * 14, .5), dove(998 + k * 3, 22 + k * 14, .5, True)]
    top.append(dove(747, 76, .62))
    top.append(dove(1033, 76, .62, True))
    save("citadel-top", 1600, 300, top)

    perch = [path("M0 43H360", stroke=GOLD_DARK, sw=2)] + [soldier(34 + k * 42, 42, .9) for k in range(7)]
    perch += [path("M340 43V4", stroke="#8a6a32", sw=2.4), path("M340 6h-22l6 8l-6 8h22Z", MARBLE, GOLD_DARK, 1.2), circle(340, 3, 2.6, GOLD)]
    save("citadel-perch", 360, 44, perch)

    floor = []
    for i in range(12):    # a colonnade, every bay the same
        x = 40 + i * 138
        floor.append(path(f"M{x} 96C{x + 10} 46 {x + 128} 46 {x + 138} 96", stroke=SHADE, sw=12))
        floor.append(path(f"M{x} 96C{x + 10} 46 {x + 128} 46 {x + 138} 96", stroke=MARBLE, sw=7))
        floor.append(circle(x + 69, 57, 6, GOLD, GOLD_DARK, 1.4))
    floor += [column(40 + i * 138, 208, 104, 24) for i in range(12)]
    floor += [path(f"M0 {y}H1600V{y + 10}H0Z", MARBLE, SHADE, 1) for y in (208, 218)]
    floor += [wheat(x + rng.uniform(-3, 3), 262, rng.uniform(26, 46), rng) for x in range(4, 1600, 9)]
    floor += [soldier(x, 208, 1.7) for x in (109, 385, 661, 937, 1213, 1489)]
    floor += [banner(x, 96, 26, 70) for x in (247, 523, 799, 1075, 1351)]
    save("citadel-floor", 1600, 260, floor)

    corner = [path("M0 7H116C132 7 143 18 143 34V150", stroke=GOLD, sw=2.4), path("M30 13H112C128 13 137 22 137 38V118", stroke=GOLD_DARK, sw=1),
              laurel([(143, 80), (146, 36), (122, 4), (78, 7)], rng), circle(130, 20, 6, MARBLE, GOLD_DARK, 2)]
    save("citadel-corner", 150, 150, corner)
    foot = [path("M7 0V60C7 74 18 83 34 83H170", stroke=GOLD, sw=2.4), path("M13 8V54C13 68 22 77 38 77H130", stroke=GOLD_DARK, sw=1),
            laurel([(7, 36), (2, 70), (30, 88), (84, 83)], rng), circle(22, 68, 6, MARBLE, GOLD_DARK, 2)]
    save("citadel-foot", 170, 90, foot)

    for name, flip in (("citadel-left", False), ("citadel-right", True)):
        side = [column(16, 900, 870, 30), banner(52, 130, 30, 190), banner(52, 520, 30, 190), dove(58, 420, .8)]
        side += [laurel([(16, y), (44, y + 14), (-8, y + 46), (16, y + 80)], rng) for y in (40, 330, 730)]
        save(name, 90, 900, [group(side, 90, 0, flip=True)] if flip else side)


# ---------------------------------------------------------------- blue: the archive above the sea

SEA, SEA_DARK, SEA_LIGHT, FOAM, AQUA = "#2f74c0", "#1b4680", "#62a9e0", "#d6eefc", "#54c7d4"


def fish(x, y, s=1.0, color="#f0a04a", flip=False):
    p = [path("M-14 0C-6 -10 8 -10 16 0C8 10 -6 10 -14 0Z", color), path("M-12 0L-24 -8L-21 0L-24 8Z", color), path("M-2 -7Q4 -13 8 -6", color),
         circle(9, -2, 2.2, "#fff"), circle(9.5, -2, 1.2, "#0a1a2a"), path("M3 -5Q0 0 3 5", stroke="#0a1a2a", sw=.8, op=.4)]
    return group(p, x, y, s, flip=flip)


def jelly(x, y, s=1.0, color="#a9b8f8"):
    p = [path("M-16 0C-16 -22 16 -22 16 0C10 -4 6 3 0 -1C-6 3 -10 -4 -16 0Z", color, op=.85)]
    p += [path(f"M{k} 0q{-5 if k % 2 else 5} 9 0 18q{5 if k % 2 else -5} 9 0 17", stroke=color, sw=1.6, op=.75) for k in (-11, -5, 1, 7, 12)]
    return group(p, x, y, s)


def cloud(x, y, s=1.0, color="#cfe6fb", op=.55):
    p = [path("M-60 14C-66 -4 -40 -12 -30 -2C-28 -24 8 -30 16 -8C28 -22 56 -12 50 6C66 6 66 16 52 16Z", color, op=op),
         path("M-34 6a9 9 0 1 1 9 9M14 4a10 10 0 1 1 10 10", stroke=SEA_LIGHT, sw=1.6, op=.7)]
    return group(p, x, y, s)


def island(x, y, s=1.0):
    p = [path("M-52 0L-36 22L-22 20L-8 52L6 24L20 36L32 14L52 0Z", "#57708c"), path("M-8 52L6 24L20 36L32 14L52 0H8Z", "#43586f"),
         path("M-54 0C-30 -12 30 -12 54 0C30 7 -30 7 -54 0Z", "#6fa88a"),
         path("M-10 -4V-40H8V-4Z", "#dfe9f4", "#8fa6c0", 1), path("M-14 -40L-1 -62L12 -40Z", SEA, SEA_DARK, 1), path("M-4 -28a3 3 0 0 1 6 0v7h-6Z", "#f5c96a"),
         path("M14 -4V-24H28V-4Z", "#c4d4e6", "#8fa6c0", 1), path("M11 -24L21 -38L31 -24Z", SEA_LIGHT, SEA_DARK, 1),
         path("M-36 2C-40 30 -34 44 -40 70M-30 3C-32 26 -28 40 -31 58", stroke=FOAM, sw=2.4, op=.8), ellipse(-36, 72, 13, 4, FOAM, op=.45)]
    return group(p, x, y, s)


def orrery(cx, cy, r):
    p = [circle(cx, cy, r, "none", "#7fb8ec", 1.6, .8), circle(cx, cy, r * .93, "none", "#7fb8ec", .8, .6)]
    p += [path(f"M{n(cx + math.cos(a) * r * .93)} {n(cy + math.sin(a) * r * .93)}L{n(cx + math.cos(a) * r * (1.04 if k % 6 == 0 else 1))} {n(cy + math.sin(a) * r * (1.04 if k % 6 == 0 else 1))}",
               stroke="#a8d4ff", sw=1.4) for k, a in ((k, k * math.pi / 30) for k in range(60))]
    for rx, ry, turn, planet, at in ((r * .8, r * .3, -18, "#e9c86f", 2.6), (r * .66, r * .46, 36, "#54c7d4", 5.4), (r * .46, r * .18, 74, "#f2f7ff", .7)):
        p.append(ellipse(cx, cy, rx, ry, "none", turn, "#c9a85a", 1.3, .95))
        ct, st = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        px, py = math.cos(at) * rx, math.sin(at) * ry
        p.append(circle(cx + px * ct - py * st, cy + px * st + py * ct, 4.6, planet, SEA_DARK, 1))
    p.append(glow(f"core{int(cx)}{int(cy)}", cx, cy, r * .34, "#bfe4ff", .95))
    p.append(circle(cx, cy, r * .09, "#eaf6ff"))
    return "".join(p)


def drake(x, y, s=1.0, flip=False, color="#3f86cf", wing="#69b6ee"):
    p = [path("M-6 -4C-30 -40 -56 -34 -66 -20C-52 -24 -46 -16 -44 -10C-36 -18 -28 -14 -26 -6C-20 -12 -12 -8 -8 2Z", wing, SEA_DARK, 1),
         path("M-44 14C-28 4 -14 -4 2 -2C14 0 18 -10 26 -14C34 -18 44 -12 48 -6L36 -5C30 -4 26 4 18 9C4 17 -16 8 -44 14Z", color),
         path("M-44 14C-56 18 -62 10 -70 14", stroke=color, sw=3.4), path("M-70 14l-9 -5l3 9Z", color),
         path("M30 -15l-3 -11l9 9M38 -15l3 -10l4 11", color, color, 1), circle(36, -9, 1.6, "#fff2a8"),
         path("M2 -1C-6 -34 -30 -48 -44 -40C-30 -38 -26 -28 -26 -20C-16 -26 -8 -20 -8 -10C-2 -12 4 -8 8 -1Z", wing, SEA_DARK, 1)]
    return group(p, x, y, s, flip=flip)


def tentacle(p, width, color="#3a5fb0"):
    parts = [taper(p, width, width * .12, color, steps=36)]
    for k in range(3, 34, 3):
        t = k / 36
        (x, y), a, w = bez(p, t), heading(p, t), width * (1 - .88 * t)
        parts.append(circle(x + math.sin(a) * w * .26, y - math.cos(a) * w * .26, max(.8, w * .16), "#b9c9f4"))
    return "".join(parts)


def octopus(x, y, s=1.0):
    p = [tentacle([(-6, -8), (-20, 6), (-30, -6), (-36, -16)], 9), tentacle([(6, -8), (22, 6), (30, -4), (40, -2)], 9),
         tentacle([(-4, -6), (-8, 6), (-22, 4), (-24, 0)], 7), tentacle([(4, -6), (10, 8), (20, 2), (18, -4)], 7),
         path("M-15 -8C-20 -38 20 -38 15 -8C8 -2 -8 -2 -15 -8Z", "#3a5fb0"), circle(-6, -16, 4, "#fdfbe8"), circle(6, -16, 4, "#fdfbe8"),
         circle(-5.4, -15.4, 2, "#101830"), circle(5.4, -15.4, 2, "#101830")]
    return group(p, x, y, s)


def books(x, y, s=1.0):
    p = []
    for k, (w, color, dx) in enumerate(((46, "#24497f", 0), (40, "#2f8a96", 3), (44, "#5b3f8f", -2), (32, "#1f5fa8", 2))):
        top = -8 * (k + 1)
        p += [path(f"M{dx - w / 2} {top}h{w}v8h{-w}Z", color, "#0f1f40", .9), path(f"M{dx - w / 2 + 5} {top + 1.5}v5M{dx + w / 2 - 5} {top + 1.5}v5", stroke="#e9c86f", sw=1.2)]
    return group(p, x, y, s)


def hourglass(x, y, s=1.0):
    p = [path("M-11 -34H11M-11 0H11", stroke="#c9a85a", sw=3.4), path("M-9 -32C-9 -22 -2 -20 -2 -17C-2 -14 -9 -12 -9 -2H9C9 -12 2 -14 2 -17C2 -20 9 -22 9 -32Z", "#cfe8f8", "#7fb8ec", 1, .9),
         path("M-6 -27H6L0 -20Z M-7 -3Q0 -11 7 -3Z", "#e9c86f"), path("M0 -20V-8", stroke="#e9c86f", sw=.9), path("M-10 -34V0M10 -34V0", stroke="#8a6a32", sw=1.6)]
    return group(p, x, y, s)


def orb(x, y, s=1.0):
    p = [glow(f"orb{int(x)}{int(y)}", 0, -22, 24, "#8fd8ff", .8), circle(0, -22, 14, "#5fb6e8", "#d6eefc", 1.4),
         path("M-9 -24C-6 -32 4 -34 8 -30", stroke="#fff", sw=2.2), path("M-8 -20C0 -14 6 -24 -1 -24C-5 -24 -3 -19 1 -19", stroke="#e6f7ff", sw=1.2),
         path("M-13 0H13L8 -9H-8Z", "#c9a85a", "#7a5f22", 1)]
    return group(p, x, y, s)


def waves(y, color, height, step, shift, w=1600, bottom=260):
    d = f"M{-step + shift} {bottom}V{y}"
    x = -step + shift
    while x < w + step:
        d += f"C{x + step * .2} {y - height} {x + step * .55} {y - height * 1.15} {x + step * .72} {y - height * .45}C{x + step * .56} {y - height * .62} {x + step * .5} {y - height * .2} {x + step} {y}"
        x += step
    return path(d + f"V{bottom}Z", color)


def constellation(points, links):
    p = [path(f"M{points[a][0]} {points[a][1]}L{points[b][0]} {points[b][1]}", stroke="#8fc4f4", sw=.9, op=.7) for a, b in links]
    for x, y in points:
        p += [path(f"M{x} {y - 5}Q{x} {y} {x + 5} {y}Q{x} {y} {x} {y + 5}Q{x} {y} {x - 5} {y}Q{x} {y} {x} {y - 5}Z", "#cfe6ff")]
    return "".join(p)


def tide_scene():
    rng = random.Random(11)
    top = [constellation([(60, 40), (120, 18), (178, 52), (236, 30), (262, 78), (196, 96)], [(0, 1), (1, 2), (2, 3), (3, 4), (2, 5)]),
           constellation([(430, 14), (486, 34), (548, 16), (606, 42), (668, 20)], [(0, 1), (1, 2), (2, 3), (3, 4)]),
           constellation([(1150, 112), (1210, 136), (1280, 108), (1356, 130), (1420, 104)], [(0, 1), (1, 2), (2, 3), (3, 4)])]
    top += [circle(rng.uniform(0, 1600), rng.uniform(0, 170), rng.uniform(.7, 1.8), "#d6eaff", op=round(rng.uniform(.35, .9), 2)) for _ in range(110)]
    top += [orrery(890, 72, 76), cloud(200, 140, 1.3, op=.3), cloud(640, 132, 1.0, op=.3), cloud(1190, 24, 1.1, op=.35), cloud(1490, 132, 1.4, op=.3),
            island(1038, 92, .82), island(1500, 66, 1.0), island(1320, 112, .6), drake(766, 46, .82), drake(1140, 126, .42, True),
            cloud(758, 138, .8, op=.45), cloud(1020, 150, .9, op=.45)]
    save("tide-top", 1600, 300, top)

    perch = [path("M0 43H360", stroke=SEA_LIGHT, sw=1.6), books(40, 43, 1.0), hourglass(90, 42, 1.05), orb(136, 43, 1.0), octopus(218, 39, .98)]
    perch += [books(286, 43, .82), path("M320 43V32a8 4 0 0 1 16 0v11Z", "#1b4680", "#d6eefc", .8),
              path("M328 32C332 18 346 8 356 4C354 18 344 28 328 32Z", "#d6eefc", "#62a9e0", .8), path("M328 32L348 12", stroke="#62a9e0", sw=.8), fish(178, 12, .42, "#54c7d4")]
    save("tide-perch", 360, 44, perch)

    floor = [waves(168, "#2a63a8", 40, 190, 0), tentacle([(330, 260), (290, 180), (390, 150), (350, 66)], 46), tentacle([(440, 260), (500, 190), (430, 150), (482, 104)], 34),
             tentacle([(1210, 260), (1270, 170), (1160, 130), (1228, 46)], 50), tentacle([(1110, 260), (1070, 200), (1130, 164), (1088, 122)], 30),
             waves(202, "#225493", 34, 150, 60), waves(232, "#1b4680", 26, 120, 20), waves(254, "#143660", 18, 90, 40)]
    floor += [fish(x, y, s, c, f) for x, y, s, c, f in ((140, 214, 1.1, "#f0a04a", False), (172, 232, .8, "#f0a04a", False), (116, 238, .7, "#f0a04a", False),
              (690, 190, 1.2, "#54c7d4", True), (728, 208, .9, "#54c7d4", True), (655, 214, .7, "#54c7d4", True), (940, 236, 1.0, "#e8739a", False), (1400, 196, 1.3, "#e9c86f", True))]
    floor += [jelly(560, 120, 1.2), jelly(1010, 96, .9, "#c4a9f8"), jelly(1490, 110, 1.4), jelly(60, 100, .85, "#9fe0ea")]
    floor += [drake(820, 110, .9, True)]
    floor += [circle(rng.uniform(0, 1600), rng.uniform(150, 250), rng.uniform(1.5, 4), "none", FOAM, 1, .6) for _ in range(60)]
    save("tide-floor", 1600, 260, floor)

    swirl = "M20 7H131C141 7 147 13 145 20C143 25 137 24 137 19"
    corner = [path(swirl, stroke=SEA_LIGHT, sw=3.4), path("M44 13H112", stroke=AQUA, sw=1.8), path("M143 40C137 76 148 108 143 148", stroke=SEA_LIGHT, sw=2.6),
              path("M143 62C134 64 133 76 140 77C145 78 145 72 141 71", stroke=AQUA, sw=1.8), circle(97, 17, 2.4, "none", FOAM, 1.2), circle(135, 96, 2.2, "none", FOAM, 1.2),
              constellation([(56, 13), (76, 17), (92, 12)], [(0, 1), (1, 2)])]
    save("tide-corner", 150, 150, corner)
    foot = [waves(89, "#2a63a8", 8, 26, 0, 100, 90), waves(92, "#1b4680", 6, 20, 8, 72, 90), path("M6 6V62", stroke=SEA_LIGHT, sw=2.6), fish(40, 83, .3, "#f0a04a"),
            circle(11, 52, 2.4, "none", FOAM, 1.2), circle(13, 38, 1.8, "none", FOAM, 1.2)]
    save("tide-foot", 170, 90, foot)

    for name, flip in (("tide-left", False), ("tide-right", True)):
        side = []
        for x0, color, sway in ((6, "#1f7f86", 30), (20, "#2a9d8f", -24), (2, "#1a6070", 22)):
            x, y = x0, 900
            top_y = rng.uniform(120, 360)
            while y > top_y:
                side.append(taper([(x, y), (x + sway, y - 50), (x - sway, y - 90), (x, y - 140)], 10, 8, color))
                y -= 140
        side += [fish(46, 210, 1.0, "#f0a04a"), fish(54, 480, .8, "#54c7d4", True), jelly(50, 90, .9), jelly(44, 680, .7, "#c4a9f8")]
        side += [circle(rng.uniform(20, 70), rng.uniform(20, 880), rng.uniform(1.5, 4), "none", FOAM, 1.1, .7) for _ in range(16)]
        save(name, 90, 900, [group(side, 90, 0, flip=True)] if flip else side)


# ---------------------------------------------------------------- black: the swamp under the moon

DEAD, DEAD_DARK, BONE, VIOLET, SICKLY = "#4a3a52", "#2a1f31", "#e6dcc4", "#7a4a9a", "#9fd86a"


def raven(x, y, s=1.0, flip=False):
    p = [path("M-22 -6L-34 4L-16 -4Z", "#16101c"), path("M-20 -8C-14 -22 2 -28 12 -26C16 -32 26 -31 27 -24L37 -20L26 -18C24 -8 12 -2 -2 -3C-10 -3 -16 -4 -20 -8Z", "#1f1728", "#8b6fa8", .8),
         path("M-16 -10C-4 -20 8 -18 12 -12C2 -8 -8 -6 -16 -10Z", "#2e2340"), circle(21, -25, 1.8, "#ff5a4a"), path("M-2 -3v4M8 -4v5", stroke="#8b6fa8", sw=1.6)]
    return group(p, x, y, s, flip=flip)


def bat(x, y, s=1.0, rot=0):
    p = [path("M0 -2C6 -10 14 -12 24 -8C20 -7 19 -4 19 0C15 -3 12 -2 10 2C8 -1 5 0 3 4Z M0 -2C-6 -10 -14 -12 -24 -8C-20 -7 -19 -4 -19 0C-15 -3 -12 -2 -10 2C-8 -1 -5 0 -3 4Z", "#1f1728", "#7a5c96", .8),
         ellipse(0, 1, 3.4, 6, "#1f1728"), path("M-3 -4L-3 -10L0 -6L3 -10L3 -4Z", "#1f1728"), circle(-1.4, -3, .8, "#ff5a4a"), circle(1.4, -3, .8, "#ff5a4a")]
    return group(p, x, y, s, rot)


def web(cx, cy, r, start, end, op=.55):
    spokes = 7
    angles = [start + (end - start) * k / (spokes - 1) for k in range(spokes)]
    p = [path(f"M{n(cx)} {n(cy)}L{n(cx + math.cos(a) * r)} {n(cy + math.sin(a) * r)}", stroke="#cfc3dc", sw=.8, op=op) for a in angles]
    for f in (.25, .45, .65, .85):
        d = f"M{n(cx + math.cos(angles[0]) * r * f)} {n(cy + math.sin(angles[0]) * r * f)}"
        for a, b in zip(angles, angles[1:]):
            m = (a + b) / 2
            d += f"Q{n(cx + math.cos(m) * r * f * .86)} {n(cy + math.sin(m) * r * f * .86)} {n(cx + math.cos(b) * r * f)} {n(cy + math.sin(b) * r * f)}"
        p.append(path(d, stroke="#cfc3dc", sw=.8, op=op))
    return "".join(p)


def spider(x, y, s=1.0, thread=0):
    p = [path(f"M0 {-thread}V-6", stroke="#cfc3dc", sw=.8, op=.7)] if thread else []
    for side in (-1, 1):
        p += [path(f"M{side * 3} {k * 3 - 3}q{side * 9} {k * 2 - 8} {side * 13} {k * 5 - 1}", stroke="#171020", sw=1.6) for k in range(4)]
    p += [ellipse(0, 4, 6.5, 8, "#171020"), circle(0, -5, 4, "#171020"), circle(-1.5, -6, .9, "#ff5a4a"), circle(1.5, -6, .9, "#ff5a4a"), path("M-2 2l2 3l2 -3l-2 6Z", "#c33")]
    return group(p, x, y, s)


def candle(x, y, h, s=1.0):
    p = [glow(f"flame{int(x)}{int(y)}{int(h)}", 0, -h - 6, 17, "#ffb04a", .7), path(f"M-4 0V{-h}Q0 {-h - 3} 4 {-h}V0Z", BONE, "#a99a78", .8),
         path(f"M-4 {-h}q1 6 3 2q1 7 3 1", stroke="#fbf5e4", sw=1.8), path(f"M0 {-h - 2}c-4 -3 -1 -8 0 -11c2 4 5 7 0 11Z", "#ffb02e"), path(f"M0 {-h - 3}c-2 -2 0 -4 0 -5c1 2 2 3 0 5Z", "#fff2b0")]
    return group(p, x, y, s)


def skull(x, y, s=1.0):
    p = [path("M-13 -12C-15 -32 15 -32 13 -12C13 -8 10 -7 8 -6L7 0H-7L-8 -6C-10 -7 -13 -8 -13 -12Z", BONE, "#8d8168", 1),
         ellipse(-5.5, -14, 4, 4.6, "#22182a"), ellipse(5.5, -14, 4, 4.6, "#22182a"), path("M0 -10l-2.4 4h4.8Z", "#22182a"), path("M-4 -5v5M0 -5v5M4 -5v5", stroke="#8d8168", sw=1)]
    return group(p, x, y, s)


def coins(x, y, s=1.0):
    p = [ellipse(dx, dy, 7, 2.8, "#d9ad3c", 0, "#7a5c14", .9) for dx, dy in ((-10, -2), (-10, -5), (-10, -8), (2, -2), (2, -5), (13, -2), (-4, -1))]
    return group(p, x, y, s)


def grave(x, y, w, h, tilt, rng, cross=False):
    if cross:
        d = f"M{-w * .16} 0V{-h * .62}H{-w * .5}V{-h * .8}H{-w * .16}V{-h}H{w * .16}V{-h * .8}H{w * .5}V{-h * .62}H{w * .16}V0Z"
    else:
        d = f"M{-w / 2} 0V{-h + w / 2}A{w / 2} {w / 2} 0 0 1 {w / 2} {-h + w / 2}V0Z"
    p = [path(d, "#6d6478", "#2a2233", 1.6)]
    if not cross:
        p += [path(f"M{-w * .26} {-h * .62}H{w * .26}M{-w * .26} {-h * .48}H{w * .26}M{-w * .18} {-h * .34}H{w * .18}", stroke="#3a3146", sw=2)]
    p += [path(f"M{rng.uniform(-w * .2, w * .2):.1f} {-h * .9}l{rng.uniform(-5, 5):.1f} 10l{rng.uniform(-6, 6):.1f} 9", stroke="#2a2233", sw=1.2)]
    return group(p, x, y, rot=tilt)


def reeds(x, y, rng, h=40):
    p = []
    for k in range(5):
        dx, lean, tall = k * 5 - 10, rng.uniform(-9, 9), h * rng.uniform(.6, 1.1)
        p.append(path(f"M{n(x + dx)} {n(y)}Q{n(x + dx)} {n(y - tall * .6)} {n(x + dx + lean)} {n(y - tall)}", stroke="#5c6b3a", sw=1.7))
        if k % 2 == 0:
            p.append(ellipse(x + dx + lean, y - tall + 4, 2.6, 8, "#6b4a32", math.degrees(math.atan2(lean, tall))))
    return "".join(p)


def wisp(name, x, y, r=16):
    return glow(name, x, y, r, "#b8f58a", .85) + circle(x, y, r * .16, "#eaffd4")


def thorn(p, width, rng):
    parts = [taper(p, width, 1, DEAD)]
    for k in range(2, 20, 2):
        (x, y), a = bez(p, k / 20), heading(p, k / 20)
        side = 1 if k % 4 else -1
        nx, ny = -math.sin(a) * side, math.cos(a) * side
        parts.append(poly([(x + math.cos(a) * 3, y + math.sin(a) * 3), (x + nx * 9 + math.cos(a) * 4, y + ny * 9 + math.sin(a) * 4), (x - math.cos(a) * 3, y - math.sin(a) * 3)], DEAD))
    return "".join(parts)


def mire():
    rng = random.Random(13)
    top = [glow("halo", 892, 74, 150, "#a77fd0", .55), circle(892, 74, 56, "#e9e4cf", "#a99ac0", 2),
           circle(872, 58, 10, "#cfc8ae", op=.7), circle(910, 90, 14, "#cfc8ae", op=.6), circle(906, 52, 5, "#cfc8ae", op=.7), circle(866, 94, 6, "#cfc8ae", op=.6)]
    top += [web(0, 0, 150, 0, math.pi / 2), web(1600, 0, 130, math.pi / 2, math.pi)]
    for x, y, a, length, w in ((-10, 24, .2, 60, 16), (1610, 56, math.pi - .1, 104, 24), (1180, -10, 2.55, 70, 13), (610, -12, 1.2, 34, 9)):
        top.append(branches(x, y, a, length, w, 4, DEAD_DARK, rng, .62))
    top.append(taper([(1180, 58), (1070, 118), (900, 122), (742, 112)], 15, 3, DEAD_DARK))
    top.append(branches(760, 113, 3.6, 24, 4, 2, DEAD_DARK, rng))
    top.append(branches(952, 120, 1.15, 22, 5, 2, DEAD_DARK, rng))
    top += [raven(826, 113, 1.1), raven(968, 116, .9, True), spider(1054, 122, .9, 122), bat(746, 44, 1.0, -10), bat(776, 72, .62, 8), bat(1012, 34, .85, 12),
            bat(948, 62, .55, -14), bat(1120, 92, .7, -6), bat(130, 130, .8, 10), bat(1470, 128, .9, -12)]
    top += [ellipse(x, y, rng.uniform(90, 170), rng.uniform(8, 16), "#8c7aa8", op=.16) for x, y in ((180, 160), (640, 152), (900, 150), (1300, 164))]
    save("mire-top", 1600, 300, top)

    perch = [path("M0 43H360", stroke=VIOLET, sw=1.6), candle(22, 42, 20), candle(34, 42, 30), candle(46, 42, 14), skull(72, 42, .95), coins(116, 43, 1.1),
             raven(170, 41, 1.05), path("M204 43V28h30v15Z", "#e6dcc4", "#8d8168", 1), path("M208 33h22M208 37h18", stroke="#6b5f48", sw=1), circle(232, 40, 4.6, "#a3202c"),
             skull(264, 43, .72), candle(284, 42, 18), coins(312, 43, .9), spider(340, 24, .7, 24), wisp("wp1", 142, 18, 10)]
    save("mire-perch", 360, 44, perch)

    floor = [path("M0 206C200 196 420 214 640 204S1100 196 1340 208S1540 200 1600 204V260H0Z", "#2b2a3a")]
    floor += [ellipse(rng.uniform(0, 1600), rng.uniform(214, 256), rng.uniform(30, 90), rng.uniform(1.2, 2.6), "#6a5a86", op=.6) for _ in range(46)]
    floor += [branches(x, 220, -math.pi / 2 + lean, 66, 22, 4, DEAD_DARK, rng, .66) for x, lean in ((150, -.12), (1060, .16), (1530, -.2))]
    floor += [grave(x, 214, w, h, t, rng, c) for x, w, h, t, c in ((330, 46, 62, -8, False), (394, 30, 56, 12, True), (452, 40, 46, 4, False), (718, 52, 70, 7, False),
              (790, 34, 60, -13, True), (1210, 44, 58, -5, False), (1284, 36, 44, 14, False))]
    for x in range(520, 670, 18):    # a leaning iron fence
        floor.append(group([path("M0 0V-48", stroke="#1d1724", sw=4), path("M-4 -46L0 -57L4 -46Z", "#1d1724")], x, 214, rot=rng.uniform(-9, 9)))
    floor.append(path("M514 186L668 178M516 204L668 200", stroke="#1d1724", sw=3))
    hand = [path("M0 0V-30", stroke=BONE, sw=9)] + [path(f"M{a} -30L{b} {c}L{d} {e}", stroke=BONE, sw=4) for a, b, c, d, e in
            ((-4, -13, -44, -15, -58), (-1, -4, -52, -3, -68), (3, 7, -50, 9, -66), (5, 16, -42, 20, -54), (-6, -17, -28, -26, -34))]
    floor.append(group(hand, 892, 222, rot=-6))
    floor += [reeds(x, 236 + rng.uniform(-6, 14), rng, rng.uniform(40, 70)) for x in (24, 70, 250, 290, 470, 690, 950, 990, 1140, 1380, 1420, 1580)]
    floor += [snake([(1096, 246), (1140, 214), (1170, 262), (1220, 234)], 10, rng), skull(604, 240, 1.2), coins(640, 244, 1.3), raven(720, 143, 1.2), raven(1062, 122, 1.0, True)]
    floor += [wisp(f"w{k}", x, y, r) for k, (x, y, r) in enumerate(((214, 150, 24), (560, 116, 18), (850, 128, 15), (1340, 144, 26), (1460, 190, 16)))]
    save("mire-floor", 1600, 260, floor)

    corner = [web(150, 0, 46, math.pi / 2, math.pi, .75), spider(143, 56, .44, 56), thorn([(30, 5), (60, 11), (96, 0), (122, 7)], 2.4, rng)]
    save("mire-corner", 150, 150, corner)
    rose = [path("M30 74c-8 -8 0 -18 8 -14c10 -6 18 4 12 12c-4 8 -16 9 -20 2Z", "#8e1f36"), path("M34 66q8 -4 12 4q-8 6 -12 -4", stroke="#4f0f1f", sw=1.4), path("M44 76q2 8 -4 12", stroke=DEAD, sw=2)]
    foot = [thorn([(2, 0), (12, 40), (-3, 64), (8, 86)], 3.4, rng), thorn([(4, 88), (50, 93), (90, 79), (164, 88)], 3.4, rng), group(rose, 0, 49, .46)]
    save("mire-foot", 170, 90, foot)

    for name, flip in (("mire-left", False), ("mire-right", True)):
        side = [taper([(4, 900), (30, 660), (-8, 320), (8, 0)], 46, 20, DEAD_DARK)]
        side += [branches(12, y, rng.uniform(-.9, .3), 30, 9, 2, DEAD_DARK, rng) for y in (130, 330, 520, 730)]
        side += [web(6, 386, 74, -.2, 1.5), spider(48, 250, .8, 80), bat(52, 60, .8, 12), wisp("side" + str(int(flip)), 46, 610, 18), thorn([(20, 900), (64, 820), (8, 760), (46, 660)], 5, rng)]
        save(name, 90, 900, [group(side, 90, 0, flip=True)] if flip else side)


# ---------------------------------------------------------------- red: the mountains on fire

ROCK, ROCK_DARK, LAVA, FIRE, HOT = "#6e2f26", "#431a17", "#ff5a1f", "#ff9a1f", "#ffe06a"


def flame(x, y, s=1.0, lean=0):
    p = [path(f"M-12 0C-18 -14 -6 -20 -8 -30C0 -24 0 -18 2 -16C2 -28 {8 + lean} -34 {6 + lean} -46C18 -34 20 -20 14 -12C18 -14 20 -18 20 -20C24 -10 20 0 10 0Z", LAVA),
         path(f"M-7 0C-10 -10 -2 -13 -2 -20C3 -15 2 -11 4 -10C5 -18 {10 + lean * .6} -22 {9 + lean * .6} -28C16 -20 14 -8 10 0Z", FIRE),
         path("M-2 0C-4 -6 2 -8 2 -13C7 -8 8 -4 6 0Z", HOT)]
    return group(p, x, y, s)


def bolt(x, y, s=1.0, rot=0):
    p = [path("M0 0L14 0L4 26L14 26L-14 74L-4 36L-14 36Z", "#ffd84a", "#fff6c8", 1.6)]
    return group(p, x, y, s, rot)


def mountains(points, base, fill):
    return path("M" + " L".join(f"{x} {y}" for x, y in points) + f" L{points[-1][0]} {base} L{points[0][0]} {base} Z", fill)


def ridge(rng, x0, x1, low, high, step):
    pts, x = [(x0, low)], x0
    while x < x1:
        x += step * rng.uniform(.7, 1.3)
        pts.append((round(min(x, x1)), round(high + rng.uniform(-10, 18))))
        x += step * rng.uniform(.6, 1.1)
        pts.append((round(min(x, x1)), round(low - rng.uniform(-6, 22))))
    return pts


def dragon(x, y, s=1.0, flip=False, breath=True):
    body, wing = "#8f1d17", "#c2361f"
    p = [path("M-4 -6C-18 -48 -50 -56 -78 -44C-62 -44 -58 -36 -58 -28C-46 -36 -38 -30 -38 -20C-26 -28 -16 -20 -12 -6Z", wing, "#4a0d0a", 1.2),
         path("M-40 16C-24 6 -12 -6 6 -6C18 -6 20 -22 34 -26C42 -28 52 -22 58 -16L44 -15C36 -14 34 -4 24 6C10 20 -14 8 -40 16Z", body, "#4a0d0a", 1),
         path("M-40 16C-60 24 -68 8 -82 14C-90 18 -94 26 -88 30", stroke=body, sw=5), path("M-88 30l-10 -2l6 10Z", body),
         path("M36 -26L28 -40L42 -28M46 -25L44 -40L52 -24", body, "#4a0d0a", 1.4), circle(46, -20, 2, HOT),
         path("M4 -5C2 -46 -22 -70 -50 -68C-34 -60 -34 -52 -32 -44C-22 -50 -14 -44 -14 -34C-4 -40 4 -34 6 -26C10 -28 16 -26 18 -22C14 -14 10 -10 4 -5Z", "#d8481f", "#4a0d0a", 1.2),
         path("M-2 13l-4 12M16 8l6 12", stroke=body, sw=4)]
    p += [poly([(-30 + k * 11, 8 - k * 4), (-27 + k * 11, -1 - k * 4), (-23 + k * 11, 6 - k * 4)], wing) for k in range(3)]
    if breath:
        p += [path("M56 -14C74 -18 84 -6 104 -10C96 -2 108 2 118 2C102 6 100 12 88 8C86 16 70 10 56 -10Z", FIRE), path("M56 -13C70 -14 78 -6 92 -6C80 -2 74 4 56 -11Z", HOT)]
    return group(p, x, y, s, flip=flip)


def goblin(x, y, s=1.0, flip=False, torch=True):
    skin = "#c9562f"
    p = [path("M-5 -8L-8 0M5 -8L9 0", stroke=skin, sw=3.6), path("M-8 -7L-6 -21H6L8 -7Z", "#5a3a24"), circle(0, -28, 9, skin),
         path("M-7 -31L-22 -37L-8 -24ZM7 -31L22 -37L8 -24Z", skin), circle(-3.4, -30, 2.2, HOT), circle(3.4, -30, 2.2, HOT), circle(-3, -30, 1, "#1a0a04"), circle(3.8, -30, 1, "#1a0a04"),
         path("M-5 -24Q0 -20 5 -24Z", "#3a120a"), path("M-3 -23.4l1.4 2l1.4 -2M1 -23l1.4 2l1.4 -2", fill="#fff")]
    if torch:
        p += [path("M5 -18L15 -20", stroke=skin, sw=3), path("M15 -10V-28", stroke="#7a5030", sw=2.6), flame(15, -27, .34)]
    p += [path("M-5 -18L-13 -13", stroke=skin, sw=3)]
    return group(p, x, y, s, flip=flip)


def bomb(x, y, s=1.0):
    p = [circle(0, -12, 12, "#241418", "#7a4a44", 1), path("M-6 -16Q-3 -21 2 -21", stroke="#b98a84", sw=2), path("M4 -23h6v-6h-6Z", "#4a3036"),
         path("M7 -29q4 -9 14 -7", stroke="#c9a070", sw=1.6), glow(f"fuse{int(x)}{int(y)}", 22, -36, 10, HOT, 1),
         path("M22 -43l2 5l5 -2l-3 5l4 3l-6 0l-2 6l-2 -6l-5 1l4 -4l-3 -4l5 1Z", HOT)]
    return group(p, x, y, s)


def salamander(x, y, s=1.0, flip=False):
    p = [taper([(-30, -3), (-18, -16), (-2, 2), (14, -8)], 2, 11, LAVA), ellipse(18, -9, 9, 6, LAVA, -10), circle(21, -12, 1.8, "#1a0a04"),
         path("M-10 -6l-5 7M-4 -5l5 6M6 -6l-3 7M12 -6l6 6", stroke="#d8401a", sw=2.6)]
    p += [circle(a, b, 1.6, HOT) for a, b in ((-20, -8), (-10, -8), (0, -6), (8, -7))]
    p += [flame(-4, -12, .22), flame(-18, -11, .16)]
    return group(p, x, y, s, flip=flip)


def cracks(rng, x, y, length, angle, width=3):
    pts = [(x, y)]
    for _ in range(4):
        angle += rng.uniform(-.6, .6)
        x, y = x + math.cos(angle) * length / 4, y + math.sin(angle) * length / 4
        pts.append((x, y))
    d = "M" + " L".join(f"{n(a)} {n(b)}" for a, b in pts)
    return path(d, stroke=LAVA, sw=width) + path(d, stroke=HOT, sw=max(.6, width * .32))


def embers(rng, count, x0, x1, y0, y1):
    return "".join(circle(rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(.8, 2.6), rng.choice((FIRE, HOT, LAVA)), op=round(rng.uniform(.4, .95), 2)) for _ in range(count))


def wildfire():
    rng = random.Random(17)
    top = [glow("blaze", 896, 80, 220, "#ff6a1f", .6), mountains(ridge(rng, -20, 1620, 176, 118, 54), 200, "#5a241f")]
    top.append(path("M792 176L862 76L880 88L894 72L912 86L928 78L1000 176Z", ROCK_DARK))
    top.append(path("M862 76L880 88L894 72L912 86L928 78L918 98L902 92L890 108L876 96L868 100Z", LAVA))
    top += [path("M876 92C866 116 880 128 858 148S852 168 836 176", stroke=LAVA, sw=5), path("M912 90C926 118 912 134 936 152S944 168 958 176", stroke=LAVA, sw=4),
            path("M894 100C890 130 902 140 894 176", stroke=FIRE, sw=3)]
    top += [flame(880, 82, .8, -4), flame(902, 80, 1.05, 6), flame(918, 84, .6)]
    top.append(mountains(ridge(rng, -20, 1620, 204, 168, 40), 214, "rgba(67,26,23,.55)"))
    top += [bolt(1046, 0, 1.15, -8), bolt(712, 6, .8, 12), bolt(1490, 0, 1.2, -16), dragon(778, 74, .78), dragon(1138, 118, .42, True, False)]
    top.append(embers(rng, 120, 0, 1600, 10, 170))
    top.append(embers(rng, 40, 800, 1000, 0, 90))
    save("wildfire-top", 1600, 300, top)

    perch = [path("M0 43H360", stroke=LAVA, sw=2.4)] + [flame(x, 43, rng.uniform(.3, .6), rng.uniform(-4, 4)) for x in (10, 24, 130, 146, 250, 262, 344, 354)]
    perch += [goblin(62, 42, 1.0), bomb(100, 43, .92), salamander(196, 42, 1.0), goblin(298, 42, .92, True), embers(rng, 20, 0, 360, 4, 34)]
    save("wildfire-perch", 360, 44, perch)

    floor = [mountains(ridge(rng, -20, 1620, 190, 96, 70), 262, "#5a241f"), mountains(ridge(rng, -20, 1620, 222, 160, 44), 262, ROCK_DARK)]
    floor.append(path("M0 232C180 220 330 246 520 234S860 222 1040 238S1420 224 1600 232V260H0Z", "#2a0f10"))
    floor += [cracks(rng, x, rng.uniform(236, 254), rng.uniform(50, 120), rng.uniform(-.3, .3), 3.4) for x in range(20, 1600, 96)]
    floor += [cracks(rng, x, 170, 62, math.pi / 2, 3) for x in (140, 610, 1090, 1470)]
    floor += [flame(x, 240 + rng.uniform(-6, 10), rng.uniform(.6, 1.5), rng.uniform(-8, 8)) for x in range(30, 1600, 74)]
    floor += [dragon(420, 96, 1.2), goblin(760, 232, 1.7), goblin(816, 236, 1.4, True), bomb(866, 238, 1.4), salamander(1130, 240, 1.8), bolt(980, 20, 1.6, 10), bolt(1340, 34, 1.3, -14)]
    floor.append(embers(rng, 90, 0, 1600, 80, 236))
    save("wildfire-floor", 1600, 260, floor)

    def seam(d, width):
        return path(d, stroke=LAVA, sw=width) + path(d, stroke=HOT, sw=width * .32)

    corner = [seam("M150 5L128 11L108 4L84 10L62 5L40 8", 3.2), seam("M144 0L139 26L147 48L139 74L146 102L141 130", 3), seam("M128 11L120 19L122 27", 2),
              bolt(141, 20, .3, 8), embers(rng, 8, 70, 148, 3, 16), embers(rng, 8, 134, 148, 20, 120)]
    save("wildfire-corner", 150, 150, corner)
    foot = [path("M0 80L12 84L24 81L44 87L84 86L120 90H0Z", ROCK_DARK), flame(11, 90, .28, -3), flame(22, 90, .2, 4), flame(32, 90, .14),
            seam("M6 88L30 89L52 86L76 89L96 87", 1.8), embers(rng, 6, 2, 16, 24, 70), embers(rng, 6, 20, 80, 74, 86)]
    save("wildfire-foot", 170, 90, foot)

    for name, flip in (("wildfire-left", False), ("wildfire-right", True)):
        side = [path("M0 0L26 40L18 130L40 210L22 330L44 420L20 540L38 640L24 760L46 900H0Z", ROCK_DARK), path("M0 90L14 160L8 300L22 420L6 600L18 700L8 900H0Z", ROCK)]
        side += [cracks(rng, 2, y, 46, rng.uniform(.3, 1.2), 3) for y in (60, 230, 400, 560, 720)]
        side += [flame(32, 212, .5), flame(36, 646, .6), flame(30, 880, 1.2), embers(rng, 40, 20, 80, 10, 890)]
        save(name, 90, 900, [group(side, 90, 0, flip=True)] if flip else side)


THEMES = {"overgrowth": forest, "citadel": citadel_scene, "tide": tide_scene, "mire": mire, "wildfire": wildfire}

if __name__ == "__main__":
    for draw in THEMES.values():
        draw()
    stamp()
    total = sum(os.path.getsize(os.path.join(OUT, name)) for name in os.listdir(OUT))
    print("wrote", len(os.listdir(OUT)), "pictures,", total // 1024, "KB, into", OUT)
