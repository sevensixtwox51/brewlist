"""Writes static/brew-loader.svg: the logo, animated. The five mana pips bubble up out of the pot, one after another, to
their places in the logo and pop. Also writes static/logo-brew.svg, the same on the logo's dark tile, which the title's
logo shows while it is hovered. Built from static/logo.svg, so run this again if the logo changes:
    python3 scripts/make_brew_loader.py
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BREW_X, BREW_Y = 128, 156          # where a pip surfaces
SURFACE = 152                      # the middle of the brew's ellipse
SECONDS = 2.5                      # one pip's trip; the five are spread evenly over it
ORDER = ["W", "U", "B", "R", "G"]   # the order they come up


def build(logo: str, tile: bool = False) -> str:
    """The animated logo; with `tile`, on the logo's own dark square and framed as the logo is."""
    pips = re.findall(r'<circle cx="(\d+)" cy="(\d+)" r="(\d+)" fill="#14110f"/>\s*(<svg [^>]*?x=.*?</svg>)', logo, re.S)
    assert len(pips) == 5, "expected the logo's five pips"
    pips.sort(key=lambda p: next(i for i, letter in enumerate(ORDER) if f'data-mana="{letter}"' in p[3]))
    pot = logo[logo.index('<g stroke="#e9c46a"'):logo.rindex("</svg>")].strip()

    css, art = [], []
    for i, (cx, cy, r, mark) in enumerate(pips):
        dx, dy = BREW_X - int(cx), BREW_Y - int(cy)
        css.append(
            f"@keyframes rise{i} {{ 0% {{ transform:translate({dx}px,{dy}px) scale(.2); opacity:0; }} 8% {{ opacity:1; }}"
            f" 50% {{ transform:translate(0,0) scale(1); }} 70% {{ transform:translate(0,-8px) scale(1); opacity:1; }}"
            f" 84%, 100% {{ transform:translate(0,-15px) scale(1.25); opacity:0; }} }}"
        )
        css.append(f".p{i} {{ transform-origin:{cx}px {cy}px; animation:rise{i} {SECONDS}s cubic-bezier(.3,.6,.4,1) "
                   f"{-(SECONDS - i * SECONDS / 5):g}s infinite; }}")
        art.append(f'<g class="pip p{i}"><circle cx="{cx}" cy="{cy}" r="{r}" fill="#14110f"/>\n{mark}</g>')

    backdrop = re.findall(r"^<rect [^\n]*/>$", logo[:logo.index("<circle")], re.M)   # the tile and its edge
    bubbles = []
    for i, (x, y, r) in enumerate([(98, 152, 6), (150, 150, 7), (172, 153, 4), (121, 155, 5), (84, 154, 3)]):
        bubbles.append(f'<circle class="bub" cx="{x}" cy="{y}" r="{r}" style="transform-origin:{x}px {y}px;'
                       f'animation-delay:{-i * 0.23:g}s;animation-duration:{0.9 + i * 0.13:g}s"/>')

    style = "\n".join([
        ".bub { fill:#a8ecbb; animation:bub 1s ease-in infinite; }",
        "@keyframes bub { 0% { transform:translateY(2px) scale(.2); opacity:0; } 30% { opacity:1; } "
        "80% { transform:translateY(-9px) scale(1); opacity:.9; } 100% { transform:translateY(-12px) scale(1.5); opacity:0; } }",
        *css,
        "@media (prefers-reduced-motion: reduce) { .pip, .bub { animation:none; } }",    # still: simply the logo
    ])
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {0 if tile else -12} 256 256" width="256" height="256">',
        "<title>Brewing</title>",
        f"<style>\n{style}\n</style>",
        *(backdrop if tile else []),
        # a pip is only seen above the surface or inside the brew, so it comes up out of the liquid, not through the pot
        f'<clipPath id="above"><rect x="-20" y="-40" width="296" height="{SURFACE + 40}"/>'
        f'<ellipse cx="128" cy="{SURFACE}" rx="63" ry="10"/></clipPath>',
        pot,
        *bubbles,
        '<g clip-path="url(#above)">',
        *art,
        "</g>",
        "</svg>",
        "",
    ])


if __name__ == "__main__":
    with open(os.path.join(ROOT, "static", "logo.svg"), encoding="utf-8") as f:
        source = f.read()
    for name, tile in (("brew-loader.svg", False), ("logo-brew.svg", True)):
        out = build(source, tile)
        with open(os.path.join(ROOT, "static", name), "w", encoding="utf-8") as f:
            f.write(out)
        print(f"static/{name}: {len(out)} bytes")
