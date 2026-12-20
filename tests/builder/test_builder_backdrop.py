"""The Deck Builder's commander backdrop fades in once its picture has loaded and fades out when the commander is cleared."""
import os
import re
import subprocess
import tempfile

import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


html = A.app.test_client().get("/builder").get_data(as_text=True)
check("the backdrop starts invisible and has an opacity transition", re.search(r"body::before \{[^}]*opacity: 0; transition: opacity", html) is not None)
check("it is shown by a class on the body", "body.has-backdrop::before { opacity: 1; }" in html)
check("reduced motion drops the transition", "prefers-reduced-motion: reduce) { body::before { transition: none; }" in html)
check("the picture is preloaded before it is shown", "const img = new Image();" in html and "function setBackdrop(url)" in html)
check("clearing the commander no longer drops the picture at once", "removeProperty('--commander-bg-url')" not in html)
check("the picture is dimmed, not blurred", "filter: blur(" not in html and "filter:blur(" not in html)
scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "builder.js")
    with open(path, "w") as f:
        f.write(max(scripts, key=len))
    done = subprocess.run(["node", "--check", path], capture_output=True, text=True)
check("the builder script has no syntax error", done.returncode == 0, done.stderr[:300])
print("FAILURES:", fails if fails else "none")
