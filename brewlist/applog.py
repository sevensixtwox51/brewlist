"""A small local log, so what the app did can be looked at afterwards: data/app.log (about 1 MB, three files kept).

What goes in it:
  - every server error with its full traceback (a request that crashed, or a background thread that did)
  - one line per page or data request with how long it took; anything over SLOW_SECONDS is flagged SLOW; failed (4xx/5xx)
    requests, including images, are logged too
  - start and stop, with the version, and the card-database rebuild (brewlist_core logs that one)
  - errors and failed or slow requests seen by the browser itself, sent to /log/client by a tiny script this module adds to
    every page (a page stuck on "0 of 7 done" or a script that threw is invisible to the server)

What never goes in it: card names, deck names, collection contents, search text or query strings -- only route names, timings,
status codes and error messages. It is never sent anywhere; data/ is not part of the repository.

Other modules write to it with logging.getLogger("brewlist") (no import of this module is needed).
"""
from __future__ import annotations

import atexit
import logging
import logging.handlers
import os
import re
import subprocess
import sys
import threading
import time

SLOW_SECONDS = 3.0
LOG_NAME = "brewlist"
_QUIET_PREFIXES = ("/static/", "/img/", "/pictures/status", "/health", "/log/client", "/compare/progress/", "/collection/progress")   # not logged while they succeed: far too many to be useful
_CLIENT_KINDS = {"js": logging.WARNING, "promise": logging.WARNING, "fetch": logging.WARNING, "fetch-failed": logging.WARNING, "slow-fetch": logging.INFO}
_client_times: list[float] = []
_client_lock = threading.Lock()
_ready = False

# Added to every HTML page the app serves (right after <head>, so errors while the page loads are caught). It does nothing for
# a report opened as a file, which has no server to tell.
CLIENT_LOG_JS = r"""<script>(function(){
if(!/^https?:$/.test(location.protocol))return;
var sent=0,seen={};
function send(kind,msg){
  msg=String(msg).replace(/\s+/g,' ').slice(0,300);
  var key=kind+'|'+msg; if(seen[key]||sent>=25)return; seen[key]=1; sent++;
  var body=JSON.stringify({kind:kind,msg:msg,page:location.pathname});
  try{ if(navigator.sendBeacon) navigator.sendBeacon('/log/client',new Blob([body],{type:'application/json'}));
       else fetch('/log/client',{method:'POST',headers:{'Content-Type':'application/json'},body:body,keepalive:true}); }catch(e){}
}
addEventListener('error',function(e){ if(e.target&&e.target!==window)return; send('js',(e.message||'error')+' ('+String(e.filename||'').replace(/^.*\//,'')+':'+(e.lineno||0)+')'); });
addEventListener('unhandledrejection',function(e){ var r=e.reason; send('promise',(r&&r.message)||r); });
var orig=window.fetch; if(!orig)return;
window.fetch=function(input,init){
  var url=typeof input==='string'?input:(input&&input.url)||'', t=Date.now(), path;
  try{ var u=new URL(url,location.href); path=u.origin===location.origin?u.pathname:null; }catch(e){ path=null; }
  var p=orig.apply(this,arguments);
  if(!path||path==='/health'||path==='/log/client')return p;
  return p.then(function(r){
    if(!r.ok) send('fetch',path+' '+r.status);
    else if(Date.now()-t>8000) send('slow-fetch',path+' took '+Math.round((Date.now()-t)/1000)+'s');
    return r;
  },function(err){ send('fetch-failed',path+' '+((err&&err.message)||err)); throw err; });
};
})();</script>"""


def _git_version() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=os.path.dirname(os.path.abspath(__file__)),
                             capture_output=True, text=True, timeout=3)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def init(app, data_dir: str) -> logging.Logger:
    """Starts the log file and hooks it into the Flask app. Safe to call once; a log that cannot be written (read-only folder,
    full disk) is skipped, because logging must never stop the app."""
    global _ready
    log = logging.getLogger(LOG_NAME)
    if _ready:
        return log
    _ready = True
    log.setLevel(logging.INFO)
    log.propagate = False
    try:
        os.makedirs(data_dir, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(os.path.join(data_dir, "app.log"), maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S"))
        log.addHandler(handler)
    except OSError:
        log.addHandler(logging.NullHandler())
        return log

    log.info("START pid=%s python=%s version=%s", os.getpid(), sys.version.split()[0], _git_version())
    atexit.register(lambda: log.info("STOP pid=%s", os.getpid()))

    prev_thread_hook, prev_hook = threading.excepthook, sys.excepthook

    def thread_hook(args):
        log.error("THREAD %s crashed", getattr(args.thread, "name", "?"), exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
        prev_thread_hook(args)

    def main_hook(tp, val, tb):
        log.error("UNCAUGHT", exc_info=(tp, val, tb))
        prev_hook(tp, val, tb)

    threading.excepthook, sys.excepthook = thread_hook, main_hook

    from flask import g, request
    from flask import got_request_exception

    @app.before_request
    def _log_start():
        g._applog_t0 = time.perf_counter()

    @app.after_request
    def _log_request(resp):
        try:
            t0 = getattr(g, "_applog_t0", None)
            secs = (time.perf_counter() - t0) if t0 is not None else 0.0
            path = request.path
            quiet = path.startswith(_QUIET_PREFIXES)
            if resp.status_code >= 400:
                log.warning("%s %s -> %s %.1fs", request.method, path, resp.status_code, secs)
            elif secs >= SLOW_SECONDS:
                log.warning("SLOW %s %s -> %s %.1fs", request.method, path, resp.status_code, secs)
            elif not quiet and resp.status_code != 304:
                log.info("%s %s -> %s %.2fs", request.method, path, resp.status_code, secs)
            # the client-side reporter goes into every page
            if resp.status_code == 200 and resp.mimetype == "text/html" and not resp.direct_passthrough:
                body = resp.get_data(as_text=True)
                m = re.search(r"<head[^>]*>", body)
                if m and "/log/client" not in body[:m.end() + 200]:
                    resp.set_data(body[:m.end()] + CLIENT_LOG_JS + body[m.end():])
        except Exception:  # noqa: BLE001 -- logging must never break a response
            pass
        return resp

    def _on_exception(sender, exception, **_):
        try:
            log.error("ERROR %s %s", request.method, request.path, exc_info=exception)
        except Exception:  # noqa: BLE001
            pass

    got_request_exception.connect(_on_exception, app, weak=False)   # a local function: a weak reference would be dropped at once

    @app.route("/log/client", methods=["POST"])
    def _client_log():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return ("", 204)
        now = time.time()
        with _client_lock:
            _client_times[:] = [t for t in _client_times if now - t < 3600]
            if len(_client_times) >= 200:
                return ("", 204)
            _client_times.append(now)
        kind = body.get("kind")
        if kind not in _CLIENT_KINDS:
            return ("", 204)
        clean = lambda v, n: re.sub(r"[\r\n]+", " ", str(v if v is not None else ""))[:n]
        log.log(_CLIENT_KINDS[kind], "BROWSER %s on %s: %s", kind, clean(body.get("page"), 80).split("?")[0], clean(body.get("msg"), 300))
        return ("", 204)

    return log
