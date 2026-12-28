"""Makes the sandbox its saved Fastest Table Kill results, from its made-up collection: bracket 3 on a $100 budget and
unrestricted, cut down to a few commanders and decks so it takes minutes rather than the whole search. Run from the sandbox
folder (setup.sh does)."""
import os
import sys

sys.path.insert(0, os.getcwd())
from brewlist import fastest  # noqa: E402

# set outside the guard below, so the search's own processes (which load this file too) get them as well
fastest.SECOND_LOOK, fastest.TUNE_COUNT, fastest.FINAL_GAMES = 8, 3, 500

if __name__ == "__main__":
    data = os.path.join(os.getcwd(), "data")
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    for budget in (100.0, None):
        os.environ.pop("BREWLIST_BUDGET", None)    # the search's own processes read it from here
        if budget:
            os.environ["BREWLIST_BUDGET"] = str(budget)
        fastest.BUDGET = budget
        out = fastest.run("3", data, lambda *a, **k: None, commanders_limit=limit)
        print(len(out["results"]), "decks saved,", "unrestricted" if budget is None else f"under ${budget:g}")
    # the app files each search it starts under the collection and card database it read, and calls any other out of date
    import json
    import app
    with open(app._fast_key_path(), "w", encoding="utf-8") as f:
        json.dump({app._fast_mode("3", True, True, budget): app._packing_key() for budget in (100.0, None)}, f)
