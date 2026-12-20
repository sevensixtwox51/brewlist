"""Leaving Setup during a database or combo download and coming back shows its progress, and it can't be started twice."""
import threading

import app

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


hold, broken = threading.Event(), []


def slow(*args, **kwargs):
    hold.wait(20)
    if broken:
        raise ValueError("the download broke")


app.rebuild_price_index_isolated = app.download_spellbook_combos_isolated = slow     # nothing is downloaded
client = app.app.test_client()


def wait_for_end(job_id):
    for _ in range(200):
        if app.JOBS.get(job_id, {}).get("status") != "running":
            return
        threading.Event().wait(0.02)


for kind, url, js_name in (("database", "/price-index/refresh", "resumeDatabase"), ("combos", "/combos/download", "resumeCombos")):
    hold.clear()
    broken.clear()
    app.JOBS.clear()
    check(f"{kind}: nothing to pick up when none is running", f'const {js_name} = "";' in client.get("/setup").get_data(as_text=True))
    first = client.post(url).get_json()["job_id"]
    check(f"{kind}: a second click joins the one running", client.post(url).get_json()["job_id"] == first)
    check(f"{kind}: Setup picks its progress back up", f'const {js_name} = "{first}";' in client.get("/setup").get_data(as_text=True))
    hold.set()
    wait_for_end(first)
    check(f"{kind}: once it has finished, Setup is back to normal", f'const {js_name} = "";' in client.get("/setup").get_data(as_text=True))

    app.JOBS.clear()
    hold.set()
    broken.append(True)
    failed = client.post(url).get_json()["job_id"]
    wait_for_end(failed)
    check(f"{kind}: a failure while you were away is shown on return", f'const {js_name} = "{failed}";' in client.get("/setup").get_data(as_text=True))
    check(f"{kind}: and only once", client.get("/compare/progress/" + failed).get_json()["error"] == "the download broke"
          and f'const {js_name} = "";' in client.get("/setup").get_data(as_text=True))

print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
