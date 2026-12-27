"""The Rule 0 pitch writes itself, so its button only takes you back from your own words to the generated draft: it shows
only while the box holds something else, and the draft it puts back keeps up with the deck again."""
import json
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


page = A.render_builder_page()
button = re.search(r'<button[^>]*id="rule0-pitch-draft-btn"[^>]*>(.*?)</button>', page)
check("the button says what it does", button and button.group(1).endswith("Use the generated draft"), button and button.group(1))
check("...and starts hidden", button and 'style="display:none;"' in button.group(0))
check("opening Analyze again sets it to suit what the box then holds",
      "pitchBox.value = brew.pitch || lastPitchDraft;\n  fitPitchBox();\n  showDraftButton();" in page)

start = page.index("let lastPitchDraft")
script = page[start:page.index("function renderComboReference", start)]
harness = """
const els = {};
const el = () => ({ value: '', textContent: '', style: { display: 'none' }, scrollHeight: 0, on: {},
  addEventListener(kind, fn) { this.on[kind] = fn; } });
const document = { getElementById: (id) => els[id] || (els[id] = el()) };
const brew = {}; let analyzeRequestSeq = 1, lastAnalyzeData = { is_commander_format: true };
let asked = 0, answer = true;
const bwConfirm = async () => { asked++; return answer; };
const fetch = async () => ({ json: async () => ({ text: 'DRAFT' }) });
""" + script + """
const box = els['rule0-pitch'], btn = els['rule0-pitch-draft-btn'];
const shown = () => btn.style.display !== 'none';
const type = (text) => { box.value = text; box.on.input(); };
const tick = () => new Promise((done) => setTimeout(done, 0));
(async () => {
  const out = {};
  brew.pitch = 'MINE'; box.value = 'MINE'; showDraftButton(); out.beforeDraft = shown();
  writePitch(1, {}, {}); await tick(); await tick(); out.ownWhenDraftArrives = [shown(), box.value];
  answer = false; await btn.on.click(); out.declined = [box.value, brew.pitch, shown()];
  answer = true; await btn.on.click(); out.taken = [box.value, brew.pitch, shown(), asked];
  type('NEW'); out.typed = [shown(), brew.pitch];
  type('DRAFT'); out.typedBack = [shown(), brew.pitch];
  type(''); out.emptied = [shown(), brew.pitch];
  asked = 0; await btn.on.click(); out.refilled = [box.value, asked, shown()];
  console.log(JSON.stringify(out));
})();
"""
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "pitch.js")
    with open(path, "w") as f:
        f.write(harness)
    done = subprocess.run(["node", path], capture_output=True, text=True)
got = json.loads(done.stdout) if done.returncode == 0 and done.stdout.strip() else {}
check("the pitch script runs", bool(got), done.stderr[:400])
check("no button before there is a draft to go back to", got.get("beforeDraft") is False, got.get("beforeDraft"))
check("it shows once a draft arrives beside your own words, which stay", got.get("ownWhenDraftArrives") == [True, "MINE"], got.get("ownWhenDraftArrives"))
check("saying no keeps your words", got.get("declined") == ["MINE", "MINE", True], got.get("declined"))
check("saying yes puts the draft back, not saved as yours, and the button goes", got.get("taken") == ["DRAFT", "", False, 2], got.get("taken"))
check("typing your own brings the button back", got.get("typed") == [True, "NEW"], got.get("typed"))
check("typing the draft back exactly leaves it automatic", got.get("typedBack") == [False, ""], got.get("typedBack"))
check("an emptied box offers the draft again", got.get("emptied") == [True, ""], got.get("emptied"))
check("...and fills it without asking, there being nothing to lose", got.get("refilled") == ["DRAFT", 0, False], got.get("refilled"))

print("FAILURES:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
