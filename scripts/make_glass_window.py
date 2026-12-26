#!/usr/bin/env python3
"""Draws the Stained Glass theme's background, static/looks/glass-window.svg: Brewlist's own window, with a rose in the
five card colours, seven arched lights below it and irregular leaded panes around them. The same seed gives the same
window every time."""
from __future__ import annotations

import math
import os
import random

from stamp_art import stamp

WIDTH, HEIGHT = 1600, 1000
LEAD = "#0d0b12"
WHITE = ("#e8d48a", "#f2e6b0", "#cfb45c")
BLUE = ("#1f5fbf", "#3a7ad6", "#17488f")
BLACK = ("#5b3586", "#7446a6", "#3d2260")
RED = ("#b3232b", "#d14038", "#861820")
GREEN = ("#1f7a45", "#2f9a5a", "#155a32")
CARD_COLOURS = (WHITE, BLUE, BLACK, RED, GREEN)
AMBER = ("#d9901f", "#eeac3a", "#ab6c10")
FIELD = ("#1d3f7a", "#24587a", "#2c2f6e", "#43296a", "#1c5560", "#2a4f91", "#35205a", "#17406a", "#7a4a1a", "#6d1f33", "#1d5c42")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "looks", "glass-window.svg")


def point(cx, cy, r, turn):
    """A point on a circle; `turn` is in turns from the top, clockwise."""
    a = turn * 2 * math.pi - math.pi / 2
    return f"{cx + r * math.cos(a):.1f} {cy + r * math.sin(a):.1f}"


def pane(d, fill, lead=6):
    return f'<path d="{d}" fill="{fill}" stroke="{LEAD}" stroke-width="{lead}" stroke-linejoin="round"/>'


def disc(cx, cy, r, fill, lead=6):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{LEAD}" stroke-width="{lead}"/>'


def wedge(cx, cy, inner, outer, start, end):
    return (f"M{point(cx, cy, outer, start)} A{outer} {outer} 0 0 1 {point(cx, cy, outer, end)} "
            f"L{point(cx, cy, inner, end)} A{inner} {inner} 0 0 0 {point(cx, cy, inner, start)} Z")


def clip(poly, a, b, c):
    """The part of `poly` where a*x + b*y <= c."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        dp, dq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if dp <= 0:
            out.append(p)
        if (dp < 0 < dq) or (dq < 0 < dp):
            t = dp / (dp - dq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def field(rng):
    """Irregular panes covering everything: each is the ground nearest one of a scatter of points."""
    seeds = [(x + rng.uniform(-42, 42), y + rng.uniform(-42, 42)) for x in range(20, WIDTH + 60, 112) for y in range(20, HEIGHT + 60, 112)]
    parts = []
    for sx, sy in seeds:
        poly = [(0, 0), (WIDTH, 0), (WIDTH, HEIGHT), (0, HEIGHT)]
        for tx, ty in seeds:
            if (tx, ty) != (sx, sy) and abs(tx - sx) < 330 and abs(ty - sy) < 330:
                poly = clip(poly, tx - sx, ty - sy, (tx * tx + ty * ty - sx * sx - sy * sy) / 2)
        if len(poly) > 2:
            points = " ".join(f"{x:.0f},{y:.0f}" for x, y in poly)
            parts.append(f'<polygon points="{points}" fill="{rng.choice(FIELD)}" stroke="{LEAD}" stroke-width="6" stroke-linejoin="round"/>')
    return parts


def rose(cx, cy):
    parts = [disc(cx, cy, 252, AMBER[2], 14)]
    for i in range(30):    # the rim
        parts.append(pane(wedge(cx, cy, 216, 250, i / 30, (i + 1) / 30), (WHITE[0], RED[0], AMBER[0])[i % 3]))
    for i in range(10):    # the ground behind the petals
        parts.append(pane(wedge(cx, cy, 80, 216, (i - .5) / 10, (i + .5) / 10), ("#132a58", "#1c3a70")[i % 2]))
    for i in range(10):    # petals: the five card colours, twice round
        colour, turn = CARD_COLOURS[i % 5], i / 10
        tip = point(cx, cy, 208, turn)
        parts.append(pane(f"M{point(cx, cy, 80, turn - .034)} Q{point(cx, cy, 168, turn - .066)} {tip} "
                          f"Q{point(cx, cy, 168, turn + .066)} {point(cx, cy, 80, turn + .034)} Z", colour[0]))
        parts.append(pane(f"M{point(cx, cy, 92, turn)} Q{point(cx, cy, 148, turn - .032)} {point(cx, cy, 176, turn)} "
                          f"Q{point(cx, cy, 148, turn + .032)} {point(cx, cy, 92, turn)} Z", colour[1], 4))
        x, y = point(cx, cy, 182, turn + .05).split()
        parts.append(disc(x, y, 17, AMBER[1], 5))
    for i in range(5):
        parts.append(pane(wedge(cx, cy, 30, 82, i / 5, (i + 1) / 5), CARD_COLOURS[i][1]))
    parts.append(disc(cx, cy, 32, AMBER[1]))
    return parts


def arch(x, half, top, bottom):
    spring = top + half * 1.35
    return (f"M{x - half} {bottom} L{x - half} {spring} Q{x - half} {top + half * .45} {x} {top} "
            f"Q{x + half} {top + half * .45} {x + half} {spring} L{x + half} {bottom} Z")


def lancet(index, x, colour, accent, rng):
    top, half = 500, 92
    parts = [pane(arch(x, half, top, HEIGHT + 20), AMBER[2], 14), f'<clipPath id="l{index}"><path d="{arch(x, half - 18, top + 30, HEIGHT + 20)}"/></clipPath>',
             f'<g clip-path="url(#l{index})">']
    rows = list(range(top + 20, HEIGHT + 100, 78))
    for y in rows:    # two curved panes to a row
        parts.append(pane(f"M{x - half} {y} Q{x - half / 2} {y - 26} {x} {y} L{x} {y + 78} Q{x - half / 2} {y + 52} {x - half} {y + 78} Z", rng.choice(colour)))
        parts.append(pane(f"M{x} {y} Q{x + half / 2} {y - 26} {x + half} {y} L{x + half} {y + 78} Q{x + half / 2} {y + 52} {x} {y + 78} Z", rng.choice(colour)))
    parts.append("</g>")
    parts.append(f'<path d="{arch(x, half - 18, top + 30, HEIGHT + 20)}" fill="none" stroke="{LEAD}" stroke-width="7"/>')
    middle = 690
    parts.append(disc(x, middle, 52, AMBER[0], 8))
    for i in range(4):
        parts.append(pane(wedge(x, middle, 12, 40, (i - .5) / 4, (i + .5) / 4), accent[i % 2], 5))
    parts.append(disc(x, middle, 13, WHITE[1], 5))
    return parts


def build() -> str:
    rng = random.Random(1993)
    parts = [f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{LEAD}"/>'] + field(rng)
    lights = ((BLUE, AMBER), (RED, BLUE), (GREEN, WHITE), (WHITE, RED), (BLACK, GREEN), (RED, WHITE), (BLUE, BLACK))
    for i, (colour, accent) in enumerate(lights):
        parts += lancet(i, 90 + i * 237, colour, accent, rng)
    parts += rose(800, 250)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" preserveAspectRatio="xMidYMin slice">'
            + "".join(parts) + "</svg>\n")


if __name__ == "__main__":
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(build())
    stamp()
    print("wrote", OUT, os.path.getsize(OUT), "bytes")
