"""The Deck Builder's top panel is one row of controls after another: every button is the small size and every control the same
height, as in the filter rows below it, so none sits taller or lower than its neighbour."""
import re

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


page = A.app.test_client().get("/builder").get_data(as_text=True)
panel = page[page.index('<div class="card builder-top">'):page.index('<div class="builder-layout">')]
for ident in ('id="save-btn"', 'id="new-deck-btn"', 'id="report-btn"', 'id="guided-suggest-btn"', 'id="suggest-btn"', 'id="set-selection-btn"',
              "data-random-commander"):
    tag = re.search(r"<(?:a|button)\b[^>]*\s" + ident + r"[^>]*>", panel)
    classes = tag and re.search(r'class="([^"]*)"', tag.group(0))
    check(f"{ident} is a small button", classes and {"btn", "small"} <= set(classes.group(1).split()), tag and tag.group(0))

rules = {s.strip(): body for heads, body in re.findall(r"(?m)^(\.builder-top [^{]+)\{([^}]*height:38px[^}]*)\}", page) for s in heads.split(",")}
for selector in (".builder-top .action-group > .btn:not([hidden])", ".builder-top .more-menu > summary",
                 ".builder-top .set-selection-field > .btn", ".builder-top input[type=text]", ".builder-top select"):
    check(f"one control height for {selector}", "height:38px" in rules.get(selector, ""), sorted(rules))

print("FAILURES:", fails if fails else "none")
