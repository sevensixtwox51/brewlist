"""The long jobs on the Collection page say how far they are and how long is left, and the simulation audit runs on
several cores instead of being cut off half way."""
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
failures = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        failures.append(what)


def audit_checks(coverage):
    """run() reports every card it reads, and reading on several processes gives what one process gives."""
    cards = {f"Test Card {i:02}": {"oracle_text": text, "type_line": "Sorcery", "mana_cost": "{2}{R}", "color_identity": ["R"], "cmc": 3}
             for i, text in enumerate(["Draw two cards.", "Test Card 01 deals 3 damage to each opponent.", "Create two 1/1 red Goblin creature tokens.",
                                       "Flashback {4}{R}", "Add {R}{R}{R}.", "Destroy target creature.", "Each opponent loses 2 life.", "Draw a card."])}
    real = coverage.owned_cards, coverage.clock.ensure_card_stats
    coverage.owned_cards = lambda data_dir: dict(cards)
    coverage.clock.ensure_card_stats = lambda *a, **k: {}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            seen = []
            one = coverage.run(tmp, progress=lambda done, total: seen.append((done, total)))
            check("progress is reported for every card read", seen == [(i, 8) for i in range(0, 9)], seen)
            again = []
            coverage.run(tmp, progress=lambda done, total: again.append((done, total)))
            check("cards already read are not counted as work", again == [(0, 0)], again)
        with tempfile.TemporaryDirectory() as tmp:
            several = []
            two = coverage.run(tmp, workers=2, progress=lambda done, total: several.append((done, total)))
            check("on two processes every card is still counted", several == [(i, 8) for i in range(0, 9)], several)
            check("and reads the same as on one", two["cards"] == one["cards"],
                  [n for n in cards if two["cards"].get(n) != one["cards"].get(n)])
    finally:
        coverage.owned_cards, coverage.clock.ensure_card_stats = real


def current_checks(coverage):
    """Straight after an audit nothing is out of date, cards with rules on the back included."""
    name = "Front Card // Back Card"
    cards = {name: {"oracle_text": "Draw a card.", "type_line": "Sorcery // Sorcery", "mana_cost": "{2}{U}", "color_identity": ["U"], "cmc": 3}}
    stats = {coverage.core.normalize_name(name): {"p": None, "t": None, "b": {"n": "Back Card", "tl": "Sorcery", "x": "Draw two cards.", "m": "{4}{U}"}}}
    real = coverage.owned_cards, coverage.clock.ensure_card_stats, coverage.clock._read_stats
    coverage.owned_cards = lambda data_dir: dict(cards)
    coverage.clock.ensure_card_stats = lambda *a, **k: stats
    coverage.clock._read_stats = lambda: stats
    try:
        with tempfile.TemporaryDirectory() as tmp:
            coverage.run(tmp)
            state = coverage.status(tmp)
            check("a two-faced card just read is not called new or changed", state["pending"] == 0, state["pending_names"])
            cards[name] = dict(cards[name], oracle_text="Draw three cards.")
            check("one whose text changed is", coverage.status(tmp)["pending"] == 1)
    finally:
        coverage.owned_cards, coverage.clock.ensure_card_stats, coverage.clock._read_stats = real


def server_checks(A, coverage):
    """The server passes on the audit's progress while it runs."""
    real = A._cov_command, coverage.status, A.COLLECTION_PATH, A._COV_STALL_SECONDS
    coverage.status = lambda data_dir: {"audited": False}
    client = A.app.test_client()

    def fake(script):
        A._cov_command = lambda: [sys.executable, "-c", script]

    def job():
        return client.get("/collection/coverage").get_json()["job"]

    def wait(until, seconds=20):
        end = time.time() + seconds
        while time.time() < end:
            j = job()
            if until(j):
                return j
            time.sleep(0.1)
        return job()

    with tempfile.TemporaryDirectory() as tmp:
        A.COLLECTION_PATH = os.path.join(tmp, "collection.csv")
        open(A.COLLECTION_PATH, "w").close()
        gate = os.path.join(tmp, "go")
        try:
            fake("import os, time\nprint('  0/10', flush=True)\nprint('  4/10', flush=True)\n"
                 f"while not os.path.exists({gate!r}): time.sleep(0.05)\nprint('  10/10', flush=True)\nprint('3840 cards: done', flush=True)")
            client.post("/collection/coverage/run")
            j = wait(lambda j: j.get("done") == 4)
            check("the page is told how far the audit is", j["running"] and (j["done"], j["total"]) == (4, 10), j)
            check("shutting down names the audit", any("audit" in w.lower() for w in A._running_work()), A._running_work())
            open(gate, "w").close()
            j = wait(lambda j: not j["running"])
            check("and that it finished", not j["running"] and j["error"] is None, j)
            fake("import sys; print('  0/10', flush=True); sys.exit('ran out of cards')")
            client.post("/collection/coverage/run")
            j = wait(lambda j: not j["running"])
            check("a failed audit says why", j["error"] == "ran out of cards", j)
            fake("import time; print('  0/10', flush=True); time.sleep(60)")
            A._COV_STALL_SECONDS = 1
            client.post("/collection/coverage/run")
            j = wait(lambda j: not j["running"])
            check("one that goes silent is stopped", "stopped" in (j["error"] or ""), j)
        finally:
            A._cov_command, coverage.status, A.COLLECTION_PATH, A._COV_STALL_SECONDS = real


