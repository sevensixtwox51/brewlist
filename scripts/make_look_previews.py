#!/usr/bin/env python3
"""Takes the pictures of the themes that Settings shows, into static/looks/previews/: the Decks page of a copy of Brewlist
with no decks and no collection, so nothing of anybody's is in them. Needs Google Chrome and Node. Run it again after
changing how a theme looks."""
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app as A  # noqa: E402
from brewlist import looks  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

SHOOT = """
import { launch, sleep } from './cdp.mjs';
import { writeFileSync } from 'node:fs';
const [url, out, keys] = [process.argv[2], process.argv[3], JSON.parse(process.argv[4])];
const b = await launch(1200, 760, 9497, 1);
for (const mode of ['dark', 'light']) {
  await b.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: mode }] });
  for (const key of keys) {
    await fetch(url + '/settings/look', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ look: key }) });
    await b.goto(url + '/decks', 1600);
    await b.ev('document.fonts.ready.then(() => true)');
    await sleep(300);
    const r = await b.send('Page.captureScreenshot', { format: 'jpeg', quality: 84, captureBeyondViewport: true, clip: { x: 0, y: 0, width: 1200, height: 760, scale: 0.45 } });
    writeFileSync(`${out}/${key}-${mode}.jpg`, Buffer.from(r.data, 'base64'));
    console.log(key, mode);
  }
}
b.close(); process.exit(0);
"""


def main():
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    out = os.path.join(ROOT, "static", "looks", "previews")
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        A.PROJECTS_DIR = os.path.join(tmp, "projects")
        for name in ("COLLECTION_PATH", "COLLECTION_META_PATH", "BUILT_PREFS_PATH", "LOOK_PATH"):
            setattr(A, name, os.path.join(tmp, name.lower().replace("_path", ".data")))
        os.makedirs(A.PROJECTS_DIR)
        server = make_server("127.0.0.1", 0, A.app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        shutil.copy(os.path.join(ROOT, "scripts", "screenshots", "cdp.mjs"), tmp)    # its Chrome profile lands beside it
        with open(os.path.join(tmp, "shoot.mjs"), "w") as f:
            f.write(SHOOT)
        try:
            subprocess.run(["node", "shoot.mjs", f"http://127.0.0.1:{server.server_port}", out, json.dumps([look[0] for look in looks.LOOKS])],
                           cwd=tmp, check=True)
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
