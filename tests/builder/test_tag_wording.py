"""Plain wording for Oracle Tag names in the reasons next to suggested cards."""
from brewlist.tag_wording import _NOISE, _PLAIN, is_noise, plain_tag

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


check("a common tag is put in plain words", plain_tag("force draw") == "makes players draw cards", plain_tag("force draw"))
check("'egg' says what it is", "sacrifice" in plain_tag("egg"))
check("a synergy tag reads as synergy", plain_tag("synergy-artifact") == "artifact synergy" and plain_tag("synergy-artifact-creature") == "artifact creature synergy")
check("a tag that already reads plainly is unchanged", plain_tag("gives flying") == "gives flying" and plain_tag("gains haste") == "gains haste")
check("a tag with no translation keeps its own name rather than a guess", plain_tag("tome") == "tome" and plain_tag("some brand new tag") == "some brand new tag")
check("tags that say nothing about a deck are noise", is_noise("per-player") and is_noise("mini refund") and not is_noise("group slug"))
check("nothing is both translated and noise", not (set(_PLAIN) & _NOISE), set(_PLAIN) & _NOISE)
check("no translation is empty or the same as the tag", all(v and v != k for k, v in _PLAIN.items()), [k for k, v in _PLAIN.items() if v == k])
print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