def page_checks():
    """The wording of the time left (run in node)."""
    from brewlist.collection_page import JOB_PROGRESS_JS
    script = "const fmt = (n) => n.toLocaleString('en-US'); const esc = (s) => s;\n" + JOB_PROGRESS_JS + """
const at = (s) => s * 1000;
const out = [
  jobLeft('a', 0, 100, at(0)), jobLeft('a', 10, 100, at(20)), jobLeft('a', 80, 100, at(160)), jobLeft('a', 5, 100, at(200)),
  jobLeft('b', 0, 36000, at(0)), jobLeft('b', 100, 36000, at(20)),
  jobBar('c', 'Reading your cards', 25, 100, 'cards'), jobBar('d', 'Starting', 0, 0, 'cards'),
];
console.log(JSON.stringify(out));
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "job.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(script)
        done = subprocess.run(["node", path], capture_output=True, text=True)
    out = json.loads(done.stdout) if done.returncode == 0 else [""] * 8
    check("the script runs", done.returncode == 0, done.stderr[-400:])
    check("before anything is done it says it is still working it out", "how long" in out[0], out[0])
    check("then it gives the time left at the rate so far", out[1] == "about 3 min left", out[1])
    check("under a minute it says so", out[2] == "less than a minute left", out[2])
    check("a new run of the same job starts over", "how long" in out[3], out[3])
    check("a long one is given in hours", out[5] == "about 2 h left", out[5])
    check("the bar shows the count and its share", "25 of 100 cards" in out[6] and "width:25%" in out[6], out[6])
    check("and with no count yet it just says it is running", "Starting" in out[7] and "0 of 0" not in out[7], out[7])


def key_checks():
    """The colored bar on the coverage card says what each color is without having to point at it."""
    from brewlist.collection_page import COLLECTION_SCRIPT
    start = COLLECTION_SCRIPT.index("function covHtml(r) {")
    body = COLLECTION_SCRIPT[start:COLLECTION_SCRIPT.index("function loadCoverage(", start)]
    script = "const fmt = (n) => n.toLocaleString('en-US'); const esc = (s) => String(s);\n" + body + """
console.log(covHtml({ audited: true, summary: { cards: 1000, verified: 700, na: 50, todo: 250, gaps: 40, read: 200, changed: 6, unseen: 4 }, wordings: 0 }));
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "cov.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(script)
        done = subprocess.run(["node", path], capture_output=True, text=True)
    html = done.stdout
    key = html[html.find('class="ins-legend cov-key"'):].split("</div>")[0] if 'class="ins-legend cov-key"' in html else ""
    check("the bar has a key under it", done.returncode == 0 and key, done.stderr[-400:] or html[:200])
    for label, count in (("Fully read and checked", "700"), ("Nothing to play", "50"), ("Read, not yet checked", "210"), ("A line not read", "40")):
        check(f"the key names {label!r} with its count", f"{label} <b>{count}</b>" in key, key)


