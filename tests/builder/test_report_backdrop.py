"""The comparison report's commander backdrop fades in once its picture has loaded (the same behaviour as the Deck Builder's)."""
import os
import re
import subprocess
import tempfile

from brewlist import brewlist_core as core

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


t = core.HTML_TEMPLATE
check("the backdrop starts invisible with an opacity transition", re.search(r"body::before \{\{[^}]*opacity: 0;\s*transition: opacity", t) is not None)
check("a class on the body shows it", "body.has-backdrop::before {{ opacity: 1; }}" in t)
check("reduced motion drops the transition", "prefers-reduced-motion: reduce) {{ body::before {{ transition: none; }} }}" in t)
check("a page without scripts still shows it", "<noscript><style>body::before {{ opacity: 1; }}</style></noscript>" in t)
check("the picture is preloaded before the class is added", "new Image()" in t and "classList.add('has-backdrop')" in t)
check("the picture is dimmed, not blurred", "blur(6px)" not in t)
script = t.split("The commander picture behind the page waits")[1].split("</script>")[0]
script = "// " + script.replace("{{", "{").replace("}}", "}")      # what .format() turns the doubled braces into
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "s.js")
    with open(path, "w") as f:
        f.write(script)
    done = subprocess.run(["node", "--check", path], capture_output=True, text=True)
check("that script has no syntax error", done.returncode == 0, done.stderr[:300])
# and it finds the address in both forms the page can carry
for value in ("url('https://cards.scryfall.io/large/front/9/0/abc.jpg?1700000000')", "url('/img/large/front/9/0/abc.jpg')"):
    test = f"""global.Image = function () {{ this.set = (v) => {{ got = v; }}; Object.defineProperty(this, 'src', {{ set: (v) => {{ got = v; }} }}); }};
let got = null; global.getComputedStyle = () => ({{ opacity: '0' }});
global.document = {{ body: {{ style: {{ getPropertyValue: () => {value!r} }}, classList: {{ add: () => {{}} }} }} }};
{script}
console.log(got);"""
    out = subprocess.run(["node", "-e", test], capture_output=True, text=True).stdout.strip()
    want = value[5:-2]
    check(f"it preloads {want[:36]}...", out == want, out)
print("FAILURES:", fails if fails else "none")
