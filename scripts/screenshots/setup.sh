#!/bin/bash
# Builds the screenshot sandbox: a copy of the app that runs on the made-up collection in ./sample, on port 5053.
# Nothing here touches your real data: the sandbox's data folder holds only the sample files and links to public caches.
# Usage: scripts/screenshots/setup.sh [sandbox folder]      (default: /tmp/brewlist-shots)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../.." && pwd)"
BOX="${1:-/tmp/brewlist-shots}"
mkdir -p "$BOX/data/projects"
rm -rf "$BOX/brewlist" "$BOX/static"
cp -R "$REPO/brewlist" "$REPO/static" "$BOX/" && cp "$REPO/app.py" "$REPO/brewlist_cli.py" "$BOX/"
rm -rf "$BOX/brewlist/__pycache__"
cp "$HERE/sample/collection.csv" "$HERE/sample/commander_scores.json" "$BOX/data/"
cp "$HERE/sample/projects/"*.json "$BOX/data/projects/"
# public caches only (card database, EDHREC, printings, images, combos); never collection.csv, projects or scores
for f in price_index.json edhrec_cache.json printing_info.json spellbook_combos.sqlite card_stats.json image_versions.json matchup_prints.json image_cache; do
  [ -e "$BOX/data/$f" ] || { [ -e "$REPO/data/$f" ] && ln -s "$REPO/data/$f" "$BOX/data/$f"; } || true
done
cp "$HERE/cdp.mjs" "$HERE/shoot.mjs" "$HERE/fastest_sample.py" "$BOX/"; mkdir -p "$BOX/out"
if ! lsof -ti tcp:5053 >/dev/null 2>&1; then
  cd "$BOX"; NO_BROWSER=1 PORT=5053 nohup python3 app.py > out/app.out 2>&1 < /dev/null &
  disown; cd "$REPO"
fi
for i in $(seq 1 40); do curl -s -o /dev/null http://127.0.0.1:5053/decks && break; sleep 1; done
# the value chart needs the price history once (about a minute; kept in the sandbox folder afterwards)
if ! curl -s http://127.0.0.1:5053/collection/history/status | grep -q '"has_history": *true'; then
  curl -s -X POST http://127.0.0.1:5053/collection/history/build >/dev/null
  for i in $(seq 1 90); do curl -s http://127.0.0.1:5053/collection/history/status | grep -q '"running": *false' && break; sleep 3; done
fi
# saved Fastest Table Kill results to show, budget and unrestricted (a few minutes, once)
[ -e "$BOX/data/fastest_3_nopairs_under100.json" ] || (cd "$BOX" && BREWLIST_WORKERS="${BREWLIST_WORKERS:-4}" python3 fastest_sample.py)
echo "Sandbox ready in $BOX (port 5053). Take the pictures with: node $BOX/shoot.mjs   (pictures land in $BOX/out)"
echo "Stop it with: lsof -ti tcp:5053 | xargs kill"