def health_run_checks():
    """While commanders are being rated, the health card shows the loading bar, not a score that shifts under your eyes."""
    from brewlist.collection_page import COLLECTION_SCRIPT, JOB_PROGRESS_JS
    cut = lambda start, end: COLLECTION_SCRIPT[COLLECTION_SCRIPT.index(start):COLLECTION_SCRIPT.index(end)]
    script = ("const fmt = (n) => n.toLocaleString('en-US'); const esc = (s) => String(s); const tipAttr = () => ''; const tipHtml = () => '';\n"
              "const HEALTH_INFO = ''; const hlAllPlans = false; const hlLevel = () => ''; const hlPips = () => ''; const packingHtml = () => ''; const fixesHtml = () => '';\n"
              + JOB_PROGRESS_JS + cut("function healthJob(r, none) {", "function packingHtml(")
              + cut("function healthHtml(r) {", "let healthTimer") + """
const part = { score: 50, viable: 3, rated: 40, full: 40, covered: 2, total: 32, types: 2 };
const health = { rated: 40, score: 61, grade: 'Good', viable: 3, thresholds: { pct: 75, core: 25 }, combos: [], archetypes: [], tips: [],
  parts: { reach: part, colors: part, spread: part, roles: part } };
console.log(JSON.stringify([healthHtml({ health, running: true, done: 40, total: 200, current: 'Teval' }),
  healthHtml({ health: { rated: 0 }, running: true, done: 0, total: 0 }), healthHtml({ health, running: false, pending: 0 })]));
""")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "health.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(script)
        done = subprocess.run(["node", path], capture_output=True, text=True)
    out = json.loads(done.stdout) if done.returncode == 0 else ["", "", ""]
    check("the health card script runs", done.returncode == 0, done.stderr[-400:])
    check("during a run it shows the loading bar", "40 of 200" in out[0] and "ph-progress" in out[0], out[0][:300])
    check("and no score from the ratings saved so far", "hl-score" not in out[0], out[0][:300])
    check("a first run shows the bar too", "ph-progress" in out[1] and "hl-score" not in out[1], out[1][:300])
    check("the score shows once the run is over", "hl-score" in out[2] and "ph-progress" not in out[2], out[2][:300])
    script = ("const fmt = (n) => n.toLocaleString('en-US'); const esc = (s) => String(s); const tipAttr = () => ''; const tipHtml = () => '';\n"
              + JOB_PROGRESS_JS + cut("function packingHtml(", "function fixesHtml(")
              + "console.log(packingHtml({ running: true, done: 30, total: 179, found: 5, current: 'Teval' }, 75));\n")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "pack.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(script)
        done = subprocess.run(["node", path], capture_output=True, text=True)
    check("the deck packing bar shows how far it is", "30 of 179" in done.stdout and "Teval" in done.stdout, done.stderr[-400:] or done.stdout)
    check("and no running result", "fit so far" not in done.stdout, done.stdout)


