"""A lowest and a highest price, typed: two boxes that stay together. Collection's Browse cards, Find a commander and the compare
report all use this one. The label says which price is meant; the boxes are {prefix}-pmin and {prefix}-pmax.

A limit is one box of the same look (price_max_html), as on the Deck Builder's Price limit.
"""
from __future__ import annotations

import html

PRICE_RANGE_CSS = """.price-range { display:inline-flex; flex-wrap:wrap; align-items:center; gap:6px 8px; }
.price-range .pr-label { color:var(--text-dim); font-size:0.82rem; }
.price-range .pr-boxes { display:inline-flex; align-items:center; gap:8px; white-space:nowrap; color:var(--text-dim); font-size:0.82rem; }
.price-range input[type=number] { width:104px; margin:0; padding:7px 10px; border:1px solid var(--card-border); border-radius:8px; background:var(--bg); color:var(--text); font-size:0.85rem; }
@media (max-width: 480px) { .price-range input[type=number] { width:96px; } }"""


def price_max_html(box_id: str, label: str, title: str) -> str:
    return (f'<span class="price-range"><span class="pr-label" title="{html.escape(title)}">{html.escape(label)} $</span><span class="pr-boxes">'
            f'<input type="number" id="{box_id}" min="0" step="0.01" placeholder="no limit" aria-label="{html.escape(label)}" autocomplete="off"></span></span>')


def price_range_html(prefix: str, label: str, title: str) -> str:
    def box(end: str, hint: str, aria: str) -> str:
        return f'<input type="number" id="{prefix}-{end}" min="0" step="0.01" placeholder="{hint}" aria-label="{aria}" autocomplete="off">'

    return (f'<span class="price-range"><span class="pr-label" title="{html.escape(title)}">{html.escape(label)} $</span><span class="pr-boxes">'
            + box("pmin", "min", "Lowest price") + "to" + box("pmax", "max", "Highest price") + "</span></span>")
