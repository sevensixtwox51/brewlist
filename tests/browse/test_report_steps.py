"""The report's analysis counts the same steps as the Deck Builder's Analyze: they run the same checks, so a step one of them
loads without counting lets it say it is done while that table is still coming."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from brewlist import analysis_ui  # noqa: E402

failures = []


def check(what, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f"  {detail}"))
    if not ok:
        failures.append(what)


def steps(text):
    return dict(re.findall(r"(\w+): '([^']+)'", text))


app = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
builder = steps(re.search(r"const ANALYZE_STAGES = \{\{(.*?)\}\};", app).group(1))
js = analysis_ui.ANALYSIS_JS
report = steps(re.search(r"const stages = \{(.*?)\};", js).group(1))
check("same steps, same names, same order", list(builder.items()) == list(report.items()), f"builder {builder} report {report}")
for key in report:
    check(f"the report marks '{key}' done", f"done('{key}')" in js)
check("the land table is done only when its own answer is in", "post('/builder/land-curve'" in js
      and re.search(r"post\('/builder/land-curve'[^\n]*done\('land'\)", js) is not None)

print("FAILURES:", failures or "none")
raise SystemExit(1 if failures else 0)