def update_now_checks(A):
    """"Update now" under Value over time refreshes the whole card database, not just the chart's history: it used to leave
    every price elsewhere (and Settings' date) as it was. The chart panel shows how far the refresh is, and picks it up again."""
    from brewlist.collection_page import COLLECTION_SCRIPT, JOB_PROGRESS_JS
    body = COLLECTION_SCRIPT[COLLECTION_SCRIPT.index("let histPoll = null;"):COLLECTION_SCRIPT.index("// ---- Collection health:")]
    script = r"""const fmt = (n) => n.toLocaleString('en-US'); const esc = (s) => String(s); const money = (n) => '$' + n;
const calls = [], seen = {}, clicks = {}; let reloads = 0, timers = [];
let replies = {};
const el = { innerHTML: '', clientWidth: 640, querySelector: () => ({ }), querySelectorAll: () => [] };
const one = (id) => ({ addEventListener: (t, f) => { clicks[id] = f; }, set innerHTML(v) {}, clientWidth: 640 });
const document = { getElementById: (id) => id === 'ins-hist' ? el : one(id) };
const location = { reload: () => { reloads++; } };
const setInterval = (f) => { timers.push(f); return timers.length; }; const clearInterval = (i) => { if (i) timers[i - 1] = null; };
const fetch = (url, opt) => { calls.push((opt && opt.method || 'GET') + ' ' + url); const r = replies[url]; return Promise.resolve({ ok: !!r, status: r ? 200 : 404, json: () => Promise.resolve(r || { status: 'not_found' }) }); };
const HIST_INFO = '', chgHtml = () => '', openList = () => {}, phChart = () => '', phWire = () => {}, attachZoom = () => {}, brEl = () => el;
""" + JOB_PROGRESS_JS + body + r"""
const settle = () => new Promise((r) => setTimeout(r, 5));
const beat = async () => { timers.filter(Boolean).forEach((f) => f()); await settle(); };
(async () => {
  replies = { '/collection/history/status': { has_history: true, printings: 3, updated: '2027-01-01', job: { running: false }, database: null },
    '/collection/history/total': { has_history: true, dates: ['2027-01-01'], values: [10], changes: {}, risers: [], fallers: [], covered: 1, total_copies: 1, counts: [1], added: [0] } };
  loadHistPanel(); await settle();
  seen.note = el.innerHTML;
  calls.length = 0;
  replies['/price-index/refresh'] = { job_id: 'j1' };
  replies['/compare/progress/j1'] = { status: 'running', done: 104857600, total: 524288000, stage: null };
  clicks['ph-update']({ preventDefault() {} }); await settle();
  seen.started = calls.slice();
  seen.downloading = el.innerHTML;
  replies['/compare/progress/j1'] = { status: 'running', done: 4000, total: 100000, stage: 'processing' }; await beat();
  seen.processing = el.innerHTML;
  replies['/compare/progress/j1'] = { status: 'running', done: 2097152, total: 8388608, stage: 'tags' }; await beat();
  seen.tagBytes = el.innerHTML;
  replies['/compare/progress/j1'] = { status: 'done' }; await beat();
  seen.reloads = reloads; seen.left = timers.filter(Boolean).length;
  replies['/compare/progress/j1'] = { status: 'error', error: 'MTGJSON is down' };
  clicks['ph-update']({ preventDefault() {} }); await settle(); await beat();
  seen.failed = el.innerHTML; seen.again = !!clicks['ph-get'];
  calls.length = 0; timers = [];
  replies['/collection/history/status'].database = 'j2';
  replies['/compare/progress/j2'] = { status: 'running', done: 1, total: 2, stage: 'tags' };
  loadHistPanel(); await settle();
  seen.resumed = calls.slice(); seen.tags = el.innerHTML;
  console.log(JSON.stringify(seen));
})();
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "update.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(script)
        done = subprocess.run(["node", path], capture_output=True, text=True, timeout=30)
    out = json.loads(done.stdout) if done.returncode == 0 and done.stdout else {}
    check("the value-over-time script runs", bool(out), done.stderr[-500:])
    started = out.get("started", [])
    check("Update now refreshes the card database", "POST /price-index/refresh" in started, started)
    check("and not only the chart's history", out and "POST /collection/history/build" not in started, started)
    check("the note says what it updates", "everywhere" in out.get("note", ""), out.get("note", "")[-400:])
    check("the download shows its count and time", "100 of 500 MB" in out.get("downloading", "") and "left" in out.get("downloading", ""), out.get("downloading"))
    check("the reading shows its cards", "4,000 of 100,000 cards" in out.get("processing", ""), out.get("processing"))
    check("a stage measured in bytes is given in MB", "2 of 8 MB" in out.get("tagBytes", ""), out.get("tagBytes"))
    check("no chart or figures while it runs", out and "ph-chips" not in out.get("processing", "ph-chips"), out.get("processing"))
    check("the page reloads once it is done", out.get("reloads") == 1 and out.get("left") == 0, (out.get("reloads"), out.get("left")))
    check("a failed refresh says why and offers another go", "MTGJSON is down" in out.get("failed", "") and out.get("again"), out.get("failed"))
    check("a refresh already running is picked up again", "GET /compare/progress/j2" in out.get("resumed", []) and "1 of 2" in out.get("tags", ""), (out.get("resumed"), out.get("tags")))

    client = A.app.test_client()
    with A._JOBS_LOCK:
        A.JOBS["t-db"] = {"status": "running", "done": 0, "total": 0, "stage": None, "html": None, "error": None, "kind": "database"}
    try:
        check("the server names the refresh that is running", client.get("/collection/history/status").get_json().get("database") == "t-db")
    finally:
        with A._JOBS_LOCK:
            del A.JOBS["t-db"]
    check("and none when there is none", client.get("/collection/history/status").get_json().get("database", "missing") is None)


def ready_checks():
    """A popular commander's numbers say which one is short, so a higher percentage that isn't viable is not a puzzle."""
    from brewlist.collection_page import COLLECTION_SCRIPT
    start = COLLECTION_SCRIPT.index("function hlNums(rank, sc) {")
    body = COLLECTION_SCRIPT[start:COLLECTION_SCRIPT.index("const hlModal", start)]
    script = ("const hlThr = { pct: 75, core: 25 }; const fmt = String; const tipHtml = (t, l) => l.join(' '); const tipAttr = (h) => ' data-tip=\"' + h + '\"';\n" + body + """
console.log(JSON.stringify([[85, 8, 40], [79, 18, 40], [60, 20, 40], [50, 3, 40], [80, 9, 37]].map(([pct, core_owned, core_total]) => hlNums(null, { pct, core_owned, core_total }))));
""")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "ready.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(script)
        done = subprocess.run(["node", path], capture_output=True, text=True)
    out = json.loads(done.stdout) if done.returncode == 0 else [""] * 5
    colors = [[part.split('"')[0] for part in line.split('class="')[1:]] for line in out]
    check("each number is colored by its own bar", colors == [["good", "near"], ["good", "good"], ["near", "good"], ["near", "near"], ["good", "near"]], colors or done.stderr[-300:])
    check("the hover says what viable needs", "Viable needs 10." in out[0] and "Viable needs 75%." in out[2], out[0])


if __name__ == "__main__":   # the audit's own processes import this file again
    import app as A
    from brewlist import coverage
    audit_checks(coverage)
    current_checks(coverage)
    server_checks(A, coverage)
    page_checks()
    key_checks()
    health_run_checks()
    ready_checks()
    update_now_checks(A)
    print("FAILURES:", failures or "none")
