"""Makes the sandbox a saved Fastest Table Kill result, from its made-up collection: bracket 3, cut down to a few
commanders and decks so it takes minutes rather than the whole search. Run from the sandbox folder (setup.sh does)."""
import os
import sys

sys.path.insert(0, os.getcwd())
from brewlist import fastest  # noqa: E402

# set outside the guard below, so the search's own processes (which load this file too) get them as well
fastest.SECOND_LOOK, fastest.TUNE_COUNT, fastest.FINAL_GAMES = 8, 3, 500

if __name__ == "__main__":
    data = os.path.join(os.getcwd(), "data")
    out = fastest.run("3", data, lambda *a, **k: None, commanders_limit=int(sys.argv[1]) if len(sys.argv) > 1 else 40)
    # the app files each search it starts under the collection and card database it read, and calls any other out of date
    import json
    import app
    with open(app._fast_key_path(), "w", encoding="utf-8") as f:
        json.dump({app._fast_mode("3", True): app._packing_key()}, f)
    print(len(out["results"]), "decks saved")
